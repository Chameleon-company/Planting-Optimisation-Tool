import geopandas as gpd
import numpy as np
import rasterio


def apply_slope_rules(
    slope_array: np.ndarray,
    rotated_grid: gpd.GeoDataFrame,
    slope_transform,
    max_slope: float,
):
    # Extract point coordinates using vectorised operations.
    xs = rotated_grid.geometry.x.to_numpy()
    ys = rotated_grid.geometry.y.to_numpy()

    rows, cols = rasterio.transform.rowcol(slope_transform, xs, ys)

    rows = np.asarray(rows, dtype=np.intp)
    cols = np.asarray(cols, dtype=np.intp)

    height, width = slope_array.shape

    # Identify points within the raster bounds.
    in_bounds = (rows >= 0) & (rows < height) & (cols >= 0) & (cols < width)

    valid_indices = np.flatnonzero(in_bounds)

    # Read slope values only for valid raster locations.
    valid_slopes = slope_array[
        rows[valid_indices],
        cols[valid_indices],
    ].astype(float)

    # Preserve the original inclusive slope threshold.
    slope_mask = valid_slopes <= max_slope

    kept_indices = valid_indices[slope_mask]
    kept_slopes = valid_slopes[slope_mask].tolist()

    adjusted_points = rotated_grid.iloc[kept_indices].copy()

    adjusted_points = gpd.GeoDataFrame(
        adjusted_points,
        geometry=rotated_grid.geometry.name,
        crs=rotated_grid.crs,
    )

    return adjusted_points, kept_slopes
