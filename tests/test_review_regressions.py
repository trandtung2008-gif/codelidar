"""Regression coverage ported from code, adapted to the updated upstream."""
import subprocess
import sys
import textwrap
from pathlib import Path
from types import SimpleNamespace

import laspy
import matplotlib.pyplot as plt
import numpy as np
import openpyxl
import pye57
import pytest

from hamlo.analysis import reference, surface
from hamlo.io.discovery import discover_files_in
from hamlo.io.point_cloud import read_point_cloud
from hamlo.io.topcon import validate_topcon_e57
from hamlo.ui import section_dialog, surface_app
from hamlo.ui.viewer import Fast3DViewer

ROOT = Path(__file__).resolve().parents[1]

def plane():
    x, y = np.meshgrid(np.linspace(-.6, .6, 31), np.linspace(-.6, .6, 31))
    return np.c_[x.ravel(), y.ravel(), np.zeros(x.size)]


def shaft():
    angle, height = np.meshgrid(np.linspace(0, 2*np.pi, 180, endpoint=False),
                                np.linspace(0, 10, 51))
    return np.c_[(2.5*np.cos(angle)).ravel(), height.ravel(), (2.5*np.sin(angle)).ravel()]


class Widget:
    def config(self, **kw):
        self.options = kw

    def delete(self, *args):
        self.text = ""

    def insert(self, *args):
        self.text = args[-1]

    def get(self):
        return "all"


def test_missing_measurements_remain_nan_and_icp_explains_failure():
    p = plane()
    res = surface.analyse_surface([p, p + [100, 0, 0]], log=lambda _: None)
    day = res["days"][1]
    assert day["valid_n"] == 0 and day["valid_pct"] == 0
    assert all(np.isnan(day[k]) for k in
               ("median_abs_mm", "p90_abs_mm", "max_abs_mm", "changed_pct", "match_pct"))
    assert day["icp"]["status"] == "insufficient_pairs"
    assert "không đủ cặp ghép" in surface.surface_icp_note(day["icp"])
    assert day["median_to_ref_mm"] == day["icp"]["median_before"]


@pytest.mark.parametrize("fraction,shift,state", [(1., .2, "rejected"), (0., -.01, "insufficient_pairs")])
def test_unaccepted_icp_keeps_input_measurements(monkeypatch, fraction, shift, state):
    p = plane()
    monkeypatch.setattr(surface, "icp_align", lambda *a, **k:
                        (np.eye(3), np.array([0, 0, shift]), 0., fraction))
    res = surface.analyse_surface([p, p + [0, 0, .01]], log=lambda _: None)
    day = res["days"][1]
    assert not day["icp"]["applied"] and day["icp"]["status"] == state
    assert day["median_to_ref_mm"] == pytest.approx(10)
    assert day["aligned_cloud"] is None
    assert np.nanmedian(np.abs(res["dists"][:, 1])) == pytest.approx(10)


def test_mixed_missing_cycle_is_visible_in_overall_status():
    p = plane()
    res = surface.analyse_surface([p, p.copy(), p + [100, 0, 0]], use_icp=False, log=lambda _: None)
    app = SimpleNamespace(result=res, file_paths=["a", "b", "c"], clouds={"a": p},
                          scope_note="synthetic", alg_by_file={}, var_day=Widget(),
                          txt_report=Widget(), lbl_status=Widget())
    surface_app.SurfaceMonitorApp.update_report(app)
    assert "KHÔNG ĐỦ DỮ LIỆU" in app.lbl_status.options["text"]
    assert "1 file" in app.lbl_status.options["text"]
    fig, ax = plt.subplots()
    try:
        surface_app.SurfaceMonitorApp._draw_change_bars(app, ax, res, 50)
        fig.canvas.draw()
        assert any(t.get_text() == "—" for t in ax.texts)
    finally:
        plt.close(fig)


