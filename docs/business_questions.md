# PaySim Fraud Analytics: Business Questions

Source: `paysim_data/dataset.csv` (PaySim synthetic mobile-money log, 1/4 scale).
Everything below was checked against the full file with DuckDB, not just the sample rows.

## 1. What the data actually contains

| Fact | Value |
|---|---|
| Rows | 6,362,620 |
| Time span | steps 1–743 (1 step = 1 hour, ~31 simulated days). No real calendar dates. |
| Total value moved | 1,144 bn (local currency) |
| Fraud rows | 8,213 (0.129%), worth ~12.06 bn |
| Fraud by type | **only TRANSFER (4,097) and CASH_OUT (4,116)**. PAYMENT, CASH_IN and DEBIT have zero fraud. |
| `isFlaggedFraud` | 16 rows flagged, all of them real fraud, all TRANSFERs ≥ 353,874 |
| Duplicates | none (by step, origin, destination, amount, type) |
| Origin accounts | 6.35 M distinct, ~1.0 transactions each, so **there is no customer history** |
| Destination accounts | 2.72 M distinct. `C…` = customer, `M…` = merchant (merchants have no balances). |

**Patterns worth knowing up front**
- **Account draining:** 97.8% of fraud transactions move the *entire* origin balance.
- **Fraud is flat around the clock (~340 per hour of day), while legit traffic collapses at night.** At 03:00–05:00 a large share of all transactions is fraud (e.g. 326 of 2,007 at hour 3).
- **Legit volume drops sharply after day 17 but fraud does not.** Day 31 is 100% fraud. That's a simulator artifact, and any trend chart must say so.
- **Fraud comes in pairs:** a TRANSFER and a CASH_OUT with the same step and amount (~4.3k matching pairs). The *account IDs* don't link them (transfer destination ≠ cash-out origin).
- **Big thefts are split:** 287 fraud transactions sit exactly at the 10,000,000 cap.
- **The balance columns are unreliable:** origin balances don't reconcile (`old − amount ≠ new`) for 54–100% of rows depending on type. 16 fraud CASH_OUT rows have amount = 0.
- **Leakage warning (from the data provider):** fraud transactions were cancelled, so the balance columns are affected by the label. They're fine for *descriptive* reporting but **must not be used as features to detect fraud**.

## 2. Who asks the questions

| Persona | Cares about |
|---|---|
| Head of Fraud / Risk Ops | how much we lose, where, and when, plus alert workload |
| Compliance / Controls owner | whether the current rule (`isFlaggedFraud`) works |
| Finance / Executive | exposure as a % of volume, trend |
| Data Science | clean feature table, labels, data-quality caveats |
| Data Engineering (you) | trustworthy, documented, reproducible layers |

## 3. Question catalogue

Status key: **NOW** = answerable from this data with cleaning and aggregation only · **LATER** = answerable but needs modelling, simulation or business assumptions · **NO** = can't be answered, the data is missing.

### A. Exposure and scale
| ID | Question | Status | Gold output |
|---|---|---|---|
| Q1 | How many transactions and how much value per type? | NOW | `gold.fraud_by_type` |
| Q2 | What's the fraud count, value and rate, overall and per type? | NOW | `gold.fraud_by_type` |
| Q3 | What % of TRANSFER + CASH_OUT value is fraud (the exposure ratio)? | NOW | `gold.fraud_by_type` |
| Q4 | How do fraud count and value move per simulated day? (with the day-17 caveat) | NOW | `gold.kpi_daily` |
| Q5 | Which hours of the day carry the highest fraud *rate*? | NOW | `gold.kpi_hourly_risk` |
| Q6 | How do fraud amounts compare with legit ones (amount bands, how many at the 10M cap)? | NOW | `gold.amount_band_profile` |
| Q7 | What share of fraud empties the victim's account? | NOW | `gold.fraud_patterns` |

### B. Control effectiveness
| ID | Question | Status | Gold output |
|---|---|---|---|
| Q8 | How well does the existing flag rule work (precision, recall, value missed)? It catches 16 of 8,213. | NOW | `gold.rule_performance` |
| Q9 | What would the *documented* rule (TRANSFER > 200k) catch, and at what alert cost? It catches 2,740 fraud with 406k false alerts. | NOW | `gold.rule_performance` |
| Q10 | What do simple candidate rules (TRANSFER/CASH_OUT + night hours, + amount band) catch vs alert? | NOW | `gold.rule_performance` |
| Q11 | What's the cheapest alert threshold, given a cost per investigation and a loss per missed fraud? | LATER (needs cost assumptions) | `gold.rule_cost_curve` |

### C. Data trust
| ID | Question | Status | Gold output |
|---|---|---|---|
| Q12 | How reliable is each column (balance reconciliation, zero amounts, merchant gaps)? | NOW | `gold.dq_scorecard` |
| Q13 | Did every bronze row reach silver, and why were any flagged? | NOW | `gold.dq_scorecard` |

### D. Detection (data science)
| ID | Question | Status | Output |
|---|---|---|---|
| Q14 | Can we predict fraud at transaction time *without* the balance columns? | LATER | `gold.ml_features` + model |
| Q15 | Can we reconstruct the TRANSFER→CASH_OUT fraud pairs (by step + amount)? | LATER | `gold.fraud_pairs` |
| Q16 | How does detection quality change if we stop the model from "seeing" the post-day-17 artifact? | LATER | model evaluation |

### E. Can't be answered: data gaps (park these, tell the client)
| ID | Question | Missing data |
|---|---|---|
| X1 | Which customers are repeat victims, and what's their lifetime behaviour? | each origin account appears ~once |
| X2 | Which mule accounts receive and cash out stolen money? | destination IDs barely repeat. Transfer and cash-out accounts aren't linked. |
| X3 | Fraud by region, channel, device, customer segment, merchant category | no such columns |
| X4 | Seasonality: weekday/weekend, holidays, month-end | simulated hours only, no calendar |
| X5 | How much was recovered or charged back? | no outcome or recovery data |
| X6 | How fast do we detect fraud after it happens? | no detection timestamp |

## 4. MVP scope: the questions the first dashboard answers
**Q1–Q10, Q12, Q13.** They need only Bronze → Silver → Gold aggregation, which keeps the focus on the engineering. Section D is the next phase. Section E goes to the client as "needs more data".
