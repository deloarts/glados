"""The database URL Alembic runs with. A password with special characters is
percent-encoded in it, and Alembic's config takes a percent sign for the
start of a placeholder."""

import os
import subprocess
import sys
from pathlib import Path

_BACKEND = Path(__file__).resolve().parents[2]


def test_a_percent_encoded_password_survives_the_alembic_config() -> None:
    # env.py configures logging and starts a migration when it is imported,
    # so a process of its own runs it, offline: nothing is connected.
    code = """
from alembic.config import Config
from alembic.runtime.environment import EnvironmentContext
from alembic.script import ScriptDirectory

config = Config("alembic.ini")
script = ScriptDirectory.from_config(config)
with EnvironmentContext(config, script, as_sql=True, fn=lambda rev, ctx: []):
    script.run_env()
print("URL=" + config.get_main_option("sqlalchemy.url"))
"""
    url = "postgresql+psycopg://glados:p%40ss%2Fword@db.example.test:5432/glados"
    env = {**os.environ, "DATABASE__URL": url}
    result = subprocess.run(
        [sys.executable, "-c", code], cwd=_BACKEND, env=env, capture_output=True, text=True
    )

    assert result.returncode == 0, result.stderr
    assert f"URL={url}" in result.stdout
