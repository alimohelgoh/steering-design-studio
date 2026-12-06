# Test Report: Steering Design Studio 1.1.0

This report documents how the application was checked against the original MATLAB steering-system model. It also covers input validation, the user interface and the packaged Windows executable.

## Test environment

| Item | Value |
|---|---|
| Original model | `matlab_model/*.m` (22 files), unmodified |
| Reference runtime | **GNU Octave 8.4.0** running the unmodified .m files. MATLAB itself was not available. |
| Application core | Python 3.12 (Windows build, conda-forge) and Python 3.13 (Linux), NumPy 2.5.4, SciPy 1.18.1 |
| GUI | PySide6 (Qt 6.12.0), Matplotlib 3.11.2 |
| Executable | PyInstaller 6.22.3, one-folder Windows x64 build |
| Windows runtime used for tests | Wine 9.0 reporting Windows 10 (19043). This is not a physical Windows PC; see section E. |

## A. Baseline comparison

`tests/reference/make_reference.m` runs the original MATLAB functions in the same order as `main_steering_design.m` steps 1-7, without plots. It does this for five cases chosen to exercise every code path, and writes all outputs at full double precision to JSON. `tests/equivalence.py` runs the same cases through the application's core and compares every output.

| Case | Purpose |
|---|---|
| `default` | The paper's manoeuvre (50 km/h, 0 → −70° → 0), rack behind the axle, rear-wheel drive |
| `front_layout` | Rack ahead of the axle (paper eqs 8-14), different γ and d |
| `awd_aero_eta` | All-wheel drive, downforce, efficiency 0.9 (driving and back-driving branches), changed kingpin/camber/dx, **left** turn |
| `optimised_60pct` | γ optimiser applied (60 % Ackermann target) |
| `ramp` | Slow ramp input, 90° |

Every case also includes the both-direction sine check, which is a second simulation.

## B. Numerical equivalence

Tolerances are based on the numerical methods used:

* **Algebraic and kinematic quantities** (geometry, linkage solution, Ackermann study, tyre formula, structural formulas): the calculations are deterministic, so the tolerance is 1×10⁻⁹ relative.
* **ODE outputs:** MATLAB/Octave `ode45` and SciPy `RK45` both use the Dormand-Prince 5(4) method with the same `RelTol 1e-6`, `AbsTol 1e-8` and `MaxStep 0.01`. They choose different step sequences, so agreement is limited by the integration tolerance. The tolerance is 2×10⁻⁴ of each signal's peak.
* **Optimised γ:** MATLAB's `fminbnd` and SciPy's bounded Brent search use the same algorithm family with `TolX 1e-4`. The tolerance is 2×10⁻³ deg.
* **PASS/FAIL verdicts:** must be identical.

Largest deviation found, relative to the signal's peak (γ in degrees, absolute):

| Case | Checks | Failed | Derived geometry & optimiser | Kinematics / Ackermann study (301 pts) | Manoeuvre time histories (601 samples × 28 signals) | Sine-check time histories (801 samples × 28 signals) | Paper-formulation cross-check | Structural checks & peaks |
|---|---|---|---|---|---|---|---|---|
| default | 106 | 0 | 3.2e-10 | 2.3e-11 | 8.9e-07 | 8.1e-08 | 6.4e-07 | 2.4e-08 |
| front_layout | 106 | 0 | 1.1e-13 | 1.8e-12 | 4.2e-07 | 7.9e-08 | 3.0e-07 | 2.0e-08 |
| awd_aero_eta | 104 | 0 | 1.6e-10 | 3.1e-12 | 2.7e-07 | 5.1e-08 | 1.9e-07 | 5.0e-09 |
| optimised_60pct | 106 | 0 | 3.8e-12 | 1.4e-11 | 3.6e-07 | 1.0e-07 | 2.6e-07 | 1.4e-08 |
| ramp | 104 | 0 | 3.2e-10 | 2.3e-11 | 3.7e-08 | 8.1e-08 | 2.5e-08 | 2.4e-08 |

Two cases have 104 checks instead of 106 because they contain no right-turn samples. The original model returns NaN for the paper-formulation deviation in that situation, and so does the application.

