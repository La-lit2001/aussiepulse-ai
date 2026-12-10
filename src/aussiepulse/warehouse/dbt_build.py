"""Run the dbt project that rebuilds silver and gold.

The Python checks still explain the rules. The database tables are
built by the SQL in the dbt folder.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import sysconfig
from pathlib import Path
from urllib.parse import unquote, urlparse

import psycopg

ROOT = Path(__file__).resolve().parents[3]
DBT_DIR = ROOT / "dbt"


def require_file_id(database_url: str, sha256: str | None) -> int:
    """Return the bronze file to rebuild. Raise when that file is not loaded."""

    with psycopg.connect(database_url) as connection:
        if sha256 is None:
            found = connection.execute(
                """
                SELECT file_id
                FROM bronze.cpi_file
                ORDER BY ingested_at DESC, file_id DESC
                LIMIT 1
                """
            ).fetchone()
        else:
            found = connection.execute(
                "SELECT file_id FROM bronze.cpi_file WHERE sha256 = %s",
                (sha256,),
            ).fetchone()
    if found is None:
        raise ValueError("No bronze CPI file is loaded. Load the CSV before building silver.")
    return found[0]


def dbt_executable() -> str:
    """Find the dbt command installed for this Python, or on PATH.

    Windows puts the command in the Scripts folder next to Python, not beside python.exe.
    """

    found = shutil.which("dbt")
    if found:
        return found
    scripts = Path(sysconfig.get_path("scripts"))
    beside_python = Path(sys.executable).resolve().parent
    folders = (scripts, beside_python / "Scripts", beside_python, Path.home() / ".local" / "bin")
    for folder in folders:
        for name in ("dbt.exe", "dbt"):
            candidate = folder / name
            if candidate.is_file():
                return str(candidate)
    raise RuntimeError("dbt is not installed. Run: pip install -r requirements.txt")


def run_dbt(database_url: str, arguments: list[str]) -> str:
    """Run one dbt command. Raise with the dbt output when it fails."""

    parsed = urlparse(database_url)
    if parsed.hostname is None or parsed.path in ("", "/"):
        raise ValueError("DATABASE_URL must include a host and a database name.")
    environment = os.environ.copy()
    environment["AUSSIEPULSE_PGHOST"] = parsed.hostname
    environment["AUSSIEPULSE_PGPORT"] = str(parsed.port or 5432)
    environment["AUSSIEPULSE_PGUSER"] = unquote(parsed.username or "")
    environment["AUSSIEPULSE_PGPASSWORD"] = unquote(parsed.password or "")
    environment["AUSSIEPULSE_PGDATABASE"] = unquote(parsed.path.lstrip("/"))
    command = [
        dbt_executable(),
        *arguments,
        "--project-dir",
        str(DBT_DIR),
        "--profiles-dir",
        str(DBT_DIR),
        "--no-use-colors",
    ]
    completed = subprocess.run(command, env=environment, capture_output=True, text=True, check=False)
    output = (completed.stdout or "") + (completed.stderr or "")
    if completed.returncode != 0:
        raise RuntimeError(output[-4000:] or f"dbt exited with status {completed.returncode}")
    return output


def main() -> None:
    from aussiepulse.warehouse.load_bronze import read_dotenv

    read_dotenv(ROOT / ".env")
    database_url = os.environ.get("DATABASE_URL")
    if not database_url:
        raise SystemExit("Set DATABASE_URL. Copy .env.example to .env and start the database.")
    command = sys.argv[1] if len(sys.argv) > 1 else "run"
    if command not in {"run", "test"}:
        raise SystemExit("Use: python -m aussiepulse.warehouse.dbt_build run   or   test")
    print(run_dbt(database_url, [command]))


if __name__ == "__main__":
    main()
