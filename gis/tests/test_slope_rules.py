import geopandas as gpd
import numpy as np
import pytest
import rasterio
from rasterio.transform import from_origin
from shapely.geometry import Point

from sapling_estimation.slope_rules import apply_slope_rules


@pytest.fixture
def create_slope_raster():
    # Creates a 5x5 slope raster containing slope values
    data = np.array(
        [
            [20, 20, 20, 20, 20],
            [20, 5, 5, 5, 20],
            [20, 5, 5, 5, 20],
            [20, 5, 5, 5, 20],
            [20, 20, 20, 20, 20],
        ],
        dtype=np.float32,
    )

    # Defines a georeferencing transform for rasterio
    transform = from_origin(0, 5, 1, 1)  # origin_x, origin_y, pixel_width, pixel_height
    return data, transform


@pytest.fixture
def create_planting_points():
    # Creates 5 planting points for different scenarios
    points = [
        Point(2, 2),  # Inside raster, on low slope
        Point(2, 3),  # Inside raster, on low slope
        Point(3, 2),  # Inside raster, on low slope
        Point(0, 0),  # Inside raster, on high slope
        Point(10, 10),  # Outside raster
    ]

    return gpd.GeoDataFrame(geometry=points, crs="EPSG:4326")


def test_apply_slope_rules_basic(create_slope_raster, create_planting_points):
    # Create the slope raster and apply the slope rules
    slope_array, transform = create_slope_raster
    max_slope = 10
    filtered, slope_values = apply_slope_rules(slope_array, create_planting_points, transform, max_slope)

    # Slope rules check
    assert isinstance(filtered, gpd.GeoDataFrame)  # Ensure the function returns a GeoDataFrame
    assert len(filtered) == 3  # Ensure only the 3 points remains

    # Ensure the 3 remaining points are the ones inside raster and on low slope
    for p in filtered.geometry:
        r, c = rasterio.transform.rowcol(transform, p.x, p.y)
        assert slope_array[r, c] <= max_slope


def test_slope_rules_preserve_threshold_order_and_index():
    slope_array = np.array(
        [
            [0.0, 10.0, np.nan],
            [11.0, 5.0, 20.0],
        ],
        dtype=np.float32,
    )

    transform = from_origin(0, 2, 1, 1)

    grid = gpd.GeoDataFrame(
        {"label": list("ABCDEFGH")},
        geometry=[
            Point(1.5, 1.5),  # Equal to threshold
            Point(0.5, 1.5),  # Zero slope
            Point(2.5, 1.5),  # NaN
            Point(0.5, 0.5),  # Above threshold
            Point(1.5, 0.5),  # Below threshold
            Point(-0.5, 1.5),  # Outside left
            Point(3.0, 1.5),  # Outside right
            Point(0.5, 0.0),  # Outside bottom
        ],
        index=[90, 20, 70, 40, 10, 60, 30, 80],
        crs="EPSG:3857",
    )

    filtered, slopes = apply_slope_rules(
        slope_array,
        grid,
        transform,
        10.0,
    )

    assert filtered.index.tolist() == [90, 20, 10]
    assert filtered["label"].tolist() == ["A", "B", "E"]
    assert slopes == [10.0, 0.0, 5.0]
    assert all(isinstance(value, float) for value in slopes)
    assert filtered.crs == grid.crs

    assert filtered.geometry.tolist() == [
        grid.geometry.iloc[0],
        grid.geometry.iloc[1],
        grid.geometry.iloc[4],
    ]

    assert len(grid) == 8


def test_slope_rules_empty_grid():
    grid = gpd.GeoDataFrame(
        geometry=[],
        crs="EPSG:3857",
    )

    filtered, slopes = apply_slope_rules(
        np.zeros((2, 2)),
        grid,
        from_origin(0, 2, 1, 1),
        10.0,
    )

    assert isinstance(filtered, gpd.GeoDataFrame)
    assert filtered.empty
    assert filtered.crs == grid.crs
    assert slopes == []


def test_slope_rules_all_points_outside():
    grid = gpd.GeoDataFrame(
        geometry=[
            Point(-1, 1),
            Point(3, 1),
            Point(1, 3),
            Point(1, -1),
        ],
        crs="EPSG:3857",
    )

    filtered, slopes = apply_slope_rules(
        np.zeros((2, 2)),
        grid,
        from_origin(0, 2, 1, 1),
        10.0,
    )

    assert filtered.empty
    assert slopes == []


def test_slope_rules_zero_threshold():
    grid = gpd.GeoDataFrame(
        geometry=[
            Point(0.5, 0.5),
            Point(1.5, 0.5),
        ],
        crs="EPSG:3857",
    )

    filtered, slopes = apply_slope_rules(
        np.array([[0.0, 0.1]]),
        grid,
        from_origin(0, 1, 1, 1),
        0.0,
    )

    assert filtered.index.tolist() == [0]
    assert slopes == [0.0]


def test_slope_rules_custom_geometry_column():
    grid = gpd.GeoDataFrame(
        {
            "location": [
                Point(0.5, 0.5),
                Point(1.5, 0.5),
            ],
        },
        geometry="location",
        crs="EPSG:3857",
    )

    filtered, slopes = apply_slope_rules(
        np.array([[5.0, 20.0]]),
        grid,
        from_origin(0, 1, 1, 1),
        10.0,
    )

    assert filtered.geometry.name == "location"
    assert filtered.crs == grid.crs
    assert filtered.index.tolist() == [0]
    assert slopes == [5.0]
