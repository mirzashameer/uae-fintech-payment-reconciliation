import pandas as pd

AGREED_MDR_PCT = 0.0265
AGREED_FIXED_AED = 1.00
UAE_VAT_RATE = 0.05
TOLERANCE_AED = 0.02

orders = pd.read_csv("data/merchant_orders.csv")
gateway = pd.read_csv("data/gateway_settlements.csv")
bank = pd.read_csv("data/bank_statement.csv")

orders["base_order_id"] = orders["order_id"].str.replace("-DUP", "", regex=False)

merged = pd.merge(
    orders,
    gateway,
    left_on="base_order_id",
    right_on="merchant_order_ref",
    how="outer",
)

bank_batches = set(bank["batch_reference"])
latest_settlement_date = gateway["capture_date"].max()

exceptions = []
matched_count = 0
total_leakage_aed = 0.0

for _, row in merged.iterrows():
    if str(row["order_id"]).endswith("-DUP"):
        exceptions.append({
            "order_id": row["order_id"],
            "gateway_txn_id": row["gateway_txn_id"],
            "exception_code": "ERR_DUPLICATE_WEBHOOK",
            "severity": "HIGH",
            "variance_aed": row["gross_amount_aed"],
            "owner": "Engineering / Checkout API",
            "notes": "Duplicate OMS order mapped to single captured gateway transaction",
        })
        continue

    if row["order_status"] == "PAID" and row["gw_status"] == "REFUNDED":
        exceptions.append({
            "order_id": row["order_id"],
            "gateway_txn_id": row["gateway_txn_id"],
            "exception_code": "ERR_UNSYNCED_REFUND",
            "severity": "HIGH",
            "variance_aed": row["gross_aed"],
            "owner": "Finance Ops / OMS Sync",
            "notes": "Gateway refunded customer, but OMS status remains PAID",
        })
        total_leakage_aed += row["gross_aed"]
        continue

    expected_fee = round((row["gross_aed"] * AGREED_MDR_PCT) + AGREED_FIXED_AED, 2)
    expected_vat = round(expected_fee * UAE_VAT_RATE, 2)
    expected_total_deduction = round(expected_fee + expected_vat, 2)
    actual_total_deduction = round(row["mdr_fee_aed"] + row["vat_on_fee_aed"], 2)
    fee_variance = round(actual_total_deduction - expected_total_deduction, 2)

    if fee_variance > TOLERANCE_AED:
        exceptions.append({
            "order_id": row["order_id"],
            "gateway_txn_id": row["gateway_txn_id"],
            "exception_code": "ERR_MDR_FEE_OVERCHARGE",
            "severity": "MEDIUM",
            "variance_aed": fee_variance,
            "owner": "Payment Ops / Gateway Account Mgr",
            "notes": f"Charged AED {actual_total_deduction} vs expected AED {expected_total_deduction} (incl. 5% VAT)",
        })
        total_leakage_aed += fee_variance
        continue

    batch_id = row["settlement_batch_id"]
    if batch_id not in bank_batches:
        if row["capture_date"] == latest_settlement_date:
            exceptions.append({
                "order_id": row["order_id"],
                "gateway_txn_id": row["gateway_txn_id"],
                "exception_code": "WARN_PENDING_T2_CLEARING",
                "severity": "LOW",
                "variance_aed": row["net_payout_aed"],
                "owner": "Automated Next-Day Re-Check",
                "notes": f"Batch {batch_id} within T+2 bank clearing window",
            })
        else:
            exceptions.append({
                "order_id": row["order_id"],
                "gateway_txn_id": row["gateway_txn_id"],
                "exception_code": "ERR_MISSING_BANK_SETTLEMENT",
                "severity": "CRITICAL",
                "variance_aed": row["net_payout_aed"],
                "owner": "Treasury / Bank Reconciliation",
                "notes": f"Batch {batch_id} settled by gateway past T+2 SLA but missing in ENBD feed",
            })
            total_leakage_aed += row["net_payout_aed"]
        continue

    matched_count += 1

exc_df = pd.DataFrame(exceptions)
exc_df.to_csv("data/reconciliation_exceptions.csv", index=False)

print("\n=== UAE FINTECH 3-WAY RECONCILIATION SUMMARY ===")
print(f"Total OMS Records Checked : {len(orders)}")
print(f"Total Gross Volume (AED)  : AED {gateway['gross_aed'].sum():,.2f}")
print(f"Auto-Cleared (3-Way Match): {matched_count}")
print(f"Total Flagged Items       : {len(exc_df)}")
print(f"Recoverable Leakage (AED) : AED {total_leakage_aed:,.2f}\n")
print("--- Breakdown by Exception Code ---")
print(exc_df.groupby("exception_code")[["variance_aed"]].agg(["count", "sum"]))
