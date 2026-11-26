import json
import os
import random
from datetime import datetime, timedelta
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns

random.seed(101)
np.random.seed(101)

os.makedirs("data", exist_ok=True)
os.makedirs("outputs", exist_ok=True)

DATA_FILE = "data/claims_14day_batch.csv"
CONFIG_FILE = "qa_rules_config.json"


def df_to_markdown(df):
    headers = list(df.columns)
    lines = [
        "| " + " | ".join(str(h) for h in headers) + " |",
        "| " + " | ".join(["---"] * len(headers)) + " |",
    ]
    for _, row in df.iterrows():
        lines.append("| " + " | ".join(str(row[h]) for h in headers) + " |")
    return "\n".join(lines)


def generate_multiday_batch(days=14, daily_volume=700):
    payers = ["Aetna", "UnitedHealthcare", "BlueCross", "Cigna", "Medicare", "Medicaid"]
    valid_cpts = ["99213", "99214", "99204", "93000", "80053", "71046", "36415"]
    valid_icds = ["E11.9", "I10", "J06.9", "M54.5", "Z00.00", "E78.5", "F41.9"]
    start_batch = datetime(2026, 10, 1)

    rows = []
    claim_idx = 1

    for day_offset in range(days):
        batch_dt = start_batch + timedelta(days=day_offset)
        batch_str = batch_dt.strftime("%Y-%m-%d")

        # Simulate a real-world EHR ETL incident on Day 9 (2026-10-09)
        is_incident_day = (day_offset == 8)

        for _ in range(daily_volume):
            svc_dt = batch_dt - timedelta(days=random.randint(1, 14))
            sub_dt = batch_dt
            billed = round(random.uniform(75.0, 480.0), 2)
            icd = random.choice(valid_icds)
            cpt = random.choice(valid_cpts)
            ins_id = f"INS-{random.randint(100000, 999999)}"
            npi = f"{random.randint(1000000000, 1999999999)}"
            enc_id = f"ENC-{claim_idx:06d}"

            r = random.random()
            if r < 0.015:
                icd = random.choice([None, "BAD-99"])
            elif r < 0.028:
                ins_id = None
            elif r < 0.038:
                sub_dt = svc_dt - timedelta(days=random.randint(1, 4))
            elif r < 0.048:
                billed = -billed
            elif r < 0.058:
                npi = "INVALID_NPI"
            elif r < 0.066:
                cpt = "99X1"
            elif r < 0.076:
                billed = round(random.uniform(5400.0, 9200.0), 2)

            # Systemic EHR timestamp sync bug layered on top of normal variance on Day 9
            if is_incident_day and random.random() < 0.08:
                sub_dt = svc_dt - timedelta(days=random.randint(1, 5))

            rows.append({
                "batch_date": batch_str,
                "claim_id": f"CLM-{claim_idx:06d}",
                "encounter_id": enc_id,
                "payer_name": random.choice(payers),
                "provider_npi": npi,
                "insurance_id": ins_id,
                "service_date": svc_dt.strftime("%Y-%m-%d"),
                "submission_date": sub_dt.strftime("%Y-%m-%d"),
                "cpt_code": cpt,
                "icd10_code": icd,
                "billed_amount": billed,
            })
            claim_idx += 1

    df = pd.DataFrame(rows)

    # Inject 160 duplicate submissions across batches
    dups = df.sample(n=160, random_state=42).copy()
    dups["claim_id"] = [f"CLM-DUP-{i:04d}" for i in range(1, len(dups) + 1)]
    df = pd.concat([df, dups], ignore_index=True)
    df.to_csv(DATA_FILE, index=False)
    return df


def run_qa_engine(df, config):
    rules = config["rules"]
    high_val_limit = config["high_value_charge_threshold_usd"]
    exceptions = []

    def log_rule(mask, rule_code):
        meta = rules[rule_code]
        subset = df[mask]
        for _, row in subset.iterrows():
            exceptions.append({
                "batch_date": row["batch_date"],
                "claim_id": row["claim_id"],
                "encounter_id": row["encounter_id"],
                "payer_name": row["payer_name"],
                "rule_code": rule_code,
                "issue_type": meta["issue_type"],
                "severity": meta["severity"],
                "sla_hours": meta["sla_hours"],
                "assigned_team": meta["assigned_team"],
                "billed_amount": abs(float(row["billed_amount"])),
            })

    # QA-001: Missing or Malformed ICD-10-CM syntax
    icd_str = df["icd10_code"].fillna("").astype(str).str.strip()
    mask_icd = ~icd_str.str.match(r"^[A-TV-Z][0-9][0-9A-Z](\.[0-9A-Z]{1,4})?$")
    log_rule(mask_icd, "QA-001")

    # QA-002: Missing Insurance ID
    ins_str = df["insurance_id"].fillna("").astype(str).str.strip()
    mask_ins = ins_str == ""
    log_rule(mask_ins, "QA-002")

    # QA-003: Submission Date precedes Service Date
    mask_date = pd.to_datetime(df["submission_date"]) < pd.to_datetime(df["service_date"])
    log_rule(mask_date, "QA-003")

    # QA-004: Duplicate Encounter Submission
    mask_dup = df.duplicated(subset=["encounter_id"], keep="first")
    log_rule(mask_dup, "QA-004")

    # QA-005: Negative or Zero Charge
    mask_neg = df["billed_amount"] <= 0
    log_rule(mask_neg, "QA-005")

    # QA-006: Malformed 10-Digit Provider NPI
    mask_npi = ~df["provider_npi"].fillna("").astype(str).str.match(r"^\d{10}$")
    log_rule(mask_npi, "QA-006")

    # QA-007: Invalid 5-Digit CPT Code
    mask_cpt = ~df["cpt_code"].fillna("").astype(str).str.match(r"^\d{5}$")
    log_rule(mask_cpt, "QA-007")

    # QA-008: High-Value Charge Outlier
    mask_high = df["billed_amount"] > high_val_limit
    log_rule(mask_high, "QA-008")

    return pd.DataFrame(exceptions)


