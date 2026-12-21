"""Shaft volume tab, plots and workbook export."""

from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from hamlo.io.dependencies import openpyxl
from openpyxl.styles import Font
from openpyxl.styles import PatternFill
from tkinter import filedialog
from tkinter import messagebox
from tkinter import ttk
import matplotlib.pyplot as plt
import numpy as np
import os
import tkinter as tk
from hamlo.analysis.shaft_volume import calculate_shaft_volumes, shaft_volume_reference
from hamlo.config import (
    SHAFT_VOLUME_MIN_HALF_POINTS,
    SHAFT_VOLUME_RADIAL_SPREAD,
    SHAFT_VOLUME_SECTORS,
    SHAFT_VOLUME_SOURCE,
)



class ShaftVolumePanel:
    """Kết quả thể tích lòng giếng trên phần có đủ dữ liệu của các file đã chọn."""

    def __init__(self, app, frame):
        self.app = app
        self.result = None
        self.input_key = None
        self.paths = ()
        top = ttk.Frame(frame, padding=(10, 8))
        top.pack(fill=tk.X)
        ttk.Label(top, text="File tính thể tích").grid(row=0, column=0, sticky="w")
        self.scope = ttk.Combobox(top, state="readonly", width=34)
        self.scope.grid(row=0, column=1, columnspan=2, sticky="w", padx=6)
        self.scope.bind("<<ComboboxSelected>>", self._set_scope)
        self.confirm = tk.BooleanVar(frame)
        self.confirm_box = ttk.Checkbutton(top, text="Xác nhận các file cùng hệ tọa độ XYZ (m)",
                                           variable=self.confirm, command=self._invalidate)
        self.confirm_box.grid(row=0, column=3, columnspan=4, sticky="w")
        self.params = []
        controls = ttk.Frame(top)
        controls.grid(row=1, column=0, columnspan=7, sticky="w", pady=(7, 3))
        for col, caption in enumerate(("Z đầu (m)", "Z cuối (m)", "Bước tối đa (m)",
                                       "Tâm X (m)", "Tâm Y (m)", "Bán kính gợi ý (m)",
                                       "Dải lọc ± (m)")):
            ttk.Label(controls, text=caption).grid(row=0, column=col, padx=(0, 7), sticky="w")
            var = tk.StringVar(frame)
            ttk.Entry(controls, textvariable=var, width=11).grid(row=1, column=col, padx=(0, 7), sticky="w")
            self.params.append(var)
            var.trace_add("write", self._invalidate)
        self.btn_calc = ttk.Button(controls, text="Tính thể tích", command=self.calculate)
        self.btn_calc.grid(row=1, column=7, padx=(5, 5))
        self.btn_export = ttk.Button(controls, text="Xuất Excel…", command=self.export)
        self.btn_export.grid(row=1, column=8)
        ttk.Label(top, text="Dữ liệu sau ALG (nếu có), trước ICP. Lọc điểm thành quanh bán kính gợi ý, chia góc 5°.").grid(
            row=2, column=0, columnspan=7, sticky="w", pady=(4, 0))

        self.status = tk.StringVar(frame)
        ttk.Label(frame, textvariable=self.status, padding=(10, 2), wraplength=790).pack(fill=tk.X)
        summary_frame = ttk.Frame(frame, padding=(10, 4))
        summary_frame.pack(fill=tk.X)
        self.summary_headers = ("Tệp", "V đủ vòng (m³)", "ΔV đủ vòng (m³)", "V cung chung (m³)",
                                "ΔV cung chung (m³)", "ΔV so file trước (m³)")
        self.summary = self._table(summary_frame, self.summary_headers, (255, 130, 135, 145, 155, 155), 3)
        ttk.Label(frame, padding=(10, 1), wraplength=790,
                  text="ΔV so với file đầu trong phạm vi chọn. Cột so file trước dùng cùng các cung quan sát chung. "
                       "Độ phủ tính theo góc và cao độ. Chưa có ước lượng độ bất định của ΔV.").pack(fill=tk.X)
        body = ttk.Panedwindow(frame, orient=tk.HORIZONTAL)
        body.pack(fill=tk.BOTH, expand=True, padx=10, pady=(5, 8))
        self.detail_tabs = ttk.Notebook(body)
        slice_frame = ttk.Frame(self.detail_tabs)
        self.interval_tab = ttk.Frame(self.detail_tabs)
        interval_frame = ttk.Frame(self.interval_tab)
        chart_frame = ttk.Frame(body)
        body.add(self.detail_tabs, weight=3)
        body.add(chart_frame, weight=2)
        self.detail_tabs.add(slice_frame, text="Diện tích mặt cắt")
        self.detail_tabs.add(self.interval_tab, text="Thể tích từng đoạn")
        self.sections = self._table(slice_frame, ("Z (m)", "Chung (%)"), (86, 85), 12)
        interval_frame.pack(fill=tk.BOTH, expand=True)
        self.intervals = self._table(interval_frame, ("Z đầu (m)", "Z cuối (m)", "Chung (%)"), (70, 70, 70), 12)
        ttk.Label(self.interval_tab,
                  text="Thể tích tính trên các cung chung ở cả hai đầu đoạn. Chênh lệch tính so với file đầu.",
                  padding=(5, 3), wraplength=370).pack(fill=tk.X)
        self.sections.bind("<<TreeviewSelect>>", self._draw_section)
        self.intervals.bind("<<TreeviewSelect>>", self._draw_section)
        self.detail_tabs.bind("<<NotebookTabChanged>>", self._draw_section)
        self.figure = plt.Figure(figsize=(4.3, 3.5), dpi=100, layout="constrained")
        self.ax = self.figure.add_subplot(111)
        self.canvas = FigureCanvasTkAgg(self.figure, master=chart_frame)
        self.canvas.get_tk_widget().pack(fill=tk.BOTH, expand=True)

    def refresh_inputs(self, pair):
        files = tuple(self.app.file_paths)
        key = (tuple((path, id(self.app.clouds[path]), id(self.app.alg_by_file.get(path)))
                     for path in files), pair)
        if key == self.input_key:
            return
        self.input_key = key
        self.names = {path: f"File {i + 1} · {os.path.basename(path)}" for i, path in enumerate(files)}
        self.scopes = {}
        if pair and len(files) > 2:
            label = f"Cặp File {pair[0] + 1} và File {pair[1] + 1}"
            self.scopes[label] = tuple(files[i] for i in pair)
        if len(files) > 1:
            self.scopes["Tất cả file đã nạp"] = files
        self.scopes.update({name: (path,) for path, name in self.names.items()})
        self.scope.configure(values=list(self.scopes), state="readonly" if files else "disabled")
        self.scope.set(next(iter(self.scopes), ""))
        self._set_scope()

    @staticmethod
    def _set_columns(tree, headings, widths):
        keys = [str(col) for col in range(len(headings))]
        tree.configure(columns=keys)
        for key, heading, width in zip(keys, headings, widths):
            tree.heading(key, text=heading)
            tree.column(key, width=width, minwidth=width, stretch=False, anchor=tk.CENTER)

    def _table(self, parent, headings, widths, height):
        tree = ttk.Treeview(parent, show="headings", height=height, selectmode="browse")
        self._set_columns(tree, headings, widths)
        vertical = ttk.Scrollbar(parent, orient=tk.VERTICAL, command=tree.yview)
        horizontal = ttk.Scrollbar(parent, orient=tk.HORIZONTAL, command=tree.xview)
        tree.configure(yscrollcommand=vertical.set, xscrollcommand=horizontal.set)
        parent.columnconfigure(0, weight=1)
        parent.rowconfigure(0, weight=1)
        tree.grid(row=0, column=0, sticky="nsew")
        vertical.grid(row=0, column=1, sticky="ns")
        horizontal.grid(row=1, column=0, sticky="ew")
        return tree

    def _invalidate(self, *_):
        if self.result is not None:
            self.result = None
            self.btn_export.state(["disabled"])
            self.status.set("Thông số đã đổi. Bấm Tính thể tích để cập nhật.")
            for tree in (self.summary, self.sections, self.intervals):
                tree.delete(*tree.get_children())
            self._draw_section()

    def _set_scope(self, _event=None):
        self._invalidate()
        self.paths = self.scopes.get(self.scope.get(), ())
        self.btn_calc.state(["!disabled"] if self.paths else ["disabled"])
        self.btn_export.state(["disabled"])
        if not self.paths:
            self.confirm.set(False)
            self.confirm_box.state(["disabled"])
            for var in self.params:
                var.set("")
            self.status.set("Nạp ít nhất một file điểm quét để tính thể tích.")
            self._draw_section()
            return
        aligned = all(path in self.app.alg_by_file for path in self.paths)
        self.confirm.set(aligned or len(self.paths) == 1)
        self.confirm_box.state(["!disabled"] if len(self.paths) > 1 else ["disabled"])
        samples = [self.app._cloud_before_icp(path, stride=max(1, len(self.app.clouds[path]) // 50_000))
                   for path in self.paths]
        bands = [np.percentile(sample[:, 2], [1, 99]) for sample in samples]
        low_file = max(range(len(bands)), key=lambda i: bands[i][0])
        high_file = min(range(len(bands)), key=lambda i: bands[i][1])
        z_min = np.ceil(bands[low_file][0] * 1000) / 1000
        z_max = np.floor(bands[high_file][1] * 1000) / 1000
        if z_max > z_min:
            bounds = (f"{z_min:.3f}", f"{z_max:.3f}")
            ref = samples[0][(samples[0][:, 2] >= z_min) & (samples[0][:, 2] <= z_max)]
            self.status.set("Kiểm tra khoảng Z và dải lọc thành, sau đó bấm Tính thể tích.")
        else:
            bounds = ("", "")
            ref = samples[0]
            self.status.set(self._missing_z_text(bands, low_file, high_file))
        x, y, r = shaft_volume_reference(ref if len(ref) >= 10 else samples[0])
        for var, val in zip(self.params, (*bounds, "0.25", f"{x:.4f}", f"{y:.4f}", f"{r:.4f}", "0.25")):
            var.set(val)
        if z_max > z_min and r > 0.25:
            if self.confirm.get():
                self.calculate()
                return
            self.status.set("Xác nhận các file cùng hệ tọa độ XYZ rồi bấm Tính thể tích.")
        self._draw_section()

    def _missing_z_text(self, bands, low_file, high_file):
        if len(self.paths) == 1:
            return "Vùng điểm chính của file không có khoảng cao độ đủ để đặt các mặt cắt ngang."
        if not self.confirm.get():
            return "Chưa xác nhận các file cùng hệ tọa độ XYZ. Kiểm tra ALG hoặc hệ tọa độ của từng file."
        intervals = []
        for i in dict.fromkeys((low_file, high_file)):
            lo, hi = bands[i]
            intervals.append(f"{self.names[self.paths[i]]}: {lo:.3f} đến {hi:.3f} m")
        return ("Chưa có khoảng Z chung trong vùng điểm chính để so thể tích. "
                "Có thể chọn riêng một file để xem thể tích phần quan sát được.\n"
                + " · ".join(intervals))

    def calculate(self):
        if len(self.paths) > 1 and not self.confirm.get():
            messagebox.showinfo("Hệ tọa độ", "Hãy gán ALG tương ứng hoặc xác nhận các file đã cùng hệ tọa độ XYZ (m).",
                                parent=self.app.root)
            return
        self._invalidate()
        self.btn_calc.state(["disabled"])
        self.status.set("Đang bóc tách điểm thành và tính diện tích mặt cắt…")
        self.app.root.update_idletasks()
        try:
            a, b, step, x, y, r, band = [float(var.get().strip().replace(",", ".")) for var in self.params]
            clouds = (self.app._cloud_before_icp(path) for path in self.paths)
            result = calculate_shaft_volumes(clouds, a, b, step, (x, y), r, band)
        except Exception as exc:
            self.status.set("Chưa tính được thể tích. Kiểm tra các thông số đầu vào.")
            messagebox.showerror("Lỗi tính thể tích", str(exc), parent=self.app.root)
            return
        finally:
            self.btn_calc.state(["!disabled"])
        result["params"] = (a, b, step, x, y, r, band)
        self.result = result
        self.status.set(self._scope_text())
        self._fill_tables()
        self.btn_export.state(["!disabled"])

    def _scope_text(self):
        r = self.result
        a, b = r["levels"][[0, -1]]
        text = (f"Khoảng yêu cầu {a:.3f} đến {b:.3f} m · Bước và bề dày lát {r['thickness']:.4f} m"
                f" · Độ phủ cung chung {100 * r['coverage']:.1f}%.")
        if r["closed_bounds"] is None:
            text += "\nChưa có đoạn đủ vòng chung."
        else:
            lo, hi = r["closed_bounds"]
            text += f"\nĐoạn đủ vòng chung dài nhất từ {lo:.3f} đến {hi:.3f} m."
        if r["common_volumes"] is None:
            text += " Chưa đủ dữ liệu để tính thể tích trên cung chung."
        return text

    def _summary_rows(self):
        closed, shared = self.result["closed_volumes"], self.result["common_volumes"]
        for i, path in enumerate(self.paths):
            yield (self.names[path],
                   None if closed is None else float(closed[i]),
                   None if closed is None or i == 0 else float(closed[i] - closed[0]),
                   None if shared is None else float(shared[i]),
                   None if shared is None or i == 0 else float(shared[i] - shared[0]),
                   None if shared is None or i == 0 else float(shared[i] - shared[i - 1]))

    def _section_rows(self):
        r = self.result
        for k, z in enumerate(r["levels"]):
            row = [float(z), 100 * float(r["common_sections"][k])]
            for j in range(len(self.paths)):
                area, common = r["areas"][j, k], r["common_areas"][j, k]
                row.extend((100 * float(r["section_coverage"][j, k]),
                            float(area) if np.isfinite(area) else None,
                            float(common) if np.isfinite(common) else None))
            yield row

    def _section_headers(self):
        columns = ["Z (m)", "Chung (%)"]
        for path in self.paths:
            tag = self.names[path].split(" · ", 1)[0]
            columns.extend((f"{tag} phủ (%)", f"{tag} đủ vòng (m²)", f"{tag} cung chung (m²)"))
        return columns

    def _interval_rows(self):
        r = self.result
        for k, (lo, hi) in enumerate(zip(r["levels"][:-1], r["levels"][1:])):
            file_values = tuple(
                (float(lower), float(upper), float((lower + upper) * (hi - lo) / 2))
                if np.isfinite(lower) else (None, None, None)
                for lower, upper in zip(r["interval_start"][:, k], r["interval_end"][:, k])
            )
            yield float(lo), float(hi), 100 * float(r["interval_coverage"][k]), file_values

    def _fill_interval_table(self):
        tags = [self.names[path].split(" · ", 1)[0] for path in self.paths]
        columns = ["Z đầu (m)", "Z cuối (m)", "Chung (%)"]
        columns.extend(f"V {tag} (m³)" for tag in tags)
        columns.extend(f"{tag} − {tags[0]} (m³)" for tag in tags[1:])
        self._set_columns(self.intervals, columns, [70, 70, 70] + [76] * len(tags) + [128] * (len(tags) - 1))
        for k, (lo, hi, coverage, file_values) in enumerate(self._interval_rows()):
            volumes = [volume for _, _, volume in file_values]
            ref = volumes[0]
            deltas = [None if ref is None or v is None else v - ref for v in volumes[1:]]
            self.intervals.insert("", tk.END, iid=str(k), values=(
                f"{lo:.3f}", f"{hi:.3f}", f"{coverage:.3f}",
                *("—" if v is None else f"{v:.5f}" for v in volumes),
                *("—" if d is None else f"{d:+.5f}" for d in deltas),
            ))

    def _fill_tables(self):
        for name, *values in self._summary_rows():
            self.summary.insert("", tk.END, values=[name, *("—" if val is None else f"{val:.3f}" for val in values)])
        columns = self._section_headers()
        self._set_columns(self.sections, columns, [85, 88] + [94, 126, 147] * len(self.paths))
        for k, row in enumerate(self._section_rows()):
            self.sections.insert("", tk.END, iid=str(k),
                                 values=["—" if val is None else f"{val:.3f}" for val in row])
        self._fill_interval_table()
        k = int(np.argmax(self.result["common_sections"]))
        self.sections.selection_set(str(k))
        self.sections.see(str(k))
        segment = str(min(k, len(self.result["interval_coverage"]) - 1))
        self.intervals.selection_set(segment)
        self.intervals.see(segment)
        self._draw_section()

    def _draw_section(self, _event=None):
        self.ax.clear()
        interval_view = self.detail_tabs.select() == str(self.interval_tab)
        table = self.intervals if interval_view else self.sections
        selection = table.selection()
        self.ax.set_visible(self.result is not None and bool(selection))
        if self.result is not None and selection:
            self.ax.set(xlabel="X (m)", ylabel="Y (m)", aspect="equal")
            self.ax.grid(alpha=0.25)
            k = int(selection[0])
            r = self.result
            _, _, _, x, y, _, _ = r["params"]
            caption = "Mặt cắt đầu đoạn" if interval_view else "Đường bao từ điểm thành"
            self.ax.set_title(f"Z = {r['levels'][k]:.3f} m · {caption}")
            for path, radial in zip(self.paths, r["radii"][:, k]):
                xx = x + radial * np.cos(r["theta"])
                yy = y + radial * np.sin(r["theta"])
                self.ax.plot(np.r_[xx, xx[0]], np.r_[yy, yy[0]], ".-", ms=3,
                             label=self.names[path].split(" · ", 1)[0])
            self.ax.plot(x, y, "+", color="0.3", ms=7)
            self.ax.legend(loc="best", fontsize=8)
        self.canvas.draw()

    def export(self):
        if self.result is None:
            return
        path = filedialog.asksaveasfilename(parent=self.app.root, title="Xuất kết quả thể tích lòng giếng",
                                           initialfile="BaoCao_TheTich_Gieng.xlsx", defaultextension=".xlsx",
                                           filetypes=[("Bảng tính Excel", "*.xlsx")])
        if path:
            try:
                self._workbook().save(path)
            except (OSError, ValueError) as exc:
                messagebox.showerror("Lỗi xuất Excel", str(exc), parent=self.app.root)
                return
            messagebox.showinfo("Đã xuất thể tích lòng giếng", path, parent=self.app.root)

    def _workbook(self):
        r = self.result
        wb = openpyxl.Workbook()
        summary = wb.active
        summary.title = "The_Tich"
        summary.append(self.summary_headers)
        for row in self._summary_rows():
            summary.append(row)
        a, b, step, x, y, radius, band = r["params"]
        summary.append([])
        summary.append(["Phạm vi và phương pháp"])
        summary.append(["Z đầu (m)", a, "Z cuối (m)", b, "Độ phủ (%)", 100 * r["coverage"]])
        lo, hi = r["closed_bounds"] or (None, None)
        summary.append(["Z đầu đoạn đủ vòng (m)", lo, "Z cuối đoạn đủ vòng (m)", hi])
        summary.append(["Trạng thái", "Có đoạn đủ vòng chung" if lo is not None else "Chưa có đoạn đủ vòng chung",
                        "Có thể tích cung chung" if r["common_volumes"] is not None else "Thiếu dữ liệu cung chung"])
        summary.append(["Bước tối đa (m)", step, "Bước/bề dày thực (m)", r["thickness"], "Số nhóm góc", SHAFT_VOLUME_SECTORS])
        summary.append(["Tâm X (m)", x, "Tâm Y (m)", y, "Bán kính gợi ý (m)", radius])
        summary.append(["Dải lọc ± (m)", band, "P90−P10 tối đa (m)", SHAFT_VOLUME_RADIAL_SPREAD,
                        "Điểm tối thiểu mỗi nửa lát", SHAFT_VOLUME_MIN_HALF_POINTS])
        summary.append(["Căn chỉnh", "Áp dụng ALG nếu được gán. Tính trên tọa độ trước ICP."])
        summary.append(["Phương pháp", "Đường bao đa giác từ điểm thành, V = Σ (A đầu + A cuối) × ΔZ / 2."])
        summary.append(["Nguồn công thức", SHAFT_VOLUME_SOURCE])
        summary.append(["Phạm vi ΔV", "So với file đầu trong phạm vi chọn. Cột liền trước dùng các cung chung."])
        summary.append(["Diễn giải", "Cung chung là phần có dữ liệu tại cả hai mặt cắt kề và trong mọi file được chọn."])
        summary.append(["Độ bất định", "Chưa đánh giá sai số đăng ký và tách thành. Kiểm tra đường bao trước khi diễn giải ΔV."])
        summary.append([])
        summary.append(["Tệp", "Đường dẫn đầu vào", "Nguồn tọa độ", "Số điểm nạp"])
        for path in self.paths:
            alg = self.app.alg_by_file.get(path)
            summary.append([self.names[path], path, alg[0] if alg else "Tọa độ trong file", len(self.app.clouds[path])])

        sections = wb.create_sheet("Mat_Cat")
        sections.append(self._section_headers())
        for row in self._section_rows():
            sections.append(row)
        intervals = wb.create_sheet("Doan_Tich_Phan")
        headers = ["Z đầu (m)", "Z cuối (m)", "Cung chung (%)"]
        for path in self.paths:
            tag = self.names[path].split(" · ", 1)[0]
            headers.extend((f"{tag} A đầu (m²)", f"{tag} A cuối (m²)", f"{tag} V đoạn (m³)"))
        intervals.append(headers)
        for lo, hi, coverage, file_values in self._interval_rows():
            intervals.append([lo, hi, coverage, *(val for file_row in file_values for val in file_row)])
        for sheet in wb.worksheets:
            sheet.freeze_panes = "B2"
            for cell in sheet[1]:
                cell.font = Font(bold=True, color="FFFFFF")
                cell.fill = PatternFill("solid", fgColor="00695C")
                sheet.column_dimensions[cell.column_letter].width = max(17, len(cell.value) + 3)
            for row in sheet.iter_rows(min_row=2):
                for cell in row:
                    if isinstance(cell.value, float):
                        cell.number_format = "0.0000"
        summary.column_dimensions["A"].width = 35
        summary.column_dimensions["B"].width = 41
        return wb
