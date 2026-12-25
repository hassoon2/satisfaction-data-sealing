# Satisfaction data sealing: code, test data and results

These files belong to the MSc ICT thesis *Governing Satisfaction Measurement Data in Non-Profit Organizations: A System to Verify that Published Indicators Are Based on the Original Stakeholder Responses*, by Hasan Al-Nami, Al-Madinah International University, 2026.

**Version:** v1.0, published at https://github.com/hassoon2/satisfaction-data-sealing. `Evaluation/results/recheck_final_code.txt` gives the SHA-256 of every code file at the time the tests were run again.

| Folder or file | What it holds |
|---|---|
| `Sealing Tool/` | The system: commit, seal and verify, used through a local web page (thesis section 4.2). `Sealing Tool/README.md` explains how to run it. |
| `Evaluation/` | The evaluation in section 4.4: three synthetic datasets of 100, 1,000 and 5,000 responses, the scripts that ran each test, and the result files. The main summary is `Evaluation/results/summary.md`. |
| `Evaluation/demonstration/` | The complete measurement cycle on a Google Forms test form, reported in section 4.3. |
| `Evaluation/recheck_final_code.py` | Runs every verification of the evaluation and the demonstration again and compares each outcome with the result files. Its output is `Evaluation/results/recheck_final_code.txt`. |

All the data here is synthetic or was entered on a test form. No real survey response is included.

## Repeat the tests

1. Get the files: on the GitHub page press **Code**, then **Download ZIP**, and extract it.
2. Install Python 3.12, open a command window in `Sealing Tool`, and run `python -m pip install -r requirements.txt`.
3. Open a command window in `Evaluation` and run `python recheck_final_code.py`. It builds the three datasets again from their seeds, makes the same 1,800 changes and compares every outcome with the result files. It writes nothing in the project, needs no internet connection, and took about 18 minutes on the laptop described in Table 11. The last line should read `MISMATCHES: 0`.
4. In `Evaluation/demonstration`, run `python independent_check.py data-with-ids.csv`. It recalculates the dataset hash with the Python standard library only, without the code of the system. The result should be the `dataset_hash` in `certificate.json`.

`evaluation.py` is the script that ran the evaluation. Its `commit`, `seal` and `attacks` steps ask for new timestamps and write over the files of each stage, so use a copy of the folder to try them.

## Random seeds

| Used for | Seed |
|---|---|
| The datasets of 100, 1,000 and 5,000 responses | 1001, 1002 and 1003 |
| The 1,800 changes, 100 for each stage and kind | The stage number and the kind of change, such as `1-changed value` |
| The attacks | `attacks-1`, `attacks-2` and `attacks-3` |

## Two notes

- The seals, their timestamps and the times in `Evaluation/results/cost.csv` come from the evaluation run of 20 December 2026. Section 4.4 of the thesis lists what changed in the code after that run.
- Excel stores the folder path of a workbook inside it. That path was removed from the 13 workbooks that Excel saved. No cell was touched.
