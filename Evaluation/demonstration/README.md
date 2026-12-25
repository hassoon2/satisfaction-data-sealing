# Demonstration: one complete measurement cycle (thesis 4.3)

A test form in Google Forms, one question on a five-point scale and an optional comment:

- "Are you satisfied with the service provided to you?" (1 = Not satisfied at all, 5 = Fully satisfied), required
- "Any comment? (optional)", free text

All times are on 20 December 2026, UTC+03:00.

| Step | Time | Result |
|---|---|---|
| Commitment made in the tool and anchored by DigiCert | 21:58:27 | `commitment.json`, hash 68205702cc1271fd... |
| Form opens (commitment) | 22:06 | |
| 15 test responses submitted through the form | 22:08:59 to 22:10:40 | 10 with a comment |
| Form stops accepting responses | 22:30 | |
| Responses downloaded from Google Forms as CSV | 22:31 | `export/Service Satisfaction (Test Form).csv` |
| File sealed in the tool; identifiers R000001 to R000015 assigned; anchored by DigiCert | 22:32:09 | `certificate.json`, `seal.json`, `stamp.txt`, `data-with-ids.csv` |
| Sealing deadline (commitment) | 22:50 | |

Indicators in the certificate: mean satisfaction 3.73; percentage satisfied (4 or 5) 66.7%.
Dataset hash: 81087e17b43dd8e0f91cb7cb786e5623522ca4808057c8e6ee7cf690a2dcaada

## Verification runs

| Data given | Result |
|---|---|
| `data-with-ids.csv`, as sealed | Every check passed |
| `checks/data-with-ids - opened and saved in Excel.xlsx` (the CSV opened in Excel and saved as a workbook) | Every check passed |
| `checks/data-with-ids - one answer changed.csv` (R000008: 1 changed to 5) | Row R000008 named as changed, row 9 of the file; mean recalculated 4.00 (certificate 3.73); percentage 73.3% (certificate 66.7%) |

## Other checks

- Confidentiality (NFR1): none of the 15 response hashes, none of the 10 comments, none of the 15 submission times and none of the identifiers appears in `certificate.json` or `stamp.txt`.
- Both timestamp tokens (commitment and dataset) were also verified with OpenSSL 4.1.0 (`openssl ts -verify`): "Verification: OK".
- `independent_check.py` recalculates the dataset hash with the Python standard library only, from the rules in thesis 3.4.5 and Table 7, without the tool's code. It gives the same hash for `data-with-ids.csv` and a different hash for the changed copy.

## Finding

Google Forms exported the CSV with no response identifier, so the tool assigned one to each row. It wrote the submission time in the language of the account, for example `2026/12/20 10:08:59 م غرينتش+3`. Ruleset 1 does not read this form as a date, so it keeps the value as text, and the same file verifies. If the same responses are exported again with another interface language, the time may be written in another form, and those rows would then be reported as changed.
