# Revenue Leakage Definitions & Assumptions (v2 — Optimized)

## Leakage Type 1: Created but Not Paid
- **Definition**: Orders in the orders table with NO matching record in the payments table
- **Root Cause**: Cart abandonment, payment gateway failure, user drop-off
- **Assumption**: The order item value represents the potential revenue lost
- **Recovery Strategy**: Payment reminder emails, cart recovery flows, gateway retry logic
- **Estimated Recovery Rate**: 25%

## Leakage Type 2: Paid but Not Delivered (Canceled/Unavailable ONLY)
- **Definition**: Orders where payment was recorded but status is `canceled` or `unavailable`
- **Excludes**: `shipped` (in-transit), `processing/invoiced/approved/created` (handled in Type 4)
- **Root Cause**: Fulfillment failures, logistics issues, stock unavailability
- **Assumption**: The payment value represents actual money collected but service not rendered
- **Recovery Strategy**: Investigate fulfillment pipeline, issue refunds or reship, fix logistics
- **Estimated Recovery Rate**: 60%
- **Note**: Previous version double-counted these orders in Type 4 — now fixed

## Leakage Type 3: Payment Value Mismatch (Underpaid Only)
- **Definition**: Orders where SUM(item price + freight) > SUM(payment_value), with tolerance > R$1.00
- **Reports**: UNDERPAID value only (not net of overpaid, which masked real losses)
- **Root Cause**: Pricing engine bugs, discount calculation errors, voucher logic issues
- **Assumption**: Only underpayment counts as revenue leakage; overpayment is a separate customer issue
- **Recovery Strategy**: Audit pricing engine, fix discount/voucher logic
- **Estimated Recovery Rate**: 40%
- **Note**: Previous version reported R$0 because overpaid (R$3,065) exceeded underpaid (R$198)

## Leakage Type 4: Funnel Drop-off (Stuck Orders Only)
- **Definition**: Orders stuck in `created`, `approved`, `invoiced`, or `processing` status
- **Excludes**: `delivered` (success), `shipped` (in-transit), `canceled`/`unavailable` (Type 2)
- **Metric**: Count and value of orders in stuck statuses
- **Root Cause**: Automation gaps, manual processing delays, system errors
- **Recovery Strategy**: Automate order processing, add retry logic, alert ops team
- **Estimated Recovery Rate**: 35%
- **Note**: Previous version included ALL non-delivered orders (overlapping with Type 2)

## Key Assumptions (Updated)
1. The Olist dataset represents real-world Brazilian e-commerce data from 2016-2018
2. **Shipped orders are NOT leakage** — they are in-transit and will likely deliver
3. **All 4 leakage types are now non-overlapping** — no double-counting
4. Payment mismatch tolerance of R$1.00 accounts for rounding
5. Recovery rates are estimates based on industry benchmarks
6. Currency is Brazilian Real (R$) — configurable to INR in config.py
7. Only underpaid mismatches count as leakage (overpaid is a separate concern)
