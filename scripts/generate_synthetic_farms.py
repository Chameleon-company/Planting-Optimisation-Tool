"""Create made-up farms and boundaries for local setup, tests and CI (BR-36, #669).

Run from the repository root:

    python3 scripts/generate_synthetic_farms.py

It writes synthetic_data/farm_master_<date>.csv and synthetic_data/farm_boundaries_master_<date>.csv,
with the columns the import scripts expect plus a farm name. The result is the same every
time. It needs only the Python standard library.

Nothing here is based on real farm records, and the script never reads them. Farms are placed
at random inside the areas below, which were chosen only because they are on land. Environmental
values are random within broad ranges for each area, and stay within the limits the API accepts
(backend/src/schemas/constants.py).
"""

from __future__ import annotations

import csv
import math
import random
import sys
from dataclasses import dataclass, field
from pathlib import Path

SEED = 669
FARM_COUNT = 300
# Well away from the IDs used by any earlier dataset.
FIRST_EXTERNAL_ID = 900_001
OUTPUT_DIR = Path(__file__).resolve().parent.parent / "synthetic_data"
# Date of this version of the data, in the file names. Change it when the data changes.
DATA_DATE = "20261224"
FARM_FILE = f"farm_master_{DATA_DATE}.csv"
BOUNDARY_FILE = f"farm_boundaries_master_{DATA_DATE}.csv"

FARM_COLUMNS = [
    "external_id",
    "name",
    "ph",
    "rainfall_mm",
    "temperature_celsius",
    "elevation_m",
    "area_ha",
    "longitude",
    "latitude",
    "soil_texture_id",
    "coastal",
    "slope",
    "riparian",
    "nitrogen_fixing",
    "shade_tolerant",
    "bank_stabilising",
]
BOUNDARY_COLUMNS = ["external_id", "boundary"]


@dataclass(frozen=True)
class Area:
    """A box on land where farms can be placed, with rough ranges for its terrain."""

    lat: tuple[float, float]
    lon: tuple[float, float]
    elevation: tuple[float, float]
    slope: tuple[float, float]
    coastal: bool = False


WEST_LOWLANDS = Area((-8.88, -8.82), (125.12, 125.28), (50, 300), (0, 12))
WEST_HILLS = Area((-9.18, -8.92), (125.05, 125.25), (300, 900), (5, 25))
CENTRAL_HIGHLANDS = Area((-8.98, -8.72), (125.42, 125.58), (1000, 1900), (15, 40))
CENTRAL_HILLS = Area((-8.78, -8.62), (125.65, 126.05), (400, 1100), (8, 30))
SOUTH_PLAINS = Area((-8.88, -8.82), (126.05, 126.32), (50, 300), (0, 10))
EAST_HILLS = Area((-8.68, -8.52), (126.22, 126.58), (200, 700), (5, 25))
EAST_PLATEAU = Area((-8.58, -8.52), (126.65, 126.85), (300, 600), (0, 10))
SOUTH_COAST = Area((-9.127, -9.113), (125.903, 125.917), (1, 30), (0, 5), coastal=True)
SOUTH_EAST_COAST = Area((-8.967, -8.953), (126.223, 126.237), (1, 30), (0, 5), coastal=True)

# Chance of an ordinary farm being placed in each area.
AREA_WEIGHTS = [
    (WEST_LOWLANDS, 0.12),
    (WEST_HILLS, 0.16),
    (CENTRAL_HIGHLANDS, 0.12),
    (CENTRAL_HILLS, 0.18),
    (SOUTH_PLAINS, 0.12),
    (EAST_HILLS, 0.16),
    (EAST_PLATEAU, 0.08),
    (SOUTH_COAST, 0.03),
    (SOUTH_EAST_COAST, 0.03),
]


@dataclass(frozen=True)
class SpecialFarm:
    """A farm with a set purpose. Any value not in fixed is random, like an ordinary farm."""

    name: str
    area: Area
    fixed: dict = field(default_factory=dict)
    has_boundary: bool = True


