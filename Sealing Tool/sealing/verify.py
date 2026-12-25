"""Function 7: verify on demand (sections 3.4.1 and 3.4.5, FR8).

Order: timestamp tokens, commitment and sealing deadline, seal file against the
certificate, then normalization and hashing of the data, naming changed, deleted
and inserted rows, and recalculation of each indicator.

A verification is full only when the certificate, the commitment, the seal file and
the data are all given. With fewer files it is partial, and 'missing' lists the rest.
"""
from datetime import datetime

from . import anchor, core, normalize

PASS, FAIL, INFO = "pass", "fail", "info"


def _time(text):
    return datetime.fromisoformat(text.replace("Z", "+00:00"))


def _shown(dt, tz_text):
    """A time written in the survey's own time zone, e.g. '2026-12-20 21:58 (UTC+03:00)'."""
    return f"{dt.astimezone(normalize.parse_offset(tz_text)):%Y-%m-%d %H:%M} (UTC{tz_text})"


def _value(d, v):
    """An indicator value as it is shown: a percentage carries its sign."""
    return f"{v}%" if d["operation"] == "percent_at_or_above" and not v.startswith("cannot") else v


def verify(certificate, commitment_file=None, seal_file=None, data_path=None):
    checks = []

    def add(status, title, detail=""):
        checks.append({"status": status, "title": title, "detail": detail})

    dh = certificate["dataset_hash"]

    # 1. Timestamp tokens on the dataset hash
    token_times = []
    if not certificate.get("timestamps"):
        add(FAIL, "The certificate is not anchored",
            "No timestamping authority signed this dataset hash, so the time of sealing is not proven.")
    for t in certificate.get("timestamps", []):
        try:
            info = anchor.check_token(t["token"], dh)
            token_times.append(_time(info["time"]))
            add(PASS, "Timestamp token is valid",
                f"Signed by {info['authority']} (certificate chain ends at {info['root']}). "
                f"The dataset existed no later than {info['time'].replace('T', ' ').replace('Z', ' UTC')}.")
        except ValueError as exc:
            add(FAIL, "Timestamp token is not valid", str(exc))

    # 2. Commitment: same commitment, made before the survey opened, same indicators, deadline kept
    if commitment_file is None:
        add(INFO, "Commitment not given",
            "Without the commitment, the indicator definitions and the sealing deadline cannot be checked.")
    else:
        c = commitment_file["commitment"]
        if core.commitment_hash(commitment_file) != certificate["commitment_hash"]:
            add(FAIL, "The commitment does not match the certificate",
                "The certificate names a different commitment by its hash.")
        else:
            add(PASS, "The commitment matches the certificate")
            tz = c["period"]["time_zone"]
            opens = datetime.fromisoformat(c["period"]["opens"])
            ctimes = []
            for t in commitment_file.get("timestamps", []):
                try:
                    ctimes.append(_time(anchor.check_token(t["token"], certificate["commitment_hash"])["time"]))
                except ValueError as exc:
                    add(FAIL, "The commitment's timestamp token is not valid", str(exc))
            if not ctimes:
                add(FAIL, "The commitment is not anchored",
                    "Nothing proves the indicator was defined before the survey opened.")
            elif min(ctimes) <= opens:
                add(PASS, "The commitment was anchored before the survey opened",
                    f"Anchored {_shown(min(ctimes), tz)}; the survey opened {_shown(opens, tz)}.")
            else:
                add(FAIL, "The commitment was anchored after the survey opened",
                    f"Anchored {_shown(min(ctimes), tz)}; the survey opened {_shown(opens, tz)}.")
            defs = [{k: v for k, v in d.items() if k != "value"} for d in certificate["indicators"]]
            if defs == c["indicators"] and certificate["period"] == c["period"]:
                add(PASS, "The indicator definitions and the period are those fixed in the commitment")
            else:
                add(FAIL, "The certificate changes the indicator definitions or the period fixed in the commitment")
            deadline = datetime.fromisoformat(c["sealing_deadline"])
            if token_times:
                if min(token_times) <= deadline:
                    add(PASS, "Sealed before the sealing deadline",
                        f"Anchored {_shown(min(token_times), tz)}; the deadline was {_shown(deadline, tz)}.")
                else:
                    add(FAIL, "Anchored after the sealing deadline",
                        f"Anchored {_shown(min(token_times), tz)}; the deadline was {_shown(deadline, tz)}.")

    if certificate.get("cleaned_from"):
        add(INFO, "This dataset was produced by cleaning an earlier sealed dataset",
            f"Earlier dataset hash: {certificate['cleaned_from']}. Verify this data against that earlier "
            "certificate and seal file to see which rows the cleaning removed.")

    # 3. Seal file against the certificate
    stored = None
    if seal_file is not None:
        pairs = [tuple(p) for p in seal_file["responses"]]
        if core.dataset_hash(pairs) == dh and len(pairs) == certificate["response_count"]:
            add(PASS, "The seal file matches the certificate",
                f"{len(pairs)} response hashes give the dataset hash in the certificate.")
            stored = dict(pairs)
        else:
            add(FAIL, "The seal file does not match the certificate",
                "It differs from the certificate in the dataset hash or the number of responses, so rows cannot be named.")
    else:
        add(INFO, "Seal file not given", "Without the seal file, rows that changed cannot be named.")

    # 4. The data itself
    result = {"changed": [], "deleted": [], "inserted": [], "indicators": []}
    if data_path is not None:
        try:
            if certificate.get("ruleset_version") != normalize.RULESET_VERSION:
                raise core.Problem(f"The data was sealed under ruleset {certificate.get('ruleset_version')}, "
                                   f"and this copy of the system applies ruleset {normalize.RULESET_VERSION}")
            ds = core.read_dataset(data_path, certificate["identifier_column"], certificate["period"]["time_zone"])
        except (core.Problem, ValueError) as exc:
            add(FAIL, "The data cannot be read for verification", str(exc))
            ds = None
        if ds is not None:
            pairs = ds.hashes()
            if core.dataset_hash(pairs) == dh and len(pairs) != certificate["response_count"]:
                add(FAIL, "The certificate gives a different number of responses",
                    f"The data has {len(pairs)} responses; the certificate says {certificate['response_count']}.")
            elif core.dataset_hash(pairs) == dh:
                add(PASS, "The data is intact",
                    f"All {len(pairs)} responses give the sealed dataset hash.")
            elif stored is None:
                add(FAIL, "The data has changed since it was sealed",
                    "Give the seal file as well to see which rows changed.")
            else:
                row_of = {rid: n for n, rid, _ in ds.rows}
                now = dict(pairs)
                result["changed"] = [(rid, row_of[rid]) for rid, h in pairs if rid in stored and stored[rid] != h]
                result["inserted"] = [(rid, row_of[rid]) for rid, _ in pairs if rid not in stored]
                result["deleted"] = [(rid, None) for rid in stored if rid not in now]
                add(FAIL, "The data has changed since it was sealed",
                    f"{len(result['changed'])} changed, {len(result['deleted'])} deleted, "
                    f"{len(result['inserted'])} inserted.")
            records = [rec for _, _, rec in ds.rows]
            for d in certificate["indicators"]:
                try:
                    v = core.indicator_value(d, records)
                except core.Problem as exc:
                    v = f"cannot be calculated: {exc}"
                same = v == d["value"]
                result["indicators"].append({"name": d["name"], "certificate": d["value"], "recalculated": v})
                add(PASS if same else FAIL,
                    f"Indicator '{d['name']}' recalculated: {_value(d, v)}"
                    + ("" if same else f" (certificate says {_value(d, d['value'])})"),
                    core.indicator_text(d))
    else:
        add(INFO, "Data not given",
            "Without the data, the responses and the indicator values are not checked.")

    intact = all(ch["status"] != FAIL for ch in checks)
    missing = [name for name, given in (("commitment", commitment_file), ("seal file", seal_file),
                                        ("data", data_path)) if given is None]
    return {"intact": intact, "missing": missing, "checks": checks, **result,
            "dataset_name": certificate.get("dataset_name"), "dataset_hash": dh}
