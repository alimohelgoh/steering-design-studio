# PyInstaller spec - builds dist/SteeringDesignStudio/SteeringDesignStudio.exe (one-folder app)
# Run from the project root:  pyinstaller --noconfirm build/SteeringDesignStudio.spec
import os
ROOT = os.path.abspath(os.path.join(SPECPATH, ".."))

a = Analysis(
    [os.path.join(ROOT, "src", "run_app.py")],
    pathex=[os.path.join(ROOT, "src")],
    datas=[(os.path.join(ROOT, "assets", "app.ico"), "assets"),
           (os.path.join(ROOT, "assets", "app.png"), "assets"),
           (os.path.join(ROOT, "assets", "intro.jpg"), "assets"),
           (os.path.join(ROOT, "examples"), "examples")],
    hiddenimports=["matplotlib.backends.backend_qtagg", "PySide6.QtSvg", "cryptography.hazmat.primitives.asymmetric.ed25519"],
    excludes=["tkinter", "_tkinter", "PySide6.QtQml", "PySide6.QtQuick", "PySide6.QtQuickWidgets",
              "PySide6.QtPdf", "PySide6.QtPdfWidgets", "PySide6.QtNetwork", "PySide6.QtSql",
              "PySide6.QtTest", "PySide6.QtDBus", "PySide6.QtOpenGL", "PySide6.QtOpenGLWidgets",
              "PySide6.QtConcurrent", "PySide6.QtDesigner", "PySide6.QtHelp", "PySide6.QtUiTools",
              "PySide6.QtXml", "PySide6.QtMultimedia", "PySide6.QtPrintSupport",
              "IPython", "pytest", "pypdf"],
    noarchive=False,
)
# Qt's software-OpenGL fallback is not used by this raster-widget application
a.binaries = [b for b in a.binaries if os.path.basename(b[0]).lower() != "opengl32sw.dll"]
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="SteeringDesignStudio",
          debug=False, strip=False, upx=False, console=False,
          icon=os.path.join(ROOT, "assets", "app.ico"),
          version=os.path.join(ROOT, "build", "version_info.txt"))
coll = COLLECT(exe, a.binaries, a.datas, strip=False, upx=False, name="SteeringDesignStudio")
