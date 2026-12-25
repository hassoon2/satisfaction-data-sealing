"""Commitment, hashing, sealing and the verification stamp (sections 1.5 and 3.4.5)."""
import hashlib
import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP

from . import acquire, anchor, normalize

TRUST_LEVEL_1 = ("Level 1: a file exported from the survey platform by a person was sealed. "
                 "Anything that happened before the sealing is outside the seal.")
OPERATIONS = {"mean": "mean of the answers",
              "percent_at_or_above": "percentage of answers at or above"}


class Problem(ValueError):
    """Something the operator has to fix before the action can go on."""


# ---------- hashing (3.4.5) ----------

def canonical(obj):
    """JSON, keys sorted by code point, no spaces, non-ASCII characters not escaped, UTF-8."""
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"), sort_keys=True).encode("utf-8")


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def dataset_hash(pairs):
    """pairs: (response identifier, response hash). Hashes are joined in code-point order of identifier."""
    return sha256("".join(h for _, h in sorted(pairs)).encode("ascii"))


# ---------- reading and normalizing a dataset ----------

@dataclass
class Dataset:
    columns: list
    id_column: str
    rows: list                                    # (row number, identifier, normalized record)
    assigned_ids: bool = False
    raw_header: list = field(default_factory=list)
    raw_rows: list = field(default_factory=list)

    def hashes(self):
        """(identifier, response hash) in the order the rows were read."""
        return [(rid, sha256(canonical(rec))) for _, rid, rec in self.rows]


ASSIGNED_ID_COLUMN = "Response ID"


def read_dataset(path, id_column, tz_text):
    """Read and normalize a file. id_column=None means: the file has no identifier, assign one."""
    tz = normalize.parse_offset(tz_text)
    raw_header, raw_rows = acquire.read_table(path)
    columns = [normalize.column_name(c) for c in raw_header]
    if "" in columns:
        raise Problem("A column in the first row has no name")
    dup = sorted({c for c in columns if columns.count(c) > 1})
    if dup:
        raise Problem("These column names appear more than once: " + ", ".join(dup))

    assigned = id_column is None
    if assigned:
        id_column = ASSIGNED_ID_COLUMN if ASSIGNED_ID_COLUMN not in columns else ASSIGNED_ID_COLUMN + " (assigned)"
    elif id_column not in columns:
        raise Problem(f"The file has no column named {id_column!r}")

    rows, seen, dups, empty = [], {}, [], []
    for i, (n, raw) in enumerate(raw_rows, start=1):
        rec = {c: normalize.value(v, tz) for c, v in zip(columns, raw)}
        if assigned:
            rid = f"R{i:06d}"
        else:
            rid = normalize.identifier(raw[columns.index(id_column)])
            if rid == "":
                empty.append(str(n))
            elif rid in seen:
                dups.append(rid)
            seen[rid] = n
        rec[id_column] = rid
        rows.append((n, rid, rec))
    if empty:
        raise Problem("These rows have no response identifier: " + ", ".join(empty[:20]))
    if dups:
        raise Problem("These response identifiers appear more than once: " + ", ".join(sorted(set(dups))[:20]))
    return Dataset(columns + ([id_column] if assigned else []), id_column, rows, assigned,
                   raw_header, [r for _, r in raw_rows])


def column_names(path):
    """Column names of a file, for the operator to pick the identifier column."""
    header, rows = acquire.read_table(path)
    return [normalize.column_name(c) for c in header], len(rows)


def write_with_ids(ds, out_path):
    """Write a copy of the data with the assigned identifiers as the first column (kept with the data)."""
    if out_path.suffix.lower() == ".xlsx":
        import openpyxl
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.append([ds.id_column] + list(ds.raw_header))
        for (_, rid, _), raw in zip(ds.rows, ds.raw_rows):
            ws.append([rid] + list(raw))
        wb.save(out_path)
    else:
        import csv
        with open(out_path, "w", encoding="utf-8-sig", newline="") as f:
            w = csv.writer(f)
            w.writerow([ds.id_column] + list(ds.raw_header))
            for (_, rid, _), raw in zip(ds.rows, ds.raw_rows):
                w.writerow([rid] + ["" if v is None else v for v in raw])


# ---------- indicators (3.4.5) ----------

def indicator_value(defn, records):
    """Mean of the answers, or percentage of answers at or above a value. Empty answers are left out."""
    answers = []
    for rec in records:
        for col in defn["columns"]:
            v = rec.get(col, "")
            if v == "":
                continue
            if not normalize._NUMBER.fullmatch(v):         # digits 0-9 only, so NaN or Infinity is refused
                raise Problem(f"The answer {v!r} in column {col!r} is not a number, "
                              f"so indicator {defn['name']!r} cannot be calculated")
            answers.append(Decimal(v))
    if not answers:
        raise Problem(f"Indicator {defn['name']!r} has no answers to calculate from")
    if defn["operation"] == "mean":
        x = sum(answers) / len(answers)
    else:
        x = Decimal(sum(1 for a in answers if a >= Decimal(defn["threshold"]))) * 100 / len(answers)
    return str(x.quantize(Decimal(1).scaleb(-int(defn["decimals"])), rounding=ROUND_HALF_UP))


def indicator_text(defn, value=None):
    """'Overall satisfaction = 86.4% (percentage of answers at or above 4)'."""
    how = OPERATIONS[defn["operation"]]
    if defn["operation"] == "percent_at_or_above":
        how += f" {defn['threshold']}"
    shown = "" if value is None else f" = {value}{'%' if defn['operation'] != 'mean' else ''}"
    return f"{defn['name']}{shown} ({how}, columns: {'; '.join(defn['columns'])})"


