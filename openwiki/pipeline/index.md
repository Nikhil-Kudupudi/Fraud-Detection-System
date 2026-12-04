# Files

- [Bronze ingestion](bronze.md) - How pipeline/bronze.py lands the PaySim CSV unchanged into a hive-partitioned Parquet bronze layer with lineage columns, and what downstream stages inherit from that layout.
- [Gold aggregates](gold.md) - The seven gold tables built by pipeline/gold.py, their grain and business questions, the reconciliation check against silver, and the per-table Parquet export the dashboard reads.
- [Silver transactions](silver.md) - How pipeline/silver.py renames, types and enriches every bronze row into silver_transactions with time, business and data-quality flag columns, checks it, and writes it partitioned by sim_day; plus where it diverges from the backlog contract.
