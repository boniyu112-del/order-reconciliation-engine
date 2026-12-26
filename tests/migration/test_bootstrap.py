import unittest
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]


class MigrationBootstrapTests(unittest.TestCase):

    def test_alembic_configuration_exists(self):
        self.assertTrue(
            (PROJECT_ROOT / "alembic.ini").is_file(),
            "V1.2.0 must provide alembic.ini",
        )

    def test_migration_environment_exists(self):
        self.assertTrue(
            (PROJECT_ROOT / "migrations" / "env.py").is_file(),
            "V1.2.0 must provide migrations/env.py",
        )

    def test_initial_migration_exists(self):
        versions = PROJECT_ROOT / "migrations" / "versions"

        self.assertTrue(
            versions.is_dir()
            and any(versions.glob("*.py")),
            "V1.2.0 must provide an initial migration",
        )

    def test_single_initial_head(self):
        import ast

        versions = PROJECT_ROOT / "migrations" / "versions"
        scripts = [p for p in versions.glob("*.py") if p.name != "__init__.py"]
        self.assertEqual(len(scripts), 1, "Expected exactly one initial revision")
        # Inspect literal Alembic metadata without importing migration code.
        metadata = {}
        for node in ast.parse(scripts[0].read_bytes()).body:
            if isinstance(node, ast.AnnAssign):
                targets = [node.target]
            elif isinstance(node, ast.Assign):
                targets = node.targets
            else:
                continue
            for target in targets:
                if isinstance(target, ast.Name) and target.id in ("revision", "down_revision"):
                    self.assertNotIn(target.id, metadata)
                    self.assertIsInstance(node.value, ast.Constant)
                    metadata[target.id] = node.value.value
        self.assertEqual(metadata, {"revision": "0001_reconciliation_runs", "down_revision": None})


if __name__ == "__main__":
    unittest.main()
