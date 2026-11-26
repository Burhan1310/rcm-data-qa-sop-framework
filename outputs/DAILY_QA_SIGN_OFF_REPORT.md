# Automated Claims QA Sign-Off Report (14-Day Cycle)

## 1. Executive QA Status
- **Batch Window:** 2026-10-01 to 2026-10-14
- **Total Claims Audited:** 9,960
- **Unique Flagged Claims Held:** 931
- **Overall Clean Claim Pass Rate:** **90.65%**
- **Total Financial Exposure Held for QA:** **$944,407.64**
- **Baseline Monitoring Status:** **ALERT TRIGGERED (1 day below 90% threshold: 2026-10-09)**

---

## 2. QA Exception Breakdown by Rule

| rule_code | issue_type | severity | flagged_claims | held_value_usd |
| --- | --- | --- | --- | --- |
| QA-004 | Duplicate Encounter Claim | Critical | 160 | 65616.93 |
| QA-003 | Submission Date Before Service Date | Critical | 148 | 53340.76 |
| QA-001 | Missing or Malformed ICD-10 Code | Critical | 134 | 37668.68 |
| QA-002 | Missing Patient Insurance ID | Critical | 126 | 34761.04 |
| QA-006 | Malformed 10-Digit Provider NPI | High | 103 | 26121.06 |
| QA-005 | Negative or Zero Billed Charge | High | 101 | 28234.83 |
| QA-008 | High-Value Charge Outlier | Warning | 91 | 674159.49 |
| QA-007 | Invalid 5-Digit CPT Code | High | 86 | 24504.85 |

---

## 3. Cross-Functional Team Triage & SLA Queue

| assigned_team | severity | sla_hours | ticket_count | financial_exposure_usd |
| --- | --- | --- | --- | --- |
| RCM Global Operations | Critical | 4 | 160 | 65616.93 |
| Data Engineering (EHR Sync) | Critical | 4 | 148 | 53340.76 |
| Medical Coding & Billing Ops | Critical | 4 | 134 | 37668.68 |
| Account Management | Critical | 4 | 126 | 34761.04 |
| Provider Credentialing | High | 12 | 103 | 26121.06 |
| Data Engineering (Billing Feed) | High | 12 | 101 | 28234.83 |
| Medical Coding & Billing Ops | High | 12 | 86 | 24504.85 |
| Senior RCM Auditor | Warning | 24 | 91 | 674159.49 |

---

## 4. Incident Highlight (Root-Cause Detection)
On **2026-10-09**, the daily Clean Claim Rate dropped below the **90%** baseline threshold due to a sudden spike in `QA-003` (*Submission Date Before Service Date*). Per `RCM_QA_SOP_Manual.md`, this pattern indicates a systemic EHR timestamp sync defect rather than manual entry errors and requires immediate P1 escalation to **Data Engineering (EHR Sync)**.
