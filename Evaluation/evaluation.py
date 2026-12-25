"""Evaluation of the sealing tool (thesis 3.5.2, Table 9).

The data is synthetic. Each response answers three questions, "هل أنت راضٍ عن خدمة ...؟" (are you
satisfied with the ... service?), one for each of three services, on a five-point scale scored from 1 to 5,
and about three responses in ten carry a short optional comment in free text, in Arabic or English.
The indicator is the mean of all the answers; the comment is not part of it.

Three stages, each a full measurement cycle with its own commitment: 100, 1,000 and 5,000 responses.

Run the steps in this order:
  python evaluation.py commit    make and timestamp the commitments, before the survey opens
  python evaluation.py data      build the three datasets
  python evaluation.py seal      seal them after the survey closes, and the baseline file hash
  python evaluation.py naming    six kinds of change, a hundred times each at random rows, per stage
  powershell -File excel_ops.ps1 the five harmless operations, done by Microsoft Excel itself
  python evaluation.py excel     compare every cell, then verify each Excel output
  python evaluation.py attacks   the attacks that apply at Level 1, seven cases in all
  python evaluation.py attack-figures   only the edit of the figures in the certificate, added to
                                 results/attacks.csv without running the other attacks again
  python evaluation.py cost      seconds and bytes
  python evaluation.py report    results/summary.md
"""
import copy
import csv
import hashlib
import json
import random
import shutil
import statistics
import sys
import tempfile
import time
from datetime import datetime, timedelta
from decimal import Decimal
from pathlib import Path

import openpyxl
from openpyxl.cell import WriteOnlyCell

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "Sealing Tool"))
from sealing import anchor, core  # noqa: E402
from sealing import verify as verifier  # noqa: E402

TZ = "+03:00"
ID_COL = "رقم الرد"
TIME_COL = "وقت الإرسال"
SERVICES = ["الاستقبال", "الاستشارة", "المتابعة"]
QUESTIONS = [f"هل أنت راضٍ عن خدمة {s}؟" for s in SERVICES]
COMMENT_COL = "تعليق (اختياري)"
COLUMNS = [ID_COL, TIME_COL] + QUESTIONS + [COMMENT_COL]
QS = [COLUMNS.index(q) for q in QUESTIONS]          # the answer columns
CM = COLUMNS.index(COMMENT_COL)                     # the comment column
# Short comments as respondents type them. Some have spaces around them, a double space inside or a
# line break, which the text rule of Table 7 has to keep stable. No two of them are the same text
# after normalization, so replacing one with another is always a real change.
COMMENTS = ["الخدمة ممتازة", "شكراً لكم", "الموظف متعاون", "الانتظار طويل", "أتمنى سرعة الرد",
            "Good service", "Thank you", "Very helpful staff", "Too slow",
            "  الخدمة جيدة  ", "Good  but  slow", "شكراً\nالخدمة سريعة", "Nice people\nThank you "]
STAGES = {1: 100, 2: 1000, 3: 5000}
INDICATOR = {"name": "متوسط الرضا عن الخدمات", "columns": QUESTIONS,
             "operation": "mean", "threshold": None, "decimals": 2}
DATE_FORMAT = "yyyy-mm-dd hh:mm:ss"
RESULTS = HERE / "results"
WORK = Path(tempfile.gettempdir()) / "sealing-evaluation"      # trial files, outside cloud sync
KINDS = ["changed value", "deleted row", "inserted row", "pair keeping the average",
         "changed identifier", "changed date"]
TRIALS = 100


def stage_dir(n):
    d = HERE / f"stage{n}"
    d.mkdir(exist_ok=True)
    return d


