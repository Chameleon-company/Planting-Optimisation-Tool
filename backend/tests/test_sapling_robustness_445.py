"""Regression tests for sapling estimation robustness (#445)."""

from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

import pytest
from httpx import ASGITransport, AsyncClient
from pydantic import ValidationError
from shapely.geometry import Polygon
from sqlalchemy.ext.asyncio import AsyncSession

from src.main import app
from src.schemas.sapling_estimation import SaplingEstimationRequest
from src.services.sapling_estimation import SaplingEstimationService


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("spacing_x", 0),
        ("spacing_x", -1),
        ("spacing_y", 0),
        ("spacing_y", -1),
        ("max_slope", -1),
    ],
)
def test_rejects_invalid_estimation_inputs(field, value):
    payload = {
        "farm_ids": [1],
        "spacing_x": 10,
        "spacing_y": 10,
        "max_slope": 15,
    }
    payload[field] = value

    with pytest.raises(ValidationError) as exc:
        SaplingEstimationRequest(**payload)

    assert exc.value.errors()[0]["loc"] == (field,)


def test_zero_max_slope_is_valid():
    request = SaplingEstimationRequest(
        farm_ids=[1],
        spacing_x=10,
        spacing_y=10,
        max_slope=0,
    )

    assert request.max_slope == 0


@pytest.mark.parametrize(
    ("capacity", "expected_angle"),
    [(0, None), (2, 45)],
)
async def test_optimal_angle_reflects_planting_capacity(capacity, expected_angle):
    db = AsyncMock(spec=AsyncSession)

    farm = SimpleNamespace(baseline_tree_count=0)
    boundary = SimpleNamespace(boundary=Mock())
    dem = SimpleNamespace(
        valarray=[[100, 100], [100, 100]],
        ulx=125,
        uly=-9,
        scalex=0.001,
        scaley=-0.001,
        srid=4326,
    )

    db.execute.side_effect = [
        Mock(**{"scalar_one_or_none.return_value": farm}),
        Mock(**{"scalar_one_or_none.return_value": boundary}),
        Mock(**{"fetchone.return_value": dem}),
    ]

    polygon = Polygon([(125, -9), (125.001, -9), (125.001, -9.001), (125, -9)])

    estimation = {
        "final_grid": [object() for _ in range(capacity)],
        "slope_values": [0.0] * capacity,
        "optimal_angle": 45,
        "pre_slope_count": 10,
        "rotation_average": 8.0,
        "rotation_std_dev": 1.0,
    }

    with (
        patch(
            "src.services.sapling_estimation.to_shape",
            return_value=polygon,
        ),
        patch(
            "src.services.sapling_estimation.sapling_estimation",
            return_value=estimation,
        ),
    ):
        result = await SaplingEstimationService().run_estimation(
            db=db,
            farm_ids=[1],
            spacing_x=10,
            spacing_y=10,
            max_slope=15,
            persist=False,
        )

    item = result["results"][0]

    assert item["status"] == "success", item
    assert item["aligned_count"] == capacity
    assert item["optimal_angle"] == expected_angle

    db.commit.assert_not_called()


async def test_invalid_json_returns_descriptive_error():
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as client:
        response = await client.post(
            "/sapling_estimation/calculate",
            content='{"farm_ids": [1],',
            headers={"Content-Type": "application/json"},
        )

    assert response.status_code == 422

    body = response.json()

    assert body["detail"] == body["errors"]
    assert body["detail"][0]["field"] == "body"
    assert body["detail"][0]["message"] == "Invalid JSON in request body"


@pytest.mark.parametrize(
    ("item", "expected"),
    [
        (
            {"farm_id": 1, "aligned_count": 0},
            {"status": "success", "farm_id": 1, "aligned_count": 0, "optimal_angle": None},
        ),
        (
            {"farm_id": 1, "aligned_count": 2, "optimal_angle": 45},
            {"status": "success", "farm_id": 1, "aligned_count": 2, "optimal_angle": 45},
        ),
        (
            {"farm_id": 1, "status": "failed", "message": "Farm not found"},
            {"status": "failed", "farm_id": 1, "message": "Farm not found"},
        ),
    ],
)
def test_estimation_response_serialization(item, expected):
    from src.schemas.sapling_estimation import SaplingEstimationResponse

    response = SaplingEstimationResponse(
        farm_count=1,
        results=[item],
    )

    payload = response.model_dump(
        mode="json",
        exclude_none=True,
    )

    assert payload["results"][0] == expected


@pytest.fixture
def mocked_estimation_dependencies(monkeypatch):
    from src.database import get_db_session
    from src.dependencies import get_current_user

    monkeypatch.setitem(
        app.dependency_overrides,
        get_db_session,
        lambda: AsyncMock(spec=AsyncSession),
    )
    monkeypatch.setitem(
        app.dependency_overrides,
        get_current_user,
        lambda: SimpleNamespace(id=1, role="officer"),
    )


@pytest.mark.parametrize(
    ("capacity", "angle"),
    [(0, None), (2, 45)],
)
async def test_http_response_preserves_optimal_angle(mocked_estimation_dependencies, capacity, angle):
    estimation = {
        "status": "success",
        "farm_count": 1,
        "results": [
            {
                "farm_id": 1,
                "status": "success",
                "aligned_count": capacity,
                "optimal_angle": angle,
            }
        ],
    }

    with (
        patch(
            "src.services.farm.get_farm_by_id",
            new_callable=AsyncMock,
            return_value=[SimpleNamespace(id=1)],
        ),
        patch.object(
            SaplingEstimationService,
            "run_estimation",
            new_callable=AsyncMock,
            return_value=estimation,
        ),
    ):
        async with AsyncClient(
            transport=ASGITransport(app=app),
            base_url="http://test",
        ) as client:
            response = await client.post(
                "/sapling_estimation/calculate",
                json={
                    "farm_ids": [1],
                    "spacing_x": 10,
                    "spacing_y": 10,
                    "max_slope": 15,
                },
            )

    assert response.status_code == 200, response.text

    item = response.json()["results"][0]

    assert "optimal_angle" in item
    assert item["optimal_angle"] == angle
    assert item["aligned_count"] == capacity
    assert "message" not in item


async def test_http_invalid_spacing_preserves_validation_format(
    mocked_estimation_dependencies,
):
    with patch.object(
        SaplingEstimationService,
        "run_estimation",
        new_callable=AsyncMock,
    ) as service:
        async with AsyncClient(
            transport=ASGITransport(app=app),
            base_url="http://test",
        ) as client:
            response = await client.post(
                "/sapling_estimation/calculate",
                json={
                    "farm_ids": [1],
                    "spacing_x": 0,
                    "spacing_y": 10,
                    "max_slope": 15,
                },
            )

    assert response.status_code == 422

    body = response.json()
    assert body["detail"] == body["errors"]
    assert body["detail"][0]["field"] == "spacing_x"
    assert body["detail"][0]["message"]

    service.assert_not_called()
