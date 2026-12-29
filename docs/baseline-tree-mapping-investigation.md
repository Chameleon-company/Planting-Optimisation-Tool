
# Baseline Tree Mapping Investigation

## Overview

This document investigates how existing trees can be accounted for in the planting map and sapling capacity calculation.

- Requirement: BR-02
- Task: #652
- Parent user story: US-068 (#546)
- Related tasks: #651, #653, #654
- Status: Draft - pending Project Lead approval.

The investigation covers the current implementation, its limitations, feasible approaches and a recommended scope for the MVP.

## Current implementation

### Baseline tree data

Existing trees are stored as a nullable integer (`baseline_tree_count`) in the farm model.

| Value | Meaning |
|---|---|
| `null` | Baseline count has not been recorded |
| `0` | No existing trees have been recorded as present |
| Positive integer | Recorded number of existing trees |

The current implementation allows Admin users to update the baseline count. It does not store individual tree coordinates, species or occupied areas.

### Planting capacity calculation

The GIS algorithm generates planting positions using the farm boundary, planting spacing, grid rotation and terrain slope.

The backend calculates additional planting capacity using:

```python
additional_sapling_count = max(
    aligned_count - (baseline_tree_count or 0), 0
)
```

All aligned planting positions are persisted without spatial baseline filtering. The baseline count reduces the numerical capacity but does not change the generated grid.

The current data flow is:

```text
Farm boundary, spacing and terrain data
                 |
                 v
       GIS planting estimation
                 |
                 v
          Aligned positions
                 |
                 +----> Persisted planting grid
                 |               |
                 |               v
                 |         Planting map
                 v
       Deduct baseline count
                 |
                 v
       Additional planting capacity
```

### Frontend behaviour

The calculator displays the full planting grid alongside the adjusted planting capacity.

The calculation response supports `baseline_tree_count`, but the calculator does not currently display it in its results. An unrecorded count may be omitted from the API response.

For example:

| Measurement | Count |
|---|---:|
| Aligned planting positions | 100 |
| Existing baseline trees | 30 |
| Additional planting capacity | 70 |
| Points displayed on the map | 100 |

The same limitation applies to individual and combined planting maps.

## Current limitations

- Existing tree locations and occupied areas are unavailable.
- Baseline trees do not influence grid placement or rotation.
- Displayed planting points can exceed additional planting capacity.
- Planting points may still appear when additional capacity is zero.
- Missing baseline counts are treated as zero during calculation, which may overestimate available capacity.
- Planting row lines are illustrative and do not account for occupied areas.

Existing automated tests verify that the number of persisted planting positions equals the aligned count rather than the additional capacity.

## Options considered

### Option A - Count-only approach

Keep the current calculation and planting grid.

Display the baseline count and additional planting capacity in the calculator, with a clear explanation that the map represents potential planting positions before baseline deduction.

Required data:

- Existing baseline tree count.
- Current calculation response and planting grid.

Advantages:

- Uses existing backend data.
- No anticipated database migration or GIS algorithm changes.
- Low implementation effort.
- Avoids presenting estimated tree locations as actual locations.

Limitations:

- Does not identify which planting positions are occupied.
- Does not provide spatially adjusted planting recommendations.

Estimated effort: 1-2 developer days.

### Option B - Individual tree coordinates

Store verified coordinates for existing trees and exclude planting positions that fall within agreed distances of those trees.

Required data:

- Existing tree coordinates.
- Agreed exclusion distances.
- Reliable coordinate accuracy.

Proposed changes:

- Add spatial tree storage.
- Implement spatial exclusion logic.
- Update capacity calculations and persisted planting grids.
- Display existing trees and available planting positions on the map.

Advantages:

- Represents the locations of existing trees.
- Supports more spatially accurate planting recommendations.

Limitations:

- Requires additional field data and exclusion rules.
- Increases backend, GIS and frontend complexity.
- May require changes to grid optimisation.

Estimated effort: 7-12 developer days.

### Option C - Occupied area polygons

Store polygons representing areas occupied by existing vegetation and exclude planting positions within those areas.

Required data:

- Verified occupied area polygons.
- Agreed rules for identifying excluded areas.

Proposed changes:

- Add spatial polygon storage.
- Implement spatial filtering.
- Update capacity calculations and persisted grids.
- Display occupied areas as map overlays.

Advantages:

- Represents occupied areas without requiring individual tree coordinates.
- May be suitable where existing vegetation is grouped.

Limitations:

- Does not identify individual existing trees.
- Depends on the quality of occupied area boundaries.
- Requires additional spatial data and processing.

Estimated effort: 5-9 developer days.

## Options comparison

| Criteria | A - Count-only | B - Coordinates | C - Polygons |
|---|---|---|---|
| Uses currently available data | Yes | No | No |
| Database changes | Not anticipated | Required | Required |
| GIS changes | Not anticipated | Required | Required |
| Spatial exclusion | No | Yes | Yes |
| Additional field data | No | Yes | Yes |
| Estimated effort | 1-2 days | 7-12 days | 5-9 days |
| Recommended scope | MVP | Future enhancement | Future enhancement |

Options B and C are technically feasible using the existing PostGIS infrastructure. Their implementation would require suitable spatial data, agreed exclusion rules and consistent handling of capacity calculations, grid persistence and cache invalidation.

Existing trees must not be deducted twice when spatial filtering is introduced.

The estimates are preliminary and include implementation, testing and documentation. They exclude field data collection, stakeholder approval and review waiting time.

## Requirements alignment

The approved US-079 requirements matrix (#616) defines BR-02 as:

> Each farm shows an accurate count of existing (baseline) trees.

BR-02 is a Must-have MVP requirement.

BR-03 requires additional planting capacity broken down by species, while BR-05 requires a farm boundary map and future planting capacity in the farm report.

These requirements do not explicitly require individual existing tree locations or occupied areas to be displayed.

However, the current acceptance criteria of #546 require the planting map to account for the space occupied by existing trees. This cannot be reliably achieved using the current count-only data model.

### Baseline accuracy

Tasks #653 and #654 address baseline tree identification, count accuracy and improvements.

According to the Product Owner's 15 December answers documented in PR #692, the baseline count should be within ±10% of the field count on each test farm. PR #692 is pending review at the time of this investigation.

The count-only approach does not itself improve baseline count accuracy. Accuracy assessment and improvements remain within the scope of #653 and #654.

Neither task currently guarantees the availability of individual tree coordinates or occupied area polygons.

## Recommendation

Option A (count-only) has been approved by the Project Lead as the MVP approach.

The calculator should:

- Display the recorded baseline tree count.
- Distinguish "Not recorded" from zero.
- Display additional planting capacity.
- Identify missing baseline information in aggregate results.
- Clearly label the map as potential planting positions before baseline deduction.

Planting points should not be removed arbitrarily or presented as verified unoccupied locations.

Spatial exclusion should be considered as a future enhancement once suitable spatial data and exclusion rules are available.

## Proposed acceptance criteria for #546

The following criteria reflect the approved count-only MVP direction. The formal update to the acceptance criteria in #546 is being coordinated by the team lead.

- Admin users can record and update the baseline tree count from the farm editing screen, in accordance with the agreed MVP permission model in #651.
- VPA Coordinator editing is deferred until user-to-VPA assignment (BR-22) is available.
- Baseline counts accept non-negative whole numbers, with clear validation messages for invalid values.
- Missing baseline counts are distinguished from recorded zero values.
- The calculator displays the baseline count and additional planting capacity.
- Individual and combined planting maps clearly identify displayed points as potential planting positions before baseline deduction.
- The interface explains that existing tree locations are not currently included in grid placement.

Following Project Lead approval of the count-only MVP approach, spatial exclusion is deferred to a future enhancement.

Baseline entry permissions follow the agreed Admin-only MVP permission model in #651. The existing species validation criterion still requires review.

## Proposed follow-up tasks

### MVP - Display baseline-adjusted capacity

Estimated effort: 1-2 developer days.

Proposed acceptance criteria:

- Individual calculator results display the baseline tree count and additional capacity.
- Aggregate results display recorded baseline counts and identify farms with missing baseline information.
- "Not recorded" is distinguished from zero.
- Planting maps explain that displayed points represent potential positions before baseline deduction.
- Automated tests cover missing, zero and positive baseline counts, including zero additional capacity.

### Future enhancement - Spatial baseline exclusion

Estimated effort: 5-12 developer days, depending on the selected approach.

Proposed acceptance criteria:

- Spatial data availability and quality are confirmed.
- Exclusion distances or occupied area rules are agreed.
- Verified occupied locations are excluded from available planting positions.
- Capacity calculations avoid double deduction.
- Persisted grids, map layers, cached results and reports remain consistent.
- Automated spatial and regression tests cover the selected approach.

This work should be coordinated with #653 and #654 to avoid overlapping investigation and implementation.

## Outstanding decisions

| Decision | Status |
|---|---|
| Count-only approach for the MVP | Approved by Project Lead |
| Revised acceptance criteria for #546 | Formal update pending |
| Baseline entry permissions | Admin-only for the MVP, as agreed in #651 |
| VPA Coordinator editing | Deferred until user-to-VPA assignment (BR-22) is available |
| Individual tree coordinates in TreeO2 | Availability not confirmed |
| Future spatial exclusion rules | Not yet defined |

OQ-09 identifies FRM Admins and VPA Coordinators as authorised users for baseline data entry. However, #651 confirms that baseline count editing is restricted to Admin users for the MVP. VPA Coordinator editing is deferred until user-to-VPA assignment (BR-22) is available. This reflects the agreed MVP permission model rather than an outstanding permission decision.

The species validation criterion in #546 should also be reviewed because the current baseline model stores a count rather than individual species.

## Source code references

The investigation is based on the following implementation files.

### Backend

| File | Relevant implementation |
|---|---|
| [farm.py](../backend/src/models/farm.py) | Baseline tree count storage |
| [farm schema](../backend/src/schemas/farm.py) | Baseline count validation |
| [sapling_estimation.py](../backend/src/services/sapling_estimation.py) | Capacity calculation and planting grid persistence |
| [planting_estimates.py](../backend/src/models/planting_estimates.py) | Spatial planting point storage |
| [sapling estimation router](../backend/src/routers/sapling_estimation.py) | Calculation and planting grid endpoints |
| [sapling estimation schema](../backend/src/schemas/sapling_estimation.py) | Calculation response and grid structure |

### GIS

| File | Relevant implementation |
|---|---|
| [estimate.py](../gis/sapling_estimation/estimate.py) | Planting estimation workflow |
| [rotation.py](../gis/sapling_estimation/rotation.py) | Planting grid alignment |

### Frontend

| File | Relevant implementation |
|---|---|
| [calculatorResult.tsx](../frontend/src/components/calculator/calculatorResult.tsx) | Individual and aggregate calculation results |
| [calculatorFarmLayers.tsx](../frontend/src/components/calculator/calculatorFarmLayers.tsx) | Planting point and boundary rendering |
| [calculatorFarmMap.tsx](../frontend/src/components/calculator/calculatorFarmMap.tsx) | Individual planting map |
| [useCalculator.ts](../frontend/src/hooks/useCalculator.ts) | Calculation result handling |
| [useFarmMap.ts](../frontend/src/hooks/useFarmMap.ts) | Planting grid and boundary retrieval |
| [calculatorApi.ts](../frontend/src/utils/calculatorApi.ts) | Calculation API response types |
| [calculatorGridLines.ts](../frontend/src/utils/calculatorGridLines.ts) | Illustrative planting row lines |

### Existing tests

- [test_sapling_service.py](../backend/tests/test_sapling_service.py)
- [test_sapling_router.py](../backend/tests/test_sapling_router.py)

### Related documentation

- [MVP Acceptance Test Script](mvp-acceptance-tests.md)
- [GIS Feature Summary](../gis/sapling_estimation/docs/feature_summary.md)
- [GIS Output Schema](../gis/sapling_estimation/docs/output_schema.md)

## Investigation status

This investigation was conducted through static source code review.

No application code, database records, configuration files or dependencies were modified. Existing automated tests were inspected but not executed.

All numerical examples in this document are synthetic. No real farm data or personal information is included.

The recommendation, proposed acceptance criteria and follow-up tasks remain subject to Project Lead confirmation.
