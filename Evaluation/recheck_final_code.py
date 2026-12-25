"""Repeat every verification of the evaluation and the demonstration with the final code of the system,
and compare each outcome with the result files written by the evaluation. Nothing in the project is written.
Run it from this folder with: python recheck_final_code.py"""
import csv
import json
import random
import sys
import tempfile
from datetime import timedelta
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
EVAL = Path(__file__).resolve().parent
sys.path.insert(0, str(EVAL))
import evaluation as ev  # noqa: E402  (imports the tool's modules from Sealing Tool)
from sealing import core, normalize  # noqa: E402
from sealing import verify as verifier  # noqa: E402

WORK = Path(tempfile.mkdtemp(prefix="confirm-"))
problems = []


def check(label, ok):
    if not ok:
        problems.append(label)
        print("MISMATCH:", label, flush=True)


def read_csv(name):
    with open(EVAL / "results" / name, encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def seal_of(path):
    ds = core.read_dataset(path, ev.ID_COL, ev.TZ)
    return {"responses": [[rid, h] for rid, h in ds.hashes()]}


# The exact code this run used, so that any copy of it can be matched to this output
TOOL = EVAL.parent / "Sealing Tool"
print("SHA-256 of the code files used in this run:")
for p in [*sorted(TOOL.rglob("*.py")), *sorted(TOOL.glob("templates/*.html")), *sorted(TOOL.glob("static/*.css")),
          EVAL / "evaluation.py", EVAL / "excel_ops.ps1", Path(__file__).resolve()]:
    print(" ", ev.sha256_file(p), p.relative_to(EVAL.parent).as_posix())
print(flush=True)

# 0. The three datasets, built again from their seeds (1001, 1002 and 1003)
for n, size in ev.STAGES.items():
    period = ev.load_json(ev.stage_dir(n) / "commitment.json")["commitment"]["period"]
    opens, closes = ev.local(period["opens"]), ev.local(period["closes"])
    rng = random.Random(1000 + n)
    span = int((closes - opens).total_seconds())
    times = sorted(opens + timedelta(seconds=rng.randrange(span)) for _ in range(size))
    check(f"dataset {n} built again from seed {1000 + n}",
          [ev.new_response(rng, i, t) for i, t in enumerate(times, start=1)] == ev.read_rows(ev.stage_dir(n) / "data.xlsx"))
print("datasets built again from their seeds: done", flush=True)

# 1. Excel outputs
for r in read_csv("excel_operations.csv"):
    n = int(r["stage"])
    cert, cf, seal, base = ev.load_stage(n)
    res = verifier.verify(cert, cf, seal, ev.stage_dir(n) / "excel" / r["file"])
    rc, rd, ri = ev.reported(res)
    check(f"excel {n} {r['operation']}",
          str(ev.data_changed(res)) == r["tool_reports_change"] and len(rc) == int(r["tool_changed"])
          and len(rd) == int(r["tool_deleted"]) and len(ri) == int(r["tool_inserted"])
          and res["indicators"][0]["recalculated"] == r["indicator_recalculated"])
print("excel: done", flush=True)

# 2. Attacks, from the files the evaluation saved
att_rows = read_csv("attacks.csv")
for n in ev.STAGES:
    d = ev.stage_dir(n)
    a = d / "attacks"
    cert, cf, seal, base = ev.load_stage(n)
    late = ev.load_json(d / "late-commitment.json")
    cases = {
        "change after sealing": (cert, cf, seal, a / "a1-changed-after-sealing.xlsx"),
        "figures edited in the certificate": (ev.load_json(a / "a1b-edited-figures.json"), cf, seal, d / "data.xlsx"),
        "certificate anchored after the deadline": (ev.load_json(a / "a2-late-certificate.json"), late,
                                                    ev.load_json(a / "a2-late-seal.json"), d / "data.xlsx"),
        "changed formula (certificate edited)": (ev.load_json(a / "a3a-edited-certificate.json"), cf, seal,
                                                 d / "data.xlsx"),
        "changed formula (new commitment after opening)": (ev.load_json(a / "a3b-certificate.json"),
                                                           ev.load_json(a / "a3b-new-commitment.json"),
                                                           seal_of(d / "data.xlsx"), d / "data.xlsx"),
        "change before the export": (ev.load_json(a / "a4-certificate.json"), cf,
                                     seal_of(a / "a4-changed-before-export.xlsx"), a / "a4-changed-before-export.xlsx"),
        "false responses entered in the platform": (ev.load_json(a / "a5-certificate.json"), cf,
                                                    seal_of(a / "a5-false-responses.xlsx"), a / "a5-false-responses.xlsx"),
    }
    for row in [r for r in att_rows if int(r["stage"]) == n]:
        c, cmt, s, p = cases[row["attack"]]
        res = verifier.verify(c, cmt, s, p)
        fails = "; ".join(ev.checks_failed(res))
        named = len(res["changed"]) + len(res["deleted"]) + len(res["inserted"])
        check(f"attack {n} {row['attack']}",
              str(not res["intact"]) == row["reported"] and fails == row["failed_checks"]
              and named == int(row["rows_named"])
              and res["indicators"][0]["recalculated"] == row["indicator_recalculated"])
print("attacks: done", flush=True)

# 3. Demonstration
demo = EVAL / "demonstration"
cert, cf, seal = (ev.load_json(demo / x) for x in ("certificate.json", "commitment.json", "seal.json"))
r1 = verifier.verify(cert, cf, seal, demo / "data-with-ids.csv")
r2 = verifier.verify(cert, cf, seal, demo / "checks" / "data-with-ids - opened and saved in Excel.xlsx")
r3 = verifier.verify(cert, cf, seal, demo / "checks" / "data-with-ids - one answer changed.csv")
check("demo sealed file", r1["intact"])
check("demo excel copy", r2["intact"])
check("demo changed copy", (not r3["intact"]) and r3["changed"] == [("R000008", 9)]
      and [i["recalculated"] for i in r3["indicators"]] == ["4.00", "73.3"])
print("demonstration: done", flush=True)

# 4. The new checks of the final code
try:
    core.indicator_value({"name": "x", "columns": ["q"], "operation": "mean", "decimals": 2}, [{"q": "Infinity"}])
    check("Infinity refused", False)
except core.Problem:
    pass
try:
    core.indicator_value({"name": "x", "columns": ["q"], "operation": "mean", "decimals": 2}, [{"q": "NaN"}])
    check("NaN refused", False)
except core.Problem:
    pass
c9 = dict(cert, ruleset_version="9")
r9 = verifier.verify(c9, cf, seal, demo / "data-with-ids.csv")
check("other ruleset refused", (not r9["intact"]) and any("ruleset 9" in ch["detail"] for ch in r9["checks"]))
cf_extra = json.loads(json.dumps(cf))
cf_extra["commitment"]["questions"] = cf_extra["commitment"]["questions"] + ["A question not in the file"]
ds = core.read_dataset(demo / "data-with-ids.csv", cert["identifier_column"], cf["commitment"]["period"]["time_zone"])
try:
    core.seal(ds, cf_extra, "test", do_anchor=False)
    check("missing question refused", False)
except core.Problem:
    pass
c_count = dict(cert, response_count=cert["response_count"] + 1)
r_count = verifier.verify(c_count, cf, None, demo / "data-with-ids.csv")
check("edited count refused", (not r_count["intact"])
      and any(ch["title"] == "The certificate gives a different number of responses" for ch in r_count["checks"]))
r_value = verifier.verify(dict(cert, indicators=[dict(cert["indicators"][0], value="4.50")] + cert["indicators"][1:]),
                          cf, None, demo / "data-with-ids.csv")
check("edited indicator value refused", not r_value["intact"])
cn, sn, _ = core.seal(ds, cf, "test", do_anchor=False)
check("demo reseal gives the same hash", cn["dataset_hash"] == cert["dataset_hash"]
      and [i["value"] for i in cn["indicators"]] == [i["value"] for i in cert["indicators"]])
print("new checks: done", flush=True)

# 5. A verification is full only when all four files are given
data = demo / "data-with-ids.csv"
for label, files, missing in [
        ("certificate alone", (None, None, None), ["commitment", "seal file", "data"]),
        ("certificate and commitment", (cf, None, None), ["seal file", "data"]),
        ("certificate and seal file", (None, seal, None), ["commitment", "data"]),
        ("certificate and data", (None, None, data), ["commitment", "seal file"]),
        ("all four files", (cf, seal, data), [])]:
    r = verifier.verify(cert, *files)
    check(f"{label}: files reported as not given", r["intact"] and r["missing"] == missing)
print("partial and full verification: done", flush=True)

# 6. Naming: all 1,800 trials again, drawn the same way as the evaluation
named = read_csv("naming.csv")
want = {(int(r["stage"]), r["kind"], int(r["trial"])): r for r in named}
check("naming rows", len(want) == 1800)
for n in ev.STAGES:
    cert, cf, seal, base = ev.load_stage(n)
    rows = ev.read_rows(ev.stage_dir(n) / "data.xlsx")
    trial_file = WORK / f"stage{n}-trial.xlsx"
    for kind in ev.KINDS:
        rng = random.Random(f"{n}-{kind}")
        for t in range(1, ev.TRIALS + 1):
            new_rows, ec, ed, ei, note = ev.inject(kind, rows, rng, t)
            ev.write_xlsx(trial_file, new_rows)
            res = verifier.verify(cert, cf, seal, trial_file)
            rc, rd, ri = ev.reported(res)
            w = want[(n, kind, t)]
            check(f"naming {n} {kind} {t}",
                  " ".join(sorted(rc)) == w["reported_changed"] and " ".join(sorted(rd)) == w["reported_deleted"]
                  and " ".join(sorted(ri)) == w["reported_inserted"]
                  and str((rc, rd, ri) == (ec, ed, ei)) == w["named_exactly"]
                  and res["indicators"][0]["recalculated"] == w["indicator_recalculated"] and note == w["note"])
        print(f"naming stage {n} {kind}: done", flush=True)

print()
print("MISMATCHES:", len(problems))
for p in problems[:50]:
    print(" ", p)
