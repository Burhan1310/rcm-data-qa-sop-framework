# Standard Operating Procedure (SOP): Pre-Submission Healthcare Claims QA & Discrepancy Triage

**Document ID:** SOP-RCM-QA-01  
**Version:** 2.0  
**Owner:** RCM Global Operations  
**Target Audience:** Data Operations Analysts, Medical Coding, Data Engineering, Account Management, Senior Auditors  
**Review Cadence:** Monthly  

---

## 1. Purpose & Operational Standard
This Standard Operating Procedure (SOP) establishes the mandatory daily quality assurance process for auditing outbound US healthcare insurance claims prior to clearinghouse submission. Strict adherence ensures:
- Zero preventable payer rejections/denials caused by missing coding, duplicate submissions, or ETL sync errors.
- Timely cross-functional escalation when systemic pipeline defects occur.
- Full compliance with information security and Protected Health Information (PHI) protection policies.

---

## 2. End-to-End QA Triage & Escalation Workflow

```mermaid
flowchart TD
    A[Ingest Daily Outbound Claims Batch] --> B[Execute qa_validator.py against qa_rules_config.json]
    B --> C{Clean Claim Rate >= 90%?}
    C -- No: Systemic Spike --> D[Trigger P1 Alert to Shift Lead & Data Engineering]
    C -- Yes: Normal Variance --> E[Review qa_exception_report.csv by Severity]
    D --> E
    E --> F{Severity Tier}
    F -- Critical: 4h SLA --> G[Auto-Hold Claim -> Route to Coding / Eng / Acct Mgmt]
    F -- High: 12h SLA --> H[Auto-Hold Claim -> Route to Billing Feed / Credentialing]
    F -- Warning: 24h SLA --> I[Flag for Senior RCM Auditor Manual Verification]
    G --> J[Verify Fix Against EHR Source of Truth]
    H --> J
    I --> J
    J --> K[Re-Run Validation -> Release Clean Claims -> Archive Audit Log]
```

---

## 3. Severity Classification & SLA Matrix

| Severity Tier | Rule Codes | Clearinghouse Action | Resolution SLA | Escalation Channel |
| :--- | :--- | :--- | :---: | :--- |
| **Critical** | `QA-001`, `QA-002`, `QA-003`, `QA-004` | **Auto-Hold** (Block Submission) | **4 Business Hours** | P1 Jira Ticket + Ops Slack |
| **High** | `QA-005`, `QA-006`, `QA-007` | **Auto-Hold** (Block Submission) | **12 Business Hours** | P2 Jira Ticket |
| **Warning** | `QA-008` | **Manual Sign-Off Required** | **24 Business Hours** | Senior Auditor Queue |

---

## 4. Rule-by-Rule Resolution Playbook

1. **`QA-001` — Missing or Malformed ICD-10 Code (Critical | Medical Coding & Billing Ops)**
   - *Verification:* Confirm diagnosis code fails standard ICD-10-CM syntax (`^[A-TV-Z][0-9][0-9A-Z](\.[0-9A-Z]{1,4})?$`).
   - *Action:* **Never guess or infer clinical codes.** Route the `encounter_id` to Medical Coding for clinician chart review.
2. **`QA-002` — Missing Patient Insurance ID (Critical | Account Management)**
   - *Verification:* Check patient eligibility logs for active primary payer coverage.
   - *Action:* Notify Account Management to request updated subscriber ID from the clinic front desk.
3. **`QA-003` — Submission Date Before Service Date (Critical | Data Engineering)**
   - *Verification:* Compare `service_date` and `submission_date` timestamps in raw EHR staging logs.
   - *Action:* If >5 claims occur in a single batch, immediately escalate as a systemic UTC/timezone or ETL mapping bug.
4. **`QA-004` — Duplicate Encounter Claim (Critical | RCM Global Operations)**
   - *Verification:* Confirm matching `encounter_id`, `cpt_code`, and `service_date`.
   - *Action:* Suppress the secondary duplicate `claim_id` to prevent automatic `CO-18` payer denial and log suppression ID.
5. **`QA-005` — Negative or Zero Billed Charge (High | Data Engineering - Billing Feed)**
   - *Verification:* Distinguish between legitimate credit adjustments vs. corrupted charge-master ETL exports.
   - *Action:* Hold batch line item until Billing Feed Engineering confirms correct dollar value.
6. **`QA-006` — Malformed 10-Digit Provider NPI (High | Provider Credentialing)**
   - *Verification:* Validate rendering provider's 10-digit National Provider Identifier against the NPPES Registry.
   - *Action:* Update master provider table and re-validate before release.
7. **`QA-007` — Invalid 5-Digit CPT Code (High | Medical Coding & Billing Ops)**
   - *Verification:* Confirm procedure code conforms to 5-digit AMA CPT format.
   - *Action:* Return to Medical Coding to correct truncated or mistyped procedure codes.
8. **`QA-008` — High-Value Charge Outlier > $5,000 (Warning | Senior RCM Auditor)**
   - *Verification:* Cross-check itemized procedures against clinical notes to ensure no decimal-shift typos (e.g., `$150.00` entered as `$15,000`).
   - *Action:* Release only after documented Senior Auditor sign-off.

---

## 5. Cross-Team Escalation Communication Template

When escalating a systemic anomaly (e.g., Clean Claim Rate < 90%), use the standardized format below to ensure clear, actionable communication across Product, Engineering, and Account Management:

```text
[P1 QA ALERT] Pre-Submission Clean Claim Rate Breach — <Batch Date>
• Metric Impact: Clean Claim Rate dropped to <XX.X%> (Threshold: 90.0%)
• Primary Rule Triggered: <Rule & Code Issue Type> (<Count> affected claims | $<Amount> held)
• Suspected Root Cause: <e.g., EHR timestamp sync offset / upstream ETL schema change>
• Sample Anonymized IDs: <CLM-XXXXXX, CLM-YYYYYY, CLM-ZZZZZZ> (No PHI included)
• Action Requested: @<Owning Team> please investigate staging feed and confirm ETA within 4h SLA.
```

---

## 6. Information Security & PHI Protection Attestation
- Analysts must **never** include patient names, dates of birth, SSNs, or clinical notes in Slack threads, emails, or external bug trackers. Reference strictly internal anonymized keys (`claim_id`, `encounter_id`).
- Any suspected unauthorized access, misrouted payer file, or data exposure incident must be reported immediately to the **Information Security Office**.
- All daily outputs (`qa_exception_report.csv`, `team_triage_summary.csv`, `DAILY_QA_SIGN_OFF_REPORT.md`) must be archived in secure internal storage for compliance auditing.