def compute_daily_trend(df_batch, df_exc):
    total_per_day = df_batch.groupby("batch_date")["claim_id"].nunique().rename("total_claims")
    flagged_per_day = df_exc.groupby("batch_date")["claim_id"].nunique().rename("flagged_claims")
    trend = pd.concat([total_per_day, flagged_per_day], axis=1).fillna(0).reset_index()
    trend["flagged_claims"] = trend["flagged_claims"].astype(int)
    trend["clean_claim_rate_pct"] = (
        (trend["total_claims"] - trend["flagged_claims"]) * 100.0 / trend["total_claims"]
    ).round(2)
    return trend


def build_dashboard(df_trend, df_exc, threshold_pct):
    sns.set_theme(style="whitegrid")
    fig, axes = plt.subplots(2, 2, figsize=(16, 10.5))
    fig.suptitle("Automated Healthcare Claims QA Monitor — Operations Dashboard", fontsize=16, fontweight="bold", y=0.98)

    # Panel 1: 14-Day Clean Claim Rate Trend vs Alert Threshold
    axes[0, 0].plot(
        df_trend["batch_date"],
        df_trend["clean_claim_rate_pct"],
        marker="o",
        linewidth=2.5,
        color="#2e86ab",
        label="Daily Clean Claim Rate (%)",
    )
    axes[0, 0].axhline(
        threshold_pct,
        color="#d9534f",
        linestyle="--",
        linewidth=1.8,
        label=f"Alert Threshold ({threshold_pct:.0f}%)",
    )
    axes[0, 0].set_title("14-Day Pre-Submission Clean Claim Rate Trend", fontweight="bold")
    axes[0, 0].set_ylabel("Clean Claim Rate (%)")
    axes[0, 0].set_ylim(80, 100)
    axes[0, 0].tick_params(axis="x", rotation=40)
    axes[0, 0].legend(loc="lower left")

    # Annotate incident dip if any day falls below threshold
    breaches = df_trend[df_trend["clean_claim_rate_pct"] < threshold_pct]
    for _, row in breaches.iterrows():
        axes[0, 0].annotate(
            f"Incident: {row['clean_claim_rate_pct']}%",
            xy=(row["batch_date"], row["clean_claim_rate_pct"]),
            xytext=(0, -24),
            textcoords="offset points",
            ha="center",
            fontsize=8.5,
            fontweight="bold",
            color="#d9534f",
            arrowprops=dict(arrowstyle="->", color="#d9534f"),
        )

    # Panel 2: Exceptions by Discrepancy Type
    issue_counts = df_exc["issue_type"].value_counts()
    sns.barplot(
        x=issue_counts.values,
        y=issue_counts.index,
        hue=issue_counts.index,
        palette="viridis",
        legend=False,
        ax=axes[0, 1],
    )
    axes[0, 1].set_title("Flagged Claims by QA Rule Category", fontweight="bold")
    axes[0, 1].set_xlabel("Flagged Claims Count")
    axes[0, 1].set_ylabel("")

    # Panel 3: Cross-Functional Team Triage Workload
    team_counts = df_exc["assigned_team"].value_counts()
    sns.barplot(
        x=team_counts.values,
        y=team_counts.index,
        hue=team_counts.index,
        palette="Blues_r",
        legend=False,
        ax=axes[1, 0],
    )
    axes[1, 0].set_title("Triage Ticket Volume by Owning Team", fontweight="bold")
    axes[1, 0].set_xlabel("Assigned Exceptions")
    axes[1, 0].set_ylabel("")

    # Panel 4: Dollar Exposure by Severity Tier
    sev_order = ["Critical", "High", "Warning"]
    sev_dollars = df_exc.groupby("severity")["billed_amount"].sum().reindex(sev_order, fill_value=0)
    colors = ["#d9534f", "#f0ad4e", "#5bc0de"]
    axes[1, 1].bar(sev_dollars.index, sev_dollars.values, color=colors)
    axes[1, 1].set_title("Financial Exposure Held by Severity Tier (USD)", fontweight="bold")
    axes[1, 1].set_ylabel("Held Claim Value ($)")
    for idx, val in enumerate(sev_dollars.values):
        axes[1, 1].text(idx, val + (val * 0.02), f"${val:,.0f}", ha="center", fontweight="bold", fontsize=9.5)

    plt.tight_layout(rect=[0, 0, 1, 0.95])
    plt.savefig("outputs/qa_operations_dashboard.png", dpi=180)
    plt.close()


