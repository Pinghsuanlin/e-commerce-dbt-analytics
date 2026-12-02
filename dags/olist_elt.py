"""Olist ELT pipeline: extract -> load -> freshness -> dbt (one Airflow task per model) -> docs.

Airflow runs this file to learn the DAG shape; the work itself happens in the tasks.
Cosmos reads the dbt project and turns every model, seed, snapshot and its tests into
Airflow tasks, so a failed model can be retried on its own.
"""

from __future__ import annotations

import os
from datetime import datetime, timedelta
from pathlib import Path

from airflow.providers.standard.operators.bash import BashOperator
from airflow.sdk import DAG
from cosmos import DbtTaskGroup, ExecutionConfig, ProfileConfig, ProjectConfig, RenderConfig
from cosmos.constants import LoadMode, TestBehavior

REPO = Path(__file__).resolve().parents[1]           # dags/ sits in the repo root
DBT_BIN = REPO / ".venv" / "bin" / "dbt"             # dbt lives in its own venv, apart from Airflow
DB_PATH = os.environ.get("OLIST_DUCKDB_PATH", str(REPO / "data" / "olist.duckdb"))
RAW_DIR = os.environ.get("OLIST_RAW_DIR", "data/sample_synthetic")   # data/raw once step 2 works

ENV = {"DBT_PROFILES_DIR": str(REPO), "OLIST_DUCKDB_PATH": DB_PATH}

with DAG(
    dag_id="olist_elt",
    schedule="@daily",
    start_date=datetime(2026, 11, 1),
    catchup=False,                     # don't backfill every day since start_date
    max_active_runs=1,                 # one active run at the same time
    max_active_tasks=1,                # DuckDB is one file with one writer: run tasks one at a time
    default_args={"retries": 1, "retry_delay": timedelta(minutes=2)},
    tags=["olist", "elt"],
) as dag:
    # task 1. run the synthetic data generator
    extract = BashOperator(
        task_id="extract",
        # Synthetic sample for practice. After step 2: bash scripts/extract_kaggle.sh data/raw
        bash_command=f"cd {REPO} && bash scripts/extract_kaggle.sh data/raw",
        env=ENV,
        append_env=True,
    )

    # task 2. load_raw.py into the warehouse file
    load = BashOperator(
        task_id="load",
        bash_command=f"cd {REPO} && .venv/bin/python scripts/load_raw.py --data-dir {RAW_DIR} --db {DB_PATH}",
        env=ENV,
        append_env=True,
    )

    # taks 3. freshness check 
    freshness = BashOperator(
        task_id="source_freshness",
        bash_command=f"cd {REPO} && {DBT_BIN} source freshness",
        env=ENV,
        append_env=True,
    )

    # task 4. Cosmos. one Airflow task per dbt model
    transform = DbtTaskGroup(
        group_id="dbt",
        project_config=ProjectConfig(REPO, install_dbt_deps=False, env_vars=ENV), # where the dbt project is
        profile_config=ProfileConfig(
            profile_name="olist_dbt_analytics",
            target_name="dev", # which connection to use
            profiles_yml_filepath=REPO / "profiles.yml",
        ),
        execution_config=ExecutionConfig(dbt_executable_path=str(DBT_BIN)), # which dbt program to run
        render_config=RenderConfig(
            load_method=LoadMode.DBT_LS,
            test_behavior=TestBehavior.AFTER_EACH,   # each model's tests run right after it
            # A test that compares two models (e.g. equal row counts) must wait for BOTH.
            # Without this, Cosmos attaches it to one parent and it can run too early.
            should_detach_multiple_parents_tests=True,
        ),
    )

    docs = BashOperator(
        task_id="dbt_docs",
        bash_command=f"cd {REPO} && {DBT_BIN} docs generate",
        env=ENV,
        append_env=True,
    )

    extract >> load >> freshness >> transform >> docs