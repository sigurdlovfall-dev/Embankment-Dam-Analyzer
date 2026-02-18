"""
NVE Embankment Dam Stability Analysis App
Based on: Veileder for fyllingsdammer (NVE 4/2012)
Checks: §§ 5-10 and 6-1 of forskrift om sikkerhet ved vassdragsanlegg
"""

import streamlit as st
from modules.calculations import DamInputs, run_analysis
from modules.ui import (
    render_sidebar, render_geometry_tab, render_materials_tab,
    render_filter_tab, render_wave_seepage_tab, render_results,
)
from modules.report import generate_pdf
from modules.cross_section import build_cross_section, dam_geometry_from_inputs

# ---------------------------------------------------------------------------
# Page config
# ---------------------------------------------------------------------------
st.set_page_config(
    page_title="NVE Dam Analyser – Fyllingsdammer",
    page_icon="🏔️",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ---------------------------------------------------------------------------
# Sweco-inspired global CSS
# ---------------------------------------------------------------------------
st.markdown("""
<style>
  /* ---- Font & base ---- */
  html, body, [class*="css"] {
    font-family: 'Arial', 'Helvetica Neue', sans-serif;
  }

  /* ---- Top header bar ---- */
  .main-header {
    background: #1A1A1A;
    color: #FFFFFF;
    padding: 18px 28px 14px 28px;
    margin: -1rem -1rem 1.5rem -1rem;
    display: flex;
    align-items: center;
    gap: 18px;
  }
  .main-header .logo-mark {
    font-size: 28px;
    font-weight: 900;
    color: #E85D04;
    letter-spacing: -1px;
  }
  .main-header .title-block h1 {
    font-size: 20px;
    font-weight: 700;
    color: #FFFFFF;
    margin: 0;
    padding: 0;
  }
  .main-header .title-block p {
    font-size: 11px;
    color: #C8C8C8;
    margin: 2px 0 0 0;
  }

  /* ---- Section headings ---- */
  h2, h3 { color: #1A1A1A !important; }

  /* ---- Tabs ---- */
  .stTabs [data-baseweb="tab-list"] {
    border-bottom: 2px solid #E85D04;
    gap: 4px;
  }
  .stTabs [data-baseweb="tab"] {
    background: #F5F5F5;
    color: #32373C;
    border-radius: 4px 4px 0 0;
    padding: 8px 18px;
    font-weight: 600;
    font-size: 13px;
    border: 1px solid #C8C8C8;
    border-bottom: none;
  }
  .stTabs [aria-selected="true"] {
    background: #E85D04 !important;
    color: #FFFFFF !important;
    border-color: #E85D04 !important;
  }

  /* ---- Buttons ---- */
  .stButton > button[kind="primary"] {
    background-color: #E85D04 !important;
    color: #FFFFFF !important;
    border: none !important;
    border-radius: 4px !important;
    font-weight: 700 !important;
    font-size: 14px !important;
    padding: 10px 24px !important;
  }
  .stButton > button[kind="primary"]:hover {
    background-color: #C44E03 !important;
  }
  .stButton > button:not([kind="primary"]) {
    border: 2px solid #E85D04 !important;
    color: #E85D04 !important;
    background: #FFFFFF !important;
    border-radius: 4px !important;
    font-weight: 600 !important;
  }

  /* ---- Metrics ---- */
  [data-testid="stMetricValue"] {
    font-size: 16px !important;
    font-weight: 700 !important;
    color: #1A1A1A !important;
  }

  /* ---- Info / success / error boxes ---- */
  .stSuccess { border-left: 4px solid #2D6A4F !important; }
  .stError   { border-left: 4px solid #E85D04 !important; }
  .stInfo    { border-left: 4px solid #0077B6 !important; }

  /* ---- Sidebar ---- */
  [data-testid="stSidebar"] {
    background: #1A1A1A !important;
  }
  [data-testid="stSidebar"] * {
    color: #F5F5F5 !important;
  }
  [data-testid="stSidebar"] .stMarkdown a {
    color: #FB8500 !important;
  }

  /* ---- Input fields ---- */
  input[type="number"], .stTextInput input {
    border: 1px solid #C8C8C8 !important;
    border-radius: 3px !important;
    padding: 4px 8px !important;
    font-size: 13px !important;
  }
  input[type="number"]:focus, .stTextInput input:focus {
    border-color: #E85D04 !important;
    box-shadow: 0 0 0 2px rgba(232,93,4,0.15) !important;
  }

  /* ---- Compact number input labels ---- */
  [data-testid="stNumberInput"] label,
  [data-testid="stSelectbox"] label,
  [data-testid="stSlider"] label {
    font-size: 12px !important;
    margin-bottom: 0px !important;
  }
  [data-testid="stNumberInput"],
  [data-testid="stSelectbox"] {
    margin-bottom: -6px !important;
  }

  /* ---- Expanders ---- */
  .streamlit-expanderHeader {
    font-weight: 600;
    color: #1A1A1A;
    background: #F5F5F5;
    border-left: 3px solid #E85D04;
  }

  /* ---- Cross-section info box ---- */
  .cs-info-box {
    background: #F5F5F5;
    border-left: 4px solid #E85D04;
    padding: 10px 16px;
    border-radius: 0 4px 4px 0;
    font-size: 12px;
    color: #32373C;
    margin-bottom: 8px;
  }

  /* ---- Results drag hint ---- */
  .drag-hint {
    background: #1A1A1A;
    color: #F5F5F5;
    padding: 6px 14px;
    border-radius: 4px;
    font-size: 11px;
    display: inline-block;
    margin-bottom: 8px;
  }
  .drag-hint span { color: #E85D04; font-weight: 700; }
</style>
""", unsafe_allow_html=True)

# ---------------------------------------------------------------------------
# Header
# ---------------------------------------------------------------------------
st.markdown("""
<div class="main-header">
  <div class="logo-mark">◆</div>
  <div class="title-block">
    <h1>Fyllingsdammer – Stabilitetsanalyse</h1>
    <p>NVE Veileder nr. 4/2012 · §§ 5-10 og 6-1 · Damsikkerhetsforskriften</p>
  </div>
</div>
""", unsafe_allow_html=True)

# ---------------------------------------------------------------------------
# Sidebar
# ---------------------------------------------------------------------------
render_sidebar()

# ---------------------------------------------------------------------------
# Project name + layout split
# ---------------------------------------------------------------------------
left_col, right_col = st.columns([0.42, 0.58], gap="large")

with left_col:
    project_name = st.text_input("Project name", value="Dam Project 1", max_chars=80)
    st.markdown("---")

    # Input tabs
    tab1, tab2, tab3, tab4 = st.tabs([
        "📐 Geometry",
        "🪨 Materials",
        "🔵 Filter zones",
        "🌊 Wave & Seepage",
    ])

    with tab1:
        geometry = render_geometry_tab()

    with tab2:
        core_material, rockfill_material = render_materials_tab()

    with tab3:
        filter_material, transition_material = render_filter_tab()

    with tab4:
        wave_data, k_core, k_found, core_width, settlement_frac = render_wave_seepage_tab()

    st.markdown("---")
    col_run, col_dl = st.columns([1, 1])
    with col_run:
        run_btn = st.button("▶  Run Analysis", type="primary", use_container_width=True)

# ---------------------------------------------------------------------------
# Assemble inputs
# ---------------------------------------------------------------------------
inputs = DamInputs(
    geometry=geometry,
    core_material=core_material,
    filter_material=filter_material,
    transition_material=transition_material,
    rockfill_material=rockfill_material,
    wave_data=wave_data,
    seepage_permeability_core=k_core,
    seepage_permeability_foundation=k_found,
    core_width_hrv=core_width,
    expected_settlement_fraction=settlement_frac,
)

# ---------------------------------------------------------------------------
# Right column: INTERACTIVE CROSS-SECTION
# ---------------------------------------------------------------------------
with right_col:
    st.markdown("### Cross-section")

    st.markdown("""
    <div class="cs-info-box">
      <b>Interactive cross-section</b> — updates live as you edit inputs.<br>
      Use the <b style='color:#E85D04'>Edit geometry</b> sliders below to drag-adjust the dam profile,
      or edit values directly in the input tabs on the left.
    </div>
    """, unsafe_allow_html=True)

    # Drag-edit overrides (live sliders that simulate dragging)
    with st.expander("✏️  Edit geometry (drag-to-adjust)", expanded=False):
        st.caption("These sliders mirror the geometry inputs — adjust here for quick visual iteration.")
        drag_col1, drag_col2 = st.columns(2)
        with drag_col1:
            drag_H = st.slider("Dam height H [m]", 5.0, 150.0,
                                float(geometry.dam_height), 0.5, key="drag_H")
            drag_B = st.slider("Crest width B [m]", 3.0, 20.0,
                                float(geometry.crest_width), 0.5, key="drag_B")
            drag_core = st.slider("Core width at HRV [m]", 2.0, 20.0,
                                   float(core_width), 0.5, key="drag_core")
        with drag_col2:
            drag_n_u = st.slider("Upstream slope 1:n", 1.0, 5.0,
                                  float(geometry.upstream_slope), 0.25, key="drag_nu")
            drag_n_d = st.slider("Downstream slope 1:n", 1.0, 5.0,
                                  float(geometry.downstream_slope), 0.25, key="drag_nd")
            drag_hw = st.slider("Water level (% of H)", 0, 100,
                                 int(min((geometry.hrv - geometry.dam_base_elevation) / geometry.dam_height * 100, 100)),
                                 key="drag_hw")

    # Build cross-section geometry using drag values (override inputs)
    from modules.calculations import DamGeometry as DG
    from modules.cross_section import CrossSectionGeometry

    drag_geom = DG(
        dam_height=drag_H,
        crest_width=drag_B,
        upstream_slope=drag_n_u,
        downstream_slope=drag_n_d,
        hrv=geometry.dam_base_elevation + drag_H * drag_hw / 100,
        dfv=geometry.dfv,
        mfv=geometry.mfv,
        dam_base_elevation=geometry.dam_base_elevation,
        consequence_class=geometry.consequence_class,
    )

    cs_geom = dam_geometry_from_inputs(drag_geom, core_width_hrv=drag_core,
                                        camber=settlement_frac * drag_H)
    fig = build_cross_section(cs_geom)

    # Render with full width and good height
    st.plotly_chart(fig, use_container_width=True, config={
        "displayModeBar": True,
        "modeBarButtonsToRemove": ["select2d", "lasso2d", "autoScale2d"],
        "displaylogo": False,
        "scrollZoom": True,
        "toImageButtonOptions": {
            "format": "png",
            "filename": "dam_cross_section",
            "height": 600,
            "width": 1200,
            "scale": 2,
        },
    })

    # Quick geometry summary below chart
    H = drag_H
    n_u = drag_n_u
    n_d = drag_n_d
    base_w = n_u * H + drag_B + n_d * H
    from modules.calculations import required_crest_width
    B_req = required_crest_width(H, geometry.consequence_class)

    st.markdown("""
    <div style='display:flex; gap:12px; flex-wrap:wrap; margin-top:8px;'>
    """ + "".join([
        f"<div style='background:#1A1A1A; color:#F5F5F5; padding:6px 14px; border-radius:4px; font-size:11px;'>"
        f"<span style='color:#E85D04; font-weight:700;'>{label}</span><br>{value}</div>"
        for label, value in [
            ("Dam height", f"{H:.1f} m"),
            ("Base width", f"{base_w:.1f} m"),
            ("Crest width", f"{drag_B:.1f} m (req. {B_req:.1f} m)"),
            ("Up. slope", f"1:{n_u}"),
            ("Down. slope", f"1:{n_d}"),
            ("Water level", f"{drag_hw}% of H"),
        ]
    ]) + "</div>", unsafe_allow_html=True)

# ---------------------------------------------------------------------------
# Run analysis and show results (full width below)
# ---------------------------------------------------------------------------
if run_btn:
    with st.spinner("Running NVE checks..."):
        results = run_analysis(inputs)
    st.session_state["results"] = results
    st.session_state["inputs"] = inputs
    st.session_state["project_name"] = project_name

if "results" in st.session_state:
    results = st.session_state["results"]
    inputs_cached = st.session_state["inputs"]
    project_cached = st.session_state.get("project_name", project_name)

    st.markdown("---")
    render_results(results)

    with col_dl:
        with st.spinner("Generating PDF..."):
            pdf_bytes = generate_pdf(inputs_cached, results, project_cached)
        st.download_button(
            label="📄 Download PDF Report",
            data=pdf_bytes,
            file_name=f"dam_analysis_{project_cached.replace(' ', '_')}.pdf",
            mime="application/pdf",
            use_container_width=True,
        )
else:
    with left_col:
        st.info("Fill in the inputs above, then click **Run Analysis** to see results.")

# ---------------------------------------------------------------------------
# Footer
# ---------------------------------------------------------------------------
st.markdown("""
<div style='margin-top:2rem; padding:12px 0; border-top:2px solid #E85D04;
     font-size:11px; color:#6D6E71; text-align:center;'>
  NVE Dam Analyser &nbsp;·&nbsp; Based on <em>Veileder for fyllingsdammer</em> (NVE 4/2012)
  &nbsp;·&nbsp; For preliminary design screening only
  &nbsp;·&nbsp; Final design requires full geotechnical analysis
</div>
""", unsafe_allow_html=True)
