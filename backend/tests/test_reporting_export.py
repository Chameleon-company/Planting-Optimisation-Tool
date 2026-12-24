import io
from datetime import datetime, timezone

import pytest
from docx import Document
from docx.shared import RGBColor
from PIL import Image
from pypdf import PdfReader

from src.domains.reporting import FarmReportContract, FarmReportMetadata, RecommendationReportEntry, SaplingReportSummary
from src.services.reporting_export import (
    BASELINE_NOT_RECORDED_NOTE,
    _get_reason_color_docx,
    _get_reason_color_pdf,
    _split_reason,
    generate_docx,
    generate_pdf,
)

FARM_METADATA = FarmReportMetadata(
    id=1,
    user_name="Test Farmer",
    rainfall_mm=1200,
    temperature_celsius=25,
    elevation_m=100,
    ph=6.5,
    soil_texture="Loam",
    area_ha=2.5,
    latitude=-9.0,
    longitude=125.0,
)

RECOMMENDATION = RecommendationReportEntry(
    species_id=1,
    species_name="Tectona grandis",
    species_common_name="Teak",
    rank_overall=1,
    score_mcda=0.85,
    key_reasons=["rainfall: inside optimal range"],
)


def _build_report(*, boundary=None, sapling=None, planting_guidance=None) -> FarmReportContract:
    return FarmReportContract(
        farm=FARM_METADATA,
        recommendations=[RECOMMENDATION],
        exclusions=[],
        generated_at=datetime.now(timezone.utc),
        boundary=boundary,
        sapling=sapling,
        planting_guidance=planting_guidance,
    )


def _fake_png_bytes() -> bytes:
    image = Image.new("RGB", (10, 10), color=(34, 139, 34))
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


def _pdf_text(pdf_bytes: bytes) -> str:
    reader = PdfReader(io.BytesIO(pdf_bytes))
    return "\n".join(page.extract_text() for page in reader.pages)


def _docx_text(docx_bytes: bytes) -> str:
    doc = Document(io.BytesIO(docx_bytes))
    paragraphs = [p.text for p in doc.paragraphs]
    table_cells = [cell.text for table in doc.tables for row in table.rows for cell in row.cells]
    return "\n".join(paragraphs + table_cells)


def _pdf_image_count(pdf_bytes: bytes) -> int:
    reader = PdfReader(io.BytesIO(pdf_bytes))
    return sum(len(page.images) for page in reader.pages)


def _docx_image_count(docx_bytes: bytes) -> int:
    return len(Document(io.BytesIO(docx_bytes)).inline_shapes)


def test_split_reason_with_colon():
    factor, result = _split_reason("rainfall: inside optimal range")
    assert factor == "rainfall"
    assert result == "inside optimal range"


def test_split_reason_without_colon():
    factor, result = _split_reason("suitable rainfall")
    assert factor == ""
    assert result == "suitable rainfall"


def test_split_reason_extra_colons():
    factor, result = _split_reason("rainfall: below minimum: by 200mm")
    assert factor == "rainfall"
    assert result == "below minimum: by 200mm"


def test_split_reason_strips_whitespace():
    factor, result = _split_reason("  ph :  inside range  ")
    assert factor == "ph"
    assert result == "inside range"


def test_get_reason_color_pdf_green():
    assert _get_reason_color_pdf("inside optimal range") == (0, 128, 0)
    assert _get_reason_color_pdf("exact match") == (0, 128, 0)
    assert _get_reason_color_pdf("plateau") == (0, 128, 0)


def test_get_reason_color_pdf_red():
    assert _get_reason_color_pdf("below minimum") == (220, 0, 0)
    assert _get_reason_color_pdf("above maximum") == (220, 0, 0)


def test_get_reason_color_pdf_amber():
    assert _get_reason_color_pdf("marginal") == (200, 120, 0)
    assert _get_reason_color_pdf("unknown result") == (200, 120, 0)


def test_get_reason_color_docx_green():
    assert _get_reason_color_docx("inside optimal range") == RGBColor(0, 128, 0)
    assert _get_reason_color_docx("exact match") == RGBColor(0, 128, 0)
    assert _get_reason_color_docx("plateau") == RGBColor(0, 128, 0)


def test_get_reason_color_docx_red():
    assert _get_reason_color_docx("below minimum") == RGBColor(220, 0, 0)
    assert _get_reason_color_docx("above maximum") == RGBColor(220, 0, 0)


def test_get_reason_color_docx_amber():
    assert _get_reason_color_docx("marginal") == RGBColor(200, 120, 0)
    assert _get_reason_color_docx("unknown result") == RGBColor(200, 120, 0)


