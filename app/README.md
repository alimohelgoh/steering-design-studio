# Steering Design Studio 1.1.0

Steering Design Studio is a Windows desktop application for designing and checking a rack-and-pinion steering system. The method follows M. Drakulić, L. Stojnić, I. Blagojević, A. Đurić and S. Perić, *Development of mathematical model for design of vehicle steering system*, IOP Conf. Ser.: Mater. Sci. Eng. **1271** (2022) 012009.

The calculation core is a port of the MATLAB model in `matlab_model/`. It was checked against the original on five test cases. The largest relative deviation in any time history is below 10⁻⁶, and every pass/fail verdict is identical. See [TEST_REPORT.md](TEST_REPORT.md).

![Results](docs/screenshots/02_results_exe.png)

## 1. Install and activate

**Requirements:** Windows 10 (version 1903 or later) or Windows 11, 64-bit. MATLAB and Python are not needed.

1. Unzip `SteeringDesignStudio_v1.1.0_win64.zip`, for example to `C:\Tools\`.
2. Run `SteeringDesignStudio\SteeringDesignStudio.exe`. Keep the `_internal` folder next to it.
3. The executable is not code-signed. If Windows SmartScreen shows "Windows protected your PC", select **More info**, then **Run anyway**.
4. On first start the program asks for a licence. Paste the key or open the `.sdslic` file, then select **Activate**. Activation works offline.

**Licence types**

| Edition | Use |
|---|---|
| Professional | Full use |
| Academic | Full use. Reports and figures carry the note "Academic licence. Not for commercial use." |
| Trial | Full use for a limited time. Reports and figures carry an evaluation note. |

A licence is either bound to one computer (by the Computer ID shown in the activation dialog and under File > License) or valid on any computer. A licence for all users of a PC can be placed as `license.sdslic` next to the exe. File > License shows the status and expiry date, and lets you change or remove the licence. A warning appears 14 days before expiry.

**Installation check** (no licence needed):
```
SteeringDesignStudio.exe --self-test "%USERPROFILE%\Desktop\sds_selftest"
```

## 2. Using the application

| Area | Purpose |
|---|---|
| **File** menu | Save, Save As, Open, Close, Info (title, author, revision, notes), Recent, New (blank or example), Export, License, Bug Reporting, Options, Help, About, Exit |
| **Inputs** | Six groups: Vehicle, Steering linkage, Kingpin & wheel, Tyre, Manoeuvre, Structure & targets. Symbols are shown in scientific form, e.g. *I*<sub>z</sub>. A Pacejka `.tir` file can be loaded on the Tyre page. |
| **Results** | Key results, the verdict, a one-sentence statement of the outcome, and numbered three-line tables |
| **Plots** | 20 figures in publication style: curves labelled directly, line types instead of colours, outward ticks, no gridlines, and a numbered legend under each figure |
| **Study** | Vary any numeric input over a range (2 to 41 steps). The table and figure fill in run by run. Export as CSV. |
| **Compare** | Keep runs as named cases (ribbon: **Add case**). Shows a table with differences from the first case, and overlay figures. Cases are saved in the project. |
| Quick access | Save, Undo and Redo at the top left (Ctrl+S, Ctrl+Z, Ctrl+Y) |

**Options:** figure line style (publication black or colour), plot-area shape (1:1, 3:4 or fill), report organisation, author and logo, and recovery copies every few minutes. After a crash, the next start offers the recovered project.

**Exports**

| Format | Content |
|---|---|
| PDF report | Statement of the outcome, numbered tables, assumptions, inputs and all 20 figures with legends |
| Excel workbook | Results with symbols in rich text, inputs, tyre data and all time histories |
| CSV | Five files at full precision (UTF-8, opens in Excel with the ° and · signs intact) |
| Figures | One PNG per figure plus `figure_legends.txt` |
| Summary | The result tables as plain text |

**Batch mode** (needs a licence):
```
SteeringDesignStudio.exe --batch project.sdsp --out results_folder --formats pdf,xlsx,csv,png,txt
```
Exit codes: 0 means all checks passed, 1 means the design fails a check, 2 means a licence problem, and 3 means an input or file error. `batch.log` is written to the output folder.

Sign convention (ISO 8855): x points forward, y left and z up. A positive steering angle turns the vehicle left.

## 3. What is calculated

1. Derived geometry: tie-rod length, kingpin ground-point spacing, scrub radius, trail, kingpin moment arm and angles
2. Steering trapezoid kinematics and Ackermann study: steering ratio and turning radius
3. Steering-arm angle optimisation for a target Ackermann percentage (optional)
4. Vehicle simulation with Magic Formula 5.2 tyres: slip angles, wheel loads, kingpin moments, tie-rod and rack forces, steering-wheel torque
5. Cross-check of the 3-D kingpin model against the planar projection method
6. Structural checks: tie-rod yield and buckling, column torsion, steering effort
7. Both-direction sine-steer check

The assumptions are listed under File > Help.

## 4. Project structure

```
src/steering_app/
  core/            computational model (model.py runs the full study)
  config/          input schema: label, symbol, unit, tooltip and rule for each input
  validation/      input checks
  results/         definition and formatting of every reported quantity
  visualization/   figure style (style.py) and the 20 figures (plots.py)
  export/          project files, CSV, Excel, PNG, PDF, TXT
  licensing/       licence verification (Ed25519 signatures)
  ui/              main window, File menu, pages, study, compare, activation dialog
matlab_model/      original MATLAB model (reference)
tests/             pytest suite, MATLAB reference data, GUI smoke test
examples/          example projects (.sdsp)
build/             PyInstaller spec and build scripts
docs/              screenshots and the exe self-test output
```

## 5. For developers

```
pip install -r requirements.txt
python src/run_app.py                  # run from source (needs a licence)
python -m pytest -q tests              # 47 tests
python tests/equivalence.py            # MATLAB equivalence on five cases
python tests/gui_smoke.py out_dir      # drives the GUI and saves screenshots
```

Licences are issued with the separate vendor kit (`license_generator.py` and the private key). The private key is not part of the application. Only the public key is compiled in.

## 6. Limitations

- The executable was tested under Wine 9 (Windows 10 mode), not on a physical Windows PC. Run the self-test on your machine to confirm it works.
- Licensing is offline. It stops unlicensed use and detects altered keys, but a determined attacker with a debugger can patch any program that runs offline. Code signing and an online activation server would raise the bar further.
- It is not code-signed, so Windows SmartScreen shows a warning on first start.
- The unzipped size is about 223 MB, mostly NumPy, SciPy and Qt.
