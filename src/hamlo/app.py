"""App entrypoint; parsing --help does not import GUI or scientific dependencies."""

import argparse
import os
from pathlib import Path


def main(argv=None):
    parser = argparse.ArgumentParser(description="LiDAR: surface, section and shaft analysis")
    parser.add_argument("--data-dir", type=Path, default=Path.cwd(),
                        help="Folder with point clouds and optional startup-pair configuration")
    args = parser.parse_args(argv)
    if not args.data_dir.is_dir():
        parser.error("--data-dir must point to an existing directory")
    os.environ["HAMLO_DATA_DIR"] = str(args.data_dir.resolve())

    import tkinter as tk

    import matplotlib.pyplot as plt

    from hamlo.ui.surface_app import SurfaceMonitorApp

    root = tk.Tk()
    try:
        SurfaceMonitorApp(root)
        root.mainloop()
    finally:
        plt.close("all")
        try:
            root.destroy()
        except tk.TclError:
            pass  # The window manager may have destroyed it already.
