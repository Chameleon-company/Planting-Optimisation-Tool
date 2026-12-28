# Sapling Estimation Performance Optimisation

Related issue: #593 – Fix Sapling Estimation response time.

## Overview

This optimisation improves sapling estimation response times while preserving existing calculation behaviour. Baseline profiling identified grid rotation as the primary bottleneck, accounting for approximately 78–81% of GIS processing time.

## Implementation

- Used Shapely prepared geometries and vectorised containment checks during rotation angle evaluation.
- Replaced individual point rotations with NumPy coordinate transformations.
- Vectorised planting point generation while preserving point ordering and strict polygon containment.
- Vectorised slope filtering while preserving raster bounds, slope thresholds, indices and CRS.

No new dependencies, database migrations or API contract changes were introduced.

## Benchmark Methodology

- Baseline commit: `0d2df94`.
- Environment: Windows, Intel Core i7-12700H, 8 GB RAM, Python 3.14.10.
- Synthetic farm geometries and elevation rasters.
- Isolated PostgreSQL/PostGIS and Redis containers.
- Planting spacing: 3 × 3 metres.
- Maximum slope: 15 degrees.
- DEM resolution: 5 metres.
- GIS: 2 warm-up runs and 7 measured runs.
- Backend/API: 1 warm-up run and 5 measured runs.

All timings represent median execution times. No confidential or production data was used.

## Performance Results

### GIS Calculation

| Farm size | Before (ms) | After (ms) | Reduction |
|---|---:|---:|---:|
| 100 × 100 m | 145.27 | 60.62 | 58.3% |
| 200 × 200 m | 472.12 | 64.00 | 86.4% |
| 500 × 500 m | 2,670.46 | 334.04 | 87.5% |

### API Calculation

| Farms | Before (ms) | After (ms) | Reduction |
|---|---:|---:|---:|
| 1 | 285.89 | 136.27 | 52.3% |
| 5 | 1,214.20 | 618.90 | 49.0% |
| 10 | 2,311.89 | 1,177.47 | 49.1% |
| 20 | 4,641.45 | 2,304.46 | 50.4% |

For 20 farms, backend processing time decreased from 2.90s to 0.60s without persistence and from 4.71s to 2.24s with persistence.

## Testing and Validation

- Added 17 permanent GIS regression tests.
- All 24 targeted GIS tests passed.
- All 59 targeted backend tests passed, including portfolio estimation, router, service and robustness tests.
- All 83 targeted regression tests passed after rebasing onto master (`9fc5561`).
- All 8 GIS correctness scenarios produced identical baseline and optimised SHA-256 hashes.
- All 8 backend benchmark scenarios returned identical calculation results.
- Ruff lint, formatting, Git diff and confidential data checks passed.

Regression coverage includes polygon containment, point ordering, rotation accuracy, tie-breaking, projected coordinates, empty grids and slope filtering.

Backend validation also covers farm ownership, authentication, portfolio limits, input validation, cache behaviour and partial calculation failures.

## Limitations

Benchmarks were conducted locally using synthetic workloads and in-process API requests. Production performance, network latency, browser rendering and Google Earth Engine integration were not evaluated. Map retrieval was checked for the first farm in each batch only.

The persisted 20-farm calculation remains above the aspirational one-second target. Database persistence may be investigated separately.

## Conclusion

The optimisation achieved up to 87.5% lower GIS processing time and approximately 50% lower API calculation response time while preserving tested calculation results, addressing the acceptance criterion of issue #593.