def test_reference_scope_and_excel_match_actual_fitted_points(tmp_path, monkeypatch):
    points = shaft()
    design = reference.estimate_design(points, "circular", 1, 2, mode="shaft")
    assert design["reference_scope"] == "whole_cloud"
    assert design["n_ref"] == len(points)
    assert design["s_ref"] == (0, 10) and design["requested_s_ref"] == (1, 2)
    assert design["R"] == pytest.approx(2.5, abs=1e-8)
    assert "toàn bộ" in reference.reference_label(design)
    axis = dict(mode_type="shaft", s_name="Z", u_name="X", v_name="Y",
                s_bounds=(0, 10), u_bounds=(-2.5, 2.5), v_bounds=(-2.5, 2.5))
    app = SimpleNamespace(current_fname=str(tmp_path / "shaft.e57"), axis_info=axis,
                          design=design, summary={}, surface_details={}, surf_dev={}, rows=[])
    messages, errors = [], []
    monkeypatch.setattr(section_dialog.messagebox, "showinfo", lambda *a: messages.append(a))
    monkeypatch.setattr(section_dialog.messagebox, "showerror", lambda *a: errors.append(a))
    section_dialog.DecompositionDialog._export_excel(app)
    assert messages and not errors
    wb = openpyxl.load_workbook(tmp_path / "shaft_BocTach_TietDien.xlsx")
    try:
        values = dict(wb["Tong_Quan"].values)
        assert values["Nguồn tiết diện chuẩn"] == reference.reference_label(design)
        assert values["Số điểm tham chiếu"] == len(points)
        assert values["Khoảng tham chiếu thực dùng (m)"] == "0.000 → 10.000"
    finally:
        wb.close()


def test_reference_fallback_is_disclosed():
    points = shaft()
    design = reference.estimate_design(points, "box", 100, 101)
    assert design["reference_scope"] == "whole_cloud_fallback"
    assert design["s_ref"] == (0, 10) and design["n_ref"] == len(points)
    assert "thiếu điểm" in reference.reference_label(design)


def test_3d_uses_filtered_measurements_in_alg_frame(monkeypatch):
    local = np.vstack([np.c_[np.linspace(0, .1, 24), np.zeros(24), np.ones(24)],
                       np.c_[np.linspace(3, 3.1, 6), np.zeros(6), np.ones(6)]])
    frame = np.eye(4)
    frame[:3, 3] = [100, 200, 25]
    cores = local + frame[:3, 3]
    dists = np.c_[np.zeros(30), np.r_[np.full(24, 100.), np.arange(6.)]]
    result = dict(cores=cores, dists=dists.copy(), reference_alg=frame, filter_obstacles=True,
                  bounds=(cores.min(0)-1, cores.max(0)+1))
    monkeypatch.setattr(Fast3DViewer, "show", lambda self: None)
    app = SimpleNamespace(result=result, file_paths=["a", "b"])
    surface_app.SurfaceMonitorApp.view_3d(app)
    try:
        panel = app._viewer.panels[1]
        np.testing.assert_array_equal(panel["c"], np.arange(6.))
        np.testing.assert_array_equal(panel["x"], cores[24:, 0])
        np.testing.assert_array_equal(result["dists"], dists)
    finally:
        plt.close(app._viewer.fig)


def test_3d_renders_empty_cycle(monkeypatch):
    p = plane()
    result = surface.analyse_surface([p, p + [100, 0, 0]], log=lambda _: None)
    monkeypatch.setattr(Fast3DViewer, "show", lambda self: None)
    app = SimpleNamespace(result=result, file_paths=["a", "b"])
    surface_app.SurfaceMonitorApp.view_3d(app)
    try:
        assert len(app._viewer.panels[1]["c"]) == 0
        app._viewer._render(hq=False)
    finally:
        plt.close(app._viewer.fig)


def test_3d_all_filtered_is_reported(monkeypatch):
    p = plane()
    result = surface.analyse_surface([p, p.copy()], filter_obstacles=True, log=lambda _: None)
    messages = []
    monkeypatch.setattr(surface_app.messagebox, "showinfo", lambda *a: messages.append(a))
    surface_app.SurfaceMonitorApp.view_3d(SimpleNamespace(result=result, file_paths=["a", "b"]))
    assert messages and "Không có điểm" in messages[0][1]


def test_discovery_excludes_auxiliary_files(tmp_path):
    for name in ("cau_hinh_be_mat.txt", "requirements.txt", "requirements-dev.txt",
                 "BaoCao_test.csv", "KetQua_test.csv", "cloud.csv"):
        (tmp_path / name).write_text("dummy", encoding="utf-8")
    assert [Path(p).name for p in discover_files_in(str(tmp_path))] == ["cloud.csv"]


