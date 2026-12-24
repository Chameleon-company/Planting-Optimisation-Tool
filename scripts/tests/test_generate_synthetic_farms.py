import csv
import re
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

import generate_synthetic_farms as generator  # noqa: E402

FILES = (generator.FARM_FILE, generator.BOUNDARY_FILE)


def read(path: Path) -> list[dict]:
    with path.open(encoding="utf-8", newline="") as file:
        return list(csv.DictReader(file))


class GenerateSyntheticFarmsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.farms, cls.boundaries = generator.generate()

    def test_only_the_current_files_are_in_the_folder(self):
        # An old dated copy left behind would be loaded by nothing, but would look current.
        csv_files = {path.name for path in generator.OUTPUT_DIR.glob("*.csv")}
        self.assertEqual(csv_files, set(FILES))

    def test_committed_files_match_the_script(self):
        with tempfile.TemporaryDirectory() as folder:
            generator.main(Path(folder))
            for name in FILES:
                with self.subTest(name):
                    self.assertEqual((Path(folder) / name).read_text(encoding="utf-8"), (generator.OUTPUT_DIR / name).read_text(encoding="utf-8"))

    def test_ids_and_names_are_unique_and_new(self):
        self.assertEqual(len(self.farms), generator.FARM_COUNT)
        self.assertEqual(len({farm["name"] for farm in self.farms}), generator.FARM_COUNT)
        ids = [farm["external_id"] for farm in self.farms]
        self.assertEqual(len(set(ids)), generator.FARM_COUNT)
        self.assertGreaterEqual(min(ids), generator.FIRST_EXTERNAL_ID)

    def test_values_are_within_the_api_limits(self):
        # Same limits as backend/src/schemas/constants.py.
        limits = {"ph": (5.0, 8.5), "rainfall_mm": (500, 3000), "temperature_celsius": (15, 30), "elevation_m": (0, 2963), "area_ha": (0, 100), "slope": (0, 90), "soil_texture_id": (1, 12)}
        for farm in self.farms:
            for column, (low, high) in limits.items():
                self.assertTrue(low <= farm[column] <= high, f"{farm['name']}: {column}={farm[column]}")

    def test_edge_cases_are_included(self):
        by_name = {farm["name"]: farm for farm in self.farms}
        self.assertTrue(all(f"Test Farm {label}" in " ".join(by_name) for label in "ABCDEFG"))
        self.assertLess(min(farm["area_ha"] for farm in self.farms), 0.05)
        self.assertGreater(max(farm["area_ha"] for farm in self.farms), 90)
        self.assertGreater(max(farm["slope"] for farm in self.farms), 50)
        self.assertTrue(any(farm["coastal"] for farm in self.farms))
        self.assertTrue(any(farm["riparian"] for farm in self.farms))

        with_boundary = {row["external_id"] for row in self.boundaries}
        without = {farm["name"] for farm in self.farms if farm["external_id"] not in with_boundary}
        self.assertEqual(without, {"Test Farm B (no boundary)", "Edge Case: no boundary, steep"})

    def test_boundaries_are_closed_and_match_the_farm_area(self):
        farms = {farm["external_id"]: farm for farm in self.farms}
        for row in self.boundaries:
            farm = farms[row["external_id"]]
            points = [tuple(map(float, pair)) for pair in re.findall(r"(-?[\d.]+) (-?[\d.]+)", row["boundary"])]
            self.assertEqual(points[0], points[-1])
            lat_m, lon_m = generator.metres_per_degree(farm["latitude"])
            # Measured from the farm's centre, to avoid rounding error with large coordinates.
            metres = [((lon - farm["longitude"]) * lon_m, (lat - farm["latitude"]) * lat_m) for lon, lat in points]
            hectares = sum(x1 * y2 - x2 * y1 for (x1, y1), (x2, y2) in zip(metres, metres[1:])) / 2 / 10_000
            self.assertAlmostEqual(hectares, farm["area_ha"], delta=farm["area_ha"] * 0.01)


if __name__ == "__main__":
    unittest.main()
