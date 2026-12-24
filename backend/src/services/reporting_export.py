import io
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Inches, RGBColor
from fpdf import FPDF, XPos, YPos

from src.domains.reporting import FarmReportContract, SaplingReportSummary
from src.schemas.species_mix import SpeciesMixResponse

LOGO_PATH_SVG = Path(__file__).parent.parent.parent.parent / "frontend" / "public" / "assets" / "images" / "logo2.svg"
LOGO_PATH_PNG = Path(__file__).parent.parent.parent.parent / "frontend" / "public" / "assets" / "images" / "logo2.png"


def _get_reason_color_docx(result: str) -> RGBColor:
    if any(x in result for x in ["inside", "exact match", "plateau"]):
        return RGBColor(0, 128, 0)
    elif any(x in result for x in ["below", "above"]):
        return RGBColor(220, 0, 0)
    return RGBColor(200, 120, 0)


def _get_reason_color_pdf(result: str) -> tuple:
    if any(x in result for x in ["inside", "exact match", "plateau"]):
        return (0, 128, 0)
    elif any(x in result for x in ["below", "above"]):
        return (220, 0, 0)
    return (200, 120, 0)


def _split_reason(reason: str) -> tuple[str, str]:
    parts = reason.split(":", 1)
    if len(parts) == 2:
        return parts[0].strip(), parts[1].strip()
    return "", reason.strip()


def _add_key_reasons_docx(table, rec):
    if not rec.key_reasons:
        return
    row_cells = table.add_row().cells
    row_cells[0].merge(row_cells[3])
    para = row_cells[0].paragraphs[0]
    for reason in rec.key_reasons:
        factor, result = _split_reason(reason)
        text = f"  {factor}: {result}   " if factor else f"  {result}   "
        run = para.add_run(text)
        run.font.color.rgb = _get_reason_color_docx(result)


def _add_key_reasons_pdf(pdf, rec):
    if not rec.key_reasons:
        return
    for reason in rec.key_reasons:
        factor, result = _split_reason(reason)
        text = f"  {factor}: {result}" if factor else f"  {result}"
        r, g, b = _get_reason_color_pdf(result)
        pdf.set_text_color(r, g, b)
        pdf.cell(0, 6, text, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.set_text_color(0, 0, 0)


BASELINE_NOT_RECORDED_NOTE = "Existing trees have not been recorded for this farm, so the additional capacity assumes there are none."


def _sapling_summary_rows(sapling: SaplingReportSummary) -> list[tuple[str, str]]:
    return [
        ("Existing Trees", str(sapling.baseline_tree_count) if sapling.baseline_tree_count is not None else "Not recorded"),
        ("Aligned Planting Positions", str(sapling.aligned_count) if sapling.aligned_count is not None else "N/A"),
        ("Additional Capacity", str(sapling.additional_sapling_count) if sapling.additional_sapling_count is not None else "N/A"),
    ]


BLOCK_PLANTING_NOTE = "These numbers assume block planting at 3 x 3 m spacing."
BASIS_TEXT = {
    "additional_capacity": "The farm's additional capacity",
    "planned_trees": "The farmer's planned trees",
}


def _plan_summary_rows(plan: SpeciesMixResponse) -> list[tuple[str, str]]:
    return [
        ("Based On", BASIS_TEXT.get(plan.basis, "")),
        ("Trees To Plant", f"{plan.trees_to_split:,}"),
        ("Seedlings To Collect", f"{plan.seedlings_to_collect:,} (includes {plan.spare_percent}% spare)"),
    ]


def _pdf_safe(text: str) -> str:
    """The PDF's built-in font only covers Latin-1, so swap anything else (such as an en dash)."""
    return text.replace("\u2013", "-").replace("\u2014", "-").encode("latin-1", "replace").decode("latin-1")


def _add_planting_plan_docx(doc, plan: SpeciesMixResponse | None):
    if plan is None:
        return
    doc.add_heading("Planting Plan", level=2)

    if plan.status != "success":
        doc.add_paragraph(plan.message or "No planting mix can be suggested for this farm.")
    else:
        table = doc.add_table(rows=0, cols=2)
        table.style = "Table Grid"
        for label, value in _plan_summary_rows(plan):
            row_cells = table.add_row().cells
            row_cells[0].text = label
            row_cells[1].text = value

        for mix in plan.mixes:
            doc.add_heading(mix.label, level=3)
            mix_table = doc.add_table(rows=1, cols=3)
            mix_table.style = "Table Grid"
            header_cells = mix_table.rows[0].cells
            header_cells[0].text = "Species"
            header_cells[1].text = "Common Name"
            header_cells[2].text = "Trees"
            for sp in mix.species:
                row_cells = mix_table.add_row().cells
                row_cells[0].text = sp.species_name
                row_cells[1].text = sp.species_common_name or ""
                row_cells[2].text = f"{sp.trees:,}"
            total_cells = mix_table.add_row().cells
            total_cells[0].text = "Total"
            total_cells[2].text = f"{mix.total:,}"

    if plan.plant_with_care:
        doc.add_heading("Plant With Care", level=3)
        for sp in plan.plant_with_care:
            doc.add_paragraph(f"{sp.species_name}: {sp.reason}", style="List Bullet")

    if plan.status == "success":
        doc.add_paragraph(BLOCK_PLANTING_NOTE)
    doc.add_paragraph("")


def _add_planting_plan_pdf(pdf, plan: SpeciesMixResponse | None):
    if plan is None:
        return
    pdf.set_font("Helvetica", style="B", size=13)
    pdf.cell(0, 10, "Planting Plan", new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    if plan.status != "success":
        pdf.set_font("Helvetica", size=10)
        pdf.multi_cell(0, 6, _pdf_safe(plan.message or "No planting mix can be suggested for this farm."), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    else:
        for label, value in _plan_summary_rows(plan):
            pdf.set_font("Helvetica", style="B", size=10)
            pdf.cell(60, 8, label, border=1)
            pdf.set_font("Helvetica", size=10)
            pdf.cell(0, 8, _pdf_safe(value), border=1, new_x=XPos.LMARGIN, new_y=YPos.NEXT)

        for mix in plan.mixes:
            pdf.ln(3)
            pdf.set_font("Helvetica", style="B", size=11)
            pdf.cell(0, 8, _pdf_safe(mix.label), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
            pdf.set_font("Helvetica", style="B", size=10)
            pdf.cell(75, 8, "Species", border=1)
            pdf.cell(75, 8, "Common Name", border=1)
            pdf.cell(0, 8, "Trees", border=1, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
            pdf.set_font("Helvetica", size=10)
            for sp in mix.species:
                pdf.cell(75, 8, _pdf_safe(sp.species_name[:38]), border=1)  # Truncated to fit column width
                pdf.cell(75, 8, _pdf_safe((sp.species_common_name or "")[:38]), border=1)
                pdf.cell(0, 8, f"{sp.trees:,}", border=1, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
            pdf.set_font("Helvetica", style="B", size=10)
            pdf.cell(150, 8, "Total", border=1)
            pdf.cell(0, 8, f"{mix.total:,}", border=1, new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    if plan.plant_with_care:
        pdf.ln(3)
        pdf.set_font("Helvetica", style="B", size=11)
        pdf.cell(0, 8, "Plant With Care", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        pdf.set_font("Helvetica", size=10)
        for sp in plan.plant_with_care:
            pdf.multi_cell(0, 6, _pdf_safe(f"- {sp.species_name}: {sp.reason}"), new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    if plan.status == "success":
        pdf.ln(2)
        pdf.set_font("Helvetica", style="I", size=9)
        pdf.multi_cell(0, 5, BLOCK_PLANTING_NOTE, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.ln(5)


def _add_boundary_map_docx(doc, map_image_bytes: bytes | None):
    if not map_image_bytes:
        return
    doc.add_heading("Farm Boundary Map", level=2)
    image_para = doc.add_paragraph()
    image_para.add_run().add_picture(io.BytesIO(map_image_bytes), width=Inches(5.5))
    doc.add_paragraph("")


def _add_sapling_summary_docx(doc, sapling: SaplingReportSummary | None):
    if sapling is None:
        return
    doc.add_heading("Sapling Capacity", level=2)
    table = doc.add_table(rows=1, cols=2)
    table.style = "Table Grid"
    header_cells = table.rows[0].cells
    header_cells[0].text = "Property"
    header_cells[1].text = "Value"

    for label, value in _sapling_summary_rows(sapling):
        row_cells = table.add_row().cells
        row_cells[0].text = label
        row_cells[1].text = value

    if sapling.baseline_tree_count is None:
        doc.add_paragraph(BASELINE_NOT_RECORDED_NOTE)

    doc.add_paragraph("")


def _add_planting_guidance_docx(doc, guidance: str | None):
    if not guidance:
        return
    doc.add_heading("Planting Guidance", level=2)
    para = doc.add_paragraph()
    label_run = para.add_run("Planting Guidance: ")
    label_run.bold = True
    para.add_run(guidance)
    doc.add_paragraph("")


def _add_boundary_map_pdf(pdf, map_image_bytes: bytes | None):
    if not map_image_bytes:
        return
    pdf.set_font("Helvetica", style="B", size=13)
    pdf.cell(0, 10, "Farm Boundary Map", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.image(io.BytesIO(map_image_bytes), w=150)
    pdf.ln(5)


def _add_sapling_summary_pdf(pdf, sapling: SaplingReportSummary | None):
    if sapling is None:
        return
    pdf.set_font("Helvetica", style="B", size=13)
    pdf.cell(0, 10, "Sapling Capacity", new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    col_w = 60
    for label, value in _sapling_summary_rows(sapling):
        pdf.set_font("Helvetica", style="B", size=10)
        pdf.cell(col_w, 8, label, border=1)
        pdf.set_font("Helvetica", size=10)
        pdf.cell(0, 8, value, border=1, new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    if sapling.baseline_tree_count is None:
        pdf.ln(2)
        pdf.set_font("Helvetica", style="I", size=9)
        pdf.multi_cell(0, 5, BASELINE_NOT_RECORDED_NOTE, new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    pdf.ln(5)


def _add_planting_guidance_pdf(pdf, guidance: str | None):
    if not guidance:
        return
    pdf.set_font("Helvetica", style="B", size=13)
    pdf.cell(0, 10, "Planting Guidance", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.set_font("Helvetica", size=10)
    pdf.multi_cell(0, 6, guidance)
    pdf.ln(5)


def generate_docx(report: FarmReportContract, map_image_bytes: bytes | None = None) -> bytes:
    doc = Document()

    if LOGO_PATH_PNG.exists():
        logo_para = doc.add_paragraph()
        logo_para.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        logo_para.add_run().add_picture(str(LOGO_PATH_PNG), width=Inches(1.5))

    doc.add_heading("Planting Optimisation Tool - Farm Report", level=1)
    doc.add_paragraph(f"Generated: {report.generated_at.strftime('%Y-%m-%d %H:%M UTC')}")
    doc.add_paragraph("")

    doc.add_heading("Farm Profile", level=2)
    farm = report.farm
    farm_details = [
        ("Farm ID", str(farm.id)),
        ("Farm Owner", farm.user_name),
        ("Rainfall", f"{farm.rainfall_mm} mm"),
        ("Temperature", f"{farm.temperature_celsius} °C"),
        ("Elevation", f"{farm.elevation_m} m"),
        ("pH", str(farm.ph)),
        ("Soil Texture", farm.soil_texture),
        ("Area", f"{farm.area_ha} ha"),
        ("Latitude", str(farm.latitude)),
        ("Longitude", str(farm.longitude)),
    ]

    table = doc.add_table(rows=1, cols=2)
    table.style = "Table Grid"
    header_cells = table.rows[0].cells
    header_cells[0].text = "Property"
    header_cells[1].text = "Value"

    for label, value in farm_details:
        row_cells = table.add_row().cells
        row_cells[0].text = label
        row_cells[1].text = value

    doc.add_paragraph("")

    _add_boundary_map_docx(doc, map_image_bytes)
    _add_sapling_summary_docx(doc, report.sapling)
    _add_planting_guidance_docx(doc, report.planting_guidance)
    _add_planting_plan_docx(doc, report.species_mix)

    doc.add_heading("Species Recommendations", level=2)

    if not report.recommendations:
        doc.add_paragraph("No recommendations available for this farm.")
    else:
        rec_table = doc.add_table(rows=1, cols=4)
        rec_table.style = "Table Grid"
        header_cells = rec_table.rows[0].cells
        header_cells[0].text = "Rank"
        header_cells[1].text = "Species"
        header_cells[2].text = "Common Name"
        header_cells[3].text = "Score"

        for rec in report.recommendations:
            row_cells = rec_table.add_row().cells
            row_cells[0].text = str(rec.rank_overall)
            row_cells[1].text = rec.species_name
            row_cells[2].text = rec.species_common_name
            row_cells[3].text = f"{rec.score_mcda:.2f}"
            _add_key_reasons_docx(rec_table, rec)

    doc.add_paragraph("")
    doc.add_heading("Excluded Species", level=2)

    if not report.exclusions:
        doc.add_paragraph("No species were excluded for this farm.")
    else:
        excl_table = doc.add_table(rows=1, cols=3)
        excl_table.style = "Table Grid"
        excl_header = excl_table.rows[0].cells
        excl_header[0].text = "Species"
        excl_header[1].text = "Common Name"
        excl_header[2].text = "Reasons"

        for excl in report.exclusions:
            row_cells = excl_table.add_row().cells
            row_cells[0].text = excl.species_name
            row_cells[1].text = excl.species_common_name
            para = row_cells[2].paragraphs[0]
            for reason in excl.key_reasons:
                factor, result = _split_reason(reason)
                text = f"{factor}: {result}  " if factor else f"{result}  "
                run = para.add_run(text)
                run.font.color.rgb = RGBColor(220, 0, 0)

    buffer = io.BytesIO()
    doc.save(buffer)
    buffer.seek(0)
    return buffer.read()


def generate_pdf(report: FarmReportContract, map_image_bytes: bytes | None = None) -> bytes:
    pdf = FPDF()
    pdf.add_page()
    pdf.set_auto_page_break(auto=True, margin=15)

    if LOGO_PATH_SVG.exists():
        pdf.image(str(LOGO_PATH_SVG), x=160, y=8, w=30)

    pdf.set_font("Helvetica", style="B", size=16)
    pdf.cell(0, 10, "Planting Optimisation Tool - Farm Report", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.set_font("Helvetica", size=10)
    pdf.cell(0, 8, f"Generated: {report.generated_at.strftime('%Y-%m-%d %H:%M UTC')}", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.ln(5)

    pdf.set_font("Helvetica", style="B", size=13)
    pdf.cell(0, 10, "Farm Profile", new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    farm = report.farm
    farm_details = [
        ("Farm ID", str(farm.id)),
        ("Farm Owner", farm.user_name),
        ("Rainfall", f"{farm.rainfall_mm} mm"),
        ("Temperature", f"{farm.temperature_celsius} C"),
        ("Elevation", f"{farm.elevation_m} m"),
        ("pH", str(farm.ph)),
        ("Soil Texture", farm.soil_texture),
        ("Area", f"{farm.area_ha} ha"),
        ("Latitude", str(farm.latitude)),
        ("Longitude", str(farm.longitude)),
    ]

    col_w = 60
    for label, value in farm_details:
        pdf.set_font("Helvetica", style="B", size=10)
        pdf.cell(col_w, 8, label, border=1)
        pdf.set_font("Helvetica", size=10)
        pdf.cell(0, 8, value, border=1, new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    pdf.ln(5)

    _add_boundary_map_pdf(pdf, map_image_bytes)
    _add_sapling_summary_pdf(pdf, report.sapling)
    _add_planting_guidance_pdf(pdf, report.planting_guidance)
    _add_planting_plan_pdf(pdf, report.species_mix)

    pdf.set_font("Helvetica", style="B", size=13)
    pdf.cell(0, 10, "Species Recommendations", new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    if not report.recommendations:
        pdf.set_font("Helvetica", size=10)
        pdf.cell(0, 8, "No recommendations available for this farm.", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    else:
        pdf.set_font("Helvetica", style="B", size=10)
        pdf.cell(15, 8, "Rank", border=1)
        pdf.cell(60, 8, "Species", border=1)
        pdf.cell(60, 8, "Common Name", border=1)
        pdf.cell(0, 8, "Score", border=1, new_x=XPos.LMARGIN, new_y=YPos.NEXT)

        pdf.set_font("Helvetica", size=10)
        for rec in report.recommendations:
            pdf.cell(15, 8, str(rec.rank_overall), border=1)
            pdf.cell(60, 8, rec.species_name[:30], border=1)  # Truncated to fit column width
            pdf.cell(60, 8, rec.species_common_name[:30], border=1)
            pdf.cell(0, 8, f"{rec.score_mcda:.2f}", border=1, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
            _add_key_reasons_pdf(pdf, rec)

    pdf.ln(5)
    pdf.set_font("Helvetica", style="B", size=13)
    pdf.cell(0, 10, "Excluded Species", new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    if not report.exclusions:
        pdf.set_font("Helvetica", size=10)
        pdf.cell(0, 8, "No species were excluded for this farm.", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    else:
        pdf.set_font("Helvetica", style="B", size=10)
        pdf.cell(60, 8, "Species", border=1)
        pdf.cell(60, 8, "Common Name", border=1)
        pdf.cell(0, 8, "Reason", border=1, new_x=XPos.LMARGIN, new_y=YPos.NEXT)

        for excl in report.exclusions:
            pdf.set_font("Helvetica", size=10)
            pdf.cell(60, 8, excl.species_name[:30], border=1)
            pdf.cell(60, 8, excl.species_common_name[:30], border=1)
            pdf.cell(0, 8, "", border=1, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
            _add_key_reasons_pdf(pdf, excl)

    return bytes(pdf.output())


def generate_all_farms_docx(reports: list[FarmReportContract]) -> bytes:
    doc = Document()

    if LOGO_PATH_PNG.exists():
        logo_para = doc.add_paragraph()
        logo_para.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        logo_para.add_run().add_picture(str(LOGO_PATH_PNG), width=Inches(1.5))

    doc.add_heading("Planting Optimisation Tool - All Farms Report", level=1)
    if reports:
        doc.add_paragraph(f"Generated: {reports[0].generated_at.strftime('%Y-%m-%d %H:%M UTC')}")
    doc.add_paragraph(f"Total farms: {len(reports)}")
    doc.add_paragraph("")

    for report in reports:
        farm = report.farm

        doc.add_heading(f"Farm {farm.id}", level=2)
        doc.add_heading("Farm Profile", level=3)
        farm_details = [
            ("Farm ID", str(farm.id)),
            ("Farm Owner", farm.user_name),
            ("Rainfall", f"{farm.rainfall_mm} mm"),
            ("Temperature", f"{farm.temperature_celsius} °C"),
            ("Elevation", f"{farm.elevation_m} m"),
            ("pH", str(farm.ph)),
            ("Soil Texture", farm.soil_texture),
            ("Area", f"{farm.area_ha} ha"),
            ("Latitude", str(farm.latitude)),
            ("Longitude", str(farm.longitude)),
        ]

        table = doc.add_table(rows=1, cols=2)
        table.style = "Table Grid"
        header_cells = table.rows[0].cells
        header_cells[0].text = "Property"
        header_cells[1].text = "Value"

        for label, value in farm_details:
            row_cells = table.add_row().cells
            row_cells[0].text = label
            row_cells[1].text = value

        doc.add_paragraph("")
        doc.add_heading("Species Recommendations", level=3)

        if not report.recommendations:
            doc.add_paragraph("No recommendations available for this farm.")
        else:
            rec_table = doc.add_table(rows=1, cols=4)
            rec_table.style = "Table Grid"
            rec_header = rec_table.rows[0].cells
            rec_header[0].text = "Rank"
            rec_header[1].text = "Species"
            rec_header[2].text = "Common Name"
            rec_header[3].text = "Score"

            for rec in report.recommendations:
                row_cells = rec_table.add_row().cells
                row_cells[0].text = str(rec.rank_overall)
                row_cells[1].text = rec.species_name
                row_cells[2].text = rec.species_common_name
                row_cells[3].text = f"{rec.score_mcda:.2f}"
                _add_key_reasons_docx(rec_table, rec)

        doc.add_paragraph("")
        doc.add_heading("Excluded Species", level=3)

        if not report.exclusions:
            doc.add_paragraph("No species were excluded for this farm.")
        else:
            excl_table = doc.add_table(rows=1, cols=3)
            excl_table.style = "Table Grid"
            excl_header = excl_table.rows[0].cells
            excl_header[0].text = "Species"
            excl_header[1].text = "Common Name"
            excl_header[2].text = "Reasons"

            for excl in report.exclusions:
                row_cells = excl_table.add_row().cells
                row_cells[0].text = excl.species_name
                row_cells[1].text = excl.species_common_name
                para = row_cells[2].paragraphs[0]
                for reason in excl.key_reasons:
                    factor, result = _split_reason(reason)
                    text = f"{factor}: {result}  " if factor else f"{result}  "
                    run = para.add_run(text)
                    run.font.color.rgb = RGBColor(220, 0, 0)

        if report != reports[-1]:
            doc.add_page_break()

    buffer = io.BytesIO()
    doc.save(buffer)
    buffer.seek(0)
    return buffer.read()


def generate_all_farms_pdf(reports: list[FarmReportContract]) -> bytes:
    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)

    for index, report in enumerate(reports):
        pdf.add_page()
        farm = report.farm

        if LOGO_PATH_SVG.exists():
            pdf.image(str(LOGO_PATH_SVG), x=160, y=8, w=40)

        pdf.set_font("Helvetica", style="B", size=16)
        pdf.cell(0, 10, f"Farm {farm.id} - Planting Report", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        pdf.set_font("Helvetica", size=10)
        pdf.cell(0, 8, f"Generated: {report.generated_at.strftime('%Y-%m-%d %H:%M UTC')}", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        pdf.cell(0, 8, f"Farm {index + 1} of {len(reports)}", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        pdf.ln(5)

        pdf.set_font("Helvetica", style="B", size=13)
        pdf.cell(0, 10, "Farm Profile", new_x=XPos.LMARGIN, new_y=YPos.NEXT)

        farm_details = [
            ("Farm ID", str(farm.id)),
            ("Farm Owner", farm.user_name),
            ("Rainfall", f"{farm.rainfall_mm} mm"),
            ("Temperature", f"{farm.temperature_celsius} C"),
            ("Elevation", f"{farm.elevation_m} m"),
            ("pH", str(farm.ph)),
            ("Soil Texture", farm.soil_texture),
            ("Area", f"{farm.area_ha} ha"),
            ("Latitude", str(farm.latitude)),
            ("Longitude", str(farm.longitude)),
        ]

        col_w = 60
        for label, value in farm_details:
            pdf.set_font("Helvetica", style="B", size=10)
            pdf.cell(col_w, 8, label, border=1)
            pdf.set_font("Helvetica", size=10)
            pdf.cell(0, 8, value, border=1, new_x=XPos.LMARGIN, new_y=YPos.NEXT)

        pdf.ln(5)
        pdf.set_font("Helvetica", style="B", size=13)
        pdf.cell(0, 10, "Species Recommendations", new_x=XPos.LMARGIN, new_y=YPos.NEXT)

        if not report.recommendations:
            pdf.set_font("Helvetica", size=10)
            pdf.cell(0, 8, "No recommendations available for this farm.", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        else:
            pdf.set_font("Helvetica", style="B", size=10)
            pdf.cell(15, 8, "Rank", border=1)
            pdf.cell(60, 8, "Species", border=1)
            pdf.cell(60, 8, "Common Name", border=1)
            pdf.cell(0, 8, "Score", border=1, new_x=XPos.LMARGIN, new_y=YPos.NEXT)

            pdf.set_font("Helvetica", size=10)
            for rec in report.recommendations:
                pdf.cell(15, 8, str(rec.rank_overall), border=1)
                pdf.cell(60, 8, rec.species_name[:30], border=1)  # Truncated to fit column width
                pdf.cell(60, 8, rec.species_common_name[:30], border=1)
                pdf.cell(0, 8, f"{rec.score_mcda:.2f}", border=1, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
                _add_key_reasons_pdf(pdf, rec)

        pdf.ln(5)
        pdf.set_font("Helvetica", style="B", size=13)
        pdf.cell(0, 10, "Excluded Species", new_x=XPos.LMARGIN, new_y=YPos.NEXT)

        if not report.exclusions:
            pdf.set_font("Helvetica", size=10)
            pdf.cell(0, 8, "No species were excluded for this farm.", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        else:
            pdf.set_font("Helvetica", style="B", size=10)
            pdf.cell(60, 8, "Species", border=1)
            pdf.cell(60, 8, "Common Name", border=1)
            pdf.cell(0, 8, "Reason", border=1, new_x=XPos.LMARGIN, new_y=YPos.NEXT)

            for excl in report.exclusions:
                pdf.set_font("Helvetica", size=10)
                pdf.cell(60, 8, excl.species_name[:30], border=1)
                pdf.cell(60, 8, excl.species_common_name[:30], border=1)
                pdf.cell(0, 8, "", border=1, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
                _add_key_reasons_pdf(pdf, excl)

    return bytes(pdf.output())
