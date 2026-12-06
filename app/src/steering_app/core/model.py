"""Single entry point for the computational model.

``run_analysis`` reproduces steps 1-7 of ``main_steering_design.m`` exactly
(same functions, same order, same hard-coded both-direction check defaults)
and returns every result in one object.  The GUI never computes anything
itself - it only calls this function.
"""
from __future__ import annotations

import copy
import datetime as _dt
import math
from dataclasses import dataclass, field

import numpy as np

from .analysis import ackermann_analysis, optimize_trapezoid, structural_checks
from .kingpin import kingpin_moments_paper
from .params import derive_params
from .vehicle import simulate_maneuver

#: Defaults of the both-direction check, as hard-coded in main_steering_design.m
SINE_DEFAULTS = {"amp_deg": 60.0, "freq": 0.5, "tEnd": 4.0}


@dataclass
class AnalysisOptions:
    do_optimise: bool = False                 # DO_OPTIMISE in main_steering_design.m
    sine_amp_deg: float = SINE_DEFAULTS["amp_deg"]
    sine_freq: float = SINE_DEFAULTS["freq"]
    sine_tEnd: float = SINE_DEFAULTS["tEnd"]


@dataclass
class AnalysisResult:
    P: dict                       # parameters actually simulated (derived)
    inputs: dict                  # primary inputs exactly as supplied
    options: AnalysisOptions
    opt: dict                     # gamma optimisation info
    A: dict                       # Ackermann / kinematics study
    R: dict                       # main manoeuvre
    C: dict                       # structural checks, main manoeuvre
    R2: dict                      # both-direction (sine) manoeuvre
    C2: dict
    warnings: list = field(default_factory=list)
    timestamp: str = ""

    @property
    def overall_pass(self) -> bool:
        return bool(self.C["pass"] and self.C2["pass"]
                    and self.A["Rout_lock"] <= self.P["design"]["turnRadiusMax"])


def run_analysis(P_primary: dict, options: AnalysisOptions | None = None,
                 progress=None, cancel=None) -> AnalysisResult:
    """Run the complete design study.

    P_primary : primary parameters (derived fields are recomputed)
    progress  : optional callable(str) receiving the name of the current stage
    cancel    : optional callable() -> bool; True aborts with CancelledError
    """
    options = options or AnalysisOptions()
    say = progress or (lambda s: None)
    warns: set = set()

    say("Deriving geometry")
    P = derive_params(P_primary)

    say("Optimising steering-arm angle")
    Popt, opt = optimize_trapezoid(P)
    if options.do_optimise:
        P = Popt

    say("Steering kinematics and Ackermann study")
    A = ackermann_analysis(P, warnings_out=warns)

    say("Simulating manoeuvre")
    R = simulate_maneuver(P, cancel=cancel, warnings_out=warns)

    say("Cross-checking with the planar projection method")
    mask = R["theta"] < -math.radians(1)
    Mp = kingpin_moments_paper(
        P["kpg"], -R["delta"][:, 0], -R["delta"][:, 1],
        np.column_stack([R["Fz"][:, 1], R["Fz"][:, 0]]),
        np.column_stack([R["Fx"][:, 1], R["Fx"][:, 0]]),
        -np.column_stack([R["Fy"][:, 1], R["Fy"][:, 0]]),
        np.column_stack([R["Mz"][:, 1], R["Mz"][:, 0]]))
    R["paper"] = {"mask": mask, "M": Mp}

    def dev(a, b):
        if not np.any(mask):
            return float("nan")
        return 100 * np.mean(np.abs(a[mask] - b[mask])) / np.mean(np.abs(a[mask]))

    R["paper"]["devR_pct"] = dev(R["MR"]["Z"], Mp["d"]["Z"])
    R["paper"]["devL_pct"] = dev(R["ML"]["Z"], Mp["l"]["Z"])

    say("Structural checks")
    C = structural_checks(P, R)

    say("Both-direction check (sine steer)")
    P2 = copy.deepcopy(P)
    P2["man"].update({"type": "sine", "amp_deg": options.sine_amp_deg,
                      "freq": options.sine_freq, "tEnd": options.sine_tEnd})
    R2 = simulate_maneuver(P2, cancel=cancel, warnings_out=warns)
    C2 = structural_checks(P2, R2)

    say("Done")
    return AnalysisResult(P=P, inputs=copy.deepcopy(P_primary), options=options, opt=opt, A=A, R=R, C=C, R2=R2, C2=C2,
                          warnings=sorted(warns),
                          timestamp=_dt.datetime.now().strftime("%Y-%m-%d %H:%M"))


