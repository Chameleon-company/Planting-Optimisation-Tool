import geopandas as gpd
import numpy as np
import shapely

# The planting points function accepts the polygon and bounds of the input farm, along with separate spacing rules (spacing_x, spacing_y in meters).
# The function first reprojects the farm polygon into to DEM CRS.
# A rectangular grid is generated based on these spacings.
# Each point is tested to ensure it falls within the farm polygon.


def generate_planting_points(
    farm_polygon,
    target_crs,
    slope_bounds: tuple,
    spacing_x: float,
    spacing_y: float,
):
    farm_poly_series = gpd.GeoSeries(
        [farm_polygon],
        crs=target_crs,
    )
    farm_poly_shp = farm_poly_series.iloc[0]

    xmin, ymin, xmax, ymax = slope_bounds

    xs = np.arange(xmin, xmax, spacing_x)
    ys = np.arange(ymin, ymax, spacing_y)

    # Preserve the original x-major point ordering.
    xx, yy = np.meshgrid(xs, ys, indexing="ij")
    x = xx.ravel()
    y = yy.ravel()

    # Strict containment excludes points on the polygon boundary.
    inside = shapely.contains_xy(farm_poly_shp, x, y)

    planting_points = shapely.points(
        x[inside],
        y[inside],
    )

    return gpd.GeoDataFrame(
        geometry=planting_points,
        crs=target_crs,
    )