@pytest.mark.parametrize("suffix", [".csv", ".las", ".e57"])
def test_real_format_roundtrip(tmp_path, suffix):
    points = plane() + [1, 2, 3]
    path = tmp_path / ("cloud" + suffix)
    if suffix == ".csv":
        np.savetxt(path, points, delimiter=",", header="x,y,z", comments="")
    elif suffix == ".las":
        header = laspy.LasHeader(point_format=3, version="1.2")
        header.scales = [.0001] * 3
        cloud = laspy.LasData(header)
        cloud.x, cloud.y, cloud.z = points.T
        cloud.write(path)
    else:
        with pye57.E57(str(path), mode="w") as cloud:
            cloud.write_scan_raw(dict(zip(("cartesianX", "cartesianY", "cartesianZ"), points.T)))
    np.testing.assert_allclose(read_point_cloud(str(path)), points, atol=1e-4)


def test_multiscan_e57_pose_and_alg_guard(tmp_path):
    points = plane()
    path = tmp_path / "posed.e57"
    with pye57.E57(str(path), mode="w") as cloud:
        for shift in ([0., 0., 0.], [1., 2., 3.]):
            cloud.write_scan_raw(dict(zip(("cartesianX", "cartesianY", "cartesianZ"), points.T)),
                                 rotation=np.array([1., 0., 0., 0.]), translation=np.array(shift))
    np.testing.assert_allclose(read_point_cloud(str(path)), np.vstack([points, points+[1, 2, 3]]), atol=1e-8)
    with pytest.raises(ValueError):
        validate_topcon_e57(str(path))


def test_real_tk_success_export_then_failure_clears_stale_result(tmp_path):
    script = textwrap.dedent(r"""
        import sys
        sys.path.insert(0, sys.argv[1])
        import tkinter as tk
        import matplotlib.pyplot as plt
        import numpy as np
        import openpyxl
        from pathlib import Path
        from hamlo.ui import surface_app
        surface_app.DATA_DIR = sys.argv[2]
        surface_app.SURF_STARTUP_CONFIG = str(Path(sys.argv[2]) / 'none.json')
        surface_app.get_last_folder = lambda: None
        errors = []
        surface_app.messagebox.showerror = lambda *a, **k: errors.append(a)
        root = tk.Tk()
        root.withdraw()
        try:
            app = surface_app.SurfaceMonitorApp(root)
            x, y = np.meshgrid(np.linspace(-.6,.6,31), np.linspace(-.6,.6,31))
            points = np.c_[x.ravel(), y.ravel(), np.zeros(x.size)]
            app.file_paths = ['a.e57', 'b.e57']
            app.clouds = {'a.e57': points, 'b.e57': points + [0,0,.01]}
            app.load_info = {p: (len(points),0.) for p in app.file_paths}
            app.refresh_listbox()
            app.var_icp.set(False)
            app.var_filter_obs.set(False)
            app.run_analysis()
            assert app.result is not None
            app.export_excel(open_after=False)
            wb = openpyxl.load_workbook(Path(sys.argv[2]) / 'BaoCao_BeMat_TongQuat.xlsx')
            assert abs(wb['Tong_Quan'].cell(3,7).value - 10) < 1e-7
            wb.close()
            def fail(*a, **kw):
                raise RuntimeError('synthetic failure')
            surface_app.analyse_surface = fail
            app.run_analysis()
            assert app.result is None and app.comp is None and errors
            assert not app.tree_cycles.get_children() and not app.tree_pairs.get_children()
            assert 'synthetic failure' in app.txt_report.get('1.0','end')
            app.result, app.comp = {'stale': True}, {'stale': True}
            app.file_paths = ['a.e57']
            app.run_analysis()
            assert app.result is None and app.comp is None
        finally:
            plt.close('all')
            root.destroy()
    """)
    run = subprocess.run([sys.executable, "-X", "utf8", "-B", "-I", "-c", script,
                          str(ROOT / "src"), str(tmp_path)], capture_output=True,
                         text=True, encoding="utf-8", timeout=60)
    assert run.returncode == 0, run.stdout + run.stderr
