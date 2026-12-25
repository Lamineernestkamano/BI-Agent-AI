"""0001_baseline : initialise Alembic sans créer de table métier."""

revision = "0001_baseline"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Aucune opération : le socle ne crée aucune table métier."""


def downgrade() -> None:
    """Aucune opération inverse nécessaire."""
