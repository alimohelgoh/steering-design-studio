# Steering Design Studio

Rack-and-pinion steering design software for Formula Student cars, and the verified steering model behind it.

This repository accompanies the article:

> Elgohary A. A verified rack and pinion steering model shows that caster angle governs steering wheel torque in Formula Student cars. *Discover Applied Sciences* (under review).

It extends the analytical model of Drakulić et al. (IOP Conf Ser Mater Sci Eng. 2022;1271:012009, https://doi.org/10.1088/1757-899X/1271/1/012009) to both turn directions with a three-dimensional formulation of the kingpin moments. It also corrects three typographical errors and one formulation error in the published equations.

## Contents

| Folder | What it holds |
|---|---|
| `app/` | Source code of the Steering Design Studio desktop application (Python 3.12, PySide6, NumPy, SciPy, Matplotlib), version 1.1.0 |
| `matlab/` | Reference implementation of the model in the MATLAB language (22 files, base functions only); runs in MATLAB and in GNU Octave 8.4 |
| `reference_results/` | Script that reproduces the results used for the article's figures and sensitivity study, and its output (`reference_results.json`) |
| `paper_figures/` | Script that draws Figs. 1 to 8 of the article from the reference results, and the two application screenshots used in Fig. 3 |

## Running the reference implementation

In MATLAB or GNU Octave, from the `matlab/` folder:

```matlab
main_steering_design      % full design study with report and figures
run_tests                 % consistency checks
```

To regenerate the reference results used in the article (the vehicle data of Table 4 of the article: steering-arm length 0.075 m, pinion pitch diameter 0.020 m):

```
octave --no-gui reference_results/export_reference_results.m
```

Then draw the figures:

```
cd paper_figures
python make_figures.py
```

The variable `do` in `ackermann_analysis.m` and `optimize_trapezoid.m` was renamed `dout`, because `do` is a reserved word in Octave. The rename has no effect in MATLAB.

## Default data

Default values are representative Formula Student values, not measured data. The aligning-torque coefficients of the default tyre were fitted to the published tyre curves in Fig. 14 of Drakulić et al. Use your own vehicle and tyre data (`read_tir.m` reads a `.tir` file) before using the results for design.

## Limitations

The model is verified computationally; it has not been validated against measured steering loads. It assumes positive kingpin inclination and caster, ignores the change of steering-arm angle with wheel travel, treats the linkage as massless and rigid, and uses pure side slip, quasi-static wheel loads and constant forward speed.

## Citation

If you use this software, please cite the article above and this repository (see `CITATION.cff`).

## Licence

See `LICENSE`.
