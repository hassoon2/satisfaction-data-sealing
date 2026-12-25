# Evaluation results

Synthetic data: three questions, "هل أنت راضٍ عن خدمة ...؟" (are you satisfied with the ... service?), one for each of three services (الاستقبال، الاستشارة، المتابعة), on a five-point scale scored from 1 to 5, and an optional comment in free text, in Arabic or English, in about three responses in ten. The indicator is the mean of all the answers; the comment is not part of it. Three stages, each a full cycle with its own commitment.

## Stages

| Stage | Responses | Mean satisfaction (1 to 5) | Commitment anchored (UTC) | Survey opened | Survey closed | Seal anchored (UTC) | Authority |
|---|---|---|---|---|---|---|---|
| 1 | 100 | 3.92 | 2026-12-20T18:39:01Z | 2026-12-20T21:43+03:00 | 2026-12-20T21:53+03:00 | 2026-12-20T18:53:33Z | DigiCert, Inc. |
| 2 | 1,000 | 3.95 | 2026-12-20T18:39:02Z | 2026-12-20T21:43+03:00 | 2026-12-20T21:53+03:00 | 2026-12-20T18:53:35Z | DigiCert, Inc. |
| 3 | 5,000 | 3.93 | 2026-12-20T18:39:03Z | 2026-12-20T21:43+03:00 | 2026-12-20T21:53+03:00 | 2026-12-20T18:53:36Z | DigiCert, Inc. |

## Naming of changed rows (6 kinds x 100 trials per stage)

| Stage | Kind | Trials | Rows named exactly | Reported as changed | Published figure still the same | Baseline reports a change | Baseline rows named |
|---|---|---|---|---|---|---|---|
| 1 | changed value | 100 | 100/100 (100%) | 100/100 (100%) | 66/100 (66%) | 100/100 (100%) | 0 |
| 1 | deleted row | 100 | 100/100 (100%) | 100/100 (100%) | 62/100 (62%) | 100/100 (100%) | 0 |
| 1 | inserted row | 100 | 100/100 (100%) | 100/100 (100%) | 45/100 (45%) | 100/100 (100%) | 0 |
| 1 | pair keeping the average | 100 | 100/100 (100%) | 100/100 (100%) | 100/100 (100%) | 100/100 (100%) | 0 |
| 1 | changed identifier | 100 | 100/100 (100%) | 100/100 (100%) | 100/100 (100%) | 100/100 (100%) | 0 |
| 1 | changed date | 100 | 100/100 (100%) | 100/100 (100%) | 100/100 (100%) | 100/100 (100%) | 0 |
| 2 | changed value | 100 | 100/100 (100%) | 100/100 (100%) | 100/100 (100%) | 100/100 (100%) | 0 |
| 2 | deleted row | 100 | 100/100 (100%) | 100/100 (100%) | 100/100 (100%) | 100/100 (100%) | 0 |
| 2 | inserted row | 100 | 100/100 (100%) | 100/100 (100%) | 100/100 (100%) | 100/100 (100%) | 0 |
| 2 | pair keeping the average | 100 | 100/100 (100%) | 100/100 (100%) | 100/100 (100%) | 100/100 (100%) | 0 |
| 2 | changed identifier | 100 | 100/100 (100%) | 100/100 (100%) | 100/100 (100%) | 100/100 (100%) | 0 |
| 2 | changed date | 100 | 100/100 (100%) | 100/100 (100%) | 100/100 (100%) | 100/100 (100%) | 0 |
| 3 | changed value | 100 | 100/100 (100%) | 100/100 (100%) | 100/100 (100%) | 100/100 (100%) | 0 |
| 3 | deleted row | 100 | 100/100 (100%) | 100/100 (100%) | 100/100 (100%) | 100/100 (100%) | 0 |
| 3 | inserted row | 100 | 100/100 (100%) | 100/100 (100%) | 100/100 (100%) | 100/100 (100%) | 0 |
| 3 | pair keeping the average | 100 | 100/100 (100%) | 100/100 (100%) | 100/100 (100%) | 100/100 (100%) | 0 |
| 3 | changed identifier | 100 | 100/100 (100%) | 100/100 (100%) | 100/100 (100%) | 100/100 (100%) | 0 |
| 3 | changed date | 100 | 100/100 (100%) | 100/100 (100%) | 100/100 (100%) | 100/100 (100%) | 0 |

All stages: rows named exactly in 1800/1800 (100%) of 1800 injected changes.

## Harmless operations done by Microsoft Excel

| Stage | Operation | Cells compared | Cells Excel changed | Tool reports a change | Baseline reports a change |
|---|---|---|---|---|---|
| 1 | open and save | 600 | 0 | False | True |
| 1 | xlsx to CSV UTF-8 | 600 | 0 | False | True |
| 1 | reorder the columns | 600 | 0 | False | True |
| 1 | reorder the rows | 600 | 0 | False | True |
| 1 | number formatting | 600 | 0 | False | True |
| 2 | open and save | 6000 | 0 | False | True |
| 2 | xlsx to CSV UTF-8 | 6000 | 0 | False | True |
| 2 | reorder the columns | 6000 | 0 | False | True |
| 2 | reorder the rows | 6000 | 0 | False | True |
| 2 | number formatting | 6000 | 0 | False | True |
| 3 | open and save | 30000 | 0 | False | True |
| 3 | xlsx to CSV UTF-8 | 30000 | 0 | False | True |
| 3 | reorder the columns | 30000 | 0 | False | True |
| 3 | reorder the rows | 30000 | 0 | False | True |
| 3 | number formatting | 30000 | 0 | False | True |

False alarms of the tool: 0 of 15 runs. False alarms of the baseline: 15 of 15.

## Attacks that apply at Level 1

