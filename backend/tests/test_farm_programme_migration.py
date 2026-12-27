import os
import subprocess
import sys
from pathlib import Path

import pytest
from alembic.script import ScriptDirectory
from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.pool import NullPool

BACKEND_DIR = Path(__file__).resolve().parents[1]
PROGRAMME_REVISION = "64f08cf2ae73"
PROGRAMME_TABLES = {
    "farmers",
    "municipalities",
    "administrative_posts",
    "sucos",
    "aldeias",
    "vpa_implementers",
    "vpas",
}
PROGRAMME_COLUMNS = {"programme_farm_code", "farmer_id", "aldeia_id", "vpa_id"}


def run_alembic(env, *args):
    result = subprocess.run(
        [sys.executable, "-m", "alembic", *args],
        cwd=BACKEND_DIR,
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    assert result.returncode == 0, result.stderr


async def seed_legacy_farm(connection):
    soil_id = await connection.scalar(text("INSERT INTO soil_textures (name) VALUES ('Synthetic loam') RETURNING id"))
    farm_id = await connection.scalar(
        text(
            """
            INSERT INTO farms (
                name, rainfall_mm, temperature_celsius, elevation_m, ph, soil_texture_id,
                area_ha, latitude, longitude, slope, external_id, baseline_tree_count
            ) VALUES ('Synthetic legacy farm', 1000, 25, 100, 6, :soil_id, 2.5, 1, 1, 5, 9001, 4)
            RETURNING id
            """
        ),
        {"soil_id": soil_id},
    )
    for role in ("officer", "admin"):
        user_id = await connection.scalar(
            text(
                """
                INSERT INTO users (name, email, hashed_password, role, is_approved, is_verified)
                VALUES ('Synthetic test user', :email, 'unused-test-password-hash', :role, true, true)
                RETURNING id
                """
            ),
            {"email": f"synthetic-{role}@example.test", "role": role},
        )
        await connection.execute(
            text("INSERT INTO farm_owners (farm_id, user_id) VALUES (:farm_id, :user_id)"),
            {"farm_id": farm_id, "user_id": user_id},
        )
    await connection.execute(
        text(
            """
            INSERT INTO boundary (id, external_id, boundary)
            VALUES (:farm_id, 9001, ST_GeomFromText('MULTIPOLYGON(((1 1, 2 1, 2 2, 1 1)))', 4326))
            """
        ),
        {"farm_id": farm_id},
    )
    return farm_id


async def legacy_snapshot(connection, farm_id):
    result = await connection.execute(
        text(
            """
            SELECT farms.id, farms.external_id, farms.area_ha, farms.baseline_tree_count,
                   boundary.external_id, ST_AsEWKT(boundary.boundary),
                   array_agg(farm_owners.user_id ORDER BY farm_owners.user_id)
            FROM farms
            JOIN boundary ON boundary.id = farms.id
            JOIN farm_owners ON farm_owners.farm_id = farms.id
            WHERE farms.id = :farm_id
            GROUP BY farms.id, boundary.id
            """
        ),
        {"farm_id": farm_id},
    )
    return result.one()


async def public_tables(connection):
    return set((await connection.scalars(text("SELECT tablename FROM pg_tables WHERE schemaname = 'public'"))).all())


async def test_programme_migration_round_trip_preserves_legacy_rows():
    target = os.environ.get("POT_MIGRATION_TEST_DATABASE_URL")
    if not target:
        pytest.skip("Requires an explicitly provisioned empty PostGIS migration test database")

    url = make_url(target)
    assert url.drivername == "postgresql+asyncpg"
    assert url.host in {"127.0.0.1", "localhost"}
    assert url.database and url.database.endswith("_migration_test")
    assert url.port and url.username and url.password
    assert not url.query
    env = {
        **os.environ,
        "POSTGRES_HOST": url.host,
        "POSTGRES_PORT": str(url.port),
        "POSTGRES_DB": url.database,
        "POSTGRES_USER": url.username,
        "POSTGRES_PASSWORD": url.password,
    }

    engine = create_async_engine(url, poolclass=NullPool)
    try:
        async with engine.connect() as connection:
            assert await connection.scalar(text("SELECT current_database()")) == url.database
            assert await public_tables(connection) <= {"spatial_ref_sys"}, "The migration test database must be empty"

        # Read the revision parent so rebasing #648 onto a new head also updates this test.
        script = ScriptDirectory(str(BACKEND_DIR / "alembic"))
        prior_revision = script.get_revision(PROGRAMME_REVISION).down_revision
        assert isinstance(prior_revision, str)

        run_alembic(env, "upgrade", prior_revision)
        async with engine.begin() as connection:
            farm_id = await seed_legacy_farm(connection)
            legacy = await legacy_snapshot(connection, farm_id)

        run_alembic(env, "upgrade", PROGRAMME_REVISION)
        async with engine.begin() as connection:
            assert PROGRAMME_TABLES <= await public_tables(connection)
            assert await legacy_snapshot(connection, farm_id) == legacy
            links = await connection.execute(
                text("SELECT programme_farm_code, farmer_id, aldeia_id, vpa_id FROM farms WHERE id = :farm_id"),
                {"farm_id": farm_id},
            )
            assert links.one() == (None, None, None, None)
            farmer_id = await connection.scalar(text("INSERT INTO farmers (treeo2_farmer_id) VALUES ('SYN-0001') RETURNING id"))
            await connection.execute(
                text("UPDATE farms SET farmer_id = :farmer_id, programme_farm_code = 'synthetic-source-code' WHERE id = :farm_id"),
                {"farmer_id": farmer_id, "farm_id": farm_id},
            )

        run_alembic(env, "downgrade", prior_revision)
        async with engine.connect() as connection:
            assert PROGRAMME_TABLES.isdisjoint(await public_tables(connection))
            columns = await connection.scalars(text("SELECT column_name FROM information_schema.columns WHERE table_schema = 'public' AND table_name = 'farms'"))
            assert PROGRAMME_COLUMNS.isdisjoint(columns.all())
            assert await legacy_snapshot(connection, farm_id) == legacy

        run_alembic(env, "upgrade", PROGRAMME_REVISION)
        async with engine.connect() as connection:
            assert PROGRAMME_TABLES <= await public_tables(connection)
            assert await connection.scalar(text("SELECT version_num FROM alembic_version")) == PROGRAMME_REVISION
            assert await connection.scalar(text("SELECT count(*) FROM farmers")) == 0
            links = await connection.execute(
                text("SELECT programme_farm_code, farmer_id, aldeia_id, vpa_id FROM farms WHERE id = :farm_id"),
                {"farm_id": farm_id},
            )
            assert links.one() == (None, None, None, None)
            assert await legacy_snapshot(connection, farm_id) == legacy
    finally:
        await engine.dispose()
