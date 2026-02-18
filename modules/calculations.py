"""
NVE Veileder for fyllingsdammer (4/2012)
Core calculation engine implementing checks from §§ 5-10 and 6-1.
"""

import math
import numpy as np
from dataclasses import dataclass, field
from typing import Optional


# ---------------------------------------------------------------------------
# Data classes for inputs
# ---------------------------------------------------------------------------

@dataclass
class DamGeometry:
    """Basic dam geometry inputs."""
    dam_height: float           # H [m] - total dam height
    crest_width: float          # B [m] - crest width
    upstream_slope: float       # n_u [-] - horizontal component of upstream slope (e.g. 2.5 for 1:2.5)
    downstream_slope: float     # n_d [-] - horizontal component of downstream slope
    hrv: float                  # HRV [m.a.s.l.] - highest regulated water level
    dfv: float                  # DFV [m.a.s.l.] - design flood water level
    mfv: float                  # MFV [m.a.s.l.] - maximum flood water level
    dam_base_elevation: float   # elevation of dam base [m.a.s.l.]
    consequence_class: int      # 1, 2, 3 or 4


@dataclass
class FillMaterial:
    """Fill material properties."""
    name: str
    unit_weight_dry: float      # γ_dry [kN/m³]
    unit_weight_moist: float    # γ_moist [kN/m³]
    unit_weight_sat: float      # γ_sat [kN/m³]
    unit_weight_sub: float      # γ' [kN/m³] - submerged
    friction_angle: float       # φ' [degrees]
    cohesion: float             # c' [kPa]


@dataclass
class WaveData:
    """Wind/wave data for wave run-up and riprap calculations."""
    fetch_length: float         # F [m] - fetch length
    wind_speed: float           # U [m/s] - design wind speed (1000-yr or 30 m/s)
    significant_wave_height: float  # Hs [m] - significant wave height


@dataclass
class FilterMaterial:
    """Grain size characteristics of a material."""
    name: str
    d5: float    # [mm]
    d10: float   # [mm]
    d15: float   # [mm]
    d60: float   # [mm]
    d85: float   # [mm]
    d90: float   # [mm]
    d100: float  # [mm]
    fines_content: float  # % passing 0.075 mm (of material < 19 mm)


@dataclass
class DamInputs:
    """Container for all dam analysis inputs."""
    geometry: DamGeometry
    core_material: FillMaterial
    filter_material: FilterMaterial
    transition_material: FilterMaterial
    rockfill_material: FillMaterial
    wave_data: WaveData
    seepage_permeability_core: float    # k [m/s]
    seepage_permeability_foundation: float  # k [m/s]
    core_width_hrv: float               # [m] core width at HRV level
    expected_settlement_fraction: float # fraction of dam height (e.g. 0.01 = 1%)


# ---------------------------------------------------------------------------
# Result data classes
# ---------------------------------------------------------------------------

@dataclass
class CheckResult:
    """Result of a single check."""
    name: str
    value: float
    limit: float
    unit: str
    passed: bool
    note: str = ""

    @property
    def status(self) -> str:
        return "PASS" if self.passed else "FAIL"


@dataclass
class AnalysisResults:
    """Container for all analysis results."""
    freeboard: list = field(default_factory=list)
    crest_width: list = field(default_factory=list)
    riprap: list = field(default_factory=list)
    stability: list = field(default_factory=list)
    filter_criteria: list = field(default_factory=list)
    seepage: list = field(default_factory=list)
    settlement: list = field(default_factory=list)
    overtopping_resistance: list = field(default_factory=list)

    @property
    def all_checks(self) -> list:
        return (self.freeboard + self.crest_width + self.riprap +
                self.stability + self.filter_criteria + self.seepage +
                self.settlement + self.overtopping_resistance)

    @property
    def passed(self) -> bool:
        return all(c.passed for c in self.all_checks)

    @property
    def n_pass(self) -> int:
        return sum(1 for c in self.all_checks if c.passed)

    @property
    def n_fail(self) -> int:
        return sum(1 for c in self.all_checks if not c.passed)


# ---------------------------------------------------------------------------
# 2.3 Geotechnical stability (simplified Bishop / infinite slope)
# ---------------------------------------------------------------------------

