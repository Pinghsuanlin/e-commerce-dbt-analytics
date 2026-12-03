"""Load the Olist CSVs into BigQuery, the cloud version of load_raw.py.

Same contract as the DuckDB loader: every column lands as STRING, typing happens
once in dbt staging, and every row gets a _loaded_at timestamp.

Two hops, a common warehouse pattern:
  1. landing.<table>  CSV file loaded as-is (a BigQuery load job: free, no query cost)
  2. raw.<table>      landing + _loaded_at, rebuilt with one CREATE OR REPLACE query

Usage:
    python scripts/load_raw_bigquery.py --data-dir data/raw --project $GCP_PROJECT
    python scripts/load_raw_bigquery.py --data-dir data/raw --project x --dry-run   # print schemas only
Auth: GOOGLE_APPLICATION_CREDENTIALS must point at a service-account key file.
"""

from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

# Same table list as the DuckDB loader, so dbt sources don't change.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from load_raw import TABLES  # noqa: E402


def header(path: Path) -> list[str]:
    """Column names from the first CSV line, with byte-order marks and spaces removed."""
    with path.open(encoding="utf-8-sig", newline="") as f:
        return [name.replace("", "").strip() for name in next(csv.reader(f))]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--data-dir", default="data/raw")
    parser.add_argument("--project", required=True)
    parser.add_argument("--location", default="EU")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    data_dir = Path(args.data_dir)

    missing = [name for name in TABLES.values() if not (data_dir / name).exists()]
    if missing:
        print(f"Missing files in {data_dir}: {missing}", file=sys.stderr)
        return 1

    if args.dry_run:
        for table, file_name in TABLES.items():
            print(f"{table}: {header(data_dir / file_name)}")
        return 0

    from google.cloud import bigquery  # installed with dbt-bigquery

    client = bigquery.Client(project=args.project, location=args.location)
    for dataset in ("landing", "raw"):
        ds = bigquery.Dataset(f"{args.project}.{dataset}")
        ds.location = args.location
        client.create_dataset(ds, exists_ok=True)

    for table, file_name in TABLES.items():
        path = data_dir / file_name
        job_config = bigquery.LoadJobConfig(
            source_format=bigquery.SourceFormat.CSV,
            skip_leading_rows=1,
            schema=[bigquery.SchemaField(name, "STRING") for name in header(path)],
            allow_quoted_newlines=True,          # review text spans several lines
            write_disposition=bigquery.WriteDisposition.WRITE_TRUNCATE,   # full refresh, idempotent
        )
        with path.open("rb") as f:
            client.load_table_from_file(f, f"{args.project}.landing.{table}", job_config=job_config).result()

        client.query(
            f"create or replace table `{args.project}.raw.{table}` as "
            f"select *, current_timestamp() as _loaded_at from `{args.project}.landing.{table}`"
        ).result()
        n_rows = client.get_table(f"{args.project}.raw.{table}").num_rows
        print(f"raw.{table:<36} {n_rows:>10,} rows")

    print(f"Loaded {len(TABLES)} tables into {args.project}.raw")
    return 0


if __name__ == "__main__":
    sys.exit(main())