# Automated Multi-Gateway Payment Reconciliation & Exception Engine (UAE FinTech)

A 3-way payment reconciliation pipeline (`Merchant OMS ↔ Payment Gateways ↔ Corporate Bank Feed`) built with Python and Pandas, accompanied by a Business Analyst Functional Specification & Exception SLA Case Study.

## Business Problem
UAE e-commerce merchants processing payments across multiple gateways (**Checkout.com**, **Network International**) and BNPL providers (**Tabby**, **Tamara**) into local corporate bank accounts (**Emirates NBD**) face daily reconciliation bottlenecks. Manual spreadsheet matching delays month-end close and misses silent revenue leaks caused by unrecorded refunds, webhook retries, missing settlement batches, and unverified MDR + 5% UAE VAT deductions.

## Key Results (5-Day Simulation Run)
- **Total OMS Records Audited:** 503 orders
- **Total Gross Transaction Volume:** AED 379,665.40
- **Auto-Cleared (Exact 3-Way Match):** 360 transactions (71.6%)
- **In-Transit (`T+2` Bank Clearing Cutoff):** 99 transactions (AED 69,277.00)
- **True Operational Exceptions Caught:** 44 transactions
- **Total Recoverable Revenue Leakage Identified:** **AED 16,352.31**

### Exception Breakdown
| Exception Code | Count | Variance (AED) | Root Cause & Operational Owner |
| :--- | :---: | :---: | :--- |
| `ERR_MISSING_BANK_SETTLEMENT` | 23 | AED 12,978.78 | Settled gateway batch missing from ENBD feed past T+2 SLA (Treasury) |
| `ERR_UNSYNCED_REFUND` | 6 | AED 3,300.93 | Gateway processed refund, OMS status remained `PAID` (Finance Ops / Engineering) |
| `ERR_DUPLICATE_WEBHOOK` | 3 | AED 1,028.83 | Duplicate OMS order mapped to a single gateway capture (Checkout API) |
| `ERR_MDR_FEE_OVERCHARGE` | 12 | AED 72.60 | International BIN fee (`3.40%`) applied instead of contracted `2.65%` + 5% VAT (Payment Ops) |
| `WARN_PENDING_T2_CLEARING` | 99 | AED 69,277.00 | Valid `T+2` bank clearing lag on latest capture date (Auto-Requeue) |

## Repository Structure
- `Payment_Reconciliation_Case_Study.pdf` — 3-page Business Analyst specification, data flow, and SLA matrix
- `src/generate_data.py` — Synthetic UAE multi-gateway & bank feed generator with injected edge cases
- `src/reconcile.py` — 3-way matching engine with 5% UAE VAT rate-card validation and exception routing
- `data/` — Generated input CSVs and `reconciliation_exceptions.csv` audit output

## Quick Start
```bash
python3 src/generate_data.py
python3 src/reconcile.py

