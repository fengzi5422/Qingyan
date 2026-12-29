"""PyInstaller entry point. Use the package's real application and checks."""

import runpy

runpy.run_module("qingyan.__main__", run_name="__main__")