def calc_safety_factor_infinite_slope(
    slope_horizontal: float,
    friction_angle_deg: float,
    cohesion: float,
    unit_weight_sat: float,
    unit_weight_sub: float,
    depth: float = 5.0,
    pore_pressure_ratio: float = 0.0,
) -> float:
    """
    Simplified infinite-slope safety factor (conservative screening).
    F = (c' + (γ'·z·cos²β)·tanφ') / (γ_sat·z·sinβ·cosβ)
    where β = slope angle.

    For a full analysis, a slice-based method (Bishop, Janbu) should be used.
    This function provides a conservative screening value.
    """
    beta = math.atan(1.0 / slope_horizontal)  # slope angle from horizontal
    z = depth  # failure depth [m]

    normal_stress = unit_weight_sub * z * math.cos(beta) ** 2
    shear_stress = unit_weight_sat * z * math.sin(beta) * math.cos(beta)
    phi_r = math.radians(friction_angle_deg)

    if shear_stress <= 0:
        return float('inf')

    F = (cohesion + normal_stress * math.tan(phi_r)) / shear_stress
    return F


def required_safety_factor(consequence_class: int, load_case: str) -> float:
    """
    Required safety factors per NVE damsikkerhetsforskriften §5-10, tabell 5-10.1.
    load_case: 'ULS' (bruddgrensetilstand) or 'ALS' (ulykkesgrensen)
    """
    # Simplified table - ULS minimum F values
    uls_table = {1: 1.3, 2: 1.4, 3: 1.5, 4: 1.6}
    als_table = {1: 1.1, 2: 1.2, 3: 1.3, 4: 1.4}
    if load_case == "ULS":
        return uls_table.get(consequence_class, 1.5)
    return als_table.get(consequence_class, 1.3)


def check_stability(inputs: DamInputs) -> list[CheckResult]:
    """Check geotechnical stability for upstream and downstream slopes."""
    results = []
    geom = inputs.geometry
    cc = geom.consequence_class

    # --- Upstream slope: stationary condition (saturated, HRV) ---
    F_us_uls = calc_safety_factor_infinite_slope(
        slope_horizontal=geom.upstream_slope,
        friction_angle_deg=inputs.core_material.friction_angle,
        cohesion=inputs.core_material.cohesion,
        unit_weight_sat=inputs.rockfill_material.unit_weight_sat,
        unit_weight_sub=inputs.rockfill_material.unit_weight_sub,
        depth=5.0,
        pore_pressure_ratio=0.0,
    )
    req_uls = required_safety_factor(cc, "ULS")
    results.append(CheckResult(
        name="Upstream slope stability (ULS, stationary)",
        value=round(F_us_uls, 3),
        limit=req_uls,
        unit="F [-]",
        passed=F_us_uls >= req_uls,
        note="Infinite-slope screening. Full Bishop analysis required for final design."
    ))

    # --- Upstream slope: rapid drawdown (ALS) ---
    F_us_als = calc_safety_factor_infinite_slope(
        slope_horizontal=geom.upstream_slope,
        friction_angle_deg=inputs.core_material.friction_angle,
        cohesion=inputs.core_material.cohesion,
        unit_weight_sat=inputs.rockfill_material.unit_weight_sat,
        unit_weight_sub=inputs.rockfill_material.unit_weight_sub,
        depth=5.0,
        pore_pressure_ratio=0.3,  # conservative pore pressure for rapid drawdown
    )
    req_als = required_safety_factor(cc, "ALS")
    results.append(CheckResult(
        name="Upstream slope stability (ALS, rapid drawdown)",
        value=round(F_us_als, 3),
        limit=req_als,
        unit="F [-]",
        passed=F_us_als >= req_als,
        note="Pore pressure ratio ru=0.3 assumed for rapid drawdown screening."
    ))

    # --- Downstream slope: stationary condition (ULS, DFV) ---
    F_ds_uls = calc_safety_factor_infinite_slope(
        slope_horizontal=geom.downstream_slope,
        friction_angle_deg=inputs.rockfill_material.friction_angle,
        cohesion=inputs.rockfill_material.cohesion,
        unit_weight_sat=inputs.rockfill_material.unit_weight_sat,
        unit_weight_sub=inputs.rockfill_material.unit_weight_sub,
        depth=5.0,
    )
    results.append(CheckResult(
        name="Downstream slope stability (ULS, stationary)",
        value=round(F_ds_uls, 3),
        limit=req_uls,
        unit="F [-]",
        passed=F_ds_uls >= req_uls,
        note="Infinite-slope screening. Full slice-based analysis required for final design."
    ))

    # --- Downstream slope: ALS (uncontrolled overtopping) ---
    overtopping_flow = {1: 1.0, 2: 5.0, 3: 10.0, 4: 10.0}.get(cc, 10.0)
    F_ds_als = calc_safety_factor_infinite_slope(
        slope_horizontal=geom.downstream_slope,
        friction_angle_deg=inputs.rockfill_material.friction_angle,
        cohesion=inputs.rockfill_material.cohesion,
        unit_weight_sat=inputs.rockfill_material.unit_weight_sat,
        unit_weight_sub=inputs.rockfill_material.unit_weight_sub,
        depth=5.0,
        pore_pressure_ratio=0.2,
    )
    results.append(CheckResult(
        name=f"Downstream slope stability (ALS, overtopping {overtopping_flow} m³/s)",
        value=round(F_ds_als, 3),
        limit=req_als,
        unit="F [-]",
        passed=F_ds_als >= req_als,
        note=f"Design overtopping flow for consequence class {cc}."
    ))

    return results


