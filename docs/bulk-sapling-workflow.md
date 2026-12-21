
# Bulk Sapling Portfolio Estimation Workflow

## Overview

This document describes the backend workflow for calculating sapling estimates across all farms owned by an authenticated user.

The portfolio endpoint introduced in #701 resolves farm IDs from the authenticated user's ownership records instead of requiring the client to provide farm IDs. It reuses the existing sapling estimation service and response schema.

The implementation is defined across:

- `backend/src/routers/sapling_estimation.py`
- `backend/src/schemas/sapling_estimation.py`
- `backend/src/services/farm.py`
- `backend/src/services/sapling_estimation.py`

## Scope

This document covers the backend API introduced in #701.

Frontend integration is tracked separately under US-047:

- #284: Run Portfolio Calculation button.
- #285: Loading, error and empty-state handling.
- #286: Portfolio results table.

The existing `/sapling_estimation/calculate` endpoint remains available for calculations involving explicitly selected farm IDs.

---

## Workflow Diagram

```text
Authenticated client request
          |
          v
POST /sapling_estimation/portfolio
          |
          v
Authentication and request validation
          |
          v
Resolve owned farm IDs from current_user.id
          |
          v
Check portfolio size
          |
          +-- No farms: return empty result
          |
          +-- Over limit: return HTTP 400
          |
          v
SaplingEstimationService.run_estimation()
          |
          v
Invalidate planting grid cache entries
          |
          v
Return portfolio estimation results
```

---

## 1. Portfolio Estimation Router

File:

`backend/src/routers/sapling_estimation.py`

Endpoint:

```http
POST /sapling_estimation/portfolio
```

The endpoint uses the following dependencies:

- `get_db_session`
- `require_role(Role.OFFICER)`

Officer, supervisor and administrator roles can access the endpoint.

Unlike endpoints that allow elevated roles to access other users' farms, portfolio estimation applies strict ownership filtering to all supported roles.

The authenticated user ID is obtained from:

```python
current_user.id
```

Rate limiting is applied using:

```python
@limiter.limit("10/minute", key_func=get_user_id)
```

The client does not supply farm IDs or a user ID.

---

## 2. Request Schema

File:

`backend/src/schemas/sapling_estimation.py`

Request model:

```python
PortfolioEstimationRequest
```

Example request:

```http
POST /sapling_estimation/portfolio
Authorization: Bearer <access_token>
Content-Type: application/json
```

Example request body:

```json
{
  "spacing_x": 3,
  "spacing_y": 3,
  "max_slope": 15
}
```

Request fields:

| Field | Type | Validation |
| --- | --- | --- |
| `spacing_x` | float | Finite number greater than zero |
| `spacing_y` | float | Finite number greater than zero |
| `max_slope` | float | Finite number greater than or equal to zero |

All three fields are required.

Additional request fields are forbidden. Requests containing `farm_ids`, `user_id` or other unexpected fields are rejected with HTTP 422.

---

## 3. Farm Ownership and Portfolio Limit

File:

`backend/src/services/farm.py`

The router retrieves farm IDs using:

```python
farm_ids = await farm_service.list_owned_farm_ids(
    db,
    user_id=current_user.id,
    limit=MAX_PORTFOLIO_FARMS + 1,
)
```

The ownership query:

- Selects farm IDs associated with the authenticated user.
- Applies ownership filtering regardless of the user's role.
- Orders farm IDs by ID for deterministic processing.
- Limits the number of records retrieved from the database.

The current maximum portfolio size is defined in the router:

```python
MAX_PORTFOLIO_FARMS = 20
```

One additional farm ID is retrieved to detect portfolios exceeding the limit without loading the entire portfolio.

If the user owns more than 20 farms, the endpoint returns HTTP 400:

```json
{
  "detail": "Portfolio calculation supports a maximum of 20 farms per request."
}
```

No estimation is started when the portfolio exceeds the limit. The endpoint does not silently truncate the user's portfolio.

If the user owns no farms, the endpoint returns HTTP 200:

```json
{
  "status": "success",
  "farm_count": 0,
  "results": []
}
```

The estimation service is not called for an empty portfolio.

---

## 4. Estimation Service

File:

`backend/src/services/sapling_estimation.py`

The portfolio endpoint reuses:

```python
SaplingEstimationService.run_estimation()
```

