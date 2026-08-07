from pathlib import Path

from alembic.config import Config
from alembic.script import ScriptDirectory


def test_alembic_configuration_loads() -> None:
    config = Config("infra/migrations/alembic.ini")
    script = ScriptDirectory.from_config(config)

    assert Path(script.versions).as_posix().endswith("infra/migrations/versions")