def test_generate_pdf_full_report_includes_new_sections():
    sapling = SaplingReportSummary(aligned_count=50, baseline_tree_count=5, additional_sapling_count=45)
    report = _build_report(boundary={"type": "Feature"}, sapling=sapling, planting_guidance="Plant Teak first.")

    pdf_bytes = generate_pdf(report, map_image_bytes=_fake_png_bytes())
    text = _pdf_text(pdf_bytes)

    assert "Farm Boundary Map" in text
    assert "Sapling Capacity" in text
    assert "Existing Trees" in text
    assert "5" in text
    assert "45" in text
    assert "Planting Guidance" in text
    assert "Plant Teak first." in text
    assert "Species Recommendations" in text
    # Not just that the heading rendered: the actual image must be embedded too.
    assert _pdf_image_count(pdf_bytes) == 2  # logo + boundary map


@pytest.mark.parametrize("generate, extract", [(generate_pdf, _pdf_text), (generate_docx, _docx_text)])
def test_report_says_not_recorded_when_baseline_count_is_missing(generate, extract):
    sapling = SaplingReportSummary(aligned_count=50, baseline_tree_count=None, additional_sapling_count=50)
    report = _build_report(boundary=None, sapling=sapling, planting_guidance=None)

    # Join wrapped lines so the note can be matched as one sentence
    text = " ".join(extract(generate(report, map_image_bytes=None)).split())

    assert "Not recorded" in text
    assert "N/A" not in text
    assert BASELINE_NOT_RECORDED_NOTE in text


@pytest.mark.parametrize("generate, extract", [(generate_pdf, _pdf_text), (generate_docx, _docx_text)])
def test_report_shows_zero_when_baseline_count_is_recorded_as_zero(generate, extract):
    sapling = SaplingReportSummary(aligned_count=50, baseline_tree_count=0, additional_sapling_count=50)
    report = _build_report(boundary=None, sapling=sapling, planting_guidance=None)

    text = " ".join(extract(generate(report, map_image_bytes=None)).split())

    assert "Not recorded" not in text
    assert BASELINE_NOT_RECORDED_NOTE not in text


def test_generate_pdf_minimal_report_omits_new_sections():
    report = _build_report(boundary=None, sapling=None, planting_guidance=None)

    pdf_bytes = generate_pdf(report, map_image_bytes=None)
    text = _pdf_text(pdf_bytes)

    assert "Farm Boundary Map" not in text
    assert "Sapling Capacity" not in text
    assert "Planting Guidance" not in text
    assert "Species Recommendations" in text
    assert _pdf_image_count(pdf_bytes) == 1  # logo only, no map


def test_generate_docx_full_report_includes_new_sections():
    sapling = SaplingReportSummary(aligned_count=50, baseline_tree_count=5, additional_sapling_count=45)
    report = _build_report(boundary={"type": "Feature"}, sapling=sapling, planting_guidance="Plant Teak first.")

    docx_bytes = generate_docx(report, map_image_bytes=_fake_png_bytes())
    text = _docx_text(docx_bytes)

    assert "Farm Boundary Map" in text
    assert "Sapling Capacity" in text
    assert "Existing Trees" in text
    assert "5" in text
    assert "45" in text
    assert "Planting Guidance" in text
    assert "Plant Teak first." in text
    assert "Species Recommendations" in text
    # Not just that the heading rendered: the actual image must be embedded too.
    assert _docx_image_count(docx_bytes) == 2  # logo + boundary map


def test_generate_docx_minimal_report_omits_new_sections():
    report = _build_report(boundary=None, sapling=None, planting_guidance=None)

    docx_bytes = generate_docx(report, map_image_bytes=None)
    text = _docx_text(docx_bytes)

    assert "Farm Boundary Map" not in text
    assert "Sapling Capacity" not in text
    assert "Planting Guidance" not in text
    assert "Species Recommendations" in text
    assert _docx_image_count(docx_bytes) == 1  # logo only, no map


def test_generate_pdf_no_recommendations_shows_placeholder_text():
    report = FarmReportContract(
        farm=FARM_METADATA,
        recommendations=[],
        exclusions=[],
        generated_at=datetime.now(timezone.utc),
    )

    text = _pdf_text(generate_pdf(report))

    assert "No recommendations available for this farm." in text


def test_generate_docx_no_recommendations_shows_placeholder_text():
    report = FarmReportContract(
        farm=FARM_METADATA,
        recommendations=[],
        exclusions=[],
        generated_at=datetime.now(timezone.utc),
    )

    text = _docx_text(generate_docx(report))

    assert "No recommendations available for this farm." in text


def test_generate_pdf_with_exclusions_lists_species_and_reasons():
    exclusion = RecommendationReportEntry(
        species_id=2,
        species_name="Excluded Species",
        species_common_name="Excluded Common",
        rank_overall=-1,
        score_mcda=0.0,
        key_reasons=["rainfall: below minimum"],
    )
    report = FarmReportContract(
        farm=FARM_METADATA,
        recommendations=[],
        exclusions=[exclusion],
        generated_at=datetime.now(timezone.utc),
    )

    text = _pdf_text(generate_pdf(report))

    assert "Excluded Species" in text
    assert "Excluded Common" in text
    assert "below minimum" in text


