# Steering System Design Model (MATLAB)

A MATLAB implementation of the steering system design model in:

> M. Drakulić, L. Stojnić, I. Blagojević, A. Đurić, S. Perić, *Development of mathematical model for design of vehicle steering system*, IOP Conf. Ser.: Mater. Sci. Eng. **1271** (2022) 012009, doi:10.1088/1757-899X/1271/1/012009

The model runs the full chain from geometry to driver effort. The path is: steering trapezoid kinematics → kingpin geometry → Pacejka tyre forces → moments about the kingpin → tie-rod and rack forces → steering-wheel torque. It runs inside a vehicle simulation of the paper's validation manoeuvre (50 km/h, steering wheel 0 → 70° → 0). It then adds design checks: Ackermann percentage, turning radius, tie-rod yield and buckling, column torsion and driver-effort limit.

It needs **base MATLAB R2016b or later**, with no toolboxes. It was also verified in GNU Octave 8.4.

## Quick start

```matlab
>> run_tests              % verification suite (11 checks)
>> main_steering_design   % full design study -> ./results
```

The `results/` folder will contain:

| File | Content |
|---|---|
| `design_report.txt` | Geometry, kinematics, loads, safety factors, PASS/FAIL |
| `01_kinematics.png` | Inner vs outer angle, % Ackermann, steering ratio, plan view to scale |
| `02_tyre.png` | Magic Formula Fy and Mz (with points digitised from paper Fig. 14) |
| `03_manoeuvre.png` | Steering input, road-wheel and slip angles, wheel loads, ay (paper Figs 13, 15, 16) |
| `04_steering_loads.png` | Rack force by wheel, tie-rod forces, steering-wheel torque (paper Figs 17–19) |
| `05_moment_contributions.png` | Kingpin moment from Fz, Fx, Fy and tyre Mz, for each wheel |
| `06_exact_vs_paper.png` | This model's exact formulation vs the paper's eqs 15–45 |
| `07_sine_steer.png` | Both-direction manoeuvre |
| `steering_results.mat` | All signals |

## Adapting it to your vehicle

1. Edit `steering_params.m`. Every input is documented there with units. The values shipped are **representative Formula Student values**, because the paper does not publish the "Road Arrow" data.
2. Load your tyre data: `P.tyreFront = read_tir('tyre.tir'); P.tyreRear = P.tyreFront;`. Check the result in figure 2 before trusting it, since tyre files use different sign conventions. Alternatively, refit the aligning-torque coefficients from your own data with `fit_tyre_mz`.
3. After changing geometry in a script, call `P = derive_params(P)`.
4. Set `DO_OPTIMISE = true` in `main_steering_design.m` to apply the steering-arm angle γ that gives the target % Ackermann (`P.design.ackermannTarget`).

## File map and the paper's equations

| File | Paper | Purpose |
|---|---|---|
| `steering_kinematics.m` | §2, eqs 1–14 | Loop-closure solution of the trapezoid, for both turn directions and both rack layouts |
| `trapezoid_paper.m` | eqs 1–14 | Closed form exactly as published (reference) |
| `kingpin_geometry.m` | eqs 15–16, 23 | Trail, scrub radius, lM, αM, β_ZiKP, axis vectors |
| `mf_tyre_lateral.m` | eqs 46–71 | Magic Formula 5.2, pure side slip: Fy0, Mz0 |
| `kingpin_moments.m` | §3.1–3.4 | Exact 3-D moments about the kingpin axis |
| `kingpin_moments_paper.m` | eqs 17–45, 72–73 | Paper formulation (reference) |
| `steering_loads.m` | eqs 74–89 | Tie-rod forces, rack force, steering-wheel torque |
| `wheel_loads.m` | — | Lateral and longitudinal load transfer, roll centres, aero |
| `evaluate_vehicle.m`, `simulate_maneuver.m` | §4 | Planar two-track vehicle model with MF tyres on all four wheels |
| `steer_profile.m` | Fig. 13 | Steering inputs: `paper`, `sine`, `ramp` |
| `ackermann_analysis.m`, `optimize_trapezoid.m` | §2 | Geometry study and choice of γ |
| `structural_checks.m` | — | Tie rod (yield and Euler buckling), column torsion, effort limit |
| `read_tir.m`, `fit_tyre_mz.m` | §3.5 | Tyre data import and fitting |

## Corrections and extensions to the published equations

The published equations contain some typesetting errors, and the model makes some simplifying assumptions. This implementation handles them as follows:

* **Eqs 1 and 8:** the tie-rod length is printed with `cos(φ)`. The length is a constant of the linkage, so it is evaluated at straight ahead with `cos(γ)`. With this correction the closed form matches the loop-closure solver to 1e-7° (test 1).
* **Eq 72:** the term `M_vd` is read as the lateral-force moment `M_ld`.
* **Eqs 49, 52, 66, 68:** these were checked against Pacejka, *Tire and Vehicle Dynamics* (2012), and the missing or incorrect scaling factors and the `2/π` factor were restored.
* **Turn direction:** the paper's restriction to right turns is removed. Its authors give it as the cause of the deviation at about 1.8 s in their validation. Kinematics and moments here are valid for both directions (tests 2 and 8).
* **Lateral force direction:** the paper assumes it acts along the vehicle Y-axis (restriction 1). The exact formulation applies the tyre forces in tyre axes, at the contact point rotated about the kingpin axis (Rodrigues). This captures caster and KPI jacking at any steer angle. At straight ahead the two formulations agree within about 1% (test 5). At large steer they differ by about 6–11% on average (figure 6).
* **Planar projection:** the paper multiplies the kingpin moment by `cos β_ZiKP` to get the moment about Z. For a linkage modelled in the XY plane, equilibrium requires `M_Z = M_KP / cos β_ZiKP`, and that is what is used here. The difference is about 2% at β = 8.5°.
* **Steering-wheel torque:** this is computed through the tie rods and rack (eqs 74–89, generalised). It is checked against an independent virtual-work calculation (test 3).

## Assumptions and limitations

* The linkage elements are rigid and massless, and the linkage is in its plan-view projection. Bump steer and suspension compliance are not modelled (same as the paper).
* Tyres use pure side slip. Rear tractive force holds speed, without combined-slip reduction. Wheel loads are quasi-static, with a first-order roll lag.
* Kingpin and caster angles must be positive (same as the paper).
* The default tyre is fitted to the paper's Fig. 14 for Mz only (RMS error 0.86 N·m). Its lateral-force coefficients are representative values. Use measured tyre data for final design.