| Stage | Attack | How | Expected | Reported | Failed checks | Rows named | Note |
|---|---|---|---|---|---|---|---|
| 1 | change after sealing | 5 answers of 1 or 2 on the follow-up service raised to 5 | reported | True | The data has changed since it was sealed; Indicator 'متوسط الرضا عن الخدمات' recalculated: 3.98 (certificate says 3.92) | 5 | rows edited: 5 |
| 1 | figures edited in the certificate | mean raised from 3.92 to 4.22, number of responses from 100 to 105 | reported | True | The seal file does not match the certificate; The certificate gives a different number of responses; Indicator 'متوسط الرضا عن الخدمات' recalculated: 3.92 (certificate says 4.22) | 0 |  |
| 1 | certificate anchored after the deadline | sealed at 2026-12-20T18:55:26Z, deadline 2026-12-20T21:47+03:00 | reported | True | Anchored after the sealing deadline | 0 |  |
| 1 | changed formula (certificate edited) | formula changed from the mean to the share of answers of 4 or 5 = 72% | reported | True | The certificate changes the indicator definitions or the period fixed in the commitment | 0 |  |
| 1 | changed formula (new commitment after opening) | new commitment anchored 2026-12-20T18:55:26Z, survey opened 2026-12-20T21:43+03:00 | reported | True | The commitment was anchored after the survey opened | 0 |  |
| 1 | change before the export | 5 answers of 1 or 2 on the follow-up service raised to 5 before sealing | not reported (limit) | False |  | 0 | figure sealed 3.97; the unaltered data gives 3.92 |
| 1 | false responses entered in the platform | 5 responses answering 5 to every question added before sealing | not reported (limit) | False |  | 0 | figure sealed 3.97; the unaltered data gives 3.92 |
| 2 | change after sealing | 50 answers of 1 or 2 on the follow-up service raised to 5 | reported | True | The data has changed since it was sealed; Indicator 'متوسط الرضا عن الخدمات' recalculated: 4.01 (certificate says 3.95) | 50 | rows edited: 50 |
| 2 | figures edited in the certificate | mean raised from 3.95 to 4.25, number of responses from 1000 to 1050 | reported | True | The seal file does not match the certificate; The certificate gives a different number of responses; Indicator 'متوسط الرضا عن الخدمات' recalculated: 3.95 (certificate says 4.25) | 0 |  |
| 2 | certificate anchored after the deadline | sealed at 2026-12-20T18:55:30Z, deadline 2026-12-20T21:47+03:00 | reported | True | Anchored after the sealing deadline | 0 |  |
| 2 | changed formula (certificate edited) | formula changed from the mean to the share of answers of 4 or 5 = 73% | reported | True | The certificate changes the indicator definitions or the period fixed in the commitment | 0 |  |
| 2 | changed formula (new commitment after opening) | new commitment anchored 2026-12-20T18:55:31Z, survey opened 2026-12-20T21:43+03:00 | reported | True | The commitment was anchored after the survey opened | 0 |  |
| 2 | change before the export | 50 answers of 1 or 2 on the follow-up service raised to 5 before sealing | not reported (limit) | False |  | 0 | figure sealed 4.01; the unaltered data gives 3.95 |
| 2 | false responses entered in the platform | 50 responses answering 5 to every question added before sealing | not reported (limit) | False |  | 0 | figure sealed 4.00; the unaltered data gives 3.95 |
| 3 | change after sealing | 250 answers of 1 or 2 on the follow-up service raised to 5 | reported | True | The data has changed since it was sealed; Indicator 'متوسط الرضا عن الخدمات' recalculated: 3.99 (certificate says 3.93) | 250 | rows edited: 250 |
| 3 | figures edited in the certificate | mean raised from 3.93 to 4.23, number of responses from 5000 to 5250 | reported | True | The seal file does not match the certificate; The certificate gives a different number of responses; Indicator 'متوسط الرضا عن الخدمات' recalculated: 3.93 (certificate says 4.23) | 0 |  |
| 3 | certificate anchored after the deadline | sealed at 2026-12-20T18:55:37Z, deadline 2026-12-20T21:47+03:00 | reported | True | Anchored after the sealing deadline | 0 |  |
| 3 | changed formula (certificate edited) | formula changed from the mean to the share of answers of 4 or 5 = 72% | reported | True | The certificate changes the indicator definitions or the period fixed in the commitment | 0 |  |
| 3 | changed formula (new commitment after opening) | new commitment anchored 2026-12-20T18:55:41Z, survey opened 2026-12-20T21:43+03:00 | reported | True | The commitment was anchored after the survey opened | 0 |  |
| 3 | change before the export | 250 answers of 1 or 2 on the follow-up service raised to 5 before sealing | not reported (limit) | False |  | 0 | figure sealed 3.99; the unaltered data gives 3.93 |
| 3 | false responses entered in the platform | 250 responses answering 5 to every question added before sealing | not reported (limit) | False |  | 0 | figure sealed 3.98; the unaltered data gives 3.93 |

## Cost (median of 5 runs; anchoring measured once, at sealing)

| Stage | Responses | Data file (bytes) | Seal (s) | Anchoring (s) | Verify (s) | Certificate (bytes) | Seal file (bytes) | Seal file per response (bytes) |
|---|---|---|---|---|---|---|---|---|
| 1 | 100 | 8098 | 0.02 | 0.798 | 0.083 | 16557 | 10491 | 104.9 |
| 2 | 1000 | 31936 | 0.136 | 0.632 | 0.195 | 16562 | 103192 | 103.2 |
| 3 | 5000 | 129551 | 0.621 | 0.583 | 0.592 | 16562 | 519192 | 103.8 |

Computer: Windows-11-10.0.26300-SP0, Python 3.12.10.
