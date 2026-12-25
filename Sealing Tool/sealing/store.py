"""Local store (3.4.4): commitments, sealed datasets, certificates and verification runs.

Everything is kept as plain files in the 'store' folder next to the program.
No response value is kept here except the data copy written when identifiers
are assigned, which the operator must keep with the data.
"""
import json
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent / "store"


def _now():
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def _write(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


# ---------- commitments ----------

def save_commitment(cf):
    key = cf["commitment_hash"][:16]
    _write(ROOT / "commitments" / f"{key}.json", cf)
    return key


def commitments():
    out = []
    for p in sorted((ROOT / "commitments").glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True):
        cf = read_json(p)
        out.append({"key": p.stem, "survey": cf["commitment"]["survey"],
                    "period": cf["commitment"]["period"], "anchored": cf["anchored"], "file": cf})
    return out


def commitment(key):
    p = ROOT / "commitments" / f"{key}.json"
    return read_json(p) if p.exists() else None


def add_token(cf_or_certificate, entry):
    """Anchor again without sealing again (3.4.3): add one more token to the record."""
    cf_or_certificate["timestamps"].append(entry)
    cf_or_certificate["anchored"] = True
    return cf_or_certificate


# ---------- sealed datasets ----------

def save_sealed(certificate, seal_file, stamp_text):
    key = f"{certificate['dataset_hash'][:16]}-{_now()}"
    folder = ROOT / "datasets" / key
    _write(folder / "seal.json", seal_file)
    update_sealed(folder, certificate, stamp_text)
    return key, folder


def update_sealed(folder, certificate, stamp_text):
    _write(folder / "certificate.json", certificate)
    (folder / "stamp.txt").write_text(stamp_text, encoding="utf-8")


def datasets():
    out = []
    base = ROOT / "datasets"
    for folder in sorted(base.glob("*"), key=lambda p: p.stat().st_mtime, reverse=True) if base.exists() else []:
        if (folder / "certificate.json").exists():
            out.append({"key": folder.name, "certificate": read_json(folder / "certificate.json"),
                        "files": sorted(p.name for p in folder.iterdir())})
    return out


def dataset_folder(key):
    folder = (ROOT / "datasets" / key).resolve()
    if folder.parent != (ROOT / "datasets").resolve() or not folder.is_dir():
        return None
    return folder


# ---------- verification runs ----------

def log_verification(report):
    ROOT.mkdir(parents=True, exist_ok=True)
    entry = {"time": _now(), "dataset_name": report["dataset_name"], "dataset_hash": report["dataset_hash"],
             "intact": report["intact"], "files_not_given": report["missing"],
             "failed_checks": [c["title"] for c in report["checks"] if c["status"] == "fail"],
             "changed": len(report["changed"]), "deleted": len(report["deleted"]),
             "inserted": len(report["inserted"])}
    with open(ROOT / "verifications.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")
