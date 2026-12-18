# Fraud Model: How the Training Pipeline Was Built

Notebook: `notebooks/model_training.ipynb`. Shared code: `data_simulation/features.py`. Consumer: `data_simulation/source_faker.py`.

**Goal:** learn `isFraud` and `isFlaggedFraud` from the other PaySim columns, so the simulator can generate transactions
at random and let the model decide the labels, keeping simulated fraud patterns close to the real data.

```
paysim_raw ──3.1 split──> raw_split ──3.2 clean──> clean_transactions ──3.3 features──> ml_features
                                                                                            │
data_simulation/simulation_models/fraud_model.joblib <──3.6 save── 3.5 test <── 3.4 train ──┘
                                    │
                         data_simulation/source_faker.py (step 4)
```

Run it: open the notebook and *Run All* (close the EDA notebook's kernel first; DuckDB allows one writer per file).
A full run on 6.36M rows takes about 5 minutes.

---

## Step 3.1: Train / test split (70 / 30)

- The split happens on the **raw** rows, before cleaning, so nothing learned from test rows can reach training.
- It is stratified on the `isFraud` × `isFlaggedFraud` combination, so the 16 flagged rows land in both sets (11 train, 5 test).
- Only row ids go through pandas (`train_test_split`, `random_state=42`); the rows stay in DuckDB as table `raw_split` with a `split` column.

| split | rows | fraud | flagged |
|---|---|---|---|
| train | 4,453,834 | 5,749 | 11 |
| test | 1,908,786 | 2,464 | 5 |

## Step 3.2: Cleaning

`clean_sql()` builds `clean_transactions`:

- `type`, `nameOrig`, `nameDest`: trimmed and lowercased.
- `amount` and all four balances: cast to `DOUBLE`.
- No rows are removed. Asserts check the row count is unchanged and no uppercase values remain.

## Step 3.3: Feature engineering

`features_sql()` builds `ml_features`. Raw columns pass through unchanged; these are added:

| Column | Definition | Role |
|---|---|---|
| `is_zero` | `amount = 0` | zero-amount filter flag |
| `is_invalid` | amount ≤ 0, a negative balance, or an unknown type | invalid filter flag |
| `balance_mismatch` | origin ledger does not reconcile (cash_in adds, the rest subtract), excluding PaySim's overdraft-floored-at-0 case | mismatch filter flag |
| `drains_origin` | amount equals the whole origin balance | condition (98% of fraud, 0% of legit) |
| `orig_unchanged` | origin had money and it did not move (a blocked transfer) | condition (100% of flagged rows) |
| `dest_unchanged` | destination balance did not move | condition |
| `amount_band` | 0-1k, 1k-10k, 10k-100k, 100k-200k, 200k-1m, 1m+ | amount range |
| `hour_of_day` | `step % 24` | time |
| `actual_category` | from `isFraud` × `isFlaggedFraud` (below) | **target** |

| `actual_category` | isFraud | isFlaggedFraud | rows |
|---|---|---|---|
| `not_fraud` | 0 | 0 | 6,354,407 |
| `fraud_not_flagged` | 1 | 0 | 8,197 |
| `fraud_flagged` | 1 | 1 | 16 |
| `flagged_not_fraud` | 0 | 1 | 0 (the PaySim flag never fires on legit) |

**Decision: the filters are flags, not deletions.** Dropping zero-amount rows would delete 16 frauds. This matches the
silver layer's rule: flag bad rows, keep them. The flags are model features; the notebook reports how many rows each catches.

**Leakage guard:** `isFraud`, `isFlaggedFraud` and `actual_category` are never in the feature list (asserted in code and in the notebook),
and the notebook asserts no nulls in any feature or label.

## Step 3.4: Training

Features: 6 numeric (amount, 4 balances, hour), 2 categorical (`type`, `amount_band`), 6 boolean flags.

- **Preprocessing** (`ColumnTransformer`): numeric → `log1p` → `StandardScaler`; categorical → one-hot; flags → int.
- **One model, two labels.** The model predicts `actual_category`; `isFraud` and `isFlaggedFraud` are read off it
  (`CATEGORY_LABELS`), so they can never contradict each other. A separate flag model would have only 11 positive rows.
- **Models:** `LogisticRegression` baseline and `HistGradientBoostingClassifier` (`learning_rate=0.05`, `l2_regularization=1.0`, 300 iterations).
  Without the regularisation, boosting blew up on these near-separable classes in earlier runs.
- **Imbalance:** `class_weight="balanced"`, plus the `not_fraud` majority in train downsampled to 500k rows for fit time. The test set keeps the real mix.
- **Real-world probabilities:** balanced weights train the model as if every category were equally common.
  `predict_labels()` multiplies by the real class priors (from the full train split) and renormalises.

## Step 3.5: Testing (30% held-out set)

| Label | Model | Precision | Recall | F1 | PR-AUC |
|---|---|---|---|---|---|
| `isFraud` | baseline | 1.000 | 0.974 | 0.987 | 0.998 |
| `isFraud` | **hgb** | 1.000 | 0.995 | 0.998 | 0.998 |
| `isFlaggedFraud` | baseline | 1.0 | 0.6 | 0.75 | 1.0 |
| `isFlaggedFraud` | **hgb** | 1.0 | 1.0 | 1.0 | 1.0 |

Also in the notebook: per-category report, confusion matrices, an error breakdown by flag, and a calibration table
(expected frauds from probabilities: 2,453 vs actual 2,464).

**Read these with care:**
- Accuracy is ~99.9% for any model, because 99.87% of rows are `not_fraud`. Use precision, recall, F1 and PR-AUC.
- `isFlaggedFraud` is scored on **5 test rows**.
- The scores are optimistic: PaySim cancels fraud, so the balance columns are partly caused by the label (see the EDA notebook, §6.2).

## Step 3.6: Save the models

`data_simulation/simulation_models/fraud_model.joblib` (gradient boosting, used by the simulator) and `data_simulation/simulation_models/fraud_baseline.joblib`. Each is a dict:

| Key | Contents |
|---|---|
| `model` | fitted sklearn pipeline (preprocessing + classifier) |
| `class_priors` | real category frequencies, used by `predict_labels` |
| `features`, `category_labels` | feature list and category → (isFraud, isFlaggedFraud) mapping |
| `metrics` | test metrics from step 3.5 |
| `sim_profile` | real per-type distributions for the simulator (below) |
| `random_state`, `sklearn` | for reproducing the run |

## Step 4: Using the model in the simulator

```
uv run python -m data_simulation.source_faker [n_rows] [seed]
```

1. `fake_transaction()` generates the feature columns from `sim_profile`.
2. The rows go through the same `clean_sql` → `features_sql` as training.
3. `predict_labels(..., rng=...)` **samples** a category from the model's probabilities and sets `isFraud` and `isFlaggedFraud`.
   Sampling, not the most likely category: taking the most likely one would turn every borderline row into `not_fraud` and undercount fraud.

**Why the simulator needs `sim_profile`.** The model is only trustworthy on rows that look like its training data.
With uniform random amounts, 93% of simulated TRANSFERs were over 1M and kept money in the account, which barely happens in real
data, and the model labelled 51% of them fraud. The profile, computed from the train split, fixes that:

| Profile key | Used for |
|---|---|
| `type_share` | how often each type is generated |
| `amount_quantiles` | amount per type, sampled from the real distribution (inverse CDF over percentiles) |
| `overdraft_share` | how often the amount exceeds the balance and PaySim floors the origin at 0 (89% of legit cash_out, 96% of transfer) |
| `drain_share` | how often a row empties the origin account (the fraud-shaped pattern) |

**Result (notebook part H, 100k simulated rows vs the real test set):**

| type | real fraud % | simulated fraud % |
|---|---|---|
| CASH_OUT | 0.18 | 0.11 |
| TRANSFER | 0.78 | 0.88 |
| CASH_IN, DEBIT, PAYMENT | 0 | 0 |
| **All** | **0.129** | **0.114** |

## Known limits

- Simulated `isFlaggedFraud` is always 0: the generator never produces a blocked transfer (real rate: 16 in 6.3M).
- Simulated fraud is almost only the account-draining kind; the ~2% of real fraud that does not drain the account is not generated.
- The split is stratified, not chronological, so it does not test how the model holds up on future time steps.
- Retraining changes `sim_profile` too: rerun the notebook end to end, never only the training cells.
