"""Regression tests for follow-up review findings, independent of field data."""
import subprocess
import sys
import textwrap
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import openpyxl
import pytest

from hamlo.analysis import reference, sections, surface
from hamlo.io.point_cloud import read_point_cloud
from hamlo.ui import section_dialog, surface_app

ROOT = Path(__file__).resolve().parents[1]


def station(s=0., dr=.02):
    return {"s": s, "ok": True, "pass": True, "dr": dr,
            "ub_max": .02, "ob_max": -.02, "ub_ratio": 0., "ob_ratio": 0., "station_step": .25}


def test_empty_station_summary_is_missing():
    result = sections.station_summary([])
    assert result["n_dr"] == 0
    assert all(np.isnan(result[key]) for key in
               ("dr_span", "dr_min", "dr_max", "dr_first", "dr_last", "dr_min_s", "dr_max_s"))


def test_single_station_keeps_measurement_without_inventing_variation():
    result = sections.station_summary([station(2., .02)])
    assert result["n_dr"] == 1
    assert result["dr_first"] == result["dr_last"] == .02
    assert result["dr_min"] == result["dr_max"] == .02
    assert result["dr_min_s"] == result["dr_max_s"] == 2.
    assert np.isnan(result["dr_span"])


def test_station_summary_uses_actual_step():
    result = sections.station_summary([station(0., .02), station(.25, -.01)])
    assert result["dr_span"] == pytest.approx(.03)
    assert result["run"] == (0., .25, .5)


@pytest.mark.parametrize("step", [0., -.1, np.nan, np.inf, 1e-12])
def test_invalid_or_excessive_station_step_is_rejected(step):
    with pytest.raises(ValueError, match="[Bb]ước|trạm"):
        sections.analyse_stations(np.empty((0, 3)), np.empty(0, dtype=int),
            reference.design_from_params("circular", 5, 5, 0, -2.5), (0., 10.), step=step)


@pytest.mark.parametrize("half", [0., -.1, np.nan, np.inf])
def test_invalid_slice_thickness_is_rejected(half):
    with pytest.raises(ValueError, match="dày"):
        sections.analyse_stations(np.empty((0, 3)), np.empty(0, dtype=int),
            reference.design_from_params("circular", 5, 5, 0, -2.5), (0., 1.), half=half)


@pytest.mark.parametrize("content,fragment", [
    ("x,y,z\n1,2,3\n", "10 điểm"),
    ("x,y,z\n", "điểm"),
    ("x,y\n" + "1,2\n" * 10, "X, Y, Z"),
    ("x,y,z\n" + "nan,inf,1\n" * 10, "10 điểm"),
    ("x,y,z\nwrong,2,3\n", "CSV/TXT"),
])
def test_malformed_csv_reports_domain_error(tmp_path, content, fragment):
    path = tmp_path / "input.csv"
    path.write_text(content, encoding="utf-8")
    with pytest.raises(RuntimeError, match=fragment):
        read_point_cloud(str(path))


def test_surface_export_permission_error_is_reported(tmp_path, monkeypatch):
    x, y = np.meshgrid(np.linspace(-.6, .6, 31), np.linspace(-.6, .6, 31))
    points = np.c_[x.ravel(), y.ravel(), np.zeros(x.size)]
    result = surface.analyse_surface([points, points.copy()], use_icp=False, log=lambda _: None)
    app = SimpleNamespace(result=result, file_paths=["a", "b"], scope_note="test", alg_by_file={})
    errors = []
    monkeypatch.setattr(surface_app, "DATA_DIR", str(tmp_path))
    monkeypatch.setattr(surface_app.messagebox, "showerror", lambda *a, **k: errors.append(a))
    def locked(*args, **kwargs):
        raise PermissionError("synthetic locked workbook")
    monkeypatch.setattr(openpyxl.Workbook, "save", locked)
    surface_app.SurfaceMonitorApp.export_excel(app, open_after=False)
    assert errors and "đang mở" in errors[0][1]
    assert app.result is result


