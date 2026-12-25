"""Local web page of the sealing tool (3.4.4).

The page calculates nothing itself: every request is passed to the modules in
the 'sealing' package. It listens only on this computer (127.0.0.1).
Start it with 'Start Sealing Tool.bat' or: python app.py
"""
import json
import re
import shutil
import sys
import tempfile
import threading
import uuid
import webbrowser
from pathlib import Path

from flask import Flask, abort, render_template, request, send_file
from werkzeug.utils import secure_filename

from sealing import acquire, anchor, core, normalize, store
from sealing import verify as verifier

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 200 * 1024 * 1024
UPLOADS = store.ROOT / "uploads"
ADDRESS = "http://127.0.0.1:5000"
TIME_ZONES = [f"{'+' if m >= 0 else '-'}{abs(m) // 60:02d}:{abs(m) % 60:02d}"
              for m in sorted({h * 60 for h in range(-12, 15)} | {-210, 210, 270, 330, 345, 390, 570, 630})]
DATASET_FILES = {"certificate.json", "seal.json", "stamp.txt", "data-with-ids.xlsx", "data-with-ids.csv"}


class FormProblem(ValueError):
    pass


def _numbers(text, n):
    """'1-3, 5' -> [1, 2, 3, 5], each between 1 and n."""
    out = []
    for part in [p.strip() for p in text.split(",") if p.strip()]:
        m = re.fullmatch(r"(\d+)\s*-\s*(\d+)|(\d+)", part)
        if not m:
            raise FormProblem(f"Question numbers must look like 1-5 or 1, 2, 4, not {part!r}")
        a, b = (int(m.group(1)), int(m.group(2))) if m.group(1) else (int(m.group(3)), int(m.group(3)))
        if not 1 <= a <= b <= n:
            raise FormProblem(f"Question numbers must be between 1 and {n}")
        out += [i for i in range(a, b + 1) if i not in out]
    if not out:
        raise FormProblem("Give the question numbers each indicator uses")
    return out