def test_generate_docx_with_exclusions_lists_species_and_reasons():
    exclusion = RecommendationReportEntry(
        species_id=2,
        species_name="Excluded Species",
        species_common_name="Excluded Common",
        rank_overall=-1,
        score_mcda=0.0,
        key_reasons=["rainfall: below minimum"],
    )
    report = FarmReportContract(
        farm=FARM_METADATA,
        recommendations=[],
        exclusions=[exclusion],
        generated_at=datetime.now(timezone.utc),
    )

    text = _docx_text(generate_docx(report))

    assert "Excluded Species" in text
    assert "Excluded Common" in text
    assert "below minimum" in text


# --- Planting plan (#635) ---

from src.schemas.species_mix import SpeciesMixResponse  # noqa: E402
from src.services.species_mix import RankedSpecies, SpeciesMixSettings, plan_species_mix  # noqa: E402

FARM_X_SPECIES = [RankedSpecies(i, f"Species {i}", f"Common {i}", s) for i, s in enumerate([0.97, 0.94, 0.93, 0.90, 0.88, 0.85, 0.82], start=1)]


def _plan(capacity, species=FARM_X_SPECIES) -> SpeciesMixResponse:
    return SpeciesMixResponse(**plan_species_mix(1, capacity, species, SpeciesMixSettings()))


def _report_with_plan(plan) -> FarmReportContract:
    return _build_report().model_copy(update={"species_mix": plan})


@pytest.mark.parametrize("generate, extract", [(generate_pdf, _pdf_text), (generate_docx, _docx_text)])
def test_report_shows_the_three_mixes_and_seedlings(generate, extract):
    # Farm X from #633: 1,000 trees, 1,100 seedlings.
    text = " ".join(extract(generate(_report_with_plan(_plan(1000)))).split())

    assert "Planting Plan" in text
    assert "The farm's additional capacity" in text
    assert "1,100 (includes 10% spare)" in text
    for label in ("Mix 1: Balanced", "Mix 2: More species", "Mix 3: Best match only"):
        assert label in text
    assert "These numbers assume block planting at 3 x 3 m spacing." in text


def test_docx_mix_tables_match_the_plan():
    plan = _plan(1000)
    doc = Document(io.BytesIO(generate_docx(_report_with_plan(plan))))
    mix_tables = [t for t in doc.tables if t.rows[0].cells[0].text == "Species" and t.rows[0].cells[2].text == "Trees"]

    assert len(mix_tables) == 3
    for table, mix in zip(mix_tables, plan.mixes):
        rows = [[cell.text for cell in row.cells] for row in table.rows[1:]]
        assert rows[:-1] == [[sp.species_name, sp.species_common_name, f"{sp.trees:,}"] for sp in mix.species]
        assert rows[-1][0] == "Total" and rows[-1][2] == f"{mix.total:,}"
    # Balanced mix for Farm X, as agreed in #633
    assert [sp.trees for sp in plan.mixes[0].species] == [200, 150, 150, 150, 150, 100, 100]


@pytest.mark.parametrize("generate, extract", [(generate_pdf, _pdf_text), (generate_docx, _docx_text)])
@pytest.mark.parametrize(
    "capacity, species, message",
    [
        (0, FARM_X_SPECIES, "This farm has no space for additional trees"),
        (9, FARM_X_SPECIES, "This farm has space for fewer than 10 trees"),
        (500, [], "No species are a Top fit for this farm"),
        (None, FARM_X_SPECIES, "boundary or terrain data is missing"),
    ],
)
def test_report_explains_when_there_is_no_mix(generate, extract, capacity, species, message):
    text = " ".join(extract(generate(_report_with_plan(_plan(capacity, species)))).split())

    assert "Planting Plan" in text
    assert message in text
    assert "Mix 1: Balanced" not in text
    assert "Seedlings To Collect" not in text
    assert "block planting" not in text


@pytest.mark.parametrize("generate, extract", [(generate_pdf, _pdf_text), (generate_docx, _docx_text)])
def test_plant_with_care_species_are_listed_separately(generate, extract):
    plan = _plan(1000).model_copy(update={"plant_with_care": [{"species_id": 9, "species_name": "Swietenia macrophylla", "reason": "Invasive near rivers"}]})
    plan = SpeciesMixResponse.model_validate(plan.model_dump())

    text = " ".join(extract(generate(_report_with_plan(plan))).split())

    assert "Plant With Care" in text
    assert "Swietenia macrophylla: Invasive near rivers" in text


def test_pdf_handles_the_no_vpa_message_dash():
    plan = SpeciesMixResponse(status="no_mix", farm_id=1, reason="no_vpa_linked", message="No VPA linked – link this farm to a VPA to see the planting plan.", mixes=[], plant_with_care=[])

    text = " ".join(_pdf_text(generate_pdf(_report_with_plan(plan))).split())

    assert "No VPA linked - link this farm to a VPA to see the planting plan." in text


@pytest.mark.parametrize("generate, extract", [(generate_pdf, _pdf_text), (generate_docx, _docx_text)])
def test_report_without_a_plan_has_no_planting_plan_section(generate, extract):
    # The all-farms report doesn't calculate plans.
    assert "Planting Plan" not in extract(generate(_build_report()))
