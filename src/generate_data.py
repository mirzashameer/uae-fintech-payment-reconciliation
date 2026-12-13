import os
import random
from datetime import datetime, timedelta
import pandas as pd

os.makedirs("data", exist_ok=True)
random.seed(42)

AGREED_MDR_PCT = 0.0265
AGREED_FIXED_AED = 1.00
UAE_VAT_RATE = 0.05

GATEWAYS = ["CHECKOUT_COM", "NETWORK_INTL", "TABBY", "TAMARA"]
START_DATE = datetime(2026, 12, 6, 8, 0, 0)

orders = []
gateway_txns = []
batches = {}

for i in range(1, 501):
    order_id = f"ORD-2026-{10000 + i}"
    gw_txn_id = f"GW-{900000 + i}"
    day_offset = (i - 1) // 100
    ts = START_DATE + timedelta(days=day_offset, minutes=random.randint(0, 840))
    gateway = random.choice(GATEWAYS)
    gross = round(random.uniform(75.0, 1450.0), 2)

    expected_fee = round((gross * AGREED_MDR_PCT) + AGREED_FIXED_AED, 2)
    expected_vat = round(expected_fee * UAE_VAT_RATE, 2)

    actual_fee = expected_fee
    actual_vat = expected_vat
    order_status = "PAID"
    gw_status = "CAPTURED"

    # 1. Fee Overcharge (International BIN rate 3.40% applied instead of 2.65%)
    if i in range(15, 27):
        actual_fee = round((gross * 0.0340) + AGREED_FIXED_AED, 2)
        actual_vat = round(actual_fee * UAE_VAT_RATE, 2)

    # 2. Unsynced Refund (Gateway refunded, OMS still shows PAID)
    if i in [42, 88, 134, 219, 305, 412]:
        gw_status = "REFUNDED"

    net_payout = round(gross - actual_fee - actual_vat, 2) if gw_status == "CAPTURED" else 0.00
    batch_id = f"BATCH-{(ts + timedelta(days=1)).strftime('%Y%m%d')}-{gateway[:3]}"

    orders.append({
        "order_id": order_id,
        "timestamp": ts.strftime("%Y-%m-%d %H:%M:%S"),
        "gateway": gateway,
        "gross_amount_aed": gross,
        "order_status": order_status,
    })

    gateway_txns.append({
        "gateway_txn_id": gw_txn_id,
        "merchant_order_ref": order_id,
        "capture_date": ts.strftime("%Y-%m-%d"),
        "gateway": gateway,
        "gw_status": gw_status,
        "gross_aed": gross,
        "mdr_fee_aed": actual_fee,
        "vat_on_fee_aed": actual_vat,
        "net_payout_aed": net_payout,
        "settlement_batch_id": batch_id,
    })

    # 3. Duplicate Webhook Bug
    if i in [55, 178, 340]:
        orders.append({
            "order_id": f"{order_id}-DUP",
            "timestamp": (ts + timedelta(seconds=3)).strftime("%Y-%m-%d %H:%M:%S"),
            "gateway": gateway,
            "gross_amount_aed": gross,
            "order_status": "PAID",
        })

    if net_payout > 0:
        batches.setdefault(batch_id, {"date": (ts + timedelta(days=2)).strftime("%Y-%m-%d"), "total": 0.0})
        batches[batch_id]["total"] = round(batches[batch_id]["total"] + net_payout, 2)

bank_rows = []
sorted_batches = sorted(batches.items())

for idx, (batch_id, info) in enumerate(sorted_batches):
    # 4. Missing Bank Settlement
    if idx == 3:
        continue
    # 5. T+2 Clearing Cutoff Lag
    if "20261211" in batch_id:
        continue

    bank_rows.append({
        "bank_ref": f"ENBD-FT-{5000 + idx}",
        "posting_date": info["date"],
        "batch_reference": batch_id,
        "credited_amount_aed": info["total"],
        "currency": "AED",
    })

pd.DataFrame(orders).to_csv("data/merchant_orders.csv", index=False)
pd.DataFrame(gateway_txns).to_csv("data/gateway_settlements.csv", index=False)
pd.DataFrame(bank_rows).to_csv("data/bank_statement.csv", index=False)

print("SUCCESS: Generated CSV datasets in data/")