# Conditions that suit many species, so the farm has recommendations and planting capacity.
MODERATE = {
    "ph": 6.5,
    "rainfall_mm": 1600,
    "temperature_celsius": 25,
    "elevation_m": 350,
    "area_ha": 2.0,
    "soil_texture_id": 4,
    "slope": 6.0,
    "riparian": False,
    "nitrogen_fixing": False,
    "shade_tolerant": False,
    "bank_stabilising": False,
}

SPECIAL_FARMS = [
    # Farms A to G in docs/mvp-acceptance-tests.md. Farmers, VPAs, crops and Officer links
    # are not in these files, so they still have to be set up for those tests.
    SpecialFarm("Test Farm A", EAST_PLATEAU, MODERATE),
    SpecialFarm("Test Farm B (no boundary)", EAST_HILLS, has_boundary=False),
    SpecialFarm("Test Farm C", EAST_PLATEAU, {**MODERATE, "area_ha": 1.5}),
    SpecialFarm("Test Farm D", SOUTH_PLAINS, {**MODERATE, "elevation_m": 120, "temperature_celsius": 26}),
    SpecialFarm("Test Farm E", CENTRAL_HILLS, {**MODERATE, "elevation_m": 600, "temperature_celsius": 23}),
    SpecialFarm("Test Farm F", WEST_LOWLANDS, {**MODERATE, "elevation_m": 150, "temperature_celsius": 26}),
    SpecialFarm("Test Farm G", EAST_HILLS, {**MODERATE, "area_ha": 3.0}),
    # Edge cases.
    SpecialFarm("Edge Case: very small", SOUTH_PLAINS, {"area_ha": 0.02}),
    SpecialFarm("Edge Case: very large", CENTRAL_HILLS, {"area_ha": 99.5}),
    SpecialFarm("Edge Case: steep", CENTRAL_HIGHLANDS, {"slope": 55.0}),
    SpecialFarm("Edge Case: flat", SOUTH_PLAINS, {"slope": 0.0}),
    SpecialFarm("Edge Case: coastal", SOUTH_COAST, {"elevation_m": 1}),
    SpecialFarm("Edge Case: riparian", SOUTH_PLAINS, {"riparian": True, "bank_stabilising": True}),
    SpecialFarm("Edge Case: coastal and riparian", SOUTH_EAST_COAST, {"riparian": True, "bank_stabilising": True}),
    SpecialFarm("Edge Case: lowest limits", SOUTH_PLAINS, {"ph": 5.0, "rainfall_mm": 500, "temperature_celsius": 15, "elevation_m": 0}),
    SpecialFarm("Edge Case: highest limits", CENTRAL_HIGHLANDS, {"ph": 8.5, "rainfall_mm": 3000, "temperature_celsius": 30, "elevation_m": 2963}),
    SpecialFarm("Edge Case: no boundary, steep", CENTRAL_HIGHLANDS, {"slope": 45.0}, has_boundary=False),
]


@dataclass(frozen=True)
class Placed:
    """Where a farm is, and the furthest its boundary reaches from there."""

    lat: float
    lon: float
    reach_m: float


def metres_per_degree(lat: float) -> tuple[float, float]:
    """Length of one degree of latitude and longitude at this latitude (WGS84)."""
    phi = math.radians(lat)
    lat_m = 111132.954 - 559.822 * math.cos(2 * phi) + 1.175 * math.cos(4 * phi)
    lon_m = 111412.84 * math.cos(phi) - 93.5 * math.cos(3 * phi) + 0.118 * math.cos(5 * phi)
    return lat_m, lon_m


def pick_area(rng: random.Random) -> Area:
    target = rng.random() * sum(weight for _, weight in AREA_WEIGHTS)
    for area, weight in AREA_WEIGHTS:
        target -= weight
        if target < 0:
            return area
    return AREA_WEIGHTS[-1][0]