def test_real_tk_input_changes_clear_all_result_views(tmp_path):
    script = textwrap.dedent(r"""
        import sys
        sys.path.insert(0, sys.argv[1])
        import tkinter as tk
        from pathlib import Path
        import numpy as np
        import matplotlib.pyplot as plt
        from hamlo.ui import surface_app
        from hamlo.ui.viewer import Fast3DViewer
        surface_app.DATA_DIR = sys.argv[2]
        surface_app.SURF_STARTUP_CONFIG = str(Path(sys.argv[2]) / 'none.json')
        surface_app.get_last_folder = lambda: None
        Fast3DViewer.show = lambda self: None
        root = tk.Tk()
        root.withdraw()
        try:
            app = surface_app.SurfaceMonitorApp(root)
            x,y = np.meshgrid(np.linspace(-.6,.6,31), np.linspace(-.6,.6,31))
            points = np.c_[x.ravel(), y.ravel(), np.zeros(x.size)]
            app.file_paths = ['a.e57', 'b.e57', 'c.e57']
            app.clouds = {name: points + [0,0,i*.01] for i,name in enumerate(app.file_paths)}
            app.load_info = {name: (len(points),0.) for name in app.file_paths}
            app.refresh_listbox()
            app._rebuild_day_menu()
            app.var_icp.set(False)
            app.var_filter_obs.set(False)
            app.run_analysis()
            app.view_3d()
            viewer_figure = app._viewer.fig.number
            overlay = app.open_surface_overlay()
            overlay.window.withdraw()
            app.listbox_files.selection_clear(0, 'end')
            app.listbox_files.selection_set(2)
            app.remove_selected()
            assert app.file_paths == ['a.e57', 'b.e57']
            assert app.result is None and app.comp is None
            assert not app.tree_cycles.get_children() and not app.tree_pairs.get_children()
            assert app._viewer is None and not plt.fignum_exists(viewer_figure)
            assert not overlay.window.winfo_exists()
            assert 'PHÂN TÍCH LẠI' in app.fig.axes[0].texts[0].get_text()
            # Repeated ALG assignment must always start from untouched input points.
            surface_app.validate_topcon_e57 = lambda path: None
            matrix = np.eye(4)
            matrix[:3,3] = [10,20,30]
            surface_app.read_topcon_alg = lambda path: (path, matrix.copy())
            before = app.clouds['a.e57'].copy()
            app.set_topcon_alg('a.e57', 'synthetic.alg')
            app.set_topcon_alg('a.e57', 'synthetic.alg')
            np.testing.assert_allclose(app._cloud_before_icp('a.e57'), before + matrix[:3,3])
            np.testing.assert_array_equal(app.clouds['a.e57'], before)
            app.set_topcon_alg('a.e57', None)
            np.testing.assert_array_equal(app._cloud_before_icp('a.e57'), before)
            # A failed file read retains the original input set and a successful read invalidates it.
            app.run_analysis()
            prior = app.result
            errors = []
            surface_app.messagebox.showerror = lambda *a, **k: errors.append(a)
            def reader(path):
                if path == 'bad.csv':
                    raise RuntimeError('synthetic read failure')
                return points.copy()
            surface_app.read_point_cloud = reader
            app.load_paths(['bad.csv'])
            assert app.result is prior and errors and len(app.file_paths) == 2
            app.load_paths(['new.csv'])
            assert app.result is None and app.comp is None and len(app.file_paths) == 3
        finally:
            plt.close('all')
            root.destroy()
    """)
    run = subprocess.run([sys.executable, "-X", "utf8", "-B", "-I", "-c", script,
                          str(ROOT / "src"), str(tmp_path)], capture_output=True,
                         text=True, encoding="utf-8", timeout=90)
    assert run.returncode == 0, run.stdout + run.stderr


@pytest.mark.parametrize("rows,expected", [
    ([], "KHÔNG ĐỦ DỮ LIỆU"),
    ([station()], "chưa thể kết luận toàn phạm vi"),
    ([station(), station(.25), {"s": .5, "ok": False}], "chưa thể kết luận toàn phạm vi"),
    ([station(), station(.25)], "TRONG DUNG SAI tại ít nhất 95% trạm có số đo"),
])
def test_section_report_qualifies_missing_and_single_station(rows, expected):
    captured = []
    alert = {}
    floor = dict(u_range=(-2.5,2.5), s_range=(0.,0.), v_range=(-2.5,2.5),
                 equation="synthetic plane", count=100, pct=10., n_core=100,
                 area=25., rms_mm=0.)
    dialog = SimpleNamespace(
        txt_summary=SimpleNamespace(delete=lambda *a: None, insert=lambda *a: captured.append(a[-1])),
        lbl_sec_alert=SimpleNamespace(config=lambda **kw: alert.update(kw)),
        axis_info=dict(mode_type="shaft", s_bounds=(0.,1.), length_L=1., s_name="Z",
                       u_bounds=(-2.5,2.5), v_bounds=(-2.5,2.5), width_W=5., height_H=5.,
                       u_name="X", v_name="Y"),
        surface_details={"Floor":floor, "Other":{"count":0,"pct":0.}},
        design=reference.design_from_params("circular",5.,5.,0.,-2.5),
        summary=sections.station_summary(rows), surf_dev={}, _mm=lambda v: v*1000.)
    section_dialog.DecompositionDialog._update_report(dialog)
    assert expected in captured[0] and expected in alert["text"]
    assert "nan" not in captured[0].lower()
    if len(rows) == 1:
        assert "2.520 m" in captured[0]
        assert "cần ít nhất hai trạm" in captured[0]


