import time

import geopandas as gpd
import numpy as np
import pytest
from shapely.affinity import rotate, translate
from shapely.geometry import Point, Polygon, box

from sapling_estimation.planting_points import generate_planting_points
from sapling_estimation.rotation import old_rotate_grid, rotate_grid


@pytest.fixture
def farm_polygon_45():
    """
    Creates a 1:3 rectangle (10m x 30m) rotated 45 degrees.
    """
    # Create the base unrotated rectangle (Width 10, Height 30)
    # Vertices: (0,0) -> (10,0) -> (10,30) -> (0,30)
    base_rect = Polygon([(0, 0), (10, 0), (10, 30), (0, 30), (0, 0)])

    # Rotate it 45 degrees
    # origin='center' ensures it spins in place rather than swinging around (0,0)
    rotated_rect = rotate(base_rect, 45, origin="center")

    return rotated_rect


def test_rotate_grid_basic(farm_polygon_45):
    # Use a small polygon and large spacing
    spacing_x = 4.0
    spacing_y = 4.0

    initial_grid = generate_planting_points(farm_polygon_45, "EPSG:4326", farm_polygon_45.bounds, spacing_x, spacing_y)

    final_grid, angle, _ = rotate_grid(farm_polygon_45, initial_grid, spacing_x, spacing_y)

    assert isinstance(final_grid, gpd.GeoDataFrame)
    assert 0 <= angle <= 360
    assert len(final_grid) > 0
    assert len(final_grid) >= len(initial_grid)


def test_rotation_speed(farm_polygon_45):
    spacing_x = 3.0
    spacing_y = 3.0
    planting_grid = generate_planting_points(farm_polygon_45, "EPSG:4326", farm_polygon_45.bounds, spacing_x, spacing_y)

    start = time.perf_counter()
    old_grid, _ = old_rotate_grid(farm_polygon_45, planting_grid, spacing_x)
    old_time = time.perf_counter() - start

    start = time.perf_counter()
    new_grid, _, _ = rotate_grid(farm_polygon_45, planting_grid, spacing_x, spacing_y)
    new_time = time.perf_counter() - start

    print(f"Rotation completed in {new_time:.4f} seconds.")
    print(f"Time saved: {(old_time - new_time):.4f} seconds. Speedup: {(old_time / new_time):.2f}x faster")
    assert new_time < old_time


def test_rotation_correctness(farm_polygon_45):
    spacing_x = 3.0
    spacing_y = 3.0
    planting_grid = generate_planting_points(farm_polygon_45, "EPSG:4326", farm_polygon_45.bounds, spacing_x, spacing_y)

    old_grid, old_angle = old_rotate_grid(farm_polygon_45, planting_grid, spacing_x)
    new_grid, new_angle, _ = rotate_grid(farm_polygon_45, planting_grid, spacing_x, spacing_y)

    assert len(old_grid) == len(new_grid)
    assert old_angle == new_angle


def reference_rotate_grid(polygon, crs, spacing_x, spacing_y):
    """Reference implementation using the original rotation logic."""
    xmin, ymin, xmax, ymax = polygon.bounds

    xs = np.arange(xmin, xmax, spacing_x)
    ys = np.arange(ymin, ymax, spacing_y)

    xx, yy = np.meshgrid(xs, ys)
    coords = np.column_stack([xx.ravel(), yy.ravel()])

    base_grid = gpd.GeoDataFrame(
        geometry=[Point(x, y) for x, y in coords],
        crs=crs,
    )

    center = polygon.centroid
    optimal_angle = 0
    highest_count = -1
    rotation_results = []

    for angle in range(91):
        rotated_polygon = rotate(
            polygon,
            -angle,
            origin=center,
        )

        count = int(base_grid.within(rotated_polygon).sum())
        rotation_results.append((angle, count))

        if count > highest_count:
            highest_count = count
            optimal_angle = angle

    final_grid = base_grid.copy()

    final_grid["geometry"] = final_grid.geometry.apply(
        lambda point: rotate(
            point,
            optimal_angle,
            origin=center,
        )
    )

    final_grid = final_grid[final_grid.within(polygon)]

    return final_grid, optimal_angle, rotation_results


@pytest.mark.parametrize(
    "polygon, spacing_x, spacing_y",
    [
        (box(0, 0, 20, 20), 3.0, 3.0),
        (
            rotate(box(0, 0, 15, 30), 35),
            3.0,
            3.0,
        ),
        (box(0, 0, 20, 30), 3.0, 5.0),
        (
            translate(
                rotate(box(0, 0, 15, 30), 35),
                xoff=14_000_000,
                yoff=-1_000_000,
            ),
            3.0,
            5.0,
        ),
        (
            Polygon(
                shell=[
                    (0, 0),
                    (20, 0),
                    (20, 20),
                    (0, 20),
                ],
                holes=[
                    [
                        (5, 5),
                        (15, 5),
                        (15, 15),
                        (5, 15),
                    ]
                ],
            ),
            3.0,
            3.0,
        ),
    ],
    ids=[
        "square",
        "rotated-rectangle",
        "rectangular-spacing",
        "large-projected-coordinates",
        "polygon-with-hole",
    ],
)
def test_rotation_preserves_reference_results(
    polygon,
    spacing_x,
    spacing_y,
):
    crs = "EPSG:3857"

    initial_grid = generate_planting_points(
        polygon,
        crs,
        polygon.bounds,
        spacing_x,
        spacing_y,
    )

    expected_grid, expected_angle, expected_stats = reference_rotate_grid(
        polygon,
        crs,
        spacing_x,
        spacing_y,
    )

    actual_grid, actual_angle, actual_stats = rotate_grid(
        polygon,
        initial_grid,
        spacing_x,
        spacing_y,
    )

    assert actual_angle == expected_angle
    assert actual_stats == expected_stats
    assert len(actual_stats) == 91

    assert actual_grid.index.tolist() == (expected_grid.index.tolist())

    assert actual_grid.crs == expected_grid.crs

    np.testing.assert_array_equal(
        actual_grid.geometry.x.to_numpy(),
        expected_grid.geometry.x.to_numpy(),
    )

    np.testing.assert_array_equal(
        actual_grid.geometry.y.to_numpy(),
        expected_grid.geometry.y.to_numpy(),
    )

    assert actual_grid.within(polygon).all()


def test_rotation_preserves_first_angle_on_tie():
    polygon = box(0, 0, 1, 1)
    crs = "EPSG:3857"

    initial_grid = generate_planting_points(
        polygon,
        crs,
        polygon.bounds,
        3.0,
        3.0,
    )

    final_grid, angle, stats = rotate_grid(
        polygon,
        initial_grid,
        3.0,
        3.0,
    )

    assert angle == 0
    assert final_grid.empty
    assert stats == [(angle, 0) for angle in range(91)]
