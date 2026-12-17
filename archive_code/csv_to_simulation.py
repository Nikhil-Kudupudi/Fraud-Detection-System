"""Convert the real PaySim dataset.csv into the simulation parquet format.

Same output as source_faker.generate_data(): one parquet under
<PAYSIM_DATA_DIR>/year_month_day=YYYY-MM-DD/, but sourced from the real CSV
instead of the model. Adds a created_at column (the batch timestamp the sim
convention expects); here it's backdated to seed a historical batch.
"""
import os
from datetime import datetime

import polars as pl

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_DIR = os.environ.get("PAYSIM_DATA_DIR", os.path.join(ROOT, "paysim_data"))
CSV_PATH = os.path.join(OUT_DIR, "dataset.csv")
CREATED_AT = datetime(2026, 12, 2)  # backdate this batch to Dec 2nd 2026


def convert(csv_path: str = CSV_PATH, created_at: datetime = CREATED_AT) -> str:
    df = pl.read_csv(csv_path).with_columns(created_at=pl.lit(created_at))
    part_dir = os.path.join(OUT_DIR, f"year_month_day={created_at:%Y-%m-%d}")
    os.makedirs(part_dir, exist_ok=True)
    out = os.path.join(part_dir, f"batch_{created_at:%H%M%S}_{datetime.now():%f}.parquet")
    df.write_parquet(out)
    return out


if __name__ == "__main__":
    print(convert())
