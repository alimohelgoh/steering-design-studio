"""Application entry point."""
from __future__ import annotations

import logging
import os
import sys


def _log_dir() -> str:
    base = os.environ.get("LOCALAPPDATA") or os.path.join(os.path.expanduser("~"), ".local", "share")
    d = os.path.join(base, "SteeringDesignStudio", "logs")
    try:
        os.makedirs(d, exist_ok=True)
    except OSError:
        d = os.path.expanduser("~")
    return d


def resource_path(*parts) -> str:
    """Path to bundled assets, both from source and inside the PyInstaller bundle."""
    base = getattr(sys, "_MEIPASS", None) or os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")
    return os.path.join(base, *parts)


# Values produced by the ORIGINAL MATLAB model for the default inputs
# (tests/reference/default.json).  Used by --self-test.
MATLAB_REFERENCE = {
    "Peak steering-wheel torque (N m)": (lambda r: r.C["Tsw_max"], 13.058311421688254),
    "Peak total rack force (N)": (lambda r: r.C["rack"]["Fmax"], 1305.8311421688254),
    "Ackermann at full lock (%)": (lambda r: r.A["pctAck_lock"], 41.581286624371906),
    "Both-direction peak torque (N m)": (lambda r: r.C2["Tsw_max"], 13.054349500841065),
    "Tie-rod buckling safety factor": (lambda r: r.C["tieRod"]["SFbuckling"], 10.776475409274374),
    "Optimised steering-arm angle (deg)": (lambda r: r.opt["gamma_deg"], 24.918384069671205),
}