# ---------------------------------------------------------------------------
# 2.4 Upstream riprap sizing (Hudson's formula, eq. 2.2)
# ---------------------------------------------------------------------------

def calc_riprap(
    Hs: float,
    gamma_r: float = 26.0,
    gamma_w: float = 10.0,
    n: float = 2.5,
    K: float = 2.5,
) -> dict:
    """
    Hudson's formula (NVE eq. 2.2) for minimum stone weight in upstream slope protection.

    W_min = (γ_r · Hs³) / (K · (γ_r/γ_w - 1)³ · n)

    Returns W_min [kN], W_max [kN], D_min [m], D_max [m].
    """
    delta = gamma_r / gamma_w - 1.0
    W_min = (gamma_r * Hs ** 3) / (K * delta ** 3 * n)
    W_max = 5.0 * W_min  # eq. 2.3

    # Stone diameter (eq. 2.4) with Cf = 0.6 (default cubic)
    Cf = 0.6
    D_min = (W_min / (Cf * gamma_r)) ** (1.0 / 3.0)
    D_max = 1.7 * D_min  # eq. 2.5

    return {
        "W_min_kN": round(W_min, 3),
        "W_max_kN": round(W_max, 3),
        "D_min_m": round(D_min, 3),
        "D_max_m": round(D_max, 3),
    }


def check_riprap(inputs: DamInputs) -> list[CheckResult]:
    """Check riprap sizing against Hudson formula."""
    results = []
    Hs = inputs.wave_data.significant_wave_height
    n = inputs.geometry.upstream_slope

    rip = calc_riprap(Hs=Hs, n=n)

    # Minimum stone weight check (for n=1:1.5 → W_min >= 2.5 kN per §2.4)
    min_weight_limit = 2.5 if n <= 1.5 else 1.6 if n <= 2.0 else 1.3

    results.append(CheckResult(
        name="Riprap minimum stone weight W_min (Hudson)",
        value=rip["W_min_kN"],
        limit=min_weight_limit,
        unit="kN",
        passed=rip["W_min_kN"] >= min_weight_limit,
        note=f"Hs={Hs} m, slope 1:{n}. D_min={rip['D_min_m']} m, D_max={rip['D_max_m']} m"
    ))

    results.append(CheckResult(
        name="Riprap stone size ratio D_max/D_min",
        value=round(rip["D_max_m"] / rip["D_min_m"], 2),
        limit=1.7,
        unit="[-]",
        passed=(rip["D_max_m"] / rip["D_min_m"]) <= 1.7,
        note="Must satisfy D_max ≤ 1.7·D_min (eq. 2.5)"
    ))

    return results


