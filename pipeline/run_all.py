from .bronze import run_bronze_data
from .silver import run_silver_pipeline
from .gold import run_gold_pipeline

def run_all():
    print("=== Bronze: loading raw data ===")
    run_bronze_data()
    print("Bronze done.\n")

    print("=== Silver: cleaning and enriching ===")
    run_silver_pipeline()
    print("Silver done.\n")

    print("=== Gold: building business aggregates ===")
    run_gold_pipeline()
    print("Gold done.\n")

    print("Pipeline finished: bronze -> silver -> gold.")

if __name__ == "__main__":
    run_all()
