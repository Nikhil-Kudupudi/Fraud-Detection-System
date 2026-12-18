"""Simulate PaySim transactions: random generates the feature columns, the trained model decides isFraud and isFlaggedFraud.

Each generate_data() call is one batch from the "client", saved to <PAYSIM_DATA_DIR>/created_at=YYYY-MM-DD/batch_<time>.parquet.
Needs models/fraud_model.joblib from notebooks/model_training.ipynb.
"""
import os
import random
from datetime import datetime

import duckdb
import joblib
import numpy as np
import polars as pl
from faker import Faker

from pipeline.features import clean_sql, features_sql, predict_labels

fake = Faker()
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODEL_PATH = os.path.join(ROOT, "models", "fraud_model.joblib")
OUT_DIR = os.environ.get("PAYSIM_DATA_DIR", os.path.join(ROOT, "paysim_data"))  # deployments point this at their storage, e.g. s3://fraud-data-shared-bucket/source_delivery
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


def simulate(n: int = 1000, seed: int | None = None) -> pl.DataFrame:
    """n rows in the raw PaySim schema plus created_at; isFraud and isFlaggedFraud sampled from the saved model."""
    random.seed(seed); Faker.seed(seed)
    bundle = joblib.load(MODEL_PATH)

    raw = pl.DataFrame([fake_transaction(bundle["sim_profile"]) for _ in range(n)])
    con = duckdb.connect()
    con.register("raw", raw)
    X = con.sql(features_sql(f"({clean_sql('raw')})", with_labels=False)).df()  # same cleaning + features as training

    _, is_fraud, is_flagged, p = predict_labels(bundle, X, rng=np.random.default_rng(seed))
    fraud_cols = [i for i, c in enumerate(bundle["model"].classes_) if bundle["category_labels"][c][0]]
    return raw.with_columns(
        isFraud=pl.Series(is_fraud),
        isFlaggedFraud=pl.Series(is_flagged),
        fraud_probability=pl.Series(p[:, fraud_cols].sum(axis=1)),
        created_at=pl.lit(datetime.now().replace(microsecond=0)),  # when the client sent this batch
    )


def generate_data(n: int = 10_000, seed: int | None = None) -> str:
    """Simulate one batch and save it under its created_at (date) partition. Returns the file written."""
    df = simulate(n, seed)
    created_at = df["created_at"][0]
    # one file per batch: polars' partition_by names every file 00000000.parquet, so a 2nd batch that day would overwrite the 1st
    part_dir = f"{OUT_DIR.rstrip('/')}/created_at={created_at:%Y-%m-%d}"
    if not OUT_DIR.startswith("s3://"):  # S3 has no directories to create
        os.makedirs(part_dir, exist_ok=True)
    out = f"{part_dir}/batch_{created_at:%H%M%S}_{datetime.now():%f}.parquet"
    df.write_parquet(out)  # polars writes s3:// URIs directly, credentials from the AWS_* env vars
    return out


if __name__ == "__main__":
    generate_data(n=10_000)
