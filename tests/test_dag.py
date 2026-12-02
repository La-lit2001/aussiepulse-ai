"""The Airflow job starts the daily script and does not calculate a price."""

import importlib.util
import os
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
DAG_FILE = ROOT / "dags" / "aussiepulse_daily.py"

pytest.importorskip("airflow")


def _load_dag_module():
    spec = importlib.util.spec_from_file_location("aussiepulse_daily_dag", DAG_FILE)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_the_job_runs_at_seven_sydney_and_has_one_task(tmp_path, monkeypatch):
    monkeypatch.setenv("AIRFLOW_HOME", str(tmp_path / "airflow-home"))
    monkeypatch.setenv("AIRFLOW__CORE__LOAD_EXAMPLES", "false")
    monkeypatch.setenv("AIRFLOW__CORE__DAGS_FOLDER", str(ROOT / "dags"))

    from airflow.dag_processing.dagbag import DagBag

    bag = DagBag(dag_folder=str(ROOT / "dags"))
    assert bag.import_errors == {}
    dag = bag.dags["aussiepulse_daily"]
    assert [task.task_id for task in dag.tasks] == ["run_daily_cpi"]
    assert dag.catchup is False
    assert dag.timetable.summary == "0 7 * * *"
    assert str(dag.timetable._timezone) == "Australia/Sydney"
    assert dag.get_task("run_daily_cpi").retries == 1


def test_the_task_calls_the_daily_script_and_raises_when_it_fails(monkeypatch):
    module = _load_dag_module()
    seen = {}

    def fake_run(database_url):
        seen["database_url"] = database_url
        return {"status": "success"}

    monkeypatch.setenv("DATABASE_URL", "postgresql://example/aussiepulse")
    monkeypatch.setattr(module, "run_pipeline", fake_run)
    assert module.run_daily_cpi() == "success"
    assert seen["database_url"] == "postgresql://example/aussiepulse"

    def failed_run(_database_url):
        return {"status": "failed", "error_message": "ABS did not answer"}

    monkeypatch.setattr(module, "run_pipeline", failed_run)
    with pytest.raises(RuntimeError, match="did not answer"):
        module.run_daily_cpi()