The router passes the resolved farm IDs and validated calculation parameters to the existing service:

```python
estimation_data = await service.run_estimation(
    db,
    farm_ids=farm_ids,
    spacing_x=data.spacing_x,
    spacing_y=data.spacing_y,
    max_slope=data.max_slope,
)
```

The existing service processes farms sequentially and returns individual estimation results.

Successful calculations use the existing planting estimate persistence behaviour. The portfolio endpoint does not introduce a separate GIS calculation implementation or database schema.

Individual farm failures are included in the response without preventing the remaining farms from being processed.

---

## 5. Response Schema

File:

`backend/src/schemas/sapling_estimation.py`

Response model:

```python
SaplingEstimationResponse
```

The response contains:

- `status`
- `farm_count`
- `results`

Each result contains a farm ID, a calculation status and applicable estimation fields. Failed results contain an error message.

Example response containing a successful farm and a failed farm:

```json
{
  "status": "success",
  "farm_count": 2,
  "results": [
    {
      "farm_id": 1,
      "status": "success",
      "pre_slope_count": 100,
      "aligned_count": 80,
      "optimal_angle": 10,
      "rotation_average": 5.0,
      "rotation_std_dev": 1.0
    },
    {
      "farm_id": 2,
      "status": "failed",
      "message": "Farm boundary not found"
    }
  ]
}
```

The values above are illustrative.

The response also supports existing baseline tree count and additional sapling count fields when available.

Optional fields with null values are generally omitted from the response. An explicit `optimal_angle: null` is preserved for successful zero-capacity estimates.

Clients must inspect each result's status rather than assuming that an HTTP 200 response means every farm was calculated successfully.

### HTTP Status Codes

| Status | Description |
| --- | --- |
| 200 | Estimation results, including individual farm failures |
| 200 | Empty portfolio |
| 400 | Portfolio exceeds the maximum farm limit |
| 401 | Missing or invalid authentication |
| 403 | Insufficient role permissions |
| 422 | Invalid request parameters or unexpected fields |
| 429 | Rate limit exceeded |

---

## 6. Cache Behaviour

After the estimation service returns, the router invalidates the planting grid cache entry for each processed farm:

```python
for farm_id in farm_ids:
    await cache.invalidate(f"grid:{farm_id}")
```

This prevents subsequent planting grid requests from using stale cached results.

The portfolio endpoint does not introduce a separate cache for portfolio estimation responses.

Empty and over-limit portfolios do not trigger planting grid cache invalidation.

---

## 7. Frontend Integration

The frontend should send an authenticated POST request to:

```http
POST /sapling_estimation/portfolio
```

Only the calculation parameters are required in the request body.

The frontend should:

1. Use the current authenticated user's access token.
2. Send the spacing and maximum slope parameters.
3. Prevent duplicate submissions while a calculation is in progress.
4. Handle an empty portfolio as a valid response.
5. Display an appropriate error when the portfolio exceeds the farm limit.
6. Handle authentication, validation and rate-limit errors.
7. Inspect individual farm results for partial failures.

The portfolio button and results presentation will be implemented separately under the frontend tasks associated with US-047.

---

## 8. Automated Tests

The portfolio implementation is covered by:

- `backend/tests/test_sapling_portfolio.py`
- `backend/tests/test_sapling_router.py`

The tests verify:

- Calculation requests for one or multiple owned farms.
- Strict ownership filtering for officer, supervisor and administrator roles.
- Bounded farm ID queries.
- Empty portfolio responses.
- Acceptance of portfolios at the maximum farm limit.
- Rejection of portfolios exceeding the farm limit.
- Missing and invalid authentication.
- Invalid calculation parameters and unexpected request fields.
- Planting grid cache invalidation.
- Integration with the existing estimation service.
- Partial estimation failures.

Related regression tests include:

- `backend/tests/test_sapling_service.py`
- `backend/tests/test_sapling_robustness_445.py`
- `backend/tests/test_farm_router.py`
- `backend/tests/test_farm_boundary_access_610.py`

---

## 9. Implementation Notes

- No database migration is required.
- The existing explicit farm ID calculation endpoint remains unchanged.
- The existing estimation service and response schema are reused.
- The portfolio limit is centralised in the router for future adjustment.
- The current farm limit has not been established through load testing.
- Frontend integration is outside the scope of #701.
