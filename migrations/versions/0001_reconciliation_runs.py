"""Initial reconciliation_runs revision metadata.

DEVELOPMENT_ONLY
NOT_RELEASED
NOT_EXECUTABLE
"""

revision = "0001_reconciliation_runs"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    raise RuntimeError("Initial migration upgrade is not enabled.")


def downgrade() -> None:
    raise RuntimeError("Initial migration downgrade is not enabled.")
