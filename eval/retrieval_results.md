# Retrieval benchmark

Measured on 15 labelled questions against the live data room (107 documents, 405 clause chunks).

## Summary

| Metric | Value |
|---|---:|
| Recall @ 5 (expected file in top 5) | **73.3%** |
| Freshness (top result is in-force, not archived) | **100.0%** |
| Latency p50 | 1.8 ms |
| Latency p95 | 2.5 ms |
| Index build time | 0.3s |

## Per-question results

| ID | Category | Found in top 5 | Fresh | Latency | Top-1 source |
|---|---|:---:|:---:|---:|---|
| R01 | policy_wording | YES | YES | 2 ms | `01_Policy_Wording_Private_Car_v4.pdf` |
| R02 | add_on | YES | YES | 2 ms | `03_Addon_Covers_Wording.pdf` |
| R03 | policy_wording | no | YES | 2 ms | `05_Surveyor_Guidelines.pdf` |
| R04 | policy_wording | YES | YES | 2 ms | `01_Policy_Wording_Private_Car_v4.pdf` |
| R05 | policy_wording | YES | YES | 2 ms | `15_Policy_Wording_Private_Car_v5.pdf` |
| R06 | rate_table | no | YES | 2 ms | `bulletin_2026-11-16.md` |
| R07 | manual | YES | YES | 2 ms | `16_Motor_Claims_Manual_2026.pdf` |
| R08 | manual | YES | YES | 2 ms | `16_Motor_Claims_Manual_2026.pdf` |
| R09 | add_on | no | YES | 2 ms | `16_Motor_Claims_Manual_2026.pdf` |
| R10 | sop | YES | YES | 1 ms | `04_Claims_Desk_SOP.docx` |
| R11 | circular | YES | YES | 2 ms | `16_Motor_Claims_Manual_2026.pdf` |
| R12 | policy_wording_legacy | YES | YES | 2 ms | `02_Policy_Wording_Private_Car_v3.pdf` |
| R13 | addendum | YES | YES | 2 ms | `20_Rate_Card_Addendum_RC-2027-01.pdf` |
| R14 | sop | no | YES | 2 ms | `Circular_LS-CL-2026-44_scanned.pdf` |
| R15 | manual | YES | YES | 1 ms | `14_Grievance_Redressal_Policy.pdf` |