def _json_upload(field, required=False):
    f = request.files.get(field)
    if not f or not f.filename:
        if required:
            raise FormProblem("Choose the certificate file")
        return None
    try:
        return json.loads(f.read().decode("utf-8-sig"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise FormProblem(f"{f.filename} is not a file produced by this tool")


def _save_upload(f, folder, stem):
    suffix = Path(f.filename).suffix.lower()
    if suffix not in (".xlsx", ".csv"):
        raise FormProblem("The data file must be .xlsx or .csv")
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{stem}{suffix}"
    f.save(path)
    return path


@app.route("/")
def home():
    return render_template("home.html")


# ---------- 1. Commit ----------

@app.route("/commit", methods=["GET", "POST"])
def commit():
    form, error = request.form, None
    if request.method == "POST":
        try:
            questions = [normalize.column_name(q) for q in form.get("questions", "").splitlines()]
            questions = [q for q in questions if q]
            indicators = []
            for i in (1, 2, 3):
                name = normalize.text(form.get(f"name{i}", ""))
                if not name:
                    continue
                op = form.get(f"op{i}")
                if op not in core.OPERATIONS:
                    raise FormProblem("Choose how each indicator is calculated")
                threshold = None
                if op == "percent_at_or_above":
                    threshold = normalize.value(form.get(f"thr{i}", ""), None)
                    if not re.fullmatch(r"-?\d+(\.\d+)?", threshold):
                        raise FormProblem(f"Indicator {name!r}: write the value answers must reach, e.g. 4")
                definition = {"name": name,
                              "columns": [questions[k - 1] for k in _numbers(form.get(f"cols{i}", ""), len(questions))],
                              "operation": op, "threshold": threshold,
                              "decimals": int(form.get(f"dec{i}", "1"))}
                indicators.append(definition)
            cf, problems = core.make_commitment(form.get("survey", ""), questions, form.get("opens"),
                                                form.get("closes"), form.get("tz", "+03:00"),
                                                form.get("deadline"), indicators)
            key = store.save_commitment(cf)
            late = cf["anchored"] and cf["timestamps"][0]["time"] > _utc(cf["commitment"]["period"]["opens"])
            return render_template("commit_done.html", cf=cf, key=key, problems=problems, late=late)
        except (FormProblem, core.Problem) as exc:
            error = str(exc)
    return render_template("commit.html", form=form, error=error, zones=TIME_ZONES)


def _utc(local_iso):
    from datetime import datetime, timezone
    return datetime.fromisoformat(local_iso).astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


# ---------- 2. Seal ----------

@app.route("/seal", methods=["GET", "POST"])
def seal():
    error = None
    commitments = store.commitments()
    form = request.form
    if request.method == "POST" and "token" not in form:          # step 1: read the file
        try:
            cf = store.commitment(form.get("commitment", ""))
            if cf is None:
                raise FormProblem("Choose the commitment this survey was made under")
            if not normalize.text(form.get("dataset_name", "")):
                raise FormProblem("Write a name for the dataset")
            f = request.files.get("data")
            if not f or not f.filename:
                raise FormProblem("Choose the data file exported from the survey platform")
            token = uuid.uuid4().hex
            folder = UPLOADS / token
            path = _save_upload(f, folder, "data")
            parent = request.files.get("parent")
            if parent and parent.filename:
                parent.save(folder / "parent.json")
                _parent_certificate(folder)
            columns, count = core.column_names(path)
            return render_template("seal_columns.html", token=token, columns=columns, count=count,
                                   filename=f.filename, form=form, cf=cf)
        except (FormProblem, core.Problem, acquire.FileProblem) as exc:
            error = str(exc)
    elif request.method == "POST":                                  # step 2: seal
        token = form["token"]
        if not re.fullmatch(r"[0-9a-f]{32}", token):
            abort(400)
        folder = UPLOADS / token
        try:
            cf = store.commitment(form.get("commitment", ""))
            path = next(folder.glob("data.*"))
            id_column = form.get("id_column") or None
            ds = core.read_dataset(path, id_column, cf["commitment"]["period"]["time_zone"])
            certificate, seal_file, problems = core.seal(ds, cf, form.get("dataset_name", ""),
                                                         _parent_certificate(folder))
            key, out = store.save_sealed(certificate, seal_file, core.stamp(certificate))
            if ds.assigned_ids:
                core.write_with_ids(ds, out / f"data-with-ids{path.suffix}")
            shutil.rmtree(folder, ignore_errors=True)
            return render_template("seal_done.html", c=certificate, key=key, problems=problems,
                                   stamp=core.stamp(certificate), assigned=ds.assigned_ids,
                                   suffix=path.suffix, late=core.after_deadline(certificate, cf),
                                   indicator_text=core.indicator_text)
        except StopIteration:
            error = "The uploaded file is no longer there. Choose it again."
        except (FormProblem, core.Problem, acquire.FileProblem) as exc:
            error = str(exc)
            shutil.rmtree(folder, ignore_errors=True)
    return render_template("seal.html", commitments=commitments, error=error, form=form)


def _parent_certificate(folder):
    p = folder / "parent.json"
    if not p.exists():
        return None
    try:
        c = store.read_json(p)
        c["dataset_hash"]
        return c
    except (ValueError, KeyError, TypeError):
        raise FormProblem("The earlier certificate is not a certificate produced by this tool")


# ---------- 3. Verify ----------

@app.route("/verify", methods=["GET", "POST"])
def verify():
    error = None
    if request.method == "POST":
        tmp = Path(tempfile.mkdtemp(prefix="verify-"))
        try:
            certificate = _json_upload("certificate", required=True)
            if "dataset_hash" not in certificate:
                raise FormProblem("The certificate file is not a certificate produced by this tool")
            commitment = _json_upload("commitment")
            seal_file = _json_upload("seal")
            f = request.files.get("data")
            data_path = _save_upload(f, tmp, "data") if f and f.filename else None
            report = verifier.verify(certificate, commitment, seal_file, data_path)
            store.log_verification(report)
            return render_template("verify_result.html", r=report, c=certificate)
        except (FormProblem, KeyError, TypeError) as exc:
            error = str(exc) if isinstance(exc, FormProblem) else "A file given is not one produced by this tool"
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    return render_template("verify.html", error=error)


# ---------- 4. Download ----------

@app.route("/download")
def download(notice=None, problems=()):
    return render_template("download.html", commitments=store.commitments(), datasets=store.datasets(),
                           notice=notice, problems=problems)


@app.route("/anchor/<kind>/<key>", methods=["POST"])
def anchor_again(kind, key):
    """Timestamp an unanchored commitment or certificate now, without sealing the data again."""
    if kind == "commitment" and re.fullmatch(r"[0-9a-f]{16}", key) and store.commitment(key):
        cf = store.commitment(key)
        entry, problems = anchor.anchor(cf["commitment_hash"])
        if entry:
            store.save_commitment(store.add_token(cf, entry))
    elif kind == "dataset" and store.dataset_folder(key):
        folder = store.dataset_folder(key)
        c = store.read_json(folder / "certificate.json")
        entry, problems = anchor.anchor(c["dataset_hash"])
        if entry:
            c = store.add_token(c, entry)
            store.update_sealed(folder, c, core.stamp(c))
    else:
        abort(404)
    if entry:
        return download(notice=f"Timestamped by {entry['authority']} at {entry['time'].replace('T', ' ').replace('Z', ' UTC')}.")
    return download(notice="No timestamping authority could be reached. Try again later.", problems=problems)


@app.route("/file/commitment/<key>")
def commitment_file(key):
    if not re.fullmatch(r"[0-9a-f]{16}", key):
        abort(404)
    path = store.ROOT / "commitments" / f"{key}.json"
    if not path.exists():
        abort(404)
    return send_file(path, as_attachment=True, download_name=f"commitment-{key}.json")


@app.route("/file/dataset/<key>/<name>")
def dataset_file(key, name):
    folder = store.dataset_folder(key)
    if folder is None or name not in DATASET_FILES or not (folder / name).exists():
        abort(404)
    label = secure_filename(store.read_json(folder / "certificate.json")["dataset_name"]) or "dataset"
    return send_file(folder / name, as_attachment=True, download_name=f"{label}-{name}")


if __name__ == "__main__":
    if "--no-browser" not in sys.argv:
        threading.Timer(1.5, lambda: webbrowser.open(ADDRESS)).start()
    print(f"Sealing tool running at {ADDRESS}  (close this window to stop it)")
    app.run(host="127.0.0.1", port=5000, debug=False)