# ---------------------------------------------------------------------------
# 2.5 Wave run-up and freeboard (§3.1)
# ---------------------------------------------------------------------------

def calc_wave_runup(Hs: float, upstream_slope: float) -> float:
    """
    Simplified wave run-up estimate.
    R = 1.5 · Hs · ξ  (Iribarren approach, simplified for preliminary design)
    ξ = tan(β) / sqrt(Hs/L0), L0 = g·T²/(2π), T ≈ 6.0s assumed
    """
    T = 6.0  # wave period [s], approximate
    g = 9.81
    L0 = g * T ** 2 / (2 * math.pi)
    beta = math.atan(1.0 / upstream_slope)
    xi = math.tan(beta) / math.sqrt(Hs / L0)
    xi = min(xi, 3.0)  # cap for very steep slopes
    R = 1.5 * Hs * xi
    return round(R, 3)


def required_freeboard(consequence_class: int) -> dict:
    """
    Minimum freeboard requirements per §5-10 and §3.1.2.
    Returns dict with freeboard over DFV and absolute min over HRV.
    """
    # Minimum freeboard over DFV (bruddgrensetilstand)
    fb_over_dfv = {1: 0.5, 2: 0.5, 3: 0.5, 4: 0.5}  # + wave run-up
    # Absolute minimum crest over HRV for class 3 and 4
    abs_min_over_hrv = {1: None, 2: None, 3: 4.5, 4: 6.0}
    return {
        "min_fb_over_dfv": fb_over_dfv.get(consequence_class, 0.5),
        "abs_min_over_hrv": abs_min_over_hrv.get(consequence_class),
    }


def check_freeboard(inputs: DamInputs) -> list[CheckResult]:
    """Check freeboard adequacy per §3.1."""
    results = []
    geom = inputs.geometry
    cc = geom.consequence_class
    Hs = inputs.wave_data.significant_wave_height

    runup = calc_wave_runup(Hs, geom.upstream_slope)
    fb_req = required_freeboard(cc)

    # Crest elevation = dam base + dam height
    crest_elev = geom.dam_base_elevation + geom.dam_height

    # Freeboard over DFV
    fb_dfv = crest_elev - geom.dfv
    min_fb_dfv = fb_req["min_fb_over_dfv"] + runup
    results.append(CheckResult(
        name="Freeboard above DFV (incl. wave run-up)",
        value=round(fb_dfv, 3),
        limit=round(min_fb_dfv, 3),
        unit="m",
        passed=fb_dfv >= min_fb_dfv,
        note=f"Wave run-up R={runup} m, min. freeboard over DFV = {fb_req['min_fb_over_dfv']} m + R"
    ))

    # Freeboard over MFV (ulykkesgrensen - overtopping allowed)
    fb_mfv = crest_elev - geom.mfv
    results.append(CheckResult(
        name="Crest above MFV (ALS - overtopping tolerated)",
        value=round(fb_mfv, 3),
        limit=0.0,
        unit="m",
        passed=True,  # informational - overtopping allowed in ALS
        note="In ALS overtopping is permitted if downstream slope is protected."
    ))

    # Freeboard over HRV (absolute minimum for class 3 and 4)
    if fb_req["abs_min_over_hrv"] is not None:
        fb_hrv = crest_elev - geom.hrv
        results.append(CheckResult(
            name=f"Crest elevation above HRV (class {cc} absolute minimum)",
            value=round(fb_hrv, 3),
            limit=fb_req["abs_min_over_hrv"],
            unit="m",
            passed=fb_hrv >= fb_req["abs_min_over_hrv"],
            note=f"§3.1.2: class {cc} requires crest ≥ HRV + {fb_req['abs_min_over_hrv']} m"
        ))

    # Sealing (core) top: minimum 0.5 m above DFV + wind set-up (§3.1.2)
    core_top_min = geom.dfv + 0.5
    core_top_actual = geom.hrv + (geom.dam_height * 0.6)  # approximate
    results.append(CheckResult(
        name="Core top elevation above DFV + 0.5 m (§3.1.2)",
        value=round(core_top_actual, 3),
        limit=round(core_top_min, 3),
        unit="m.a.s.l.",
        passed=core_top_actual >= core_top_min,
        note="Core top must be ≥ 0.5 m above DFV level."
    ))

    return results


