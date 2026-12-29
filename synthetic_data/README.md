# Synthetic farm data

Made-up farms for local setup, tests and CI. Nothing here comes from real farm or farmer records.

| File | Contents |
|---|---|
| `farm_master_20261224.csv` | 300 farms: ID, name and environmental values |
| `farm_boundaries_master_20261224.csv` | A boundary for each farm, except the two that test a missing boundary |

`just populate` (in `backend/`) loads these files, and the data science app reads the farm file.

## How it is made

[`scripts/generate_synthetic_farms.py`](../scripts/generate_synthetic_farms.py) creates both files. It never reads real data, and gives the same result every time. Don't edit the CSV files by hand: change the script, then run this from the repository root:

```bash
python3 scripts/generate_synthetic_farms.py
```

The date in the file names is set in the script (`DATA_DATE`): when the data changes, update it there, in `backend/src/scripts/farm_data.py` and in `datascience/src/app/repository.py`. A test checks that the files match the script. Changes in this folder need a review from a code owner (see `.github/CODEOWNERS`).

- Farms are placed at random inside broad areas of Timor-Leste, chosen only because they are on land.
- IDs start at 900001.
- Environmental values are random within realistic ranges and the limits the API accepts. They are not measurements of the place shown on the map, so the slope and elevation stored for a farm can differ from the terrain data used for its planting capacity.

## Farms for testing

Search for these by name. Their database IDs change each time the data is loaded.

- **Test Farm A to G:** the farms in the [MVP acceptance tests](../docs/mvp-acceptance-tests.md). Farmers, VPAs, crops and Officer links are not included yet, so set those up separately.
- **Edge Case:** very small, very large, steep, flat, coastal, riparian, no boundary, and values at the lowest and highest limits.

Every farm has all its environmental values, because the database doesn't allow blanks. Missing data is covered by the farms with no boundary.

## Using other data

Set `FARM_DATA_DIR` to a folder with files of the same names and columns (`name` is optional) to load those instead. This is only for private environments: real farm data must never be added to this repository.
