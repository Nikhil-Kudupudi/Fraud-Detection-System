"""Cleaning, features, labels and prediction for the fraud model.

Shared by ml/notebooks/model_training.ipynb (training) and data_simulation/source_faker.py (simulation),
so both clean and featurise rows the same way and the simulator labels rows exactly as the model was tested.
"""
import numpy as np

# Model inputs. Never add a label (see LABELS).
NUMERIC = ["amount", "oldbalanceOrg", "newbalanceOrig", "oldbalanceDest", "newbalanceDest", "hour_of_day"]
CATEGORICAL = ["type", "amount_band"]
BOOLEAN = ["is_zero", "is_invalid", "balance_mismatch", "drains_origin", "orig_unchanged", "dest_unchanged"]
FEATURES = NUMERIC + CATEGORICAL + BOOLEAN

LABELS = ["isFraud", "isFlaggedFraud", "actual_category"]
TARGET = "actual_category"
# category -> (isFraud, isFlaggedFraud); the model predicts the category, both columns are read off it
CATEGORY_LABELS = {
    "not_fraud": (0, 0),
    "fraud_not_flagged": (1, 0),
    "fraud_flagged": (1, 1),
    "flagged_not_fraud": (0, 1),  # never happens in PaySim, kept so the mapping is complete
}
CATEGORIES = list(CATEGORY_LABELS)

assert not set(FEATURES) & set(LABELS), "label leaked into FEATURES"


def clean_sql(source: str) -> str:
    """Step 3.2: lowercase text, amounts and balances as DOUBLE. Every other column passes through."""
    return f"""
    SELECT * REPLACE (
        lower(trim(type))           AS type,
        lower(trim(nameOrig))       AS nameOrig,
        lower(trim(nameDest))       AS nameDest,
        CAST(amount AS DOUBLE)         AS amount,
        CAST(oldbalanceOrg AS DOUBLE)  AS oldbalanceOrg,
        CAST(newbalanceOrig AS DOUBLE) AS newbalanceOrig,
        CAST(oldbalanceDest AS DOUBLE) AS oldbalanceDest,
        CAST(newbalanceDest AS DOUBLE) AS newbalanceDest
    )
    FROM {source}
    """


def features_sql(source: str, with_labels: bool = True) -> str:
    """Step 3.3: condition flags + amount range, on a cleaned relation. with_labels adds actual_category."""
    label = """,
        CASE
            WHEN isFraud = 1 AND isFlaggedFraud = 1 THEN 'fraud_flagged'
            WHEN isFraud = 1                        THEN 'fraud_not_flagged'
            WHEN isFlaggedFraud = 1                 THEN 'flagged_not_fraud'
            ELSE 'not_fraud'
        END AS actual_category""" if with_labels else ""
    return f"""
    SELECT *,
        step % 24 AS hour_of_day,
        CASE WHEN amount < 1e3 THEN '0-1k'      WHEN amount < 1e4 THEN '1k-10k'
             WHEN amount < 1e5 THEN '10k-100k'  WHEN amount < 2e5 THEN '100k-200k'
             WHEN amount < 1e6 THEN '200k-1m'   ELSE '1m+' END AS amount_band,
        amount = 0 AS is_zero,
        amount <= 0
          OR least(oldbalanceOrg, newbalanceOrig, oldbalanceDest, newbalanceDest) < 0
          OR type NOT IN ('cash_in', 'cash_out', 'debit', 'payment', 'transfer') AS is_invalid,
        -- origin ledger does not reconcile (cash_in adds, the rest subtract);
        -- PaySim floors overdrafts at 0, which is not counted as a mismatch
        abs(CASE WHEN type = 'cash_in' THEN oldbalanceOrg + amount ELSE oldbalanceOrg - amount END - newbalanceOrig) > 0.01
          AND NOT (type <> 'cash_in' AND amount > oldbalanceOrg AND newbalanceOrig = 0) AS balance_mismatch,
        amount > 0 AND amount = oldbalanceOrg AS drains_origin,          -- 98% of fraud, 0% of legit
        oldbalanceOrg > 0 AND oldbalanceOrg = newbalanceOrig AS orig_unchanged,  -- money did not leave: blocked
        oldbalanceDest = newbalanceDest AS dest_unchanged{label}
    FROM {source}
    """


def predict_labels(bundle: dict, X, rng: np.random.Generator | None = None):
    """isFraud and isFlaggedFraud from a saved model bundle.

    rng=None takes the most likely category (evaluation); with rng the category is sampled (simulation),
    so simulated fraud rates match real ones instead of rounding every uncertain row to not_fraud.
    """
    model = bundle["model"]
    # trained with balanced class weights, i.e. as if all categories were equally common:
    # multiplying by the real priors gives real-world probabilities, p(c|x) ~ q(c|x) * prior(c)
    p = model.predict_proba(X[FEATURES]) * np.array([bundle["class_priors"][c] for c in model.classes_])
    p /= p.sum(axis=1, keepdims=True)
    idx = p.argmax(axis=1) if rng is None else (p.cumsum(axis=1) > rng.random((len(p), 1))).argmax(axis=1)
    category = model.classes_[idx]
    is_fraud, is_flagged = np.array([CATEGORY_LABELS[c] for c in category]).T
    return category, is_fraud, is_flagged, p
