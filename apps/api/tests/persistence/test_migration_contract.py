from alembic.config import Config
from alembic.script import ScriptDirectory

from docscope_api.infrastructure.database.schema import metadata


def test_alembic_head_is_p08_validator_required_field_schema() -> None:
    config = Config("infra/migrations/alembic.ini")
    script = ScriptDirectory.from_config(config)

    assert script.get_current_head() == "20260809_0003"


def test_alembic_history_keeps_ordered_phase_schema_changes() -> None:
    config = Config("infra/migrations/alembic.ini")
    script = ScriptDirectory.from_config(config)
    revisions = list(script.walk_revisions())

    assert [revision.revision for revision in revisions] == [
        "20260809_0003",
        "20260807_0002",
        "20260806_0001",
    ]
    assert revisions[0].down_revision == "20260807_0002"
    assert revisions[1].down_revision == "20260806_0001"


def test_metadata_can_sort_tables_with_late_foreign_keys() -> None:
    sorted_names = [table.name for table in metadata.sorted_tables]

    assert sorted_names.index("organizations") < sorted_names.index("projects")
    assert sorted_names.index("documents") < sorted_names.index("pages")
    assert sorted_names.index("artifacts") < sorted_names.index("artifact_lineage")