# ---------- function 1: commitment before collection ----------

def make_commitment(survey, questions, start, end, tz_text, deadline, indicators, do_anchor=True):
    """start, end and deadline are local times 'YYYY-MM-DDTHH:MM' in the zone tz_text."""
    tz = normalize.parse_offset(tz_text)
    survey = normalize.text(survey)
    questions = [normalize.column_name(q) for q in questions if normalize.column_name(q)]
    if not survey:
        raise Problem("Write the name of the survey")
    if not questions:
        raise Problem("Write at least one question")
    t = {}
    for key, v in (("start", start), ("end", end), ("deadline", deadline)):
        try:
            t[key] = datetime.fromisoformat(v).replace(tzinfo=tz)
        except (TypeError, ValueError):
            raise Problem(f"The {key} date is missing or not valid")
    if not t["start"] < t["end"] <= t["deadline"]:
        raise Problem("The survey must close after it opens, and the sealing deadline cannot be before it closes")
    if not indicators:
        raise Problem("Define at least one indicator")
    for d in indicators:
        missing = [c for c in d["columns"] if c not in questions]
        if missing:
            raise Problem(f"Indicator {d['name']!r} uses columns that are not in the questions: {missing}")
        if d["operation"] not in OPERATIONS:
            raise Problem(f"Indicator {d['name']!r}: unknown operation {d['operation']!r}")

    content = {
        "format": "commitment/1",
        "survey": survey,
        "questions": questions,
        "period": {"opens": t["start"].isoformat(timespec="minutes"),
                   "closes": t["end"].isoformat(timespec="minutes"),
                   "time_zone": tz_text},
        "sealing_deadline": t["deadline"].isoformat(timespec="minutes"),
        "indicators": indicators,
        "ruleset_version": normalize.RULESET_VERSION,
    }
    h = sha256(canonical(content))
    entry, problems = anchor.anchor(h) if do_anchor else (None, ["anchoring not requested"])
    return {"commitment": content, "commitment_hash": h,
            "anchored": entry is not None, "timestamps": [entry] if entry else []}, problems


def commitment_hash(commitment_file):
    return sha256(canonical(commitment_file["commitment"]))


# ---------- functions 2 to 6: acquire, normalize, hash, seal, anchor ----------

def seal(ds, commitment_file, dataset_name, parent_certificate=None, do_anchor=True):
    """Return (certificate, seal_file, problems)."""
    c = commitment_file["commitment"]
    dataset_name = normalize.text(dataset_name)
    if not dataset_name:
        raise Problem("Write a name for the dataset")
    missing = [q for q in c["questions"] if q not in ds.columns]
    if missing:
        raise Problem("These questions of the commitment are not columns of the file: " + ", ".join(missing))
    if not ds.rows:
        raise Problem("The file has no responses")

    records = [rec for _, _, rec in ds.rows]
    pairs = ds.hashes()
    dh = dataset_hash(pairs)
    certificate = {
        "format": "certificate/1",
        "dataset_name": dataset_name,
        "survey": c["survey"],
        "period": c["period"],
        "dataset_hash": dh,
        "commitment_hash": commitment_hash(commitment_file),
        "response_count": len(pairs),
        "indicators": [dict(d, value=indicator_value(d, records)) for d in c["indicators"]],
        "trust_level": 1,
        "trust_level_meaning": TRUST_LEVEL_1,
        "exposure_window": "Not measured at Level 1",
        "ruleset_version": normalize.RULESET_VERSION,
        "identifier_column": ds.id_column,
        "cleaned_from": parent_certificate["dataset_hash"] if parent_certificate else None,
        "sealed_on_local_clock": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    entry, problems = anchor.anchor(dh) if do_anchor else (None, ["anchoring not requested"])
    certificate["anchored"] = entry is not None
    certificate["timestamps"] = [entry] if entry else []
    seal_file = {
        "format": "seal/1",
        "dataset_hash": dh,
        "identifier_column": ds.id_column,
        "ruleset_version": normalize.RULESET_VERSION,
        "note": "Response hashes are not to be published. This file travels only with the data.",
        "responses": [[rid, h] for rid, h in pairs],      # in the order the system read them
    }
    return certificate, seal_file, problems


def after_deadline(certificate, commitment_file):
    """True if the certificate was anchored after the sealing deadline of its commitment."""
    deadline = datetime.fromisoformat(commitment_file["commitment"]["sealing_deadline"])
    return any(datetime.fromisoformat(t["time"].replace("Z", "+00:00")) > deadline
               for t in certificate["timestamps"])


# ---------- function 8: verification stamp ----------

def stamp(certificate):
    """A short block for the published report. It holds no response value and no response hash."""
    p = certificate["period"]
    lines = [
        "VERIFICATION STAMP",
        f"Dataset: {certificate['dataset_name']}",
        f"Period: {p['opens'][:10]} to {p['closes'][:10]} (UTC{p['time_zone']})",
        f"Responses: {certificate['response_count']}",
    ]
    for d in certificate["indicators"]:
        lines.append(f"Indicator: {indicator_text(d, d['value'])}")
    lines.append(f"Dataset hash (SHA-256): {certificate['dataset_hash']}")
    if certificate["timestamps"]:
        t = certificate["timestamps"][0]
        lines.append(f"Timestamp: {t['authority']}, {t['time'].replace('T', ' ').replace('Z', ' UTC')}")
    else:
        lines.append("Timestamp: not anchored")
    return "\n".join(lines) + "\n"
