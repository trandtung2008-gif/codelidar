"""Surface overlay and point inspection dialog."""

from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.backends.backend_tkagg import NavigationToolbar2Tk
from tkinter import ttk
import matplotlib.patheffects as path_effects
import matplotlib.pyplot as plt
import numpy as np
import tkinter as tk
from hamlo.analysis.surface import surface_core_filter
from hamlo.config import SEC_SLICE_MAX_PTS
from hamlo.geometry.cloud import subsample_points



class SurfaceOverlayDialog:
    """Chồng đám mây của một cặp và chỉ ra điểm vượt ngưỡng theo cao độ."""

    def __init__(self, parent, clouds, names, coordinate_notes, result, pair, stations=None):
        self.clouds = clouds
        self.cores = result["cores"]
        self.threshold = result["threshold_mm"]
        a, b = pair
        self.target_label = f"File {b + 1}"
        self.delta = result["dists"][:, b] - result["dists"][:, a]
        _, eligible = surface_core_filter(self.cores, result["filter_obstacles"],
                                          result["reference_alg"])
        self.valid = eligible & np.isfinite(self.delta)
        self.pos_ids = np.flatnonzero(self.valid & (self.delta > self.threshold))
        self.neg_ids = np.flatnonzero(self.valid & (self.delta < -self.threshold))
        z_valid = self.cores[self.valid, 2]
        # Bỏ đuôi cao độ thưa khi mở khung nhìn, giữ mọi cao độ có so sánh hợp lệ.
        z_bands = [np.percentile(points[:, 2], [1, 99]) for points in clouds]
        if z_valid.size:
            z_bands.append([z_valid.min(), z_valid.max()])
        z_lo = float(min(band[0] for band in z_bands))
        z_hi = max(z_lo + 0.001, float(max(band[1] for band in z_bands)))
        z_start = float(np.quantile(z_valid, 0.5, method="nearest")) if z_valid.size else (z_lo + z_hi) / 2
        xy_lo = np.minimum(clouds[0][:, :2].min(0), clouds[1][:, :2].min(0))
        xy_hi = np.maximum(clouds[0][:, :2].max(0), clouds[1][:, :2].max(0))
        stations = (None, None) if stations is None else stations
        known_stations = np.array([position for position in stations if position is not None])
        view_z_lo, view_z_hi = z_lo, z_hi
        if known_stations.size:
            xy_lo = np.minimum(xy_lo, known_stations[:, :2].min(0))
            xy_hi = np.maximum(xy_hi, known_stations[:, :2].max(0))
            view_z_lo = min(z_lo, float(known_stations[:, 2].min()))
            view_z_hi = max(z_hi, float(known_stations[:, 2].max()))
        xy_pad = np.maximum(0.04 * (xy_hi - xy_lo), 0.03)

        self.window = tk.Toplevel(parent)
        self.window.title("Chồng mặt cắt — so sánh hai file")
        self.window.transient(parent)
        width = min(1220, parent.winfo_screenwidth() - 48)
        height = min(775, parent.winfo_screenheight() - 105)
        self.window.geometry(f"{width}x{height}")
        self.window.protocol("WM_DELETE_WINDOW", self._close)
        self._job = None
        self.z = tk.DoubleVar(master=self.window, value=z_start)
        self.z_readout = tk.StringVar(master=self.window, value=f"Z = {z_start:.3f} m")
        self.thickness = tk.StringVar(master=self.window, value="0.25")
        self.slice_summary = tk.StringVar(master=self.window)
        self.point_summary = tk.StringVar(master=self.window)

        header = ttk.Frame(self.window, padding=(12, 8, 12, 0))
        header.pack(fill=tk.X)
        ttk.Label(header, text="  ↔  ".join(names), font=("Arial", 12, "bold")).pack(anchor="w")
        for note in coordinate_notes:
            ttk.Label(header, text=note).pack(anchor="w")
        controls = ttk.Frame(header)
        controls.pack(fill=tk.X, pady=(5, 2))
        ttk.Label(controls, text="Cao độ lát cắt").pack(side=tk.LEFT)
        self.z_scale = ttk.Scale(controls, from_=z_lo, to=z_hi, variable=self.z, command=self._queue_slice)
        self.z_scale.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(8, 8))
        ttk.Label(controls, textvariable=self.z_readout, width=17, anchor="w",
                  font=("Arial", 10, "bold"), foreground="#6d28d9").pack(side=tk.LEFT, padx=(0, 12))
        ttk.Label(controls, text="Bề dày lát (m)").pack(side=tk.LEFT, padx=(0, 6))
        thickness_menu = ttk.Combobox(controls, textvariable=self.thickness, state="readonly",
                                       values=("0.10", "0.25", "0.50", "1.00"), width=5)
        thickness_menu.pack(side=tk.LEFT)
        thickness_menu.bind("<<ComboboxSelected>>", self._queue_slice)
        display_controls = ttk.Frame(header)
        display_controls.pack(fill=tk.X, pady=(0, 3))
        ttk.Label(display_controls, text="Hiển thị").pack(side=tk.LEFT)
        ttk.Label(header, textvariable=self.slice_summary).pack(anchor="w")
        ttk.Label(header, textvariable=self.point_summary, foreground="#455a64").pack(anchor="w")

        figure = plt.Figure(figsize=(11, 6), facecolor="white")
        self.ax_slice, self.ax_levels = figure.subplots(1, 2)
        figure.subplots_adjust(left=0.08, right=0.96, bottom=0.15, top=0.91, wspace=0.24)
        self.ax_slice.set(title="Hai file chồng trên lát X–Y", xlabel="X (m)", ylabel="Y (m)",
                          xlim=(xy_lo[0] - xy_pad[0], xy_hi[0] + xy_pad[0]),
                          ylim=(xy_lo[1] - xy_pad[1], xy_hi[1] + xy_pad[1]), aspect="equal")
        self.ax_levels.set(title="Mặt đứng X–Z · bấm để chọn cao độ", xlabel="X (m)", ylabel="Z (m)",
                           xlim=self.ax_slice.get_xlim(), ylim=(view_z_lo - 0.05, view_z_hi + 0.05))
        self.ax_slice.format_coord = lambda x, y: f"X = {x:.3f} m, Y = {y:.3f} m"
        self.ax_levels.format_coord = lambda x, z: f"X = {x:.3f} m, Z = {z:.3f} m"
        for ax in (self.ax_slice, self.ax_levels):
            ax.grid(alpha=0.18)
            ax.set_axisbelow(True)

        self.cloud_layers = [
            self.ax_slice.scatter([], [], color=color, s=5, alpha=0.48, linewidths=0,
                                  label=f"Điểm quét File {k + 1}")
            for k, color in zip(pair, ("#008577", "#db7218"))
        ]
        self.station_artists = {}
        for slot, position in enumerate(stations):
            if position is None:
                continue
            x, y, z = position
            label = f"Máy File {pair[slot] + 1}"
            color = self.cloud_layers[slot].get_facecolor()[0, :3]
            offset_x = 8 if x < (xy_lo[0] + xy_hi[0]) / 2 else -8
            offset_y = 8 if slot == 0 else -9
            artists = []
            coordinates = f"X = {x:.3f} m, Y = {y:.3f} m\nZ = {z:.3f} m"
            projections = (
                (self.ax_slice, y, f"{label} (chiếu)\n{coordinates}"),
                (self.ax_levels, z, f"{label}\n{coordinates}"),
            )
            for ax, ordinate, caption in projections:
                marker, = ax.plot(x, ordinate, marker="*", linestyle="none", markersize=15,
                                  markerfacecolor=color, markeredgecolor="#17212b", markeredgewidth=1.25,
                                  path_effects=[path_effects.withStroke(linewidth=3, foreground="white")],
                                  zorder=6)
                tag = ax.annotate(caption, (x, ordinate), xytext=(offset_x, offset_y),
                                  textcoords="offset points", fontsize=8, color="#17212b",
                                  ha="left" if offset_x > 0 else "right",
                                  va="bottom" if offset_y > 0 else "top", zorder=7,
                                  bbox=dict(boxstyle="round,pad=0.22", fc="white", ec="#d0d7de", lw=0.65))
                artists.extend((marker, tag))
            self.station_artists[slot] = artists
        self.show_cloud = [tk.BooleanVar(master=self.window, value=True) for _ in clouds]
        for layer, shown in zip(self.cloud_layers, self.show_cloud):
            ttk.Checkbutton(display_controls, text=f"{layer.get_label()} (X–Y)", variable=shown,
                            command=self._update_layer_visibility).pack(side=tk.LEFT, padx=(9, 0))
        self.show_changes = tk.BooleanVar(master=self.window, value=True)
        self.change_toggle = ttk.Checkbutton(display_controls, text=f"Tam giác vượt ngưỡng {self.target_label}",
                                             variable=self.show_changes, command=self._update_layer_visibility)
        self.change_toggle.pack(side=tk.LEFT, padx=(9, 0))
        self.core_layer = self.ax_levels.scatter(self.cores[:, 0], self.cores[:, 2], color="#cbd5e1", s=3,
                                                 linewidths=0, label="Điểm lõi File 1 (X–Z)")
        self.change_layers = []
        self.visible_ids = {}
        for ids, marker, color, label in (
            (self.pos_ids, "^", "#c02956", f"Δ > +{self.threshold:g} mm"),
            (self.neg_ids, "v", "#23469d", f"Δ < −{self.threshold:g} mm"),
        ):
            options = dict(marker=marker, facecolors="none", edgecolors=color, linewidths=0.9,
                           zorder=4)
            artist = self.ax_slice.scatter([], [], s=30, picker=5, label=label, **options)
            levels_artist = self.ax_levels.scatter(self.cores[ids, 0], self.cores[ids, 2], s=15, **options)
            self.change_layers.append((artist, levels_artist, ids))
        self.slice_edges = [self.ax_levels.axhline(z_start, color="#324354", ls="--", lw=0.8)
                            for _ in range(2)]
        self.slice_center = self.ax_levels.axhline(z_start, color="#6d28d9", lw=1.2, zorder=3)
        point_keys = [
            plt.Line2D([], [], linestyle="none", marker="o", markersize=7,
                       color=layer.get_facecolor()[0, :3], label=layer.get_label())
            for layer in (*self.cloud_layers, self.core_layer)
        ]
        change_keys = [layer for layer, _, _ in self.change_layers]
        figure.legend(handles=[*point_keys[:-1], *change_keys, point_keys[-1]],
                      loc="lower center", ncol=5, frameon=False, fontsize=9,
                      handlelength=1.3, handletextpad=0.5, columnspacing=1.0)

        self.canvas = FigureCanvasTkAgg(figure, master=self.window)
        self.toolbar = NavigationToolbar2Tk(self.canvas, self.window, pack_toolbar=False)
        self.toolbar.pack(side=tk.BOTTOM, fill=tk.X)
        self.canvas.get_tk_widget().pack(fill=tk.BOTH, expand=True)
        self.canvas.mpl_connect("button_press_event", self._choose_z)
        self.canvas.mpl_connect("pick_event", self._show_point)
        self._draw_slice()
        self.window.grab_set()

    def _close(self):
        if self._job is not None:
            self.window.after_cancel(self._job)
        self.window.destroy()

    def _queue_slice(self, _event=None):
        self.z_readout.set(f"Z = {self.z.get():.3f} m")
        if self._job is None:
            self._job = self.window.after(70, self._draw_slice)

    def _update_layer_visibility(self):
        for layer, visible in zip(self.cloud_layers, self.show_cloud):
            layer.set_visible(visible.get())
        for slot, artists in self.station_artists.items():
            for artist in artists:
                artist.set_visible(self.show_cloud[slot].get())
        self.core_layer.set_visible(any(layer.get_visible() for layer in self.cloud_layers))

        target_visible = self.show_cloud[1].get()
        self.change_toggle.state(["!disabled"] if target_visible else ["disabled"])
        show_markers = target_visible and self.show_changes.get()
        for slice_layer, levels_layer, _ in self.change_layers:
            slice_layer.set_visible(show_markers)
            levels_layer.set_visible(show_markers)
        self._reset_point_summary()
        self.canvas.draw()

    def _reset_point_summary(self):
        if not self.show_cloud[1].get():
            self.point_summary.set(f"Đang ẩn điểm quét {self.target_label} và tam giác vượt ngưỡng của cặp.")
        elif self.show_changes.get():
            self.point_summary.set("Bấm dấu tam giác trên X–Y để đọc X, Y, Z và Δ theo pháp tuyến File 1.")
        else:
            self.point_summary.set("Đang ẩn tam giác vượt ngưỡng trên cả hai hình.")

    def _choose_z(self, event):
        if event.inaxes is self.ax_levels and event.button == 1 and not self.toolbar.mode:
            self.z_scale.set(event.ydata)

    def _show_point(self, event):
        if (self.toolbar.mode or event.artist not in self.visible_ids
                or not event.artist.get_visible() or not len(event.ind)):
            return
        ids = self.visible_ids[event.artist][event.ind]
        xy_pixels = self.ax_slice.transData.transform(self.cores[ids, :2])
        cursor = (event.mouseevent.x, event.mouseevent.y)
        index = ids[np.argmin(np.sum((xy_pixels - cursor) ** 2, axis=1))]
        x, y, z = self.cores[index]
        self.point_summary.set(f"Điểm lõi File 1 · X {x:.3f} m · Y {y:.3f} m · Z {z:.3f} m"
                               f" · Δ {self.delta[index]:+.1f} mm theo pháp tuyến")

    def _draw_slice(self):
        self._job = None
        half = float(self.thickness.get()) / 2
        z_center = self.z.get()
        z_lo, z_hi = z_center - half, z_center + half
        counts = []
        for cloud, layer in zip(self.clouds, self.cloud_layers):
            z = cloud[:, 2]
            points = cloud[(z >= z_lo) & (z <= z_hi), :2]
            counts.append(len(points))
            layer.set_offsets(subsample_points(points, SEC_SLICE_MAX_PTS, seed=11))
        in_slice = (self.cores[:, 2] >= z_lo) & (self.cores[:, 2] <= z_hi)
        n_valid = np.count_nonzero(in_slice & self.valid)
        n_exceed = 0
        for layer, _, ids in self.change_layers:
            visible = ids[in_slice[ids]]
            self.visible_ids[layer] = visible
            n_exceed += len(visible)
            layer.set_offsets(self.cores[visible, :2])
        for line, edge in zip(self.slice_edges, (z_lo, z_hi)):
            line.set_ydata([edge, edge])
        self.slice_center.set_ydata([z_center, z_center])
        if n_valid:
            status = f"{n_exceed:,}/{n_valid:,} điểm lõi hợp lệ vượt {self.threshold:g} mm"
        else:
            status = "Chưa có điểm lõi so sánh hợp lệ trong lát này"
        self.slice_summary.set(f"Dải Z {z_lo:.3f} đến {z_hi:.3f} m  ·  "
                               f"Điểm mỗi file {counts[0]:,} / {counts[1]:,}  ·  {status}")
        self._reset_point_summary()
        self.canvas.draw()