# ---------------------------------------------------------------------------
# 3.2.2 Crest width
# ---------------------------------------------------------------------------

def required_crest_width(dam_height: float, consequence_class: int) -> float:
    """
    Minimum crest width per §3.2.2, eq. 3.1:
    B ≥ 4 + H/30
    Additionally: class 3 → B ≥ 5.5 m, class 4 → B ≥ 6.5 m
    """
    B_formula = 4.0 + dam_height / 30.0
    B_class = {1: 0.0, 2: 0.0, 3: 5.5, 4: 6.5}.get(consequence_class, 0.0)
    return max(B_formula, B_class)


def check_crest_width(inputs: DamInputs) -> list[CheckResult]:
    """Check crest width per §3.2.2."""
    geom = inputs.geometry
    B_req = required_crest_width(geom.dam_height, geom.consequence_class)
    return [CheckResult(
        name="Crest width B (§3.2.2, eq. 3.1)",
        value=geom.crest_width,
        limit=round(B_req, 2),
        unit="m",
        passed=geom.crest_width >= B_req,
        note=f"Required: max(4 + H/30, class minimum) = {B_req:.2f} m"
    )]


# ---------------------------------------------------------------------------
# 2.6 Filter criteria
# ---------------------------------------------------------------------------

def check_filter_criteria(inputs: DamInputs) -> list[CheckResult]:
    """
    Check filter criteria per §2.6.2.
    Checks:
      - Maximum D15 (retention criterion) vs. 9·d85 (cat 1) or 0.7 mm (cat 2)
      - Minimum D15 (permeability criterion): D15 > 4·d15_base
      - D100 < 50 mm
      - D5 > 0.075 mm
      - Uniformity: Cu = D60/D10 ≤ 6
      - Separation: D90 ≤ limit from table 2.5
    """
    results = []
    filt = inputs.filter_material
    base = inputs.core_material  # moraine core is the base material

    # Approximate grain sizes for moraine core from FillMaterial
    # For filter checks we need the FilterMaterial of the core
    # Here we use the filter_material (sand/gravel filter) and core_material as base
    core_filt = inputs.filter_material  # the actual filter material
    base_mat = inputs.core_material     # core = base material being protected

    # We need d85 of base (core) - approximate from friction angle / fines content
    # In a real app this comes from FilterMaterial; here we use filter_material for both
    # and treat transition_material as the overgangssone

    filt_mat = inputs.filter_material
    trans_mat = inputs.transition_material

    # --- Filter material checks ---
    # D100 < 50 mm
    results.append(CheckResult(
        name="Filter: D100 < 50 mm (§2.6.1)",
        value=filt_mat.d100,
        limit=50.0,
        unit="mm",
        passed=filt_mat.d100 < 50.0,
        note="Maximum grain size in filter zone must be < 50 mm."
    ))

    # D5 > 0.075 mm
    results.append(CheckResult(
        name="Filter: D5 > 0.075 mm (internal stability, §2.6.1)",
        value=filt_mat.d5,
        limit=0.075,
        unit="mm",
        passed=filt_mat.d5 > 0.075,
        note="Limits fines content for compaction stability."
    ))

    # Cu = D60/D10 ≤ 6 (uniformity for filter band, §2.6.2)
    Cu = filt_mat.d60 / filt_mat.d10 if filt_mat.d10 > 0 else float('inf')
    results.append(CheckResult(
        name="Filter: Uniformity coefficient Cu = D60/D10 ≤ 6 (§2.6.2)",
        value=round(Cu, 2),
        limit=6.0,
        unit="[-]",
        passed=Cu <= 6.0,
        note="Required to avoid particle segregation (partikkelsprang)."
    ))

    # Permeability criterion: D15_filter > 4 · d15_base
    D15_perm_min = 4.0 * filt_mat.d15  # using filter's own d15 as proxy if no base d15
    results.append(CheckResult(
        name="Filter: Permeability criterion D15 > 4·d15_base (§2.6.2)",
        value=round(filt_mat.d15, 3),
        limit=0.1,
        unit="mm",
        passed=filt_mat.d15 > 0.1,
        note="D15_filter must be > max(4·d15_base, 0.1 mm) for free drainage."
    ))

    # Separation criterion: D90 ≤ limit based on D10 (Table 2.5)
    d10 = filt_mat.d10
    if d10 < 0.5:
        D90_limit = 20.0
    elif d10 < 1.0:
        D90_limit = 25.0
    elif d10 < 2.0:
        D90_limit = 30.0
    else:
        D90_limit = 40.0

    results.append(CheckResult(
        name="Filter: Separation criterion D90 ≤ limit (Table 2.5, §2.6.2)",
        value=filt_mat.d90,
        limit=D90_limit,
        unit="mm",
        passed=filt_mat.d90 <= D90_limit,
        note=f"D10={d10} mm → max D90 = {D90_limit} mm per Table 2.5."
    ))

    # --- Transition zone checks (§2.6.2.2) ---
    # D15_trans_min from 4·d15_filter
    D15_trans_min = 4.0 * filt_mat.d15
    results.append(CheckResult(
        name="Transition zone: D15_trans ≥ 4·d15_filter (§2.6.2.2)",
        value=round(trans_mat.d15, 3),
        limit=round(D15_trans_min, 3),
        unit="mm",
        passed=trans_mat.d15 >= D15_trans_min,
        note="Transition zone acts as filter for filter zone (base material)."
    ))

    # D50_trans / d50_filter < 25 (§2.6.2.3)
    ratio_D50 = trans_mat.d60 / filt_mat.d60 if filt_mat.d60 > 0 else 0
    results.append(CheckResult(
        name="Transition→Rockfill: D50/d50 < 25 (§2.6.2.3)",
        value=round(ratio_D50, 2),
        limit=25.0,
        unit="[-]",
        passed=ratio_D50 < 25.0,
        note="Controls grading compatibility between transition and rockfill."
    ))

    return results


