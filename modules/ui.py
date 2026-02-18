"""
Streamlit UI for NVE Embankment Dam Stability Analysis.
"""

import streamlit as st
from modules.calculations import (
    DamGeometry, FillMaterial, WaveData, FilterMaterial, DamInputs
)


def render_sidebar() -> None:
    st.sidebar.image(
        "https://upload.wikimedia.org/wikipedia/commons/thumb/d/d9/NVE_logo.svg/320px-NVE_logo.svg.png",
        width=120,
    )
    st.sidebar.title("NVE Dam Analyser")
    st.sidebar.markdown(
        "**Veileder for fyllingsdammer** (4/2012)\n\n"
        "Checks per §§ 5-10 and 6-1 of the dam safety regulation."
    )
    st.sidebar.markdown("---")
    st.sidebar.markdown("Sections covered:")
    st.sidebar.markdown(
        "- §2.3 Geotechnical stability\n"
        "- §2.4 Upstream riprap\n"
        "- §2.5 Wave run-up & freeboard\n"
        "- §2.6 Filter criteria\n"
        "- §2.7 Seepage\n"
        "- §2.8 Settlement\n"
        "- §3.1 Freeboard\n"
        "- §3.2 Crest width\n"
        "- §3.2.4 Downstream riprap"
    )


def render_geometry_tab() -> DamGeometry:
    st.subheader("Dam Geometry")
    col1, col2 = st.columns(2)
    with col1:
        dam_height = st.number_input("Dam height H [m]", min_value=1.0, max_value=300.0, value=30.0, step=0.5)
        crest_width = st.number_input("Crest width B [m]", min_value=2.0, max_value=30.0, value=6.0, step=0.5)
        upstream_slope = st.number_input("Upstream slope (horiz. component n, 1:n)", min_value=1.0, max_value=5.0, value=2.5, step=0.25,
                                         help="e.g. 2.5 means slope 1 vertical : 2.5 horizontal")
        downstream_slope = st.number_input("Downstream slope (horiz. component n, 1:n)", min_value=1.0, max_value=5.0, value=2.0, step=0.25)
    with col2:
        dam_base_elevation = st.number_input("Dam base elevation [m.a.s.l.]", min_value=-100.0, max_value=2000.0, value=500.0, step=1.0)
        hrv = st.number_input("HRV – Highest regulated water level [m.a.s.l.]", min_value=-100.0, max_value=2000.0, value=526.0, step=0.5)
        dfv = st.number_input("DFV – Design flood water level [m.a.s.l.]", min_value=-100.0, max_value=2000.0, value=528.0, step=0.5)
        mfv = st.number_input("MFV – Maximum flood water level [m.a.s.l.]", min_value=-100.0, max_value=2000.0, value=529.0, step=0.5)

    consequence_class = st.selectbox(
        "Consequence class (konsekvensklasse)",
        options=[1, 2, 3, 4],
        index=2,
        help="Class 1 = lowest risk, Class 4 = highest risk (§3 damsikkerhetsforskriften)"
    )

    return DamGeometry(
        dam_height=dam_height,
        crest_width=crest_width,
        upstream_slope=upstream_slope,
        downstream_slope=downstream_slope,
        hrv=hrv,
        dfv=dfv,
        mfv=mfv,
        dam_base_elevation=dam_base_elevation,
        consequence_class=consequence_class,
    )