def random_outline(rng: random.Random, area_ha: float) -> list[tuple[float, float]]:
    """An irregular shape with exactly this area, as (east, north) metres from the farm's centre."""
    corners = 5 + int(rng.random() * 5)
    points = []
    for i in range(corners):
        # One corner per equal slice of the circle keeps the outline from crossing itself.
        angle = 2 * math.pi * (i + rng.uniform(0.15, 0.85)) / corners
        radius = rng.uniform(0.7, 1.3)
        points.append((radius * math.cos(angle), radius * math.sin(angle)))
    doubled = sum(x1 * y2 - x2 * y1 for (x1, y1), (x2, y2) in zip(points, points[1:] + points[:1]))
    scale = math.sqrt(area_ha * 10_000 / (doubled / 2))
    return [(x * scale, y * scale) for x, y in points]


def place(rng: random.Random, area: Area, reach_m: float, placed: list[Placed]) -> Placed:
    """A random spot in the area where the farm can't overlap one already placed."""
    for _ in range(1000):
        lat = rng.uniform(*area.lat)
        lon = rng.uniform(*area.lon)
        lat_m, lon_m = metres_per_degree(lat)
        if all(math.hypot((lat - p.lat) * lat_m, (lon - p.lon) * lon_m) > reach_m + p.reach_m for p in placed):
            return Placed(lat, lon, reach_m)
    raise RuntimeError("No free spot left: lower FARM_COUNT or add another area.")


def to_wkt(outline: list[tuple[float, float]], centre: Placed) -> str:
    lat_m, lon_m = metres_per_degree(centre.lat)
    points = [f"{centre.lon + x / lon_m:.7f} {centre.lat + y / lat_m:.7f}" for x, y in outline]
    return f"MULTIPOLYGON ((({', '.join([*points, points[0]])})))"


def limit(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def random_values(rng: random.Random, area: Area) -> dict:
    elevation = round(rng.uniform(*area.elevation))
    return {
        "ph": round(5.0 + 3.5 * (rng.random() + rng.random()) / 2, 1),
        # Wetter and cooler with height.
        "rainfall_mm": round(limit(rng.uniform(900, 1800) + 0.5 * elevation, 500, 3000)),
        "temperature_celsius": round(limit(27 - 0.006 * elevation + rng.uniform(-1, 1), 15, 30)),
        "elevation_m": elevation,
        # Mostly small farms, from 0.1 to 6 hectares.
        "area_ha": round(0.1 * 60 ** rng.random(), 3),
        "soil_texture_id": 1 + int(rng.random() * 12),
        "coastal": area.coastal,
        "slope": round(rng.uniform(*area.slope), 2),
        "riparian": rng.random() < 0.12,
        "nitrogen_fixing": rng.random() < 0.3,
        "shade_tolerant": rng.random() < 0.3,
        "bank_stabilising": rng.random() < 0.15,
    }


def generate(count: int = FARM_COUNT, seed: int = SEED) -> tuple[list[dict], list[dict]]:
    """Returns the farm rows and the boundary rows."""
    rng = random.Random(seed)
    specials = SPECIAL_FARMS[:count]
    ordinary = [SpecialFarm(f"Synthetic Farm {number:03d}", pick_area(rng)) for number in range(len(specials) + 1, count + 1)]

    farms, boundaries, placed = [], [], []
    for index, spec in enumerate([*specials, *ordinary]):
        values = {**random_values(rng, spec.area), **spec.fixed}
        outline = random_outline(rng, values["area_ha"])
        centre = place(rng, spec.area, max(math.hypot(x, y) for x, y in outline), placed)
        placed.append(centre)

        external_id = FIRST_EXTERNAL_ID + index
        farms.append({"external_id": external_id, "name": spec.name, "longitude": round(centre.lon, 5), "latitude": round(centre.lat, 5), **values})
        if spec.has_boundary:
            boundaries.append({"external_id": external_id, "boundary": to_wkt(outline, centre)})
    return farms, boundaries


def write_csv(path: Path, columns: list[str], rows: list[dict]) -> None:
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=columns, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def main(output_dir: Path = OUTPUT_DIR) -> int:
    farms, boundaries = generate()
    output_dir.mkdir(parents=True, exist_ok=True)
    write_csv(output_dir / FARM_FILE, FARM_COLUMNS, farms)
    write_csv(output_dir / BOUNDARY_FILE, BOUNDARY_COLUMNS, boundaries)
    print(f"Wrote {len(farms)} farms and {len(boundaries)} boundaries to {output_dir}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