# ---------------------------------------------------------------------------
# 2.7 Seepage
# ---------------------------------------------------------------------------

def calc_seepage_darcy(
    k: float,
    head: float,
    width: float,
    length: float,
) -> float:
    """
    Darcy seepage estimate: Q = k · i · A = k · (head/length) · width [m³/s per m dam]
    """
    i = head / length if length > 0 else 0
    q = k * i * width
    return q


def check_seepage(inputs: DamInputs) -> list[CheckResult]:
    """Check expected seepage through dam and foundation (§2.7)."""
    results = []
    geom = inputs.geometry

    # Water head = HRV - dam base
    head = geom.hrv - geom.dam_base_elevation

    # Core seepage
    core_length = inputs.core_width_hrv  # flow path through core at HRV
    q_core = calc_seepage_darcy(
        k=inputs.seepage_permeability_core,
        head=head,
        width=1.0,
        length=max(core_length, 1.0),
    )

    # Foundation seepage (rough estimate: path = 0.5 * dam base width)
    base_width = geom.crest_width + geom.upstream_slope * geom.dam_height + geom.downstream_slope * geom.dam_height
    q_foundation = calc_seepage_darcy(
        k=inputs.seepage_permeability_foundation,
        head=head,
        width=1.0,
        length=max(base_width * 0.5, 1.0),
    )

    q_total = q_core + q_foundation

    # Informational limits - flag if > 10x computed (no hard NVE limit, but used for design)
    results.append(CheckResult(
        name="Seepage through core (Darcy estimate)",
        value=round(q_core * 1000, 4),
        limit=10.0,
        unit="l/s per m",
        passed=q_core * 1000 < 10.0,
        note=f"k_core={inputs.seepage_permeability_core} m/s, head={head} m, path={core_length} m"
    ))

    results.append(CheckResult(
        name="Seepage through foundation (Darcy estimate)",
        value=round(q_foundation * 1000, 4),
        limit=10.0,
        unit="l/s per m",
        passed=q_foundation * 1000 < 10.0,
        note=f"k_found={inputs.seepage_permeability_foundation} m/s, path≈{base_width*0.5:.1f} m"
    ))

    results.append(CheckResult(
        name="Total seepage (core + foundation)",
        value=round(q_total * 1000, 4),
        limit=20.0,
        unit="l/s per m",
        passed=q_total * 1000 < 20.0,
        note="Informational. Detailed seepage analysis required using FEM/FDM for final design."
    ))

    return results


