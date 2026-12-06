"""GUI smoke test: drive the real main window and screenshot every view.

Usage:  python tests/gui_smoke.py [out_dir]     (headless: QT_QPA_PLATFORM=offscreen)
Exits non-zero on failure.
"""
from __future__ import annotations

import os
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
sys.path.insert(0, os.path.join(ROOT, "src"))
OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "screenshots")
os.makedirs(OUT, exist_ok=True)

import matplotlib  # noqa: E402
matplotlib.use("QtAgg")
from PySide6.QtCore import QCoreApplication, QSettings  # noqa: E402
from PySide6.QtGui import QFont  # noqa: E402
from PySide6.QtWidgets import QApplication, QMessageBox  # noqa: E402

QCoreApplication.setOrganizationName("SteeringDesignStudioSmokeTest")
QCoreApplication.setApplicationName("Steering Design Studio")
QSettings().clear()
app = QApplication(sys.argv[:1])
from steering_app.ui import theme  # noqa: E402
app.setStyle("Fusion")
app.setPalette(theme.light_palette())
f = QFont(theme.FONT_FAMILY)
f.setPointSizeF(theme.FONT_PT)
app.setFont(f)
app.setStyleSheet(theme.STYLESHEET)
from steering_app.ui.main_window import MainWindow  # noqa: E402
from steering_app.ui.splash import IntroSplash  # noqa: E402

res_path = lambda *p: os.path.join(ROOT, *p)  # noqa: E731
QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.Discard)   # no modal prompts
from steering_app.licensing import core as lc  # noqa: E402
LIC, _problem = lc.current()
if LIC is None:
    raise SystemExit("A licence must be installed before the GUI test: " + _problem)
w = MainWindow(resource_path=res_path, log_path=os.path.join(tempfile.gettempdir(), "sds_test.log"), licence=LIC)
w.resize(1366, 860)
w.show()
failures = []


def pump(sec=0.2):
    t = time.time()
    while time.time() - t < sec:
        app.processEvents()
        time.sleep(0.01)


def shot(name, widget=None):
    pump(0.3)
    (widget or w).grab().save(os.path.join(OUT, name + ".png"))


def wait_run():
    t0 = time.time()
    while w.worker is not None and time.time() - t0 < 120:
        pump(0.1)


sp = IntroSplash(res_path("assets", "intro.jpg"))
sp.set_status("Loading calculation model")
shot("00_intro", sp)

if w.body.currentWidget() is not w.backstage:
    failures.append("did not start in the File menu")
shot("01_file_new")
w.new_project(None)
if not w.project_open:
    failures.append("New project did not open a project")
shot("02_inputs_vehicle")

# combo popup must be readable (light palette)
cb = w.inputs.fields["veh.drive"].editor
w.inputs.nav.setCurrentRow(0)
cb.showPopup()
pump(0.3)
view = cb.view()
pal = view.palette()
if pal.color(pal.ColorRole.Base).lightness() < 200 or pal.color(pal.ColorRole.Text).lightness() > 80:
    failures.append("combo popup palette is not light-on-dark-text")
view.window().grab().save(os.path.join(OUT, "03_combo_popup.png"))
cb.hidePopup()

w.inputs.nav.setCurrentRow(1)
shot("04_inputs_steering")
w.inputs.nav.setCurrentRow(3)
shot("05_inputs_tyre")

# invalid -> inline errors, nothing calculated
w.inputs.nav.setCurrentRow(0)
w.inputs.fields["veh.m"].editor.setText("-5")
w.inputs.fields["kp.caster_deg"].editor.setText("abc")
w.run_analysis()
pump(0.3)
if w.result is not None or w.worker is not None:
    failures.append("analysis started with invalid inputs")
if not w.inputs.fields["veh.m"].msg.isVisible():
    failures.append("no inline error for mass")
shot("06_validation_errors")
w.inputs.fields["veh.m"].editor.setText("290")
w.inputs.fields["kp.caster_deg"].editor.setText("6")

w.run_analysis()
wait_run()
if w.result is None:
    failures.append("analysis did not produce a result")
shot("07_results")
w.show_view(2)
for pid in ("tsw", "loads", "plan", "tyre_mz"):
    w.plots.select_plot(pid)
    shot(f"08_plot_{pid}")
if not all(b.isEnabled() for b in w.plots.tools.values()):
    failures.append("plot toolbar disabled after run")
w.plots.tools["zoom"].click()
pump(0.1)
if not w.plots.tools["zoom"].isChecked():
    failures.append("zoom tool did not toggle")
w.plots.tools["zoom"].click()

# stale indicator
w.show_view(0)
pf = w.inputs.fields["steer.p"]
pf.editor.setText("80")
pf.editor.textEdited.emit("80")
pump(0.2)
if not w.stale_lbl.text():
    failures.append("stale indicator not shown")
w.show_view(1)
shot("09_results_stale")
pf.editor.setText("75")
pf.editor.textEdited.emit("75")
pump(0.2)
if w.stale_lbl.text():
    failures.append("stale indicator still shown after restoring inputs")

# File menu pages
for key in ("info", "export", "license", "bug", "options", "help", "about"):
    w.show_file(key)
    shot(f"10_file_{key}")

# save / close / reopen through Recent
tmp = os.path.join(tempfile.mkdtemp(), "Test project.sdsp")
w._write(tmp)
if not os.path.exists(tmp) or "Test project" not in w.windowTitle():
    failures.append("save did not write the project or set the title")
w.close_project()
if w.project_open:
    failures.append("close did not close the project")
w.show_file("recent")
shot("11_file_recent")
if not w.settings.recent() or w.settings.recent()[0]["path"] != os.path.abspath(tmp):
    failures.append("saved project not in recent list")
w.open_project(tmp)
if not w.project_open or w.inputs.fields["steer.p"].editor.text() != "75":
    failures.append("reopen did not restore inputs")
w.run_analysis()
wait_run()
if w.result is None:
    failures.append("second run failed")

print("peak torque:", w.result.C["Tsw_max"] if w.result else None)
print("FAILURES:", failures if failures else "none")
QSettings().clear()
w.saved_snapshot = w.inputs.snapshot()
w.close()
sys.exit(1 if failures else 0)