The same harness was run with the **Windows** build of Python under Wine, and the results were identical (worst deviation 8.9×10⁻⁷).

The text report is also checked: the output of `report_text()` is compared line by line with the `design_report.txt` written by the original MATLAB code. All lines are identical apart from the date line (test `test_report_text_identical_to_matlab`).

## C. Input validation (automated, `tests/test_app.py`)

| Test | Expected | Result |
|---|---|---|
| Default values round-trip through the form (display units ↔ SI) | Bit-identical to the model defaults | Pass |
| Empty field | "Enter a value for …" | Pass |
| Non-numeric text | "Enter a number for … (for example 12.5 or 1.25e1)" | Pass |
| Negative mass, zero pinion diameter, zero sample time | "Enter a … greater than zero." | Pass |
| Share above 100 % | "between 0 and 100 %" | Pass |
| Caster or kingpin inclination ≤ 0 | Model restriction message | Pass |
| Efficiency 0 % | Rejected | Pass |
| Optimiser range ≤ 1° | Rejected (the fit needs angles above 1°) | Pass |
| Field not used by the selected options (front tractive share with RWD) | Not validated; validated once AWD is selected | Pass |
| Tube wall thicker than half the diameter | Rejected | Pass |
| Sample time longer than the run | Rejected | Pass |
| Steering amplitude beyond the linkage toggle | Rejected, with the reachable angle stated | Pass |
| Invalid tyre coefficient / zero nominal load | Rejected per cell | Pass |
| Decimal comma (`0,005`) | Accepted as 0.005 | Pass |

Only limits that the model itself requires are enforced: divisions, definitions of shares and efficiencies, the paper's positive KPI/caster restriction, tube geometry, and the linkage toggle. No physical "reasonable range" limits were added.

## D. User interface

`tests/gui_smoke.py` drives the real main window (headless):

* Starts in the File menu; New Project opens the Inputs tab.
* The drop-down list uses the fixed light palette, so it stays readable when Windows is in dark mode.
* Invalid inputs give inline messages, a count on the affected input groups and an info bar, and no calculation runs.
* Corrected inputs run in a background thread. Run is disabled while running; progress is shown as an indeterminate bar, so no percentages are invented.
* Results and Plots show the run (13.06 N·m); the plot toolbar is enabled and the zoom tool toggles.
* Changing an input after a run shows "Results out of date"; restoring the inputs clears it.
* All File menu pages open: Export, License, Bug Reporting, Options, Help, About.
* A project is saved (title updated), closed, reopened from Recent with the same inputs, and run again.

The packaged .exe was also driven under Wine: intro screen, File menu, New Project, the drop-down list, Run (F5), Results and Plots (toolbar icons visible). Screenshots are in `docs/screenshots/*_exe.png`.

Exports (`tests/test_app.py`):
* CSV time histories are **bit-identical** to the model arrays.
* The Excel workbook has 6 sheets. Its values agree to 1×10⁻¹⁵ relative, because openpyxl writes 16 significant digits.
* The PDF contains the title, results and inputs. All 20 PNG figures are written. The TXT report equals `report_text`.
* A configuration saved and reloaded is identical, including 17-digit tyre coefficients.
* Foreign, malformed and wrongly typed configuration files are rejected with a message. Nothing in a configuration file is executed.

Result: **35 automated tests passed** (`python -m pytest -q tests`).

## E. Deployment

The packaged `dist/SteeringDesignStudio/SteeringDesignStudio.exe` was tested under Wine:

1. **Self-test** (`SteeringDesignStudio.exe --self-test <folder>`): runs the bundled model on the default inputs, compares the results with the MATLAB reference values and writes every export format. Output (`docs/exe_selftest_output.txt`):
   ```
   PASS  Peak steering-wheel torque [N m]  app=13.058311421598182  matlab=13.058311421688254  rel.dev=6.90e-12
   PASS  Peak total rack force [N]         app=1305.8311421598182  matlab=1305.8311421688254  rel.dev=6.90e-12
   PASS  Ackermann at full lock [%]        rel.dev=1.86e-14
   PASS  Sine check peak torque [N m]      rel.dev=1.43e-12
   PASS  Tie-rod buckling SF [-]           rel.dev=1.29e-10
   PASS  Optimised gamma [deg]             rel.dev=1.70e-13
   PASS  exports written (PDF, XLSX, 5 CSV, TXT, 20 PNG); config round trip
   SELF-TEST PASSED
   ```