# --------------------------------------------------------------------------
def report_text(res: AnalysisResult) -> str:
    """Port of ``write_report.m`` (same content and number formats)."""
    P, A, opt, R, C, R2, C2 = res.P, res.A, res.opt, res.R, res.C, res.R2, res.C2

    def pf(ok):
        return "PASS" if ok else "FAIL"

    line = "-" * 74
    o = []
    w = o.append
    w(f"\n{line}\n STEERING SYSTEM DESIGN REPORT\n")
    w(" Model: Drakulic et al., IOP Conf. Ser. Mater. Sci. Eng. 1271 (2022) 012009\n")
    w(f" Date : {res.timestamp}\n{line}\n")
    w("\n 1. GEOMETRY\n")
    lay = "behind" if P["steer"]["layout"].lower() == "rear" else "ahead of"
    w(f"   Rack layout                       {lay} front axle\n")
    w(f"   Steering arm p / angle gamma      {1e3*P['steer']['p']:6.1f} mm / {P['steer']['gamma_deg']:5.2f} deg\n")
    w(f"   Axle-to-rack d / rack length h    {1e3*P['steer']['d']:6.1f} mm / {1e3*P['steer']['h']:6.1f} mm\n")
    w(f"   Tie-rod length ls (derived)       {1e3*P['steer']['ls']:6.1f} mm\n")
    w(f"   KP ground-point spacing b0        {1e3*P['steer']['b0']:6.1f} mm\n")
    w(f"   Pinion pitch diameter             {1e3*P['steer']['Dp']:6.1f} mm  ({1e3*math.pi*P['steer']['Dp']:.1f} mm rack / rev)\n")
    w(f"   KPI / caster                      {P['kp']['kpi_deg']:5.2f} / {P['kp']['caster_deg']:5.2f} deg\n")
    w(f"   Scrub radius rs / mech. trail n   {1e3*P['kpg']['rs']:6.1f} mm / {1e3*P['kpg']['n']:6.1f} mm\n")
    w(f"   lM / alphaM / beta_ZiKP           {1e3*P['kpg']['lM']:6.1f} mm / {math.degrees(P['kpg']['alphaM']):5.2f} deg / {math.degrees(P['kpg']['betaZ']):5.2f} deg\n")
    w(f"\n 2. KINEMATICS (full lock, rack travel {1e3*P['steer']['rackTravelMax']:.1f} mm)\n")
    w(f"   Steering-wheel angle to lock      {A['theta_lock_deg']:6.1f} deg\n")
    w(f"   Inner / outer wheel angle         {A['inner_lock_deg']:6.2f} / {A['outer_lock_deg']:6.2f} deg\n")
    w(f"   Ackermann at full lock            {A['pctAck_lock']:6.1f} %\n")
    w(f"   Steering ratio on centre          {A['ratio_centre']:6.2f} : 1\n")
    w(f"   Outer-wheel turning radius        {A['Rout_lock']:6.2f} m   (limit {P['design']['turnRadiusMax']:.2f} m)  "
      f"{pf(A['Rout_lock'] <= P['design']['turnRadiusMax'])}\n")
    w(f"   Optimised gamma for {opt['target']:3.0f} % Ack.   {opt['gamma_deg']:6.2f} deg (RMS err {opt['rmsErr_deg']:.3f} deg; "
      f"current {opt['rmsErr_initial_deg']:.3f} deg)" + ("  [APPLIED]" if res.options.do_optimise else "  [not applied]") + "\n")
    w(f"\n 3. MANOEUVRE  \"{P['man']['type']}\", {3.6*P['man']['V']:.0f} km/h, steering-wheel amplitude {P['man']['amp_deg']:.0f} deg\n")
    w(f"   Peak lateral acceleration         {np.max(np.abs(R['ay']))/P['veh']['g']:6.2f} g\n")
    w(f"   Peak slip angle  left / right     {np.max(np.abs(np.degrees(R['alpha'][:,0]))):6.2f} / {np.max(np.abs(np.degrees(R['alpha'][:,1]))):6.2f} deg\n")
    w(f"   Peak wheel load  FL / FR          {np.max(R['Fz'][:,0]):6.0f} / {np.max(R['Fz'][:,1]):6.0f} N\n")
    w(f"   Peak rack force from L / R wheel  {C['rack']['FmaxL']:6.0f} / {C['rack']['FmaxR']:6.0f} N\n")
    w(f"   Peak total rack force             {C['rack']['Fmax']:6.0f} N\n")
    w(f"   Peak tie-rod tension / compr.     {C['tieRod']['Tmax_tension']:6.0f} / {C['tieRod']['Tmax_compression']:6.0f} N\n")
    w(f"   Peak steering-wheel torque        {C['Tsw_max']:6.2f} N m (limit {P['design']['TswMax']:.0f} N m)  {pf(C['Tsw_ok'])}\n")
    w(f"   Exact vs paper formulation (mean |dev|, right turn): R {R['paper']['devR_pct']:.1f} %, L {R['paper']['devL_pct']:.1f} %\n")
    s = P["str"]
    w(f"\n 4. STRUCTURAL CHECKS  (load factor {s['loadFactor']:.1f}, required SF >= {s['SFmin']:.2f})\n")
    w(f"   Tie rod {1e3*s['tieRod']['D']:4.1f} x {1e3*s['tieRod']['t']:4.2f} mm: sigma = {C['tieRod']['sigma']/1e6:6.1f} MPa  "
      f"SF_yield    = {C['tieRod']['SFyield']:6.2f}  {pf(C['tieRod']['SFyield'] >= s['SFmin'])}\n")
    w(f"                             Pcr   = {C['tieRod']['Pcr']:6.0f} N    SF_buckling = {C['tieRod']['SFbuckling']:6.2f}  "
      f"{pf(C['tieRod']['SFbuckling'] >= s['SFmin'])}\n")
    w(f"   Column  {1e3*s['column']['D']:4.1f} x {1e3*s['column']['t']:4.2f} mm: tau   = {C['column']['tau']/1e6:6.1f} MPa  "
      f"SF_shear    = {C['column']['SF']:6.2f}  {pf(C['column']['SF'] >= s['SFmin'])}\n")
    w(f"\n 5. BOTH-DIRECTION CHECK (sine steer +/-{res.options.sine_amp_deg:.0f} deg, {res.options.sine_freq:.2f} Hz)\n")
    w(f"   Peak steering-wheel torque        {C2['Tsw_max']:6.2f} N m\n")
    w(f"   Peak rack force                   {C2['rack']['Fmax']:6.0f} N\n")
    w(f"\n OVERALL: {pf(res.overall_pass)}\n{line}\n")
    return "".join(o)
