import geopandas as gpd
import numpy as np
import pytest
from shapely.geometry import MultiPolygon, Point, Polygon, box

from sapling_estimation.planting_points import generate_planting_points


@pytest.fixture
def create_farm_polygon():
    # Creates a 10x10 square polygon
    poly = box(0, 0, 10, 10)  # xmin, ymin, xmax, ymax
    return poly


def test_generate_planting_points(create_farm_polygon):
    spacing_x = 3.0  # Define X spacing
    spacing_y = 3.0  # Define Y spacing
    crs = "EPSG:4326"  # Define CRS

    # Define the bounds of the polygon (xmin, ymin, xmax, ymax)
    slope_bounds = (0, 0, 10, 10)

    # Run the planting point generator
    planting_grid = generate_planting_points(
        farm_polygon=create_farm_polygon,
        target_crs=crs,
        slope_bounds=slope_bounds,
        spacing_x=spacing_x,
        spacing_y=spacing_y,
    )

    # Planting grid checks
    assert isinstance(planting_grid, gpd.GeoDataFrame)  # Ensure the output is a GeoDataFrame
    assert len(planting_grid) > 0  # Ensure at least one planting point was generated
    assert planting_grid.within(create_farm_polygon).all()  # Ensure all points lie within the polygon

    # Expected number of grid points inside the 10x10 square with spacing 3
    # Grid coordinates: 3, 6, 9  >  3 x 3 = 9
    assert len(planting_grid) == 9


@pytest.mark.parametrize(
    "polygon",
    [
        box(0, 0, 12, 12),
        Polygon(
            [
                (0, 0),
                (12, 0),
                (12, 4),
                (4, 4),
                (4, 12),
                (0, 12),
            ]
        ),
        Polygon(
            shell=[
                (0, 0),
                (12, 0),
                (12, 12),
                (0, 12),
            ],
            holes=[
                [
                    (4, 4),
                    (8, 4),
                    (8, 8),
                    (4, 8),
                ]
            ],
        ),
        MultiPolygon(
            [
                box(0, 0, 5, 5),
                box(7, 7, 12, 12),
            ]
        ),
    ],
    ids=[
        "square",
        "concave",
        "polygon-with-hole",
        "multipolygon",
    ],
)
def test_planting_points_preserve_original_order(polygon):
    crs = "EPSG:3857"
    bounds = polygon.bounds
    spacing_x = 2.0
    spacing_y = 3.0

    xmin, ymin, xmax, ymax = bounds

    expected = [(x, y) for x in np.arange(xmin, xmax, spacing_x) for y in np.arange(ymin, ymax, spacing_y) if polygon.contains(Point(x, y))]

    result = generate_planting_points(
        polygon,
        crs,
        bounds,
        spacing_x,
        spacing_y,
    )

    actual = [(point.x, point.y) for point in result.geometry]

    assert actual == expected
    assert result.within(polygon).all()
    assert result.crs.to_epsg() == 3857
    assert result.index.tolist() == list(range(len(expected)))


def test_planting_points_exclude_polygon_boundary():
    polygon = box(0, 0, 10, 10)

    result = generate_planting_points(
        polygon,
        "EPSG:3857",
        polygon.bounds,
        5.0,
        5.0,
    )

    assert [(p.x, p.y) for p in result.geometry] == [
        (5.0, 5.0),
    ]


def test_planting_points_empty_result():
    polygon = box(0, 0, 1, 1)

    result = generate_planting_points(
        polygon,
        "EPSG:3857",
        polygon.bounds,
        3.0,
        3.0,
    )

    assert isinstance(result, gpd.GeoDataFrame)
    assert result.empty
    assert result.crs.to_epsg() == 3857