def test_real_tk_volume_calculate_export_and_invalidation(tmp_path):
    script = textwrap.dedent(r"""
        import sys
        sys.path[:0] = [sys.argv[1], sys.argv[2]]
        import tkinter as tk
        from pathlib import Path
        import numpy as np
        import matplotlib.pyplot as plt
        import openpyxl
        from hamlo.ui import surface_app, shaft_volume_panel
        from verification.probe_geometry_followup import cylinder
        surface_app.DATA_DIR = sys.argv[3]
        surface_app.SURF_STARTUP_CONFIG = str(Path(sys.argv[3]) / 'none.json')
        surface_app.get_last_folder = lambda: None
        root = tk.Tk()
        root.withdraw()
        try:
            app = surface_app.SurfaceMonitorApp(root)
            app.file_paths = ['a.e57','b.e57']
            app.clouds = {'a.e57': cylinder(2.), 'b.e57': cylinder(2.05)}
            app.load_info = {p:(len(app.clouds[p]),0.) for p in app.file_paths}
            app.refresh_listbox()
            app._rebuild_day_menu()
            panel = app.open_shaft_volume()
            panel.confirm.set(True)
            for var, val in zip(panel.params, (0.,1.,.25,0.,0.,2.,.4)):
                var.set(str(val))
            panel.calculate()
            assert panel.result is not None and len(panel.summary.get_children()) == 2
            expected = .5*72*np.sin(2*np.pi/72)*np.square([2.,2.05])
            np.testing.assert_allclose(panel.result['closed_volumes'],expected)
            destination = Path(sys.argv[3]) / 'volume.xlsx'
            shaft_volume_panel.filedialog.asksaveasfilename = lambda **k: str(destination)
            messages, errors = [], []
            shaft_volume_panel.messagebox.showinfo = lambda *a, **k: messages.append(a)
            shaft_volume_panel.messagebox.showerror = lambda *a, **k: errors.append(a)
            panel.export()
            assert messages and destination.is_file()
            wb = openpyxl.load_workbook(destination, data_only=True)
            assert wb.sheetnames == ['The_Tich','Mat_Cat','Doan_Tich_Phan']
            np.testing.assert_allclose([wb['The_Tich'].cell(i,2).value for i in (2,3)],expected)
            assert abs(wb['The_Tich'].cell(3,3).value - (expected[1]-expected[0])) < 1e-10
            assert wb['Mat_Cat'].max_row == 6 and wb['Doan_Tich_Phan'].max_row == 5
            wb.close()
            save = openpyxl.Workbook.save
            def locked(*a, **k):
                raise PermissionError('synthetic locked workbook')
            openpyxl.Workbook.save = locked
            panel.export()
            openpyxl.Workbook.save = save
            assert errors and panel.result is not None
            panel.params[2].set('0')
            assert panel.result is None and panel.btn_export.instate(['disabled'])
            assert not panel.summary.get_children() and not panel.sections.get_children()
            assert not panel.intervals.get_children()
            panel.calculate()
            assert panel.result is None and len(errors) == 2
            panel.params[2].set('.25')
            panel.calculate()
            assert panel.result is not None
            # Changing input coordinates also discards the result, even with identical file names.
            app.clouds['b.e57'] = cylinder(2.1)
            panel.refresh_inputs(None)
            assert panel.result is None and panel.btn_export.instate(['disabled'])
        finally:
            plt.close('all')
            root.destroy()
    """)
    run = subprocess.run([sys.executable, "-X", "utf8", "-B", "-I", "-c", script,
                          str(ROOT / "src"), str(ROOT), str(tmp_path)], capture_output=True,
                         text=True, encoding="utf-8", timeout=90)
    assert run.returncode == 0, run.stdout + run.stderr
