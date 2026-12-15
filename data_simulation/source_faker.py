"""Simulate PaySim transactions: random generates the feature columns, the trained model decides isFraud and isFlaggedFraud.

Run from the project root:  uv run python -m data_simulation.source_faker [n_rows] [seed]
Needs models/fraud_model.joblib from notebooks/model_training.ipynb.
"""
import random
import sys
from pathlib import Path

import duckdb
import joblib
import numpy as np
import pandas as pd
from faker import Faker

from pipeline.features import clean_sql, features_sql, predict_labels

fake = Faker()
ROOT = Path(__file__).resolve().parents[1]
MODEL_PATH = ROOT / "models" / "fraud_model.joblib"
FRAUD_AMOUNT_CAP = 10_000_000  # real fraud is split into chunks of at most 10M
GRID = np.linspace(0, 1, 101)  # percentile positions of profile["amount_quantiles"]

# ┌────────────────┬─────────────┐
# │  column_name   │ column_type │
# ├────────────────┼─────────────┤
# │ step           │ BIGINT      │
# │ type           │ VARCHAR     │
# │ amount         │ DOUBLE      │
# │ nameOrig       │ VARCHAR     │
# │ oldbalanceOrg  │ DOUBLE      │
# │ newbalanceOrig │ DOUBLE      │
# │ nameDest       │ VARCHAR     │
# │ oldbalanceDest │ DOUBLE      │
# │ newbalanceDest │ DOUBLE      │
# │ isFraud        │ BIGINT      │
# │ isFlaggedFraud │ BIGINT      │
# └────────────────┴─────────────┘


def fake_transaction(profile: dict) -> dict:
    """One transaction in the raw schema. profile (saved with the model) holds the real per-type distributions:
    the model is only reliable on rows that look like its training data, so values are not drawn from uniform ranges."""
    step = fake.random_int(min=1, max=743)
    t = random.choices(list(profile["type_share"]), weights=list(profile["type_share"].values()))[0]
    type = t.upper()  # raw PaySim schema is uppercase; cleaning lowercases it again
    # min(origid) 1338, max(origid) 2147483560
    nameOrig = f"C{random.randint(1338, 2147483560)}"
    # PAYMENT goes to a merchant (M...), every other type is customer to customer (C...)
    nameDest = f"{'M' if type == 'PAYMENT' else 'C'}{random.randint(2, 2147483045)}"
    # amount from the real distribution of this type (inverse CDF over saved percentiles)
    amount = round(float(np.interp(random.random(), GRID, profile["amount_quantiles"][t])), 2)

    # max_oldbalanceOrg 59585040.37, max_oldbalanceDest 356015889.35, max_newbalanceDest 356179278.92
    if type == 'CASH_IN':
        # cash deposited: the origin gains, the cash agent (dest) pays out, so the dest must cover it
        oldbalanceDest = round(amount + random.uniform(0, max(0.0, 356015889.35 - amount)), 2)
        newbalanceDest = round(oldbalanceDest - amount, 2)
        oldbalanceOrg = round(random.uniform(0, 59585040.37), 2)
        newbalanceOrig = round(oldbalanceOrg + amount, 2)
    else:
        if random.random() < profile["drain_share"][t]:
            # account-draining payment (the fraud-shaped pattern); the model decides whether it is fraud
            oldbalanceOrg = amount = round(random.uniform(0, FRAUD_AMOUNT_CAP), 2)
            newbalanceOrig = 0.0
        elif random.random() < profile["overdraft_share"][t]:
            # PaySim: amount larger than the balance, origin floored at 0 (89% of legit CASH_OUT, 96% of TRANSFER)
            oldbalanceOrg = round(random.uniform(0, amount), 2)
            newbalanceOrig = 0.0
        else:
            oldbalanceOrg = round(amount + random.uniform(0, max(0.0, 59585040.37 - amount)), 2)
            newbalanceOrig = round(oldbalanceOrg - amount, 2)
        if type == 'TRANSFER' and newbalanceOrig == 0 and amount == oldbalanceOrg:
            # PaySim quirk: 99.4% of real TRANSFER drains never update the destination balance (0 -> 0)
            oldbalanceDest = newbalanceDest = 0.0
        else:
            # cap oldbalanceDest so newbalanceDest stays <= its max
            oldbalanceDest = round(random.uniform(0, min(356015889.35, 356179278.92 - amount)), 2)
            newbalanceDest = round(oldbalanceDest + amount, 2)
    sign = 1 if type == 'CASH_IN' else -1  # direction the origin balance moves

    assert abs((oldbalanceOrg + sign * amount) - newbalanceOrig) < 0.005 or (newbalanceOrig == 0 and amount > oldbalanceOrg)
    assert abs((oldbalanceDest - sign * amount) - newbalanceDest) < 0.005 or oldbalanceDest == newbalanceDest == 0
    assert min(oldbalanceOrg, newbalanceOrig, oldbalanceDest, newbalanceDest) >= 0
    return dict(step=step, type=type, amount=amount, nameOrig=nameOrig, oldbalanceOrg=oldbalanceOrg,
                newbalanceOrig=newbalanceOrig, nameDest=nameDest, oldbalanceDest=oldbalanceDest,
                newbalanceDest=newbalanceDest)


def simulate(n: int = 1000, seed: int | None = None) -> pd.DataFrame:
    """n rows in the raw PaySim schema; isFraud and isFlaggedFraud sampled from the saved model."""
    random.seed(seed); Faker.seed(seed)
    bundle = joblib.load(MODEL_PATH)

    raw = pd.DataFrame([fake_transaction(bundle["sim_profile"]) for _ in range(n)])
    con = duckdb.connect()
    con.register("raw", raw)
    X = con.sql(features_sql(f"({clean_sql('raw')})", with_labels=False)).df()  # same cleaning + features as training

    _, is_fraud, is_flagged, p = predict_labels(bundle, X, rng=np.random.default_rng(seed))
    raw["isFraud"], raw["isFlaggedFraud"] = is_fraud, is_flagged
    fraud_cols = [i for i, c in enumerate(bundle["model"].classes_) if bundle["category_labels"][c][0]]
    raw["fraud_probability"] = p[:, fraud_cols].sum(axis=1)
    return raw


if __name__ == "__main__":
    out = simulate(int(sys.argv[1]) if len(sys.argv) > 1 else 1000, int(sys.argv[2]) if len(sys.argv) > 2 else None)
    drains = (out.amount == out.oldbalanceOrg) & (out.amount > 0) & out.type.isin(["TRANSFER", "CASH_OUT"])
    print(out.head(5).to_string())
    print(out.groupby("type")[["isFraud", "isFlaggedFraud"]].agg(["sum", "mean"]))
    print(f"fraud among draining rows {out.isFraud[drains].mean():.2%} ({drains.sum()} rows), among the rest {out.isFraud[~drains].mean():.4%}")
