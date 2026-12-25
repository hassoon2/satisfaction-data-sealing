# Satisfaction data sealing tool (Level 1)

Built from the design in Chapter 3 of the thesis: commit before the survey, seal the exported file, verify on demand.

## Start it

1. Once: install Python 3, then run `python -m pip install -r requirements.txt` in this folder.
2. Every time: double-click `Start Sealing Tool.bat`. The page opens at http://127.0.0.1:5000.
   Close the black window to stop the tool.

## Pages

| Page | Function in 1.5 |
|---|---|
| 1 Commit | 1. Commit before collection (anchored with a timestamp) |
| 2 Seal | 2–6. Acquire, normalize, hash each response, seal, anchor |
| 3 Verify | 7. Verify on demand |
| 4 Download | 8. Verification stamp, and the certificate, seal file and commitment |

## Code and Figure 5

| File | Component |
|---|---|
| `sealing/acquire.py` | Acquisition: reads .xlsx and .csv (UTF-8) exports |
| `sealing/normalize.py` | Normalization rules, version 1 (Table 7) |
| `sealing/core.py` | Canonical form, hashing, indicators, commitment, sealing, stamp |
| `sealing/anchor.py` | RFC 3161 timestamping (DigiCert, then Sectigo) and token checks |
| `sealing/verify.py` | Verification |
| `sealing/store.py` | Local store (the `store` folder) |
| `app.py`, `templates/`, `static/` | Local web page (Flask); calculates nothing itself |

## Ruleset version 1 in brief (Table 7 of the thesis gives the full rules)

- The time zone of the commitment is written as a UTC offset, e.g. `+03:00`.
- Dates written as text are read in three forms: ISO 8601 (`YYYY-MM-DD`, with `T` or a space before the time and an optional `Z` or offset), `YYYY/MM/DD` with a 24-hour time, and `M/D/YYYY` with a 24-hour time or a 12-hour time and AM/PM (Excel, en-US). Times keep milliseconds at most.
- Line breaks inside text are written as `\n`.
- TRUE/FALSE cells are written as `TRUE` and `FALSE`.

## Keep in mind

- The `store` folder holds the commitments, certificates, seal files and verification runs. With real data, keep this folder on the organization's computer, not in a cloud-synced folder.
- The certificate and the stamp may be published. The seal file goes only with the data.
- For a small survey whose values are easy to predict, keep the certificate and the stamp unpublished: both show the dataset hash (thesis 3.4.5 and 5.3).
- A verification is full only when the certificate, the commitment, the seal file and the data are all given. With fewer files the page reports a partial verification and lists what was not given.