2. **GUI:** the .exe was launched and its window shown. Run Analysis was clicked, the results appeared (13.06 N·m, PASS), and plots with the hover readout were checked. Screenshots `docs/screenshots/*_exe.png` were captured from the .exe.

Packaging problems found and fixed during these tests:
* `_ctypes` failed to load because `libffi` was not bundled. Fixed by adding conda's `Library\bin` to the DLL search path at build time.
* Qt platform plugins (`qwindows.dll`) were not collected. Fixed by making QtCore importable at build time (see below). Without this fix the app would also have failed on real Windows.

**Differences between Wine and real Windows.** These affect only the test machine, not the delivered files:

| Wine 9 is missing | Real Windows 10 1903+/11 | Test-only workaround (Wine prefix only, not shipped) |
|---|---|---|
| `ucrtbase.dll!crealf` | Present (Microsoft UCRT) | Microsoft's UCRT copied into the Wine System32 |
| `icuuc.dll` (system ICU, used by Qt 6) | Present in System32 | Forwarding DLL to conda-forge ICU (`build/make_icu_forwarder.sh`) |
| `mscms.dll` colour-profile functions | Present | Stubs returning "no profile" (Qt then uses sRGB) |

**Not verified:**
* A physical Windows 10/11 PC, high-DPI scaling (125-200 %) on real monitors, and SmartScreen behaviour for this unsigned executable.
* The exe uses Windows' own ICU, so it needs **Windows 10 version 1903 or later**, or Windows 11.

Run the self-test on the target PC to confirm an installation:
```
SteeringDesignStudio.exe --self-test "%USERPROFILE%\Desktop\sds_selftest"
```
then open `selftest.txt` in that folder.

## F. Version 1.1.0

Version 1.1.0 changes presentation, adds licensing and adds the study, comparison and project features. The calculation core is unchanged, and the full equivalence run was repeated.

| Check | Result |
|---|---|
| `tests/equivalence.py`, five cases against the Octave reference | All equivalent. Largest time-history deviation 3.6×10⁻⁷ of peak |
| `pytest tests/test_app.py` | 47 passed (35 earlier tests plus 12 new) |
| `tests/gui_smoke.py` (offscreen Qt, licence installed) | No failures |
| Exe `--self-test` under Wine | Passed. Largest relative deviation from MATLAB 1.3×10⁻¹⁰ |
| Exe started without a licence | Activation dialog shown; the main window does not open |
| Exe activation with a key for another computer | Rejected with the message naming both computer IDs |
| Exe activation with a valid key | Licence stored in `%APPDATA%\SteeringDesignStudio`, main window opens, run completes |
| Exe `--batch` with a licence | Exit code 0, PDF, XLSX, CSV, PNG and TXT written |
| Exe `--batch` without a licence | Exit code 2, nothing calculated |

New automated tests:

* Licensing: valid key and file format, altered key rejected, key signed by another private key rejected, expiry and computer binding, stable computer ID format.
* Presentation: book number style (true minus sign, thin space for thousands), no "paper", "exact", "eq" or "deg" wording in the results, italic symbols with upright subscripts, every figure has a numbered legend, no legend box and no gridlines.
* Input units: the Ackermann target is entered in percent (see the defect below).
* Projects: project information and stored cases survive a save and reload; batch-mode input validation.

**Defect found and fixed.** The "Target Ackermann (optimiser)" input applied a ÷100 percent conversion to a value the model already stores in percent. The field displayed 10 000 % for the default of 100 %. A user who typed 100 sent 1 % to the optimiser. Untouched defaults were not affected, because the display and parse conversions cancelled each other. Projects saved by version 1.0.0 after the field was edited may hold the wrong target. Check the value after opening them.