def save_json(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")


def load_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def sha256_file(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def local(text):
    """'2026-12-15T00:30+03:00' -> naive local datetime."""
    return datetime.fromisoformat(text).replace(tzinfo=None)


# ---------- step 1: commitments ----------

def cmd_commit():
    now = datetime.now().replace(second=0, microsecond=0)
    opens = now + timedelta(minutes=4)
    closes = opens + timedelta(minutes=10)
    deadline = closes + timedelta(days=7)
    late_closes = opens + timedelta(minutes=2)
    late_deadline = late_closes + timedelta(minutes=2)
    f = "%Y-%m-%dT%H:%M"
    for n, size in STAGES.items():
        name = f"قياس الرضا عن الخدمات - المرحلة {n} ({size:,} رد، بيانات تجريبية)"
        for file, survey, end, dl in (
                ("commitment.json", name, closes, deadline),
                ("late-commitment.json", name + " - لاختبار الموعد النهائي", late_closes, late_deadline)):
            cf, problems = core.make_commitment(survey, QUESTIONS + [COMMENT_COL], opens.strftime(f), end.strftime(f), TZ,
                                                dl.strftime(f), [copy.deepcopy(INDICATOR)])
            if not cf["anchored"]:
                raise SystemExit(f"stage {n} {file}: not anchored: {problems}")
            save_json(stage_dir(n) / file, cf)
            print(f"stage {n} {file}: {cf['commitment_hash'][:16]} anchored "
                  f"{cf['timestamps'][0]['time']} by {cf['timestamps'][0]['authority']}")
    print(f"opens {opens:%H:%M}, closes {closes:%H:%M}, late deadline {late_deadline:%H:%M} (UTC{TZ})")


# ---------- step 2: synthetic data ----------

SCALE = [1, 2, 3, 4, 5]                            # 1 = not satisfied at all, 5 = fully satisfied
WEIGHTS = [[0.03, 0.05, 0.12, 0.35, 0.45],         # reception
           [0.05, 0.07, 0.18, 0.35, 0.35],         # consultation
           [0.06, 0.09, 0.20, 0.33, 0.32]]         # follow-up


def new_response(rng, rid, when):
    answers = [rng.choices(SCALE, w)[0] for w in WEIGHTS]
    comment = rng.choice(COMMENTS) if rng.random() < 0.3 else None
    return [rid, when] + answers + [comment]


def write_xlsx(path, rows):
    wb = openpyxl.Workbook(write_only=True)
    ws = wb.create_sheet("Sheet1")
    ws.append(COLUMNS)
    for r in rows:
        out = []
        for v in r:
            if isinstance(v, datetime):
                c = WriteOnlyCell(ws, value=v)
                c.number_format = DATE_FORMAT
                out.append(c)
            else:
                out.append(v)
        ws.append(out)
    wb.save(path)


def read_rows(path):
    wb = openpyxl.load_workbook(path, read_only=True)
    rows = [list(r) for r in wb.worksheets[0].iter_rows(min_row=2, values_only=True)]
    wb.close()
    return [r + [None] * (len(COLUMNS) - len(r)) for r in rows]     # trailing empty cells are not stored


def cmd_data():
    for n, size in STAGES.items():
        cf = load_json(stage_dir(n) / "commitment.json")
        opens, closes = (local(cf["commitment"]["period"][k]) for k in ("opens", "closes"))
        rng = random.Random(1000 + n)
        span = int((closes - opens).total_seconds())
        times = sorted(opens + timedelta(seconds=rng.randrange(span)) for _ in range(size))
        rows = [new_response(rng, i, t) for i, t in enumerate(times, start=1)]
        write_xlsx(stage_dir(n) / "data.xlsx", rows)
        print(f"stage {n}: {size} responses, {(stage_dir(n) / 'data.xlsx').stat().st_size:,} bytes")


# ---------- step 3: sealing, and the baseline (one hash of the exported file, timestamped) ----------

def seal_file(n, data, cf, name, log):
    """Seal through the tool's own functions, as the Seal page does; log the anchoring time."""
    ds = core.read_dataset(data, ID_COL, TZ)
    real = anchor.anchor

    def timed(h):
        t = time.perf_counter()
        result = real(h)
        log.append(time.perf_counter() - t)
        return result
    anchor.anchor = timed                     # core calls anchor.anchor, so it is timed there
    try:
        cert, seal, problems = core.seal(ds, cf, name)
    finally:
        anchor.anchor = real
    if not cert["anchored"]:
        raise SystemExit(f"stage {n}: {name} not anchored: {problems}")
    return cert, seal


def cmd_seal():
    for n, size in STAGES.items():
        d = stage_dir(n)
        cf = load_json(d / "commitment.json")
        closes = datetime.fromisoformat(cf["commitment"]["period"]["closes"])
        if datetime.now().astimezone() < closes:
            raise SystemExit(f"The survey closes at {closes:%H:%M}; seal after that.")
        log = []
        cert, seal = seal_file(n, d / "data.xlsx", cf, f"المرحلة {n} - {size:,} رد", log)
        save_json(d / "certificate.json", cert)
        save_json(d / "seal.json", seal)
        (d / "stamp.txt").write_text(core.stamp(cert), encoding="utf-8")
        fh = sha256_file(d / "data.xlsx")
        entry, problems = anchor.anchor(fh)
        save_json(d / "baseline.json", {"method": "SHA-256 of the exported file, timestamped",
                                        "file": "data.xlsx", "file_sha256": fh, "timestamps": [entry] if entry else [],
                                        "problems": problems})
        save_json(d / "timings.json", {"anchoring_seconds_at_sealing": log})
        print(f"stage {n}: sealed {cert['response_count']} responses, indicator "
              f"{cert['indicators'][0]['value']}, anchored by {cert['timestamps'][0]['authority']} "
              f"at {cert['timestamps'][0]['time']} ({log[0]:.2f} s)")


def load_stage(n):
    d = stage_dir(n)
    return (load_json(d / "certificate.json"), load_json(d / "commitment.json"),
            load_json(d / "seal.json"), load_json(d / "baseline.json"))


# ---------- step 4: naming of changed rows ----------

def data_changed(res):
    """True if verification says the data differs from the sealed data (other checks aside)."""
    return any(c["status"] == "fail" and c["title"].startswith(("The data has changed", "The data cannot be read"))
               for c in res["checks"])


def reported(res):
    return ({rid for rid, _ in res["changed"]}, {rid for rid, _ in res["deleted"]},
            {rid for rid, _ in res["inserted"]})


def inject(kind, rows, rng, n_trial):
    """Return (new rows, expected changed, expected deleted, expected inserted, note)."""
    rows = [list(r) for r in rows]
    ids = [str(r[0]) for r in rows]
    unused = 900000 + n_trial
    if kind == "changed value":                    # one of the three answers or the comment
        i, c = rng.randrange(len(rows)), rng.choice(QS + [CM])
        old = rows[i][c]
        if c == CM:
            rows[i][c] = rng.choice([s for s in COMMENTS if s != old])
        else:
            rows[i][c] = rng.choice([s for s in SCALE if s != old])
        return rows, {ids[i]}, set(), set(), f"{COLUMNS[c]}: {old!r} -> {rows[i][c]!r}"
    if kind == "deleted row":
        i = rng.randrange(len(rows))
        del rows[i]
        return rows, set(), {ids[i]}, set(), ""
    if kind == "inserted row":
        i = rng.randrange(len(rows) + 1)
        when = rows[min(i, len(rows) - 1)][1]
        rows.insert(i, new_response(rng, unused, when))
        return rows, set(), set(), {str(unused)}, f"at position {i + 1}"
    if kind == "pair keeping the average":
        c = rng.choice(QS)
        up = [i for i, r in enumerate(rows) if r[c] <= 4]
        down = [i for i, r in enumerate(rows) if r[c] >= 2]
        a = rng.choice(up)
        b = rng.choice([i for i in down if i != a])
        rows[a][c] += 1
        rows[b][c] -= 1
        return rows, {ids[a], ids[b]}, set(), set(), f"{COLUMNS[c]}: +1 and -1"
    if kind == "changed identifier":
        i = rng.randrange(len(rows))
        rows[i][0] = unused
        return rows, set(), {ids[i]}, {str(unused)}, f"{ids[i]} -> {unused}"
    if kind == "changed date":
        i = rng.randrange(len(rows))
        shift = timedelta(minutes=rng.choice([-1, 1]) * rng.randint(1, 72 * 60))
        rows[i][1] = rows[i][1] + shift
        return rows, {ids[i]}, set(), set(), f"shifted {shift}"
    raise ValueError(kind)


def cmd_naming(stages=None):
    WORK.mkdir(exist_ok=True)
    RESULTS.mkdir(exist_ok=True)
    out = RESULTS / "naming.csv"
    done = set()
    if out.exists():
        with open(out, encoding="utf-8-sig") as f:
            done = {(int(r["stage"]), r["kind"], int(r["trial"])) for r in csv.DictReader(f)}
    fields = ["stage", "kind", "trial", "expected_changed", "expected_deleted", "expected_inserted",
              "reported_changed", "reported_deleted", "reported_inserted", "named_exactly",
              "reported_as_changed", "indicator_certificate", "indicator_recalculated",
              "baseline_reports_change", "baseline_names_rows", "note"]
    new_file = not out.exists()
    with open(out, "a", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        if new_file:
            w.writeheader()
        for n in (stages or STAGES):
            cert, cf, seal, base = load_stage(n)
            rows = read_rows(stage_dir(n) / "data.xlsx")
            trial_file = WORK / f"stage{n}-trial.xlsx"
            for k, kind in enumerate(KINDS):
                rng = random.Random(f"{n}-{kind}")
                t0 = time.perf_counter()
                for t in range(1, TRIALS + 1):
                    case = inject(kind, rows, rng, t)        # always drawn, so a resumed run stays the same
                    if (n, kind, t) in done:
                        continue
                    new_rows, ec, ed, ei, note = case
                    write_xlsx(trial_file, new_rows)
                    res = verifier.verify(cert, cf, seal, trial_file)
                    rc, rd, ri = reported(res)
                    ind = res["indicators"][0]
                    w.writerow({"stage": n, "kind": kind, "trial": t,
                                "expected_changed": " ".join(sorted(ec)), "expected_deleted": " ".join(sorted(ed)),
                                "expected_inserted": " ".join(sorted(ei)),
                                "reported_changed": " ".join(sorted(rc)), "reported_deleted": " ".join(sorted(rd)),
                                "reported_inserted": " ".join(sorted(ri)),
                                "named_exactly": (rc, rd, ri) == (ec, ed, ei),
                                "reported_as_changed": data_changed(res),
                                "indicator_certificate": ind["certificate"], "indicator_recalculated": ind["recalculated"],
                                "baseline_reports_change": sha256_file(trial_file) != base["file_sha256"],
                                "baseline_names_rows": False, "note": note})
                    f.flush()
                print(f"stage {n} {kind}: {time.perf_counter() - t0:.0f} s", flush=True)


# ---------- step 6: the harmless operations done by Excel (excel_ops.ps1), checked here ----------

OPS = [("open and save", "op1-open-save.xlsx"), ("xlsx to CSV UTF-8", "op2-csv-utf8.csv"),
       ("reorder the columns", "op3-reorder-columns.xlsx"), ("reorder the rows", "op4-sort-rows.xlsx"),
       ("number formatting", "op5-number-format.xlsx")]


def table_by_id(path):
    """{identifier: {column: raw value}} read without the tool, for the independent comparison."""
    if path.suffix == ".csv":
        with open(path, encoding="utf-8-sig", newline="") as f:
            rows = list(csv.reader(f))
    else:
        wb = openpyxl.load_workbook(path, read_only=True)
        rows = [list(r) for r in wb.worksheets[0].iter_rows(values_only=True)]
        wb.close()
    header = rows[0]
    key = header.index(ID_COL)
    out = {}
    for r in rows[1:]:
        if all(v in (None, "") for v in r):
            continue
        rid = r[key]
        rid = str(int(rid)) if isinstance(rid, (int, float)) else str(rid)
        out[rid] = dict(zip(header, r))
    return out


def same_value(a, b):
    """a: the original cell from openpyxl; b: the cell after Excel (xlsx value or CSV text)."""
    if a in (None, "") or b in (None, ""):
        return a in (None, "") and b in (None, "")
    if isinstance(a, datetime):
        if isinstance(b, str):
            try:
                b = datetime.strptime(b, "%Y-%m-%d %H:%M:%S")
            except ValueError:
                return False
        return isinstance(b, datetime) and abs((a - b).total_seconds()) < 0.001
    if isinstance(a, (int, float)):
        try:
            return Decimal(str(a)) == Decimal(str(b))
        except ArithmeticError:
            return False
    return str(a) == str(b)


def cmd_excel():
    RESULTS.mkdir(exist_ok=True)
    rows_out = []
    for n in STAGES:
        cert, cf, seal, base = load_stage(n)
        original = table_by_id(stage_dir(n) / "data.xlsx")
        for op, name in OPS:
            path = stage_dir(n) / "excel" / name
            after = table_by_id(path)
            diffs = []
            for rid in sorted(set(original) | set(after), key=lambda x: int(x) if x.isdigit() else 0):
                if rid not in original or rid not in after:
                    diffs.append(f"row {rid} missing on one side")
                    continue
                for col in COLUMNS:
                    if not same_value(original[rid].get(col), after[rid].get(col)):
                        diffs.append(f"{rid}/{col}: {original[rid].get(col)!r} -> {after[rid].get(col)!r}")
            res = verifier.verify(cert, cf, seal, path)
            rc, rd, ri = reported(res)
            rows_out.append({"stage": n, "operation": op, "file": name,
                             "cells_compared": len(original) * len(COLUMNS),
                             "cells_changed_by_excel": len(diffs), "example": diffs[0] if diffs else "",
                             "tool_reports_change": data_changed(res),
                             "tool_changed": len(rc), "tool_deleted": len(rd), "tool_inserted": len(ri),
                             "indicator_recalculated": res["indicators"][0]["recalculated"],
                             "baseline_reports_change": sha256_file(path) != base["file_sha256"]})
            r = rows_out[-1]
            print(f"stage {n} {op}: Excel changed {r['cells_changed_by_excel']} cells; "
                  f"tool reports change: {r['tool_reports_change']}; baseline: {r['baseline_reports_change']}")
    with open(RESULTS / "excel_operations.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows_out[0]))
        w.writeheader()
        w.writerows(rows_out)


# ---------- step 7: attacks (Table 5, those that apply at Level 1) ----------

def checks_failed(res):
    return [c["title"] for c in res["checks"] if c["status"] == "fail"]


def attack_row(n, attack, how, res, expected, extra=""):
    fails = checks_failed(res)
    print(f"stage {n} {attack}: reported={not res['intact']} ({'; '.join(fails) or 'no failed check'})")
    return {"stage": n, "attack": attack, "how": how, "expected": expected,
            "reported": not res["intact"], "failed_checks": "; ".join(fails),
            "rows_named": len(res["changed"]) + len(res["deleted"]) + len(res["inserted"]),
            "indicator_certificate": res["indicators"][0]["certificate"] if res["indicators"] else "",
            "indicator_recalculated": res["indicators"][0]["recalculated"] if res["indicators"] else "",
            "note": extra}


def edited_figures(n, size, cert, cf, seal, d, att):
    """A1b. The figures written in the certificate are raised: the mean by 0.30 and the number of
    responses by one in twenty. The data and the seal file are left as they were sealed."""
    c = copy.deepcopy(cert)
    ind = c["indicators"][0]
    old_value, old_count = ind["value"], c["response_count"]
    ind["value"] = f"{Decimal(old_value) + Decimal('0.30'):.2f}"
    c["response_count"] = old_count + max(1, size // 20)
    save_json(att / "a1b-edited-figures.json", c)
    return attack_row(n, "figures edited in the certificate",
                      f"mean raised from {old_value} to {ind['value']}, number of responses from {old_count} "
                      f"to {c['response_count']}", verifier.verify(c, cf, seal, d / "data.xlsx"), "reported")


def cmd_attack_figures():
    """Run attack A1b alone on each stage and put its rows into results/attacks.csv, after the change
    after sealing. The other attacks are left as they are, with their timestamps."""
    rows = [r for r in read_csv("attacks.csv") if r["attack"] != "figures edited in the certificate"]
    out = []
    for n, size in STAGES.items():
        d = stage_dir(n)
        cert, cf, seal, base = load_stage(n)
        row = edited_figures(n, size, cert, cf, seal, d, d / "attacks")
        for r in [r for r in rows if int(r["stage"]) == n]:
            out.append(r)
            if r["attack"] == "change after sealing":
                out.append(row)
    with open(RESULTS / "attacks.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(out[0]))
        w.writeheader()
        w.writerows(out)


def cmd_attacks():
    RESULTS.mkdir(exist_ok=True)
    WORK.mkdir(exist_ok=True)
    out = []
    for n, size in STAGES.items():
        d = stage_dir(n)
        att = d / "attacks"
        att.mkdir(exist_ok=True)
        cert, cf, seal, base = load_stage(n)
        rows = read_rows(d / "data.xlsx")
        rng = random.Random(f"attacks-{n}")
        k = max(1, size // 20)                      # the attacker raises one answer in twenty
        q = QS[-1]                                  # the follow-up service, the lowest rated

        def raise_answers(rs):
            rs = [list(r) for r in rs]
            low = [i for i, r in enumerate(rs) if r[q] <= 2]
            picked = rng.sample(low, min(k, len(low)))
            for i in picked:
                rs[i][q] = 5
            return rs, {str(rs[i][0]) for i in picked}

        def record(attack, how, res, expected, extra=""):
            out.append(attack_row(n, attack, how, res, expected, extra))

        # A1. A change after sealing: the published figure is raised by editing sealed answers
        changed, ids = raise_answers(rows)
        p = att / "a1-changed-after-sealing.xlsx"
        write_xlsx(p, changed)
        record("change after sealing", f"{len(ids)} answers of 1 or 2 on the follow-up service raised to 5",
               verifier.verify(cert, cf, seal, p), "reported",
               f"rows edited: {len(ids)}")

        # A1b. The figures written in the certificate are edited; it draws nothing from rng
        out.append(edited_figures(n, size, cert, cf, seal, d, att))

        # A2. A certificate anchored after the sealing deadline
        late = load_json(d / "late-commitment.json")
        log = []
        c2, s2 = seal_file(n, d / "data.xlsx", late, f"المرحلة {n} - ختم متأخر", log)
        save_json(att / "a2-late-certificate.json", c2)
        save_json(att / "a2-late-seal.json", s2)
        record("certificate anchored after the deadline",
               f"sealed at {c2['timestamps'][0]['time']}, deadline {late['commitment']['sealing_deadline']}",
               verifier.verify(c2, late, s2, d / "data.xlsx"), "reported")

        # A3a. A changed formula written into the certificate
        c3 = copy.deepcopy(cert)
        alt = {"name": INDICATOR["name"], "columns": QUESTIONS, "operation": "percent_at_or_above",
               "threshold": "4", "decimals": 0}
        records = [rec for _, _, rec in core.read_dataset(d / "data.xlsx", ID_COL, TZ).rows]
        c3["indicators"] = [dict(alt, value=core.indicator_value(alt, records))]
        save_json(att / "a3a-edited-certificate.json", c3)
        record("changed formula (certificate edited)",
               f"formula changed from the mean to the share of answers of 4 or 5 = {c3['indicators'][0]['value']}%",
               verifier.verify(c3, cf, seal, d / "data.xlsx"), "reported")

        # A3b. A changed formula in a new commitment made after the survey opened
        p = cf["commitment"]["period"]
        f = "%Y-%m-%dT%H:%M"
        cf3, _ = core.make_commitment(cf["commitment"]["survey"], QUESTIONS, local(p["opens"]).strftime(f),
                                      local(p["closes"]).strftime(f), TZ,
                                      local(cf["commitment"]["sealing_deadline"]).strftime(f), [alt])
        save_json(att / "a3b-new-commitment.json", cf3)
        c3b, s3b = seal_file(n, d / "data.xlsx", cf3, f"المرحلة {n} - بمعادلة جديدة", [])
        save_json(att / "a3b-certificate.json", c3b)
        record("changed formula (new commitment after opening)",
               f"new commitment anchored {cf3['timestamps'][0]['time']}, survey opened {p['opens']}",
               verifier.verify(c3b, cf3, s3b, d / "data.xlsx"), "reported")

        # A4. A change made before the export: the edited file is what gets sealed
        changed, ids = raise_answers(rows)
        p4 = att / "a4-changed-before-export.xlsx"
        write_xlsx(p4, changed)
        c4, s4 = seal_file(n, p4, cf, f"المرحلة {n} - معدل قبل التصدير", [])
        save_json(att / "a4-certificate.json", c4)
        record("change before the export", f"{len(ids)} answers of 1 or 2 on the follow-up service raised to 5 before sealing",
               verifier.verify(c4, cf, s4, p4), "not reported (limit)",
               f"figure sealed {c4['indicators'][0]['value']}; the unaltered data gives {cert['indicators'][0]['value']}")

        # A5. False responses entered in the platform before the export
        extra = max(1, size // 20)
        fake = [list(r) for r in rows]
        last = fake[-1][1]
        for j in range(extra):
            fake.append([size + 1 + j, last] + [5] * len(QS) + [None])
        p5 = att / "a5-false-responses.xlsx"
        write_xlsx(p5, fake)
        c5, s5 = seal_file(n, p5, cf, f"المرحلة {n} - ردود مختلقة", [])
        save_json(att / "a5-certificate.json", c5)
        record("false responses entered in the platform", f"{extra} responses answering 5 to every question added before sealing",
               verifier.verify(c5, cf, s5, p5), "not reported (limit)",
               f"figure sealed {c5['indicators'][0]['value']}; the unaltered data gives {cert['indicators'][0]['value']}")
    with open(RESULTS / "attacks.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(out[0]))
        w.writeheader()
        w.writerows(out)


# ---------- step 8: cost ----------

def cmd_cost(repeats=5):
    RESULTS.mkdir(exist_ok=True)
    out = []
    for n, size in STAGES.items():
        d = stage_dir(n)
        cert, cf, seal, base = load_stage(n)
        seal_times, verify_times = [], []
        for _ in range(repeats):
            t = time.perf_counter()
            ds = core.read_dataset(d / "data.xlsx", ID_COL, TZ)
            core.seal(ds, cf, "cost", do_anchor=False)
            seal_times.append(time.perf_counter() - t)
            t = time.perf_counter()
            res = verifier.verify(cert, cf, seal, d / "data.xlsx")
            verify_times.append(time.perf_counter() - t)
            assert res["intact"]
        timings = load_json(d / "timings.json")
        seal_bytes = (d / "seal.json").stat().st_size
        out.append({"stage": n, "responses": size, "data_file_bytes": (d / "data.xlsx").stat().st_size,
                    "seal_seconds_median": round(statistics.median(seal_times), 3),
                    "anchoring_seconds": round(timings["anchoring_seconds_at_sealing"][0], 3),
                    "verify_seconds_median": round(statistics.median(verify_times), 3),
                    "certificate_bytes": (d / "certificate.json").stat().st_size,
                    "seal_file_bytes": seal_bytes,
                    "seal_bytes_per_response": round(seal_bytes / size, 1)})
        print(out[-1])
    with open(RESULTS / "cost.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(out[0]))
        w.writeheader()
        w.writerows(out)


# ---------- step 9: summary ----------

def read_csv(name):
    with open(RESULTS / name, encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def table(head, rows):
    out = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    out += ["| " + " | ".join(str(c).replace("|", "/") for c in r) + " |" for r in rows]
    return "\n".join(out)


def pct(k, n):
    return f"{k}/{n} ({100 * k / n:.0f}%)"


def cmd_report():
    yes = lambda v: v == "True"
    lines = ["# Evaluation results", "",
             "Synthetic data: three questions, \"هل أنت راضٍ عن خدمة ...؟\" (are you satisfied with the ... service?), "
             "one for each of three services (" + "، ".join(SERVICES) + "), on a five-point scale scored from 1 to 5, "
             "and an optional comment in free text, in Arabic or English, in about three responses in ten. "
             "The indicator is the mean of all the answers; the comment is not part of it. "
             "Three stages, each a full cycle with its own commitment.", "", "## Stages", ""]
    rows = []
    for n, size in STAGES.items():
        cert, cf, _, base = load_stage(n)
        rows.append([n, f"{size:,}", cert["indicators"][0]["value"], cf["timestamps"][0]["time"],
                     cf["commitment"]["period"]["opens"], cf["commitment"]["period"]["closes"],
                     cert["timestamps"][0]["time"], cert["timestamps"][0]["authority"]])
    lines += [table(["Stage", "Responses", "Mean satisfaction (1 to 5)", "Commitment anchored (UTC)", "Survey opened",
                     "Survey closed", "Seal anchored (UTC)", "Authority"], rows), ""]

    nm = read_csv("naming.csv")
    lines += ["## Naming of changed rows (6 kinds x 100 trials per stage)", ""]
    rows = []
    for n in STAGES:
        for kind in KINDS:
            r = [x for x in nm if int(x["stage"]) == n and x["kind"] == kind]
            same = sum(1 for x in r if x["indicator_certificate"] == x["indicator_recalculated"])
            rows.append([n, kind, len(r), pct(sum(yes(x["named_exactly"]) for x in r), len(r)),
                         pct(sum(yes(x["reported_as_changed"]) for x in r), len(r)),
                         pct(same, len(r)), pct(sum(yes(x["baseline_reports_change"]) for x in r), len(r)), "0"])
    lines += [table(["Stage", "Kind", "Trials", "Rows named exactly", "Reported as changed",
                     "Published figure still the same", "Baseline reports a change", "Baseline rows named"], rows), ""]
    total = len(nm)
    lines += [f"All stages: rows named exactly in {pct(sum(yes(x['named_exactly']) for x in nm), total)} "
              f"of {total} injected changes.", ""]

    ex = read_csv("excel_operations.csv")
    lines += ["## Harmless operations done by Microsoft Excel", ""]
    lines += [table(["Stage", "Operation", "Cells compared", "Cells Excel changed", "Tool reports a change",
                     "Baseline reports a change"],
                    [[x["stage"], x["operation"], x["cells_compared"], x["cells_changed_by_excel"],
                      x["tool_reports_change"], x["baseline_reports_change"]] for x in ex]), ""]
    lines += [f"False alarms of the tool: {sum(yes(x['tool_reports_change']) and x['cells_changed_by_excel'] == '0' for x in ex)} "
              f"of {len(ex)} runs. False alarms of the baseline: "
              f"{sum(yes(x['baseline_reports_change']) and x['cells_changed_by_excel'] == '0' for x in ex)} of {len(ex)}.", ""]

    at = read_csv("attacks.csv")
    lines += ["## Attacks that apply at Level 1", ""]
    lines += [table(["Stage", "Attack", "How", "Expected", "Reported", "Failed checks", "Rows named", "Note"],
                    [[x["stage"], x["attack"], x["how"], x["expected"], x["reported"], x["failed_checks"],
                      x["rows_named"], x["note"]] for x in at]), ""]

    co = read_csv("cost.csv")
    lines += ["## Cost (median of 5 runs; anchoring measured once, at sealing)", ""]
    lines += [table(["Stage", "Responses", "Data file (bytes)", "Seal (s)", "Anchoring (s)", "Verify (s)",
                     "Certificate (bytes)", "Seal file (bytes)", "Seal file per response (bytes)"],
                    [[x["stage"], x["responses"], x["data_file_bytes"], x["seal_seconds_median"],
                      x["anchoring_seconds"], x["verify_seconds_median"], x["certificate_bytes"],
                      x["seal_file_bytes"], x["seal_bytes_per_response"]] for x in co]), ""]
    import platform
    lines += [f"Computer: {platform.platform()}, Python {platform.python_version()}.", ""]
    (RESULTS / "summary.md").write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    steps = {"commit": cmd_commit, "data": cmd_data, "seal": cmd_seal, "naming": cmd_naming,
             "excel": cmd_excel, "attacks": cmd_attacks, "attack-figures": cmd_attack_figures,
             "cost": cmd_cost, "report": cmd_report}
    if len(sys.argv) < 2 or sys.argv[1] not in steps:
        raise SystemExit(__doc__)
    if sys.argv[1] == "naming" and len(sys.argv) > 2:
        cmd_naming([int(s) for s in sys.argv[2:]])
    else:
        steps[sys.argv[1]]()
