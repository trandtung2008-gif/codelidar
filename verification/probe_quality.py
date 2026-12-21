"""Characterize outcomes against old protections without masking failures as passes."""
from __future__ import annotations

import json
import math
import os
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

os.environ.setdefault("MPLBACKEND", "Agg")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import numpy as np
import openpyxl

from hamlo.analysis import reference, sections, surface
from hamlo.ui import surface_app

assert Path(surface.__file__).resolve().is_relative_to(ROOT / "src")


class Widget:
    def config(self, **kw):
        self.options = kw

    def delete(self, *args):
        self.text = ""

    def insert(self, *args):
        self.text = args[-1]

    def get(self):
        return "all"


def main():
    x, y = np.meshgrid(np.linspace(-.6, .6, 31), np.linspace(-.6, .6, 31))
    p = np.c_[x.ravel(), y.ravel(), np.zeros(x.size)]
    no_overlap = surface.analyse_surface([p, p + [100, 0, 0]], log=lambda s: None)
    obj = SimpleNamespace(result=no_overlap, file_paths=["a.e57", "b.e57"],
                          clouds={"a.e57": p}, scope_note="synthetic", var_day=Widget(),
                          alg_by_file={}, txt_report=Widget(), lbl_status=Widget())
    surface_app.SurfaceMonitorApp.update_report(obj)
    with tempfile.TemporaryDirectory(prefix="3DCloudQA-") as temp:
        surface_app.DATA_DIR = temp
        surface_app.SurfaceMonitorApp.export_excel(obj, open_after=False)
        wb = openpyxl.load_workbook(Path(temp) / "BaoCao_BeMat_TongQuat.xlsx")
        sheet = wb["Tong_Quan"]
        cols = {str(i): sheet.cell(3, i).value for i in (5, 6, 7, 8, 9, 13, 14)}
        wb.close()

    cores = np.vstack([np.c_[np.linspace(0, .1, 24), np.zeros(24), np.ones(24)],
                       np.c_[np.linspace(3, 3.1, 6), np.zeros(6), np.ones(6)]])
    dists = np.c_[np.zeros(30), np.r_[np.full(24, 100.), np.zeros(6)]]
    days, _, _ = surface.summarise_surface(dists, cores, 50, filter_obstacles=True)
    pair = surface.cycle_comparison({"dists": dists, "days": days, "cores": cores, "filter_obstacles": True})

    theta = np.linspace(-.05, .05, 200)
    sparse = np.c_[2.5*np.cos(theta), np.full(200, .5), 2.5*np.sin(theta)]
    des = reference.design_from_params("circular", 5, 5, 0, -2.5)
    one = sections.analyse_stations(sparse, np.full(200, 3), des, (.5, 1),
                                    allowed=(2,3,4,5), shaft=True)[0]
    miss = no_overlap["days"][1]
    result = {
        "scope": "Synthetic characterization, not acceptance. source plotted/exported on local temporary files.",
        "input_no_overlap": {
            "raw_n_valid": miss["valid_n"],
            "raw_is_all_nan": bool(np.isnan(no_overlap["dists"][:, 1]).all()),
            "gui_status": obj.lbl_status.options["text"],
            "gui_reports_no_valid_points": "Chưa có điểm lõi so sánh hợp lệ." in obj.txt_report.text,
            "icp_matching_pair_fraction": miss["icp"]["pair_frac"],
            "xlsx_column_values_row_3": cols,
            "xlsx_missing_intended_blanks_cols_6_7_8_9_13": all(cols[str(i)] is None for i in (6,7,8,9,13)),
        },
        "input_filtered_24_of_30": {
            "filtered_valid_n": days[1]["valid_n"],
            "summary_median_mm": days[1]["median_abs_mm"],
            "pair_median_mm": float(pair["med"][0,1]),
            "figures_and_pair_same_measure_without_disclosure": bool(days[1]["median_abs_mm"] == pair["med"][0,1]),
        },
        "dense_narrow_slice": {
            "points": one["n"], "angular_span_deg": math.degrees(.1),
            "program_pass": bool(one["pass"]), "note": "count does not establish angular support"
        },
    }
    print(json.dumps(result, ensure_ascii=False, allow_nan=False, indent=2))


if __name__ == "__main__":
    main()
