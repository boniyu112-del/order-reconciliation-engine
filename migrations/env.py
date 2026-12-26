"""Block all migration entry points during static and Mock validation."""

raise RuntimeError("Alembic migration execution is disabled during the static and Mock GREEN stage.")
