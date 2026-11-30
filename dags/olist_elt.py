with DAG(
    dag_id="olist_elt",
    schedule="@daily",
    start_date=datetime(2026, 11, 1),
    catchup=False,           # don't backfill one run per day since start_date
    max_active_runs=1,
    max_active_tasks=1,      # DuckDB is one file with one writer: run tasks one at a time
    default_args={"retries": 1, "retry_delay": timedelta(minutes=2)},
) as dag: