"""
PDF report generator for NVE embankment dam stability analysis.
Uses ReportLab to produce a structured engineering calculation report.
"""

import io
from datetime import datetime
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm, mm
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
    HRFlowable, KeepTogether
)
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT

from modules.calculations import DamInputs, AnalysisResults

# ---------------------------------------------------------------------------
# Color palette (NVE-ish: dark blue + grey)
# ---------------------------------------------------------------------------
NVE_BLUE = colors.HexColor("#003865")
NVE_LIGHT_BLUE = colors.HexColor("#005B99")
NVE_GREY = colors.HexColor("#6D6E71")
PASS_GREEN = colors.HexColor("#1F7A1F")
FAIL_RED = colors.HexColor("#CC0000")
LIGHT_GREY = colors.HexColor("#F2F2F2")
MID_GREY = colors.HexColor("#CCCCCC")


def _styles():
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(
        name="ReportTitle",
        fontSize=18, leading=22,
        textColor=NVE_BLUE, spaceAfter=6,
        fontName="Helvetica-Bold",
    ))
    styles.add(ParagraphStyle(
        name="ReportSubtitle",
        fontSize=11, leading=14,
        textColor=NVE_GREY, spaceAfter=4,
        fontName="Helvetica",
    ))
    styles.add(ParagraphStyle(
        name="SectionHeader",
        fontSize=12, leading=15,
        textColor=NVE_BLUE, spaceAfter=4, spaceBefore=10,
        fontName="Helvetica-Bold",
    ))
    styles.add(ParagraphStyle(
        name="SubHeader",
        fontSize=10, leading=13,
        textColor=NVE_LIGHT_BLUE, spaceAfter=3, spaceBefore=6,
        fontName="Helvetica-Bold",
    ))
    styles.add(ParagraphStyle(
        name="BodyText2",
        fontSize=9, leading=12,
        textColor=colors.black,
        fontName="Helvetica",
    ))
    styles.add(ParagraphStyle(
        name="CaptionText",
        fontSize=8, leading=10,
        textColor=NVE_GREY,
        fontName="Helvetica-Oblique",
    ))
    styles.add(ParagraphStyle(
        name="FooterText",
        fontSize=7, leading=9,
        textColor=NVE_GREY,
        fontName="Helvetica",
    ))
    return styles


def _header_table(project_name: str, styles) -> Table:
    data = [
        [
            Paragraph("<b>NVE</b>", ParagraphStyle("h", fontSize=20, textColor=NVE_BLUE, fontName="Helvetica-Bold")),
            Paragraph(
                f"<b>Fyllingsdammer – Stabilitetsanalyse</b><br/>"
                f"<font size=9 color='#6D6E71'>Veileder nr. 4/2012 – §§ 5-10 og 6-1</font>",
                ParagraphStyle("ht", fontSize=12, textColor=NVE_BLUE, fontName="Helvetica-Bold", leading=16)
            ),
            Paragraph(
                f"<font size=8>Prosjekt: <b>{project_name}</b><br/>"
                f"Dato: {datetime.now().strftime('%d.%m.%Y')}<br/>"
                f"Versjon: 1.0</font>",
                ParagraphStyle("hr", fontSize=8, textColor=NVE_GREY, fontName="Helvetica", alignment=TA_RIGHT)
            ),
        ]
    ]
    t = Table(data, colWidths=[2.5 * cm, 10 * cm, 5.5 * cm])
    t.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LINEBELOW", (0, 0), (-1, 0), 1.5, NVE_BLUE),
        ("BOTTOMPADDING", (0, 0), (-1, 0), 8),
    ]))
    return t


def _summary_table(results: AnalysisResults, styles) -> Table:
    total = len(results.all_checks)
    n_pass = results.n_pass
    n_fail = results.n_fail

    status_text = "GODKJENT" if results.passed else "IKKE GODKJENT"
    status_color = PASS_GREEN if results.passed else FAIL_RED

    data = [
        ["Kontrollsammendrag", f"{n_pass}/{total} kontroller bestått",
         Paragraph(f"<b>{status_text}</b>",
                   ParagraphStyle("st", fontSize=11, textColor=status_color,
                                  fontName="Helvetica-Bold", alignment=TA_CENTER))]
    ]
    t = Table(data, colWidths=[7 * cm, 5 * cm, 6 * cm])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), LIGHT_GREY),
        ("GRID", (0, 0), (-1, -1), 0.5, MID_GREY),
        ("FONTNAME", (0, 0), (0, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
    ]))
    return t


def _input_table(inputs: DamInputs, styles) -> list:
    story = []
    g = inputs.geometry

    story.append(Paragraph("1. Inngangsdata", styles["SectionHeader"]))
    story.append(HRFlowable(width="100%", thickness=1, color=NVE_BLUE))
    story.append(Spacer(1, 4 * mm))

    # Geometry table
    story.append(Paragraph("Geometri", styles["SubHeader"]))
    geom_data = [
        ["Parameter", "Symbol", "Verdi", "Enhet"],
        ["Dammhøyde", "H", f"{g.dam_height}", "m"],
        ["Kronebrede", "B", f"{g.crest_width}", "m"],
        ["Oppstrøms skråning (horiz.)", "n_u", f"1:{g.upstream_slope}", "–"],
        ["Nedstrøms skråning (horiz.)", "n_d", f"1:{g.downstream_slope}", "–"],
        ["Kote dambunn", "–", f"{g.dam_base_elevation}", "m.o.h."],
        ["HRV", "HRV", f"{g.hrv}", "m.o.h."],
        ["DFV", "DFV", f"{g.dfv}", "m.o.h."],
        ["MFV", "MFV", f"{g.mfv}", "m.o.h."],
        ["Konsekvensklasse", "KK", f"{g.consequence_class}", "–"],
        ["Kronenivå (beregnet)", "–", f"{g.dam_base_elevation + g.dam_height:.1f}", "m.o.h."],
    ]
    story.append(_make_table(geom_data))
    story.append(Spacer(1, 4 * mm))

    # Material table
    story.append(Paragraph("Materialer", styles["SubHeader"]))
    mat_data = [
        ["Material", "φ' [°]", "c' [kPa]", "γ_dry", "γ_moist", "γ_sat", "γ' [kN/m³]"],
        [inputs.core_material.name,
         f"{inputs.core_material.friction_angle}",
         f"{inputs.core_material.cohesion}",
         f"{inputs.core_material.unit_weight_dry}",
         f"{inputs.core_material.unit_weight_moist}",
         f"{inputs.core_material.unit_weight_sat}",
         f"{inputs.core_material.unit_weight_sub}"],
        [inputs.rockfill_material.name,
         f"{inputs.rockfill_material.friction_angle}",
         f"{inputs.rockfill_material.cohesion}",
         f"{inputs.rockfill_material.unit_weight_dry}",
         f"{inputs.rockfill_material.unit_weight_moist}",
         f"{inputs.rockfill_material.unit_weight_sat}",
         f"{inputs.rockfill_material.unit_weight_sub}"],
    ]
    story.append(_make_table(mat_data))
    story.append(Spacer(1, 4 * mm))

    # Filter grain sizes
    story.append(Paragraph("Kornfordeling – filter og overgangssone", styles["SubHeader"]))
    filt_data = [
        ["Material", "D5", "D10", "D15", "D60", "D85", "D90", "D100", "Finstoff %"],
    ]
    for mat in [inputs.filter_material, inputs.transition_material]:
        filt_data.append([
            mat.name,
            f"{mat.d5}", f"{mat.d10}", f"{mat.d15}",
            f"{mat.d60}", f"{mat.d85}", f"{mat.d90}",
            f"{mat.d100}", f"{mat.fines_content}",
        ])
    story.append(_make_table(filt_data))
    story.append(Spacer(1, 4 * mm))

    # Wave and seepage
    story.append(Paragraph("Bølgedata og lekkasje", styles["SubHeader"]))
    wave_data = [
        ["Parameter", "Symbol", "Verdi", "Enhet"],
        ["Signifikant bølgehøyde", "Hs", f"{inputs.wave_data.significant_wave_height}", "m"],
        ["Vindshastighet", "U", f"{inputs.wave_data.wind_speed}", "m/s"],
        ["Fetclengde", "F", f"{inputs.wave_data.fetch_length}", "m"],
        ["Permeabilitet kjerne", "k_kjerne", f"{inputs.seepage_permeability_core:.2e}", "m/s"],
        ["Permeabilitet fundament", "k_fund", f"{inputs.seepage_permeability_foundation:.2e}", "m/s"],
        ["Kjernebrede ved HRV", "B_kjerne", f"{inputs.core_width_hrv}", "m"],
        ["Forventet setning", "–", f"{inputs.expected_settlement_fraction * 100:.1f}", "% av H"],
    ]
    story.append(_make_table(wave_data))

    return story


def _make_table(data: list, col_widths=None) -> Table:
    """Create a styled data table."""
    if col_widths is None:
        n_cols = len(data[0])
        total = 18 * cm
        col_widths = [total / n_cols] * n_cols

    t = Table(data, colWidths=col_widths)
    style = [
        ("BACKGROUND", (0, 0), (-1, 0), NVE_BLUE),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("GRID", (0, 0), (-1, -1), 0.3, MID_GREY),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT_GREY]),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
    ]
    t.setStyle(TableStyle(style))
    return t


def _results_section(results: AnalysisResults, styles) -> list:
    story = []
    story.append(Paragraph("2. Kontrollresultater", styles["SectionHeader"]))
    story.append(HRFlowable(width="100%", thickness=1, color=NVE_BLUE))
    story.append(Spacer(1, 4 * mm))

    categories = [
        ("2.1 Fribord (§3.1)", results.freeboard),
        ("2.2 Kronebrede (§3.2.2)", results.crest_width),
        ("2.3 Oppstrøms skråningsvern (§2.4)", results.riprap),
        ("2.4 Geoteknisk stabilitet (§2.3)", results.stability),
        ("2.5 Filterkriterier (§2.6)", results.filter_criteria),
        ("2.6 Lekkasje (§2.7)", results.seepage),
        ("2.7 Setninger (§2.8)", results.settlement),
        ("2.8 Nedstrøms erosjonssikring (§3.2.4)", results.overtopping_resistance),
    ]

    for section_title, checks in categories:
        if not checks:
            continue

        all_pass = all(c.passed for c in checks)
        status_icon = "✓" if all_pass else "✗"
        color = PASS_GREEN if all_pass else FAIL_RED

        story.append(Paragraph(
            f'<font color="#{color.hexval()[2:]}">{status_icon}</font> {section_title}',
            styles["SubHeader"]
        ))

        tbl_data = [["Kontroll", "Verdi", "Grense", "Enhet", "Status", "Merknad"]]
        col_w = [5.5 * cm, 2 * cm, 2 * cm, 1.5 * cm, 1.5 * cm, 5.5 * cm]

        for chk in checks:
            status_para = Paragraph(
                f'<b>{chk.status}</b>',
                ParagraphStyle(
                    "cs",
                    fontSize=8,
                    textColor=PASS_GREEN if chk.passed else FAIL_RED,
                    fontName="Helvetica-Bold",
                    alignment=TA_CENTER,
                )
            )
            tbl_data.append([
                Paragraph(chk.name, ParagraphStyle("cn", fontSize=7.5, fontName="Helvetica", leading=10)),
                str(chk.value),
                str(chk.limit),
                chk.unit,
                status_para,
                Paragraph(chk.note, ParagraphStyle("cn2", fontSize=7, fontName="Helvetica-Oblique",
                                                    textColor=NVE_GREY, leading=9)),
            ])

        t = Table(tbl_data, colWidths=col_w, repeatRows=1)
        style = [
            ("BACKGROUND", (0, 0), (-1, 0), NVE_BLUE),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, 0), 8),
            ("GRID", (0, 0), (-1, -1), 0.3, MID_GREY),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT_GREY]),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("TOPPADDING", (0, 0), (-1, -1), 3),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ]
        # Highlight failed rows
        for i, chk in enumerate(checks):
            if not chk.passed:
                style.append(("BACKGROUND", (0, i + 1), (-2, i + 1), colors.HexColor("#FFE5E5")))
        t.setStyle(TableStyle(style))

        story.append(KeepTogether([t, Spacer(1, 4 * mm)]))

    return story


def _disclaimer(styles) -> list:
    story = []
    story.append(HRFlowable(width="100%", thickness=0.5, color=MID_GREY))
    story.append(Spacer(1, 3 * mm))
    story.append(Paragraph(
        "<b>Merknader:</b> Denne rapporten er generert automatisk basert på forenklede beregningsmetoder "
        "i henhold til NVE Veileder for fyllingsdammer (4/2012). Stabilitetsanalysen er basert på "
        "uendelig skråningstilnærming (infinite slope) som screening-verktøy. For endelig prosjektering "
        "kreves fullstendig lamellemetode (Bishop, Janbu) og FEM/FDM for lekkasjeberegninger. "
        "Resultatene erstatter ikke faglig geoteknisk vurdering.",
        ParagraphStyle("disc", fontSize=7.5, textColor=NVE_GREY, fontName="Helvetica-Oblique",
                       leading=10, spaceAfter=3)
    ))
    story.append(Paragraph(
        f"Generert: {datetime.now().strftime('%d.%m.%Y %H:%M')} | "
        "NVE Dam Analyser v1.0 | Basert på damsikkerhetsforskriften §§ 5-10 og 6-1",
        ParagraphStyle("ft", fontSize=7, textColor=NVE_GREY, fontName="Helvetica", alignment=TA_CENTER)
    ))
    return story


def generate_pdf(inputs: DamInputs, results: AnalysisResults, project_name: str = "Fyllingsdamprosjekt") -> bytes:
    """Generate a PDF report and return as bytes."""
    buffer = io.BytesIO()

    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=2 * cm,
        rightMargin=2 * cm,
        topMargin=2 * cm,
        bottomMargin=2 * cm,
        title=f"Stabilitetsanalyse – {project_name}",
        author="NVE Dam Analyser",
        subject="Fyllingsdammer – §§ 5-10 og 6-1",
    )

    styles = _styles()
    story = []

    # Header
    story.append(_header_table(project_name, styles))
    story.append(Spacer(1, 6 * mm))

    # Title block
    story.append(Paragraph("Stabilitetsanalyse – Fyllingsdammer", styles["ReportTitle"]))
    story.append(Paragraph(
        f"Prosjekt: <b>{project_name}</b> | "
        f"Konsekvensklasse: <b>{inputs.geometry.consequence_class}</b> | "
        f"Dammhøyde: <b>{inputs.geometry.dam_height} m</b>",
        styles["ReportSubtitle"]
    ))
    story.append(Spacer(1, 4 * mm))

    # Summary
    story.append(_summary_table(results, styles))
    story.append(Spacer(1, 6 * mm))

    # Input data
    story.extend(_input_table(inputs, styles))
    story.append(Spacer(1, 6 * mm))

    # Results
    story.extend(_results_section(results, styles))

    # Disclaimer
    story.extend(_disclaimer(styles))

    doc.build(story)
    pdf_bytes = buffer.getvalue()
    buffer.close()
    return pdf_bytes