def render_materials_tab() -> tuple[FillMaterial, FillMaterial]:
    st.subheader("Fill Materials")

    st.markdown("#### Core material (tetningskjerne – morene)")
    c1, c2, c3 = st.columns(3)
    with c1:
        core_phi = st.number_input("Core friction angle φ' [°]", min_value=20.0, max_value=45.0, value=32.0, step=1.0)
        core_c = st.number_input("Core cohesion c' [kPa]", min_value=0.0, max_value=50.0, value=5.0, step=1.0)
    with c2:
        core_gd = st.number_input("Core γ_dry [kN/m³]", min_value=14.0, max_value=25.0, value=20.0, step=0.5)
        core_gm = st.number_input("Core γ_moist [kN/m³]", min_value=14.0, max_value=26.0, value=21.0, step=0.5)
    with c3:
        core_gs = st.number_input("Core γ_sat [kN/m³]", min_value=16.0, max_value=27.0, value=22.0, step=0.5)
        core_gsub = st.number_input("Core γ' submerged [kN/m³]", min_value=5.0, max_value=15.0, value=12.0, step=0.5)

    core = FillMaterial(
        name="Moraine core",
        unit_weight_dry=core_gd,
        unit_weight_moist=core_gm,
        unit_weight_sat=core_gs,
        unit_weight_sub=core_gsub,
        friction_angle=core_phi,
        cohesion=core_c,
    )

    st.markdown("---")
    st.markdown("#### Rockfill / support fill (støttefylling – sprengstein)")
    r1, r2, r3 = st.columns(3)
    with r1:
        rock_phi = st.number_input("Rockfill φ' [°]", min_value=30.0, max_value=50.0, value=42.0, step=1.0)
        rock_c = st.number_input("Rockfill c' [kPa]", min_value=0.0, max_value=10.0, value=0.0, step=1.0)
    with r2:
        rock_gd = st.number_input("Rockfill γ_dry [kN/m³]", min_value=14.0, max_value=25.0, value=18.0, step=0.5)
        rock_gm = st.number_input("Rockfill γ_moist [kN/m³]", min_value=14.0, max_value=26.0, value=19.0, step=0.5)
    with r3:
        rock_gs = st.number_input("Rockfill γ_sat [kN/m³]", min_value=16.0, max_value=27.0, value=21.0, step=0.5)
        rock_gsub = st.number_input("Rockfill γ' submerged [kN/m³]", min_value=5.0, max_value=15.0, value=11.0, step=0.5)

    rockfill = FillMaterial(
        name="Rockfill",
        unit_weight_dry=rock_gd,
        unit_weight_moist=rock_gm,
        unit_weight_sat=rock_gs,
        unit_weight_sub=rock_gsub,
        friction_angle=rock_phi,
        cohesion=rock_c,
    )

    return core, rockfill


def render_filter_tab() -> tuple[FilterMaterial, FilterMaterial]:
    st.subheader("Filter and Transition Zone Grain Sizes")
    st.info(
        "Enter characteristic grain sizes (D-values) for the filter zone and transition zone. "
        "These are used to check filter criteria per §2.6."
    )

    st.markdown("#### Filter zone (filtersone)")
    f1, f2, f3 = st.columns(3)
    with f1:
        f_d5 = st.number_input("Filter D5 [mm]", min_value=0.001, max_value=5.0, value=0.10, step=0.01, format="%.3f")
        f_d10 = st.number_input("Filter D10 [mm]", min_value=0.01, max_value=10.0, value=0.20, step=0.01, format="%.3f")
        f_d15 = st.number_input("Filter D15 [mm]", min_value=0.01, max_value=10.0, value=0.30, step=0.01, format="%.3f")
    with f2:
        f_d60 = st.number_input("Filter D60 [mm]", min_value=0.1, max_value=50.0, value=0.80, step=0.1, format="%.2f")
        f_d85 = st.number_input("Filter D85 [mm]", min_value=0.1, max_value=50.0, value=1.50, step=0.1, format="%.2f")
        f_d90 = st.number_input("Filter D90 [mm]", min_value=0.1, max_value=50.0, value=2.00, step=0.1, format="%.2f")
    with f3:
        f_d100 = st.number_input("Filter D100 [mm]", min_value=0.5, max_value=50.0, value=10.0, step=0.5, format="%.1f")
        f_fines = st.number_input("Filter fines < 0.075 mm [%]", min_value=0.0, max_value=15.0, value=2.0, step=0.5)

    filter_mat = FilterMaterial(
        name="Filter zone",
        d5=f_d5, d10=f_d10, d15=f_d15,
        d60=f_d60, d85=f_d85, d90=f_d90,
        d100=f_d100, fines_content=f_fines,
    )

    st.markdown("---")
    st.markdown("#### Transition zone (overgangssone)")
    t1, t2, t3 = st.columns(3)
    with t1:
        t_d5 = st.number_input("Trans. D5 [mm]", min_value=0.01, max_value=20.0, value=1.0, step=0.1, format="%.2f")
        t_d10 = st.number_input("Trans. D10 [mm]", min_value=0.1, max_value=50.0, value=2.0, step=0.1, format="%.2f")
        t_d15 = st.number_input("Trans. D15 [mm]", min_value=0.1, max_value=50.0, value=3.0, step=0.1, format="%.2f")
    with t2:
        t_d60 = st.number_input("Trans. D60 [mm]", min_value=1.0, max_value=100.0, value=15.0, step=1.0, format="%.1f")
        t_d85 = st.number_input("Trans. D85 [mm]", min_value=1.0, max_value=150.0, value=25.0, step=1.0, format="%.1f")
        t_d90 = st.number_input("Trans. D90 [mm]", min_value=1.0, max_value=200.0, value=30.0, step=1.0, format="%.1f")
    with t3:
        t_d100 = st.number_input("Trans. D100 [mm]", min_value=5.0, max_value=300.0, value=50.0, step=5.0, format="%.1f")
        t_fines = st.number_input("Trans. fines < 0.075 mm [%]", min_value=0.0, max_value=15.0, value=1.0, step=0.5)

    trans_mat = FilterMaterial(
        name="Transition zone",
        d5=t_d5, d10=t_d10, d15=t_d15,
        d60=t_d60, d85=t_d85, d90=t_d90,
        d100=t_d100, fines_content=t_fines,
    )

    return filter_mat, trans_mat


