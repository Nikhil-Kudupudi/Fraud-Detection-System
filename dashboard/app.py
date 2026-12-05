import duckdb
import streamlit as st

GOLD_DIR = "lake/gold"

def read(table):
    return duckdb.sql(f"SELECT * FROM read_parquet('{GOLD_DIR}/{table}.parquet')").df()

st.set_page_config(page_title="Fraud Detection Dashboard", layout="wide")
st.title("PaySim Fraud Analytics")

tab1, tab2, tab3, tab4 = st.tabs(
    ["Executive overview", "When and how", "Control effectiveness", "Data quality"]
)

with tab1:
    st.header("Exposure and scale (Q1-Q3)")
    fraud_by_type = read("gold_fraud_by_type")
    st.dataframe(fraud_by_type)
    st.bar_chart(fraud_by_type.set_index("type")["fraud_value"])

with tab2:
    st.header("Daily trend (Q4)")
    st.caption("sim_day > 17 is a known simulator artifact: legit volume collapses but fraud does not.")
    kpi_daily = read("gold_kpi_daily")
    daily_totals = kpi_daily.groupby("sim_day")[["txn_count", "fraud_count"]].sum()
    st.line_chart(daily_totals)

    st.header("Hourly risk (Q5)")
    kpi_hourly = read("gold_kpi_hourly_risk")
    st.bar_chart(kpi_hourly.set_index("hour_of_day")["fraud_rate"])

    st.header("Amount bands (Q6)")
    st.dataframe(read("gold_amount_band_profile"))

    st.header("Fraud patterns (Q7)")
    st.dataframe(read("gold_fraud_patterns"))

with tab3:
    st.header("Rule performance (Q8-Q10)")
    st.dataframe(read("gold_rule_performance"))

with tab4:
    st.header("Data quality scorecard (Q12-Q13)")
    st.dataframe(read("gold_dq_scorecard"))
