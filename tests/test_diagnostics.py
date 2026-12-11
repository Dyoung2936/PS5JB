
import unittest

from ps5jb.diagnostics import (
    check_python,
    check_project_layout,
    check_project_configuration,
    run_diagnostics,
)


class DiagnosticsTests(unittest.TestCase):

    def test_python_version(self):
        result = check_python()
        self.assertEqual(result.status, "PASS")

    def test_project_layout(self):
        results = run_diagnostics()

        layout = next(
            item for item in results
            if item.name == "Project structure"
        )

        self.assertEqual(layout.status, "PASS")

    def test_project_configuration(self):
        results = run_diagnostics()

        config = next(
            item for item in results
            if item.name == "Project configuration"
        )

        self.assertEqual(config.status, "PASS")

    def test_diagnostics_returns_results(self):
        results = run_diagnostics()

        self.assertGreater(len(results), 0)

    def test_all_results_have_valid_status(self):
        results = run_diagnostics()

        for result in results:
            self.assertIn(
                result.status,
                ("PASS", "WARN", "FAIL", "INFO"),
            )


if __name__ == "__main__":
    unittest.main()
