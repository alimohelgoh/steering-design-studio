"""Launcher used by PyInstaller and for running from source:  python src/run_app.py"""
import sys

from steering_app.app import main

if __name__ == "__main__":
    sys.exit(main())
