from pathlib import Path

from alembic.config import Config
from alembic.script import ScriptDirectory


def test_alembic_has_one_initial_schema_migration():
    config = Config(str(Path(__file__).parents[1] / "alembic.ini"))
    revisions = ScriptDirectory.from_config(config).get_heads()

    assert len(revisions) == 1


def test_revision_identifiers_fit_alembic_version_column():
    config = Config(str(Path(__file__).parents[1] / "alembic.ini"))
    revisions = ScriptDirectory.from_config(config).walk_revisions()

    assert all(len(revision.revision) <= 32 for revision in revisions)
