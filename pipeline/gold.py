# T3.1 — gold.fraud_by_type (grain: type) — Q1, Q2, Q3

# T3.2 — gold.kpi_daily (grain: sim_day x type) — Q4

# T3.3 — gold.kpi_hourly_risk (grain: hour_of_day), fraud rate per hour — Q5

# T3.4 — gold.amount_band_profile (grain: amount_band x is_fraud) — Q6

# T3.5 — gold.fraud_patterns (grain: pattern — drains, cap, pair), % draining, count at cap — Q7

# T3.6 — gold.rule_performance (grain: rule_name)
# TP, FP, FN, precision, recall, alert count, fraud value caught/missed
# for isFlaggedFraud, TRANSFER>200k, and 2-3 candidate rules — Q8, Q9, Q10

# T3.7 — gold.dq_scorecard (grain: check) — Q12, Q13

# T3.8 — tests: reconcile gold totals back to silver (fraud count, total amount)
