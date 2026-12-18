import sys
from pathlib import Path

import duckdb
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # streamlit only puts dashboard/ on the path
from utils.paths import GOLD_DIR  # noqa: E402  (S3 gold for DBT_TARGET, default dev)
from utils.s3 import enable_s3  # noqa: E402

enable_s3()


@st.cache_data(ttl=600)  # one S3 read per table per 10 minutes, not one per widget click
def read(table):
    return duckdb.sql(f"SELECT * FROM read_parquet('{GOLD_DIR}/{table}.parquet')").df()

st.set_page_config(page_title="Fraud Detection Dashboard", layout="wide")
st.title("PaySim Fraud Analytics")

tab1, tab2, tab3, tab4 = st.tabs(
    ["Executive overview", "When and how", "Control effectiveness", "Data quality"]
)

with tab1:
    st.header("Exposure and scale (Q1-Q3)")
    fraud_by_type = read("fraud_by_type")
    fraud = fraud_by_type["fraud_count"].sum()
    fv = fraud_by_type["fraud_value"].sum()
    risky = fraud_by_type[fraud_by_type["type"].isin(["TRANSFER", "CASH_OUT"])]
    c = st.columns(5)
    c[0].metric("Transactions", f"{fraud_by_type['txn_count'].sum():,}")
    c[1].metric("Fraud count", f"{fraud:,}")
    c[2].metric("Fraud rate", f"{fraud / fraud_by_type['txn_count'].sum():.3%}")
    c[3].metric("Fraud value", f"{fv / 1e9:,.1f}B")
    c[4].metric("TRANSFER + CASH_OUT exposure", f"{risky['fraud_value'].sum() / risky['txn_value'].sum():.2%}")
    st.caption("Q1-Q2: volume and fraud per type. Q3: fraud is only in TRANSFER and CASH_OUT; exposure = their fraud value / their total value.")
    st.dataframe(fraud_by_type)
    st.bar_chart(fraud_by_type.set_index("type")["fraud_value"])

with tab2:
    st.header("Daily trend (Q4)")
    st.caption("sim_day > 17 is a known simulator artifact: legit volume collapses but fraud does not.")
    kpi_daily = read("kpi_daily")
    daily_totals = kpi_daily.groupby("sim_day")[["txn_count", "fraud_count"]].sum()
    st.line_chart(daily_totals)

    st.header("Hourly risk (Q5)")
    kpi_hourly = read("kpi_hourly_risk")
    st.bar_chart(kpi_hourly.set_index("hour_of_day")["fraud_rate"])

    st.header("Amount bands (Q6)")
    st.caption("Fraud vs legit amounts by band.")
    st.dataframe(read("amount_band_profile"))

    st.header("Fraud patterns (Q7)")
    fp = read("fraud_patterns").iloc[0]
    c = st.columns(2)
    c[0].metric("Fraud that empties the victim's account", f"{fp['drains_origin_share']:.1%}")
    c[1].metric("Fraud at the 10M cap", f"{int(fp['at_cap_count']):,}")
    st.caption("Q7: share of fraud that drains the origin balance.")
    st.dataframe(read("fraud_patterns"))

with tab3:
    st.header("Rule performance (Q8-Q10)")
    rules = read("rule_performance")
    st.caption("Q8: existing flag rule. Q9: documented TRANSFER > 200k rule. Q10: candidate rules (TRANSFER/CASH_OUT + night, + amount >= 100k).")
    st.dataframe(rules.drop(columns=["total_txns"]))
    st.bar_chart(rules.set_index("rule_name")[["TP", "FP"]])

with tab4:
    st.header("Data quality scorecard (Q12-Q13)")
    dq = read("dq_scorecard").iloc[0]
    c = st.columns(6)
    c[3].metric("Bronze rows", f"{int(dq['bronze_rows']):,}")
    c[4].metric("Missing in silver", f"{int(dq['rows_missing_in_silver']):,}")
    c[5].metric("Rows flagged by any DQ check", f"{int(dq['flagged_any_count']):,}")
    c[0].metric("Zero-amount txns", f"{int(dq['zero_amount_count']):,}")
    c[1].metric("Origin balance mismatch", f"{dq['orig_balance_mismatch_share']:.1%}")
    c[2].metric("Merchant balance gaps", f"{int(dq['merchant_no_balance_count']):,}")
    st.caption("Q12: column reliability. Q13: every bronze row should reach silver; flagged rows are kept and failed a DQ check, not dropped.")
    st.dataframe(read("dq_scorecard"))