def self_test(out_dir: str) -> int:
    """Headless installation check: run the bundled model on the default inputs,
    compare with the MATLAB reference values and write every export format."""
    import platform
    import time
    import traceback

    os.makedirs(out_dir, exist_ok=True)
    lines, ok = [], True
    try:
        import matplotlib
        matplotlib.use("Agg")
        from . import __version__
        from .core.model import run_analysis
        from .core.params import default_params
        from .export import exporters

        t0 = time.time()
        res = run_analysis(default_params())
        lines.append(f"Steering Design Studio {__version__} self-test  |  {platform.platform()}  |  "
                     f"analysis time {time.time() - t0:.2f} s")
        for name, (get, ref) in MATLAB_REFERENCE.items():
            v = float(get(res))
            dev = abs(v - ref) / abs(ref)
            tol = 2e-4 if "angle" in name else 1e-5
            good = dev <= tol
            ok &= good
            lines.append(f"{'PASS' if good else 'FAIL'}  {name:36s} app={v!r:24s} matlab={ref!r:24s} rel.dev={dev:.2e}")
        exporters.export_pdf(os.path.join(out_dir, "report.pdf"), res)
        exporters.export_xlsx(os.path.join(out_dir, "results.xlsx"), res)
        exporters.export_csv(os.path.join(out_dir, "csv"), res)
        exporters.export_txt(os.path.join(out_dir, "report.txt"), res)
        n = len(exporters.export_pngs(os.path.join(out_dir, "figures"), res, dpi=100))
        exporters.save_config(os.path.join(out_dir, "config.json"), res.inputs, res.options)
        P2, o2 = exporters.load_config(os.path.join(out_dir, "config.json"))
        rt = P2 == res.inputs and o2 == res.options
        ok &= rt
        lines.append(f"{'PASS' if rt else 'FAIL'}  exports written (PDF, XLSX, 5 CSV, TXT, {n} PNG) and configuration round trip")
    except Exception:  # noqa: BLE001
        ok = False
        lines.append("FAIL  exception:\n" + traceback.format_exc())
    lines.append("SELF-TEST " + ("PASSED" if ok else "FAILED"))
    with open(os.path.join(out_dir, "selftest.txt"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    return 0 if ok else 1


def batch(args: list[str]) -> int:
    """--batch project.sdsp [--out folder] [--formats pdf,xlsx,csv,png,txt]

    Runs a project without the window and writes the exports. Needs a valid licence.
    Exit codes: 0 pass, 1 design fails a check, 2 licence problem, 3 input or file error."""
    import argparse
    ap = argparse.ArgumentParser(prog="SteeringDesignStudio --batch")
    ap.add_argument("project")
    ap.add_argument("--out", default=None)
    ap.add_argument("--formats", default="pdf,xlsx,csv,png,txt")
    try:
        a = ap.parse_args(args)
    except SystemExit:
        return 3
    out = a.out or os.path.splitext(os.path.abspath(a.project))[0] + "_results"
    os.makedirs(out, exist_ok=True)
    logp = os.path.join(out, "batch.log")

    def say(msg):
        print(msg)
        with open(logp, "a", encoding="utf-8") as fh:
            fh.write(msg + "\n")

    from .licensing import core as lc
    lic, problem = lc.current()
    if lic is None:
        say(f"Licence: {problem}")
        return 2
    import matplotlib
    matplotlib.use("Agg")
    from .core.model import run_analysis
    from .export import exporters
    from .ui.settings import AppSettings
    from .validation.validators import validate_params
    try:
        P, opts = exporters.load_config(a.project)
        extras = exporters.load_extras(a.project)
    except exporters.ConfigError as e:
        say(f"Project: {e}")
        return 3
    problems = validate_params(P, opts)
    if problems:
        say("Inputs: " + "; ".join(problems))
        return 3
    say(f"Running {a.project}")
    try:
        res = run_analysis(P, opts)
    except Exception as e:  # noqa: BLE001
        say(f"Calculation failed: {e}")
        return 3
    try:
        from PySide6.QtCore import QCoreApplication
        QCoreApplication.setOrganizationName("SteeringDesignStudio")
        QCoreApplication.setApplicationName("Steering Design Studio")
        st = AppSettings()
        style = st.plot_style(lic.watermark)
        report = {"org": st.get("report_org"), "author": extras["meta"].get("author") or st.get("report_author"),
                  "logo": st.get("report_logo"), "title": extras["meta"].get("title") or None,
                  "project": os.path.splitext(os.path.basename(a.project))[0], "stamp": lic.stamp}
    except Exception:  # noqa: BLE001  settings unavailable: defaults
        style, report = None, {"stamp": lic.stamp}
    fm = {f.strip().lower() for f in a.formats.split(",")}
    if "pdf" in fm:
        exporters.export_pdf(os.path.join(out, "report.pdf"), res, style, report)
    if "xlsx" in fm:
        exporters.export_xlsx(os.path.join(out, "results.xlsx"), res, report)
    if "csv" in fm:
        exporters.export_csv(os.path.join(out, "csv"), res)
    if "png" in fm:
        exporters.export_pngs(os.path.join(out, "figures"), res, dpi=200, style=style)
    if "txt" in fm:
        exporters.export_txt(os.path.join(out, "summary.txt"), res)
    say(f"Verdict: {'Pass' if res.overall_pass else 'Fail'}. Results in {out}")
    return 0 if res.overall_pass else 1


def main(argv=None) -> int:
    args = sys.argv[1:] if argv is None else argv[1:]
    if args and args[0] == "--self-test":
        return self_test(args[1] if len(args) > 1 else os.path.join(os.getcwd(), "selftest_output"))
    if args and args[0] == "--batch":
        return batch(args[1:])
    log_path = os.path.join(_log_dir(), "app.log")
    logging.basicConfig(filename=log_path, level=logging.INFO,
                        format="%(asctime)s %(levelname)s %(message)s")
    import time

    from PySide6.QtCore import QCoreApplication, Qt, QTimer
    from PySide6.QtGui import QFont, QGuiApplication, QIcon
    from PySide6.QtWidgets import QApplication

    from . import APP_NAME, __version__

    QCoreApplication.setOrganizationName("SteeringDesignStudio")
    QCoreApplication.setApplicationName(APP_NAME)
    QCoreApplication.setApplicationVersion(__version__)
    if sys.platform == "win32":
        try:  # own taskbar group and icon
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("SteeringDesignStudio.App.1")
        except Exception:  # noqa: BLE001
            pass
    app = QApplication(sys.argv if argv is None else argv)
    from .ui import theme
    # Light appearance regardless of the Windows dark-mode setting.
    try:
        QGuiApplication.styleHints().setColorScheme(Qt.ColorScheme.Light)
    except AttributeError:
        pass
    app.setStyle("Fusion")
    app.setPalette(theme.light_palette())
    f = QFont(theme.FONT_FAMILY)
    f.setPointSizeF(theme.FONT_PT)
    app.setFont(f)
    ico = resource_path("assets", "app.ico")
    if os.path.exists(ico):
        app.setWindowIcon(QIcon(ico))

    from .ui.settings import AppSettings
    splash = None
    intro = resource_path("assets", "intro.jpg")
    if AppSettings().get("show_intro") and os.path.exists(intro):
        from .ui.splash import IntroSplash
        splash = IntroSplash(intro)
        splash.show()
        splash.set_status("Loading calculation model")
        app.processEvents()
    t0 = time.time()

    import matplotlib
    matplotlib.use("QtAgg")
    import scipy.integrate  # noqa: F401  (load before the window, behind the intro)
    if splash:
        splash.set_status("Preparing workspace")
        app.processEvents()
    app.setStyleSheet(theme.STYLESHEET)

    # Licence check: the program does not open without a valid licence.
    from .licensing import core as lc
    lic, problem = lc.current()
    if lic is None:
        if splash:
            splash.close()
            splash = None
        from .ui.license_dialog import ActivationDialog
        first = not os.path.exists(lc.user_license_path()) and not os.path.exists(lc.site_license_path())
        dlg = ActivationDialog("" if first else problem)
        if not dlg.exec() or dlg.licence is None:
            logging.getLogger("steering_app").info("closed without a licence")
            return 0
        lic = dlg.licence
    logging.getLogger("steering_app").info("licence %s (%s)", lic.id, lic.edition)

    from .ui.main_window import MainWindow
    w = MainWindow(resource_path=resource_path, log_path=log_path, licence=lic)
    w.resize(1366, 860)
    if splash:
        while time.time() - t0 < 1.6:          # let the intro be seen briefly
            app.processEvents()
            time.sleep(0.02)
    args = [a for a in (sys.argv[1:] if argv is None else argv[1:]) if not a.startswith("-")]
    w.show()
    if splash:
        splash.finish(w)
    if args and os.path.exists(args[0]):
        w.open_project(args[0])
    else:
        QTimer.singleShot(300, w.offer_recovery)
    logging.getLogger("steering_app").info("%s %s started", APP_NAME, __version__)
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