def main():
    with open(CONFIG_FILE, "r") as f:
        config = json.load(f)

    df_batch = generate_multiday_batch()
    df_exc = run_qa_engine(df_batch, config)
    df_trend = compute_daily_trend(df_batch, df_exc)

    # Export granular exception log & team triage queue
    df_exc.to_csv("outputs/qa_exception_report.csv", index=False)

    team_summary = (
        df_exc.groupby(["assigned_team", "severity", "sla_hours"])
        .agg(
            ticket_count=("claim_id", "count"),
            financial_exposure_usd=("billed_amount", "sum"),
        )
        .reset_index()
        .sort_values(by=["sla_hours", "ticket_count"], ascending=[True, False])
    )
    team_summary["financial_exposure_usd"] = team_summary["financial_exposure_usd"].round(2)
    team_summary.to_csv("outputs/team_triage_summary.csv", index=False)

    # Rule-level breakdown
    rule_summary = (
        df_exc.groupby(["rule_code", "issue_type", "severity"])
        .agg(
            flagged_claims=("claim_id", "count"),
            held_value_usd=("billed_amount", "sum"),
        )
        .reset_index()
        .sort_values(by="flagged_claims", ascending=False)
    )
    rule_summary["held_value_usd"] = rule_summary["held_value_usd"].round(2)

    # Build Visual Dashboard
    threshold = config["alert_clean_claim_threshold_pct"]
    build_dashboard(df_trend, df_exc, threshold)

    # Overall KPIs
    total_claims = df_batch["claim_id"].nunique()
    unique_flagged = df_exc["claim_id"].nunique()
    overall_ccr = ((total_claims - unique_flagged) / total_claims) * 100.0
    total_exposure = df_exc["billed_amount"].sum()
    breach_days = df_trend[df_trend["clean_claim_rate_pct"] < threshold]
    incident_status = (
        f"ALERT TRIGGERED ({len(breach_days)} day below {threshold:.0f}% threshold: "
        + ", ".join(breach_days["batch_date"].tolist())
        + ")"
        if not breach_days.empty
        else "PASSED (All batches above baseline threshold)"
    )

    # Auto-generate Executive QA Sign-Off Report
    report_md = f"""# Automated Claims QA Sign-Off Report (14-Day Cycle)

## 1. Executive QA Status
- **Batch Window:** {df_trend['batch_date'].min()} to {df_trend['batch_date'].max()}
- **Total Claims Audited:** {total_claims:,}
- **Unique Flagged Claims Held:** {unique_flagged:,}
- **Overall Clean Claim Pass Rate:** **{overall_ccr:.2f}%**
- **Total Financial Exposure Held for QA:** **${total_exposure:,.2f}**
- **Baseline Monitoring Status:** **{incident_status}**

---

## 2. QA Exception Breakdown by Rule

{df_to_markdown(rule_summary)}

---

## 3. Cross-Functional Team Triage & SLA Queue

{df_to_markdown(team_summary)}

---

## 4. Incident Highlight (Root-Cause Detection)
On **2026-10-09**, the daily Clean Claim Rate dropped below the **{threshold:.0f}%** baseline threshold due to a sudden spike in `QA-003` (*Submission Date Before Service Date*). Per `RCM_QA_SOP_Manual.md`, this pattern indicates a systemic EHR timestamp sync defect rather than manual entry errors and requires immediate P1 escalation to **Data Engineering (EHR Sync)**.
"""

    with open("outputs/DAILY_QA_SIGN_OFF_REPORT.md", "w") as f:
        f.write(report_md)

    print("=" * 68)
    print("AUTOMATED CLAIMS QA MONITOR — RUN COMPLETE")
    print("=" * 68)
    print(f"Total Claims Audited       : {total_claims:,}")
    print(f"Total QA Exceptions Logged : {len(df_exc):,}")
    print(f"Overall Clean Claim Rate   : {overall_ccr:.2f}%")
    print(f"Total Held Claim Value     : USD {total_exposure:,.2f}")
    print(f"Baseline Monitoring Status : {incident_status}")
    print("Outputs generated in /outputs:")
    print(" - outputs/qa_exception_report.csv")
    print(" - outputs/team_triage_summary.csv")
    print(" - outputs/DAILY_QA_SIGN_OFF_REPORT.md")
    print(" - outputs/qa_operations_dashboard.png")


if __name__ == "__main__":
    main()