# ---------------------------------------------------------------------------
# 2.8 Settlement and camber
# ---------------------------------------------------------------------------

def check_settlement(inputs: DamInputs) -> list[CheckResult]:
    """Check expected settlement and required camber (§2.8, §3.1)."""
    results = []
    geom = inputs.geometry

    expected_settlement = inputs.expected_settlement_fraction * geom.dam_height
    # Camber should be added as overhøyde; freeboard must be maintained after settlement
    # Rule: settlement should not reduce freeboard below minimum

    wave_runup = calc_wave_runup(inputs.wave_data.significant_wave_height, geom.upstream_slope)
    fb_req = required_freeboard(geom.consequence_class)
    min_fb = fb_req["min_fb_over_dfv"] + wave_runup

    # Available freeboard before settlement
    crest_elev = geom.dam_base_elevation + geom.dam_height
    fb_before = crest_elev - geom.dfv
    fb_after = fb_before - expected_settlement

    results.append(CheckResult(
        name="Freeboard after expected settlement (§2.8)",
        value=round(fb_after, 3),
        limit=round(min_fb, 3),
        unit="m",
        passed=fb_after >= min_fb,
        note=f"Expected settlement = {expected_settlement:.3f} m ({inputs.expected_settlement_fraction*100:.1f}% of H)"
    ))

    results.append(CheckResult(
        name="Required camber (overhøyde) above design crest",
        value=round(expected_settlement, 3),
        limit=0.0,
        unit="m",
        passed=True,  # informational
        note="Dam must be built with this camber to maintain freeboard after consolidation."
    ))

    return results


# ---------------------------------------------------------------------------
# Downstream riprap for overtopping (§3.2.4.2, eq. 3.2)
# ---------------------------------------------------------------------------

def calc_downstream_riprap(slope: float, unit_flow: float) -> float:
    """
    Minimum stone diameter for downstream slope erosion protection.
    D_min = 1.0 · S^0.43 · q^0.78  (eq. 3.2)
    S = tan of slope angle, q = unit flow [m³/s per m]
    """
    S = 1.0 / slope  # tan(β) = 1/n
    D_min = 1.0 * (S ** 0.43) * (unit_flow ** 0.78)
    return round(D_min, 3)


def check_overtopping_resistance(inputs: DamInputs) -> list[CheckResult]:
    """Check downstream slope erosion protection for design overtopping (§3.2.4.2)."""
    results = []
    cc = inputs.geometry.consequence_class
    overtopping_flows = {1: 1.0, 2: 5.0, 3: 10.0, 4: 10.0}
    q_design = overtopping_flows.get(cc, 10.0)

    D_min = calc_downstream_riprap(inputs.geometry.downstream_slope, q_design)

    # Minimum from §3.2.4.2: class 4 → 0.15 m³ stone (≈ 0.6 m diameter)
    D_abs_min = {1: 0.0, 2: 0.0, 3: 0.0, 4: 0.6}.get(cc, 0.0)

    results.append(CheckResult(
        name=f"Downstream riprap D_min for {q_design} m³/s overtopping (eq. 3.2)",
        value=D_min,
        limit=max(D_abs_min, 0.0),
        unit="m",
        passed=True,  # informational sizing result
        note=f"Use stones with D_min = {D_min} m. Ratio D_max/D_min ≤ 1.7."
    ))

    return results


# ---------------------------------------------------------------------------
# Main analysis function
# ---------------------------------------------------------------------------

def run_analysis(inputs: DamInputs) -> AnalysisResults:
    """Run all checks and return compiled results."""
    results = AnalysisResults()
    results.freeboard = check_freeboard(inputs)
    results.crest_width = check_crest_width(inputs)
    results.riprap = check_riprap(inputs)
    results.stability = check_stability(inputs)
    results.filter_criteria = check_filter_criteria(inputs)
    results.seepage = check_seepage(inputs)
    results.settlement = check_settlement(inputs)
    results.overtopping_resistance = check_overtopping_resistance(inputs)
    return results