def render_wave_seepage_tab() -> tuple[WaveData, float, float, float, float]:
    st.subheader("Wave Data, Seepage and Settlement")

    st.markdown("#### Wave and wind data (§2.4, §2.5)")
    w1, w2, w3 = st.columns(3)
    with w1:
        fetch = st.number_input("Fetch length F [m]", min_value=10.0, max_value=100000.0, value=5000.0, step=100.0)
    with w2:
        wind_speed = st.number_input("Design wind speed U [m/s]", min_value=10.0, max_value=50.0, value=30.0, step=1.0,
                                      help="1000-yr return wind, or minimum 30 m/s per §2.4")
    with w3:
        Hs = st.number_input("Significant wave height Hs [m]", min_value=0.1, max_value=5.0, value=0.8, step=0.05,
                               help="Calculated from fetch/wind using retningslinjer for laster [4]. Enter directly here.")

    wave_data = WaveData(fetch_length=fetch, wind_speed=wind_speed, significant_wave_height=Hs)

    st.markdown("---")
    st.markdown("#### Seepage parameters (§2.7)")
    s1, s2, s3 = st.columns(3)
    with s1:
        k_core = st.number_input("Core permeability k [m/s]", min_value=1e-10, max_value=1e-4,
                                   value=1e-7, step=1e-8, format="%.2e",
                                   help="Typical moraine core: 1e-8 to 1e-6 m/s")
    with s2:
        k_found = st.number_input("Foundation permeability k [m/s]", min_value=1e-10, max_value=1e-3,
                                    value=1e-6, step=1e-7, format="%.2e")
    with s3:
        core_width = st.number_input("Core width at HRV [m]", min_value=1.0, max_value=50.0, value=4.0, step=0.5,
                                      help="Minimum 4.0 m per §3.3.1")

    st.markdown("---")
    st.markdown("#### Settlement and camber (§2.8)")
    settlement_frac = st.slider(
        "Expected settlement as fraction of dam height [%]",
        min_value=0.1, max_value=5.0, value=1.0, step=0.1,
        help="Typical values: 0.5–2% for well-compacted rockfill"
    ) / 100.0

    return wave_data, k_core, k_found, core_width, settlement_frac


def render_results(results) -> None:
    """Render analysis results with color-coded pass/fail indicators."""
    st.markdown("---")

    # Summary banner
    total = len(results.all_checks)
    n_pass = results.n_pass
    n_fail = results.n_fail

    if results.passed:
        st.success(f"ALL CHECKS PASSED ({n_pass}/{total})")
    else:
        st.error(f"{n_fail} CHECK(S) FAILED — {n_pass}/{total} passed")

    # Group results by category
    categories = [
        ("Freeboard (§3.1)", results.freeboard),
        ("Crest Width (§3.2.2)", results.crest_width),
        ("Upstream Riprap (§2.4)", results.riprap),
        ("Geotechnical Stability (§2.3)", results.stability),
        ("Filter Criteria (§2.6)", results.filter_criteria),
        ("Seepage (§2.7)", results.seepage),
        ("Settlement (§2.8)", results.settlement),
        ("Downstream Riprap / Overtopping (§3.2.4)", results.overtopping_resistance),
    ]

    for cat_name, checks in categories:
        if not checks:
            continue
        with st.expander(f"{'✅' if all(c.passed for c in checks) else '❌'} {cat_name}", expanded=True):
            for chk in checks:
                col1, col2, col3, col4 = st.columns([3, 1.5, 1.5, 1])
                with col1:
                    st.markdown(f"**{chk.name}**")
                    if chk.note:
                        st.caption(chk.note)
                with col2:
                    st.metric("Value", f"{chk.value} {chk.unit}")
                with col3:
                    st.metric("Limit", f"{chk.limit} {chk.unit}")
                with col4:
                    if chk.passed:
                        st.success(chk.status)
                    else:
                        st.error(chk.status)
                st.markdown("---")
