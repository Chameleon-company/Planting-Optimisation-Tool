import gzip
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "check_confidential_data.py"
HOOK = Path(__file__).resolve().parents[2] / "frontend/.husky/pre-commit"

# Made-up rows in the same shape as real farm data, used for copy detection tests.
SAMPLE_ROWS = "external_id,ph,rainfall_mm,elevation_m,longitude,latitude\n1,6.2,1959,585,126.6757,-8.5688\n2,6.4,1960,481,126.68015,-8.56758\n3,8.2,2021,179,126.66465,-8.64226\n"


class ConfidentialDataCheckTests(unittest.TestCase):
    def setUp(self):
        temporary_directory = tempfile.TemporaryDirectory()
        self.addCleanup(temporary_directory.cleanup)
        self.repo = Path(temporary_directory.name)
        self.run_git("init", "-q")
        self.run_git("config", "user.name", "Test")
        self.run_git("config", "user.email", "test@example.com")
        data_file = self.repo / "backend/src/scripts/data/records.csv"
        data_file.parent.mkdir(parents=True)
        data_file.write_text("confidential farm contents\n", encoding="utf-8")
        notebook = self.repo / "datascience/notebooks/example.ipynb"
        notebook.parent.mkdir(parents=True)
        notebook.write_text(json.dumps({"cells": [{"cell_type": "code", "outputs": [], "execution_count": None}]}))
        self.run_git("add", ".")
        self.run_git("commit", "-qm", "initial")

    def run_git(self, *args):
        return subprocess.run(
            ["git", *args],
            cwd=self.repo,
            check=True,
            capture_output=True,
        )

    def run_check(self):
        return subprocess.run(
            [sys.executable, str(SCRIPT), "--staged"],
            cwd=self.repo,
            capture_output=True,
            text=True,
        )

    def run_ci_check(self, base):
        head = self.run_git("rev-parse", "HEAD").stdout.decode().strip()
        return subprocess.run(
            [sys.executable, str(SCRIPT), "--base", base, "--head", head],
            cwd=self.repo,
            capture_output=True,
            text=True,
        )

    def test_new_data_file_is_blocked(self):
        data_file = self.repo / "new_farm_records.csv"
        data_file.write_text("new data\n", encoding="utf-8")
        self.run_git("add", "new_farm_records.csv")

        result = self.run_check()

        self.assertEqual(result.returncode, 1)
        self.assertIn("cannot be added or modified", result.stderr)

    def test_existing_data_file_modification_is_blocked(self):
        data_file = self.repo / "backend/src/scripts/data/records.csv"
        data_file.write_text("changed farm contents\n", encoding="utf-8")
        self.run_git("add", "backend/src/scripts/data/records.csv")

        result = self.run_check()

        self.assertEqual(result.returncode, 1)
        self.assertIn("cannot be added or modified", result.stderr)

    def test_ci_diff_blocks_added_data_file(self):
        data_file = self.repo / "new_farm_records.csv"
        data_file.write_text("new data\n", encoding="utf-8")
        self.run_git("add", "new_farm_records.csv")
        self.run_git("commit", "-qm", "add dataset")
        head = self.run_git("rev-parse", "HEAD").stdout.decode().strip()
        base = self.run_git("rev-parse", "HEAD^").stdout.decode().strip()

        result = subprocess.run(
            [sys.executable, str(SCRIPT), "--base", base, "--head", head],
            cwd=self.repo,
            capture_output=True,
            text=True,
        )

        self.assertEqual(result.returncode, 1)
        self.assertIn("cannot be added or modified", result.stderr)

    def test_ci_blocks_data_added_then_deleted(self):
        base = self.run_git("rev-parse", "HEAD").stdout.decode().strip()
        (self.repo / "farm.csv").write_text("sample data\n", encoding="utf-8")
        self.run_git("add", "farm.csv")
        self.run_git("commit", "-qm", "add data")
        self.run_git("rm", "-q", "farm.csv")
        self.run_git("commit", "-qm", "remove data")

        result = self.run_ci_check(base)

        self.assertEqual(result.returncode, 1)
        self.assertIn("farm.csv", result.stderr)

    def test_ci_blocks_notebook_outputs_added_then_cleared(self):
        base = self.run_git("rev-parse", "HEAD").stdout.decode().strip()
        notebook = self.repo / "datascience/notebooks/example.ipynb"
        notebook.write_text(json.dumps({"cells": [{"outputs": [{"text": "sample"}]}]}))
        self.run_git("add", "datascience/notebooks/example.ipynb")
        self.run_git("commit", "-qm", "save outputs")
        notebook.write_text(json.dumps({"cells": [{"outputs": [], "execution_count": None}]}))
        self.run_git("add", "datascience/notebooks/example.ipynb")
        self.run_git("commit", "-qm", "clear outputs")

        result = self.run_ci_check(base)

        self.assertEqual(result.returncode, 1)
        self.assertIn("saved cell outputs", result.stderr)

    def test_ci_allows_removing_existing_data(self):
        base = self.run_git("rev-parse", "HEAD").stdout.decode().strip()
        self.run_git("rm", "-q", "backend/src/scripts/data/records.csv")
        self.run_git("commit", "-qm", "remove legacy data")

        result = self.run_ci_check(base)

        self.assertEqual(result.returncode, 0, result.stderr)

    def test_ci_allows_legacy_notebook_outputs_to_be_cleared(self):
        notebook = self.repo / "datascience/notebooks/example.ipynb"
        notebook.write_text(json.dumps({"cells": [{"outputs": [{"text": "old output"}]}]}))
        self.run_git("add", "datascience/notebooks/example.ipynb")
        self.run_git("commit", "-qm", "legacy output")
        base = self.run_git("rev-parse", "HEAD").stdout.decode().strip()
        (self.repo / "README.md").write_text("documentation\n", encoding="utf-8")
        self.run_git("add", "README.md")
        self.run_git("commit", "-qm", "unrelated change")
        notebook.write_text(json.dumps({"cells": [{"outputs": [], "execution_count": None}]}))
        self.run_git("add", "datascience/notebooks/example.ipynb")
        self.run_git("commit", "-qm", "clear output")

        result = self.run_ci_check(base)

        self.assertEqual(result.returncode, 0, result.stderr)

    def test_copy_with_unrecognized_extension_is_blocked(self):
        copy_file = self.repo / "copied_records.txt"
        copy_file.write_text("confidential farm contents\n", encoding="utf-8")
        self.run_git("add", "copied_records.txt")

        result = self.run_check()

        self.assertEqual(result.returncode, 1)
        self.assertIn("exactly matches a tracked data asset", result.stderr)

    def test_copy_of_extensionless_data_asset_is_blocked(self):
        source = self.repo / "backend/src/scripts/data/source"
        source.write_text("legacy local data\n", encoding="utf-8")
        self.run_git("add", "backend/src/scripts/data/source")
        self.run_git("commit", "-qm", "legacy asset")
        (self.repo / "copy.txt").write_text("legacy local data\n", encoding="utf-8")
        self.run_git("add", "copy.txt")

        result = self.run_check()

        self.assertEqual(result.returncode, 1)
        self.assertIn("exactly matches a tracked data asset", result.stderr)

    def commit_sample_rows(self):
        rows_file = self.repo / "backend/src/scripts/data/sample_rows.csv"
        rows_file.write_text(SAMPLE_ROWS, encoding="utf-8")
        self.run_git("add", "backend/src/scripts/data/sample_rows.csv")
        self.run_git("commit", "-qm", "sample rows")

    def test_reformatted_copy_is_blocked(self):
        self.commit_sample_rows()
        reformatted = SAMPLE_ROWS.replace(",", "\t").replace("\n", "\r\n")
        (self.repo / "notes.txt").write_text(reformatted, encoding="utf-8", newline="")
        self.run_git("add", "notes.txt")

        result = self.run_check()

        self.assertEqual(result.returncode, 1)
        self.assertIn("notes.txt: this file is a reformatted copy", result.stderr)

    def test_single_copied_row_is_blocked(self):
        self.commit_sample_rows()
        doc = self.repo / "docs/example.md"
        doc.parent.mkdir(parents=True)
        doc.write_text("Example farm:\n\n    2, 6.4, 1960, 481, 126.68015, -8.56758\n", encoding="utf-8")
        self.run_git("add", "docs/example.md")

        result = self.run_check()

        self.assertEqual(result.returncode, 1)
        self.assertIn("docs/example.md: contains 1 row(s) copied from backend/src/scripts/data/sample_rows.csv", result.stderr)

    def test_rows_copied_into_notebook_code_are_blocked(self):
        self.commit_sample_rows()
        notebook = self.repo / "datascience/notebooks/example.ipynb"
        source = ["rows = [\n", '    "1,6.2,1959,585,126.6757,-8.5688",\n', "]\n"]
        notebook.write_text(json.dumps({"cells": [{"cell_type": "code", "outputs": [], "execution_count": None, "source": source}]}))
        self.run_git("add", "datascience/notebooks/example.ipynb")

        result = self.run_check()

        self.assertEqual(result.returncode, 1)
        self.assertIn("example.ipynb: contains 1 row(s) copied", result.stderr)

    def test_rows_copied_from_compressed_data_are_blocked(self):
        archive = self.repo / "datascience/data/field_data.csv.gz"
        archive.parent.mkdir(parents=True)
        archive.write_bytes(gzip.compress(b"tree_id,height_cm,survived,plot\n101,154.5,True,plot_a\n"))
        self.run_git("add", "datascience/data/field_data.csv.gz")
        self.run_git("commit", "-qm", "compressed data")
        sample = self.repo / "backend/tests/sample.py"
        sample.parent.mkdir(parents=True)
        sample.write_text('ROW = "101, 154.5, True, plot_a"\n', encoding="utf-8")
        self.run_git("add", "backend/tests/sample.py")

        result = self.run_check()

        self.assertEqual(result.returncode, 1)
        self.assertIn("sample.py: contains 1 row(s) copied from datascience/data/field_data.csv.gz", result.stderr)

    def test_ci_blocks_copied_rows(self):
        self.commit_sample_rows()
        base = self.run_git("rev-parse", "HEAD").stdout.decode().strip()
        (self.repo / "notes.md").write_text("3, 8.2, 2021, 179, 126.66465, -8.64226\n", encoding="utf-8")
        self.run_git("add", "notes.md")
        self.run_git("commit", "-qm", "add notes")

        result = self.run_ci_check(base)

        self.assertEqual(result.returncode, 1)
        self.assertIn("notes.md: contains 1 row(s) copied", result.stderr)

    def test_code_with_numbers_is_not_mistaken_for_data(self):
        self.commit_sample_rows()
        code = self.repo / "backend/src/settings.py"
        code.parent.mkdir(parents=True, exist_ok=True)
        code.write_text("TIMEOUT_SECONDS = 30\nBOUNDS = (126.5, -8.9, 127.4, -8.1)\n", encoding="utf-8")
        self.run_git("add", "backend/src/settings.py")

        result = self.run_check()

        self.assertEqual(result.returncode, 0, result.stderr)

    def test_synthetic_data_file_is_allowed(self):
        synthetic = self.repo / "synthetic_data/farms_2026-12-20.csv"
        synthetic.parent.mkdir(parents=True)
        synthetic.write_text("external_id,ph,rainfall_mm\n9001,5.5,1234\n9002,7.1,2345\n", encoding="utf-8")
        self.run_git("add", "synthetic_data/farms_2026-12-20.csv")

        result = self.run_check()

        self.assertEqual(result.returncode, 0, result.stderr)

    def test_exact_copy_into_synthetic_folder_is_blocked(self):
        synthetic = self.repo / "synthetic_data/records.csv"
        synthetic.parent.mkdir(parents=True)
        synthetic.write_text("confidential farm contents\n", encoding="utf-8")
        self.run_git("add", "synthetic_data/records.csv")

        result = self.run_check()

        self.assertEqual(result.returncode, 1)
        self.assertIn("exactly matches a tracked data asset", result.stderr)

    def test_real_rows_in_synthetic_folder_are_blocked(self):
        self.commit_sample_rows()
        synthetic = self.repo / "synthetic_data/farms.csv"
        synthetic.parent.mkdir(parents=True)
        synthetic.write_text("external_id,ph\n9001,5.5\n2, 6.4, 1960, 481, 126.68015, -8.56758\n", encoding="utf-8")
        self.run_git("add", "synthetic_data/farms.csv")

        result = self.run_check()

        self.assertEqual(result.returncode, 1)
        self.assertIn("synthetic_data/farms.csv: contains 1 row(s) copied", result.stderr)

    def test_real_rows_in_compressed_synthetic_file_are_blocked(self):
        self.commit_sample_rows()
        synthetic = self.repo / "synthetic_data/farms.csv.gz"
        synthetic.parent.mkdir(parents=True)
        synthetic.write_bytes(gzip.compress(SAMPLE_ROWS.replace(",", ";").encode()))
        self.run_git("add", "synthetic_data/farms.csv.gz")

        result = self.run_check()

        self.assertEqual(result.returncode, 1)
        self.assertIn("synthetic_data/farms.csv.gz: this file is a reformatted copy", result.stderr)

    def test_synthetic_rows_can_be_reused_elsewhere(self):
        synthetic = self.repo / "synthetic_data/farms.csv"
        synthetic.parent.mkdir(parents=True)
        synthetic.write_text("external_id,ph,rainfall_mm\n9001,5.5,1234,126.5,-8.5\n", encoding="utf-8")
        self.run_git("add", "synthetic_data/farms.csv")
        self.run_git("commit", "-qm", "synthetic data")
        sample = self.repo / "backend/tests/sample.py"
        sample.parent.mkdir(parents=True)
        sample.write_text('ROW = "9001,5.5,1234,126.5,-8.5"\n', encoding="utf-8")
        self.run_git("add", "backend/tests/sample.py")

        result = self.run_check()

        self.assertEqual(result.returncode, 0, result.stderr)

    def test_logo_in_synthetic_folder_is_blocked(self):
        logo = self.repo / "synthetic_data/logo.png"
        logo.parent.mkdir(parents=True)
        logo.write_bytes(b"\x89PNG")
        self.run_git("add", "synthetic_data/logo.png")

        result = self.run_check()

        self.assertEqual(result.returncode, 1)
        self.assertIn("cannot be added or modified", result.stderr)

    def test_file_name_alone_does_not_block(self):
        notes = self.repo / "docs/farm_species_soil_notes.txt"
        notes.parent.mkdir(parents=True)
        notes.write_text("Notes on how farm, species and soil scores are combined.\n", encoding="utf-8")
        self.run_git("add", "docs/farm_species_soil_notes.txt")

        result = self.run_check()

        self.assertEqual(result.returncode, 0, result.stderr)

    def test_ci_allows_replacing_real_data_with_synthetic_data(self):
        base = self.run_git("rev-parse", "HEAD").stdout.decode().strip()
        self.run_git("rm", "-q", "backend/src/scripts/data/records.csv")
        synthetic = self.repo / "synthetic_data/records_2026-12-20.csv"
        synthetic.parent.mkdir(parents=True)
        synthetic.write_text("external_id,ph,rainfall_mm\n9001,5.5,1234\n", encoding="utf-8")
        self.run_git("add", "synthetic_data/records_2026-12-20.csv")
        self.run_git("commit", "-qm", "replace real data with synthetic data")

        result = self.run_ci_check(base)

        self.assertEqual(result.returncode, 0, result.stderr)

    def test_saved_notebook_output_is_blocked(self):
        notebook = self.repo / "datascience/notebooks/example.ipynb"
        notebook.write_text(
            json.dumps(
                {
                    "cells": [
                        {
                            "cell_type": "code",
                            "execution_count": 1,
                            "outputs": [{"output_type": "stream", "text": "farm data"}],
                        }
                    ]
                }
            ),
            encoding="utf-8",
        )
        self.run_git("add", "datascience/notebooks/example.ipynb")

        result = self.run_check()

        self.assertEqual(result.returncode, 1)
        self.assertIn("saved cell outputs are not allowed", result.stderr)

    def test_notebook_widget_state_is_blocked(self):
        notebook = self.repo / "datascience/notebooks/example.ipynb"
        notebook.write_text(
            json.dumps(
                {
                    "cells": [],
                    "metadata": {"widgets": {"application/vnd.jupyter.widget-state+json": {"state": {"id": {}}}}},
                }
            )
        )
        self.run_git("add", "datascience/notebooks/example.ipynb")

        result = self.run_check()

        self.assertEqual(result.returncode, 1)
        self.assertIn("widget state", result.stderr)

    def test_notebook_in_data_directory_is_blocked(self):
        notebook = self.repo / "backend/src/scripts/data/sample.ipynb"
        notebook.write_text(json.dumps({"cells": []}))
        self.run_git("add", "backend/src/scripts/data/sample.ipynb")

        result = self.run_check()

        self.assertEqual(result.returncode, 1)
        self.assertIn("cannot be added or modified", result.stderr)

    def test_hook_reports_missing_python(self):
        empty_path = self.repo / "empty-path"
        empty_path.mkdir()
        result = subprocess.run(
            ["/bin/sh", "-e", str(HOOK)],
            cwd=self.repo,
            env={"PATH": str(empty_path)},
            capture_output=True,
            text=True,
        )

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Python", result.stderr)

    def test_hook_blocks_staged_data(self):
        scripts = self.repo / "scripts"
        scripts.mkdir()
        shutil.copyfile(SCRIPT, scripts / SCRIPT.name)
        (self.repo / "farm.csv").write_text("sample data\n", encoding="utf-8")
        self.run_git("add", "farm.csv")

        result = subprocess.run(
            ["/bin/sh", "-e", str(HOOK)],
            cwd=self.repo,
            capture_output=True,
            text=True,
        )

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("farm.csv", result.stderr)

    def test_deleting_data_file_is_allowed(self):
        self.run_git("rm", "-q", "backend/src/scripts/data/records.csv")

        result = self.run_check()

        self.assertEqual(result.returncode, 0, result.stderr)

    def test_documentation_mentioning_farms_is_allowed(self):
        doc = self.repo / "docs/farm-setup-guide.md"
        doc.parent.mkdir(parents=True)
        doc.write_text("How to set up a farm\n", encoding="utf-8")
        self.run_git("add", "docs/farm-setup-guide.md")

        result = self.run_check()

        self.assertEqual(result.returncode, 0, result.stderr)

    def test_logo_is_blocked(self):
        logo = self.repo / "frontend/public/logo.png"
        logo.parent.mkdir(parents=True)
        logo.write_bytes(b"\x89PNG")
        self.run_git("add", "frontend/public/logo.png")

        result = self.run_check()

        self.assertEqual(result.returncode, 1)
        self.assertIn("cannot be added or modified", result.stderr)

    def test_clean_staged_changes_pass(self):
        result = self.run_check()

        self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == "__main__":
    unittest.main()
