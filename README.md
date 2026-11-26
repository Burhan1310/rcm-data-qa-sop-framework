# Automated Claims QA Monitor & Operational SOP Framework

A config-driven **Healthcare Claims Quality Assurance (QA) pipeline** paired with a production-grade **Standard Operating Procedure (SOP)** manual for US Healthcare **Revenue Cycle Management (RCM)** operations teams.

Designed to demonstrate zero-error quality assurance, 14-day anomaly trend monitoring, cross-functional SLA triage, and crystal-clear process documentation.

## Operations QA Dashboard
![Automated Claims QA Dashboard](outputs/qa_operations_dashboard.png)

> **Key Documentation & Reports:**
> - Read the full [Operational SOP Manual & Triage Playbook](RCM_QA_SOP_Manual.md) (includes Mermaid escalation flowchart, SLAs & communication templates).
> - View the auto-generated [14-Day Executive QA Sign-Off Report](outputs/DAILY_QA_SIGN_OFF_REPORT.md).

---

## Core Capabilities
1. **Config-Driven Rule Engine (`qa_rules_config.json` & `qa_validator.py`):** Validates 10,000+ claims across 14 daily batches against 8 strict RCM integrity rules (ICD-10-CM regex syntax, 10-digit Provider NPI, 5-digit CPT format, duplicate encounters, invalid date timelines, missing insurance IDs, negative charges, and >$5,000 outliers).
2. **Systemic Incident Detection:** Tracks daily Clean Claim Rate against a 90% baseline threshold, automatically flagging systemic EHR ingestion spikes (simulated on `2026-10-09`) separately from routine user errors.
3. **Cross-Functional Triage Queue (`outputs/team_triage_summary.csv`):** Routes every discrepancy to the exact owning team (Medical Coding, Data Engineering, Account Management, Provider Credentialing, RCM Ops) with strict 4h/12h/24h SLAs.
4. **Operational SOP Documentation (`RCM_QA_SOP_Manual.md`):** Standardizes daily QA execution, escalation workflows, Slack/Jira alert templates, and PHI/information security compliance.

---

## Project Structure
```text
rcm-data-qa-sop-framework/
├── qa_rules_config.json                  # Externalized QA rule definitions, severity tiers & SLAs
├── qa_validator.py                       # 14-day batch generator, QA validation engine & dashboard builder
├── RCM_QA_SOP_Manual.md                  # Comprehensive SOP manual with Mermaid workflow & escalation playbook
├── data/                                 # Generated 14-day synthetic claims batch
└── outputs/                              # Exception logs, team triage queue, executive report & dashboard PNG
```

---

## How to Run Locally
```bash
pip install pandas numpy matplotlib seaborn
python3 qa_validator.py
```