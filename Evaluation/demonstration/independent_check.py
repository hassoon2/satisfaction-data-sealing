"""Recalculate the dataset hash of the demonstration from the description in thesis 3.4.5 and Table 7,
without the system's own code. Usage: python independent_check.py data-with-ids.csv

Only the rules this file needs are written here: every value in it is text or a whole number,
and the submission time stays text because ruleset 1 does not read Google's Arabic date form.
"""
import csv
import hashlib
import json
import re
import sys
import unicodedata


def text(s):
    s = unicodedata.normalize("NFC", s).replace("\r\n", "\n").replace("\r", "\n")
    return re.sub(r" {2,}", " ", s.strip())


def value(s):
    s = text(s)
    return str(int(s)) if re.fullmatch(r"\d+", s) else s


with open(sys.argv[1], encoding="utf-8-sig", newline="") as f:
    rows = list(csv.reader(f))
header = [text(c) for c in rows[0]]
pairs = []
for r in rows[1:]:
    record = {c: value(v) for c, v in zip(header, r)}
    record[header[0]] = r[0].strip()                       # the response identifier, as text
    canonical = json.dumps(record, ensure_ascii=False, separators=(",", ":"), sort_keys=True)
    pairs.append((r[0].strip(), hashlib.sha256(canonical.encode("utf-8")).hexdigest()))
print(hashlib.sha256("".join(h for _, h in sorted(pairs)).encode("ascii")).hexdigest())
