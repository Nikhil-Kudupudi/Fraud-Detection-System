"""S3 access for the default DuckDB connection."""
import duckdb


def enable_s3():
    """Read and write s3:// paths with the AWS credential chain (env vars, ~/.aws profile or the CI OIDC role)."""
    duckdb.sql("CREATE SECRET IF NOT EXISTS aws (TYPE s3, PROVIDER credential_chain)")
