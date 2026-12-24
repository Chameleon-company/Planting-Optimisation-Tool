import os
import subprocess
import sys

from sqlalchemy.engine import make_url

from src.config import settings

try:
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:
    pass

CONTAINER_NAME = os.getenv("CONTAINER_NAME", "pot_postgres_db")
SOURCE_DB = settings.POSTGRES_DB
TEST_DB = "pot_test_db"
POSTGRES_USER = settings.POSTGRES_USER


def run_docker_psql(command, database="postgres"):
    docker_cmd = [
        "docker",
        "exec",
        "-i",
        CONTAINER_NAME,
        "psql",
        "-U",
        POSTGRES_USER,
        "-d",
        database,
        "-c",
        command,
    ]
    return subprocess.run(docker_cmd, capture_output=True, text=True, check=True)


def pytest_environment() -> dict[str, str]:
    source_url = make_url(settings.DATABASE_URL)
    if not source_url.database or source_url.database == TEST_DB:
        raise ValueError(f"POSTGRES_DB must name a source database other than {TEST_DB}")

    test_url = source_url.set(database=TEST_DB)
    if configured_url := os.getenv("TEST_DATABASE_URL"):
        configured = make_url(configured_url)
        if configured.set(port=configured.port or 5432) != test_url:
            raise ValueError(f"TEST_DATABASE_URL must use the POSTGRES_* connection settings and target {TEST_DB}")

    return {
        **os.environ,
        "POSTGRES_DB": TEST_DB,
        "TEST_DATABASE_URL": test_url.render_as_string(hide_password=False),
        "TESTING": "true",
    }


def main():
    try:
        test_env = pytest_environment()
        print(f"--- Synchronizing Test Database: {TEST_DB} ---")

        term_sql = f"SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname = '{TEST_DB}';"
        subprocess.run(
            [
                "docker",
                "exec",
                "-i",
                CONTAINER_NAME,
                "psql",
                "-U",
                POSTGRES_USER,
                "-c",
                term_sql,
            ],
            capture_output=True,
        )

        run_docker_psql(f"DROP DATABASE IF EXISTS {TEST_DB};")
        run_docker_psql(f'CREATE DATABASE {TEST_DB} WITH TEMPLATE "{SOURCE_DB}";')
        run_docker_psql("CREATE EXTENSION IF NOT EXISTS postgis;", database=TEST_DB)
        run_docker_psql("CREATE EXTENSION IF NOT EXISTS postgis_raster;", database=TEST_DB)

        sync_sql = """
        DO $$ 
        DECLARE r RECORD; 
        BEGIN 
            FOR r IN (SELECT table_name, column_name FROM information_schema.columns 
                      WHERE column_default LIKE 'nextval%' AND table_schema = 'public') 
            LOOP 
                EXECUTE 'SELECT setval(pg_get_serial_sequence(' || quote_literal(r.table_name) || ', ' || 
                        quote_literal(r.column_name) || '), COALESCE(MAX(' || quote_ident(r.column_name) || '), 1)) FROM ' || quote_ident(r.table_name); 
            END LOOP; 
        END $$;
        """
        run_docker_psql(sync_sql, database=TEST_DB)
        print("--- Database Replicated Successfully ---")

        print("--- Launching Pytest Suite ---")

        result = subprocess.run(["uv", "run", "pytest"], env=test_env, check=False)
        sys.exit(result.returncode)

    except subprocess.CalledProcessError as e:
        print(f"\n[!] Error during DB replication:\n{e.stderr}", file=sys.stderr)
        sys.exit(1)
    except Exception as e:
        print(f"\n[!] Unexpected error: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
