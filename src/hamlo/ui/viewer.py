"""Interactive point-cloud viewer and display projection."""

import matplotlib.pyplot as plt
import numpy as np


def _project3d(P, azim, elev, z_up=False):
    """Chiếu trực giao điểm 3D -> (X ngang, Y dọc, độ sâu) trên màn hình.

    Hai quy ước:

    ``z_up=False`` (mặc định, dùng cho hầm): **trục hầm (Z) nằm ngang** trên màn
    hình — hầm dài 20 m mà khung hình thì rộng, để Z dọc như mpl3d thì hầm chỉ
    chiếm ~20% bề ngang và trông như một sợi chỉ. `azim` xoay quanh trục hầm
    (ngắm mặt cắt), `elev` nâng camera lên (90° = nhìn dọc theo lòng hầm).

        ngang  u = (-cosA·sinE, -sinA·sinE,  cosE)
        dọc    r = (-sinA,        cosA,        0)
        sâu    d = ( cosA·cosE,   sinA·cosE,   sinE)

    ``z_up=True`` (dùng cho phòng/công trình): Z là **phương thẳng đứng** như
    mpl3d, `elev` = góc nâng camera, `azim` = hướng nhìn quanh trục đứng.

        ngang  u = (-sinA,        cosA,        0)
        dọc    r = (-cosA·sinE,  -sinA·sinE,   cosE)
        sâu    d = ( cosA·cosE,   sinA·cosE,   sinE)
    """
    a = np.deg2rad(azim)
    e = np.deg2rad(elev)
    ca, sa = np.cos(a), np.sin(a)
    ce, se = np.cos(e), np.sin(e)
    x, y, z = P[:, 0], P[:, 1], P[:, 2]
    if z_up:
        X = -sa * x + ca * y
        Y = -ca * se * x - sa * se * y + ce * z
        D = ca * ce * x + sa * ce * y + se * z
    else:
        X = ce * z - se * (ca * x + sa * y)
        Y = -sa * x + ca * y
        D = se * z + ce * (ca * x + sa * y)
    return X, Y, D


class Fast3DViewer:
    """Xem 3D nhiều ngày, xoay/zoom mượt.

    Không dùng mpl3d: nó chiếu lại và vẽ từng marker sau mỗi lần xoay — đo được
    ~9 s/khung với 200 000 điểm/ngày nên không kéo chuột nổi. Ở đây tự chiếu điểm
    về 2D rồi tráng vào một ảnh raster (mỗi pixel giữ điểm gần camera nhất) và chỉ
    cập nhật ảnh đó: ~0,06 s/khung, nhanh hơn ~35 lần.

    - Kéo chuột trái: xoay; lăn chuột: zoom; nhấp đúp: về góc ban đầu.
    - Đang kéo thì vẽ ở nửa độ phân giải cho mượt, nhả chuột vẽ lại bản nét.
    - Mọi ô dùng chung tâm, bán kính, góc nhìn và thang màu -> so sánh được.
    """

    def __init__(self, panels, suptitle, note, cbar_label, vmin, vmax,
                 azim=-60.0, elev=20.0, cmap="jet", z_up=False,
                 axis_labels=("X - Rộng", "Y - Cao", "Z - Dọc hầm")):
        self.panels = panels
        self.z_up = bool(z_up)
        self.azim = float(azim)
        self.elev = float(elev)
        self._home = (self.azim, self.elev)
        self.zoom = 1.0
        self._drag = None

        self.cmap = plt.get_cmap(cmap)
        self.norm = plt.Normalize(vmin, vmax)

        pts = np.vstack([np.column_stack([p["x"], p["y"], p["z"]]) for p in panels])
        self.centre = (pts.min(0) + pts.max(0)) / 2.0
        self.lo = pts.min(0) - self.centre
        self.hi = pts.max(0) - self.centre
        for p in panels:
            p["P"] = np.column_stack([p["x"], p["y"], p["z"]]) - self.centre
            p["rgb"] = (self.cmap(self.norm(np.clip(p["c"], vmin, vmax))) * 255).astype(np.uint8)
            p["P_half"] = p["P"][::2]
            p["rgb_half"] = p["rgb"][::2]

        n = len(panels)
        ncols = n if n <= 3 else 2
        nrows = int(np.ceil(n / ncols))

        # Chế độ Z thẳng đứng (phòng/công trình): chọn cỡ ô theo đúng tỉ lệ hình
        # chiếu. Nếu để ô rộng 5,6 inch như chế độ hầm thì khung nhìn bị ép theo
        # bề ngang ô, đám điểm co thành một dải hẹp giữa hai khoảng trắng lớn.
        if self.z_up:
            col_w, wspace = 5.0, 0.08
            fig_w = col_w * (ncols + wspace * (ncols - 1)) / 0.88
            Xp, Yp, _ = _project3d(pts - pts.mean(0), azim, elev, True)
            asp = (Xp.max() - Xp.min()) / max(1e-6, Yp.max() - Yp.min())
            panel_h = float(np.clip(col_w / max(asp, 0.25), 2.2, 8.0))
            fig_h = panel_h * nrows / 0.86
        else:
            fig_w = 5.6 * ncols
            fig_h = 4.4 * nrows + 1.2

        self.fig = plt.figure(figsize=(fig_w, fig_h))
        self.fig.suptitle(suptitle, fontsize=12, fontweight="bold", y=0.975)

        self.axes, self.images, self.boxes, self.labels = [], [], [], []
        for k, p in enumerate(panels, 1):
            ax = self.fig.add_subplot(nrows, ncols, k)
            ax.set_xticks([])
            ax.set_yticks([])
            ax.set_frame_on(False)
            ax.set_aspect("equal")
            ax.set_title(p["title"], fontsize=9, fontweight="bold")
            self.axes.append(ax)

        cax = self.fig.add_axes([0.928, 0.18, 0.011, 0.62])
        self.fig.colorbar(plt.cm.ScalarMappable(norm=self.norm, cmap=self.cmap),
                          cax=cax, label=cbar_label)
        self.fig.text(0.5, 0.015, note, fontsize=8, ha="center", color="#555555")
        # Chế độ hầm giữ nguyên lề trên 0,80 (chiều cao hình nhỏ nên cần chừa chỗ
        # cho tiêu đề); chế độ bề mặt dùng hình cao nên 0,93 vẫn đủ.
        self.fig.subplots_adjust(left=0.02, right=0.90,
                                 top=0.93 if self.z_up else 0.80, bottom=0.08,
                                 wspace=0.08, hspace=0.10)

        # Bộ đệm ảnh phải có đúng tỉ lệ của ô vẽ, nếu không ảnh bị chừa khoảng
        # trắng (thừa viền trên/dưới) và tốn công nội suy mỗi khung.
        bb = self.axes[0].get_position()
        self.aspect = (bb.width * self.fig.get_figwidth()) / (bb.height * self.fig.get_figheight())
        self.H_HQ = 430
        self.W_HQ = int(round(self.H_HQ * self.aspect))
        self.H_DRAG = 215
        self.W_DRAG = int(round(self.H_DRAG * self.aspect))

        for ax in self.axes:
            im = ax.imshow(np.zeros((self.H_HQ, self.W_HQ, 4), np.uint8),
                           extent=(-1, 1, -1, 1), origin="lower",
                           interpolation="nearest", zorder=1)
            box, = ax.plot([], [], color="#999999", lw=0.7, zorder=2)
            labs = [ax.text(0, 0, s, fontsize=7, color="#555555", zorder=3,
                            ha="center", va="center",
                            bbox=dict(boxstyle="round,pad=0.15", fc="white",
                                      ec="none", alpha=0.85))
                    for s in axis_labels]
            self.images.append(im)
            self.boxes.append(box)
            self.labels.append(labs)

        self._bg = None
        for cid, fn in (("button_press_event", self._on_press),
                        ("motion_notify_event", self._on_move),
                        ("button_release_event", self._on_release),
                        ("scroll_event", self._on_scroll),
                        ("resize_event", self._on_resize)):
            self.fig.canvas.mpl_connect(cid, fn)

        self._render(hq=True)

    # -- vẽ ---------------------------------------------------------------
    def _render(self, hq=True):
        W, H = (self.W_HQ, self.H_HQ) if hq else (self.W_DRAG, self.H_DRAG)

        # Chiếu cả loạt trước để lấy khung bao chung -> mọi ô cùng tỉ lệ
        proj = [_project3d(p["P"], self.azim, self.elev, self.z_up) for p in self.panels]
        visible = [v for v in proj if v[0].size]
        xmin = min((np.min(v[0]) for v in visible), default=-1.0)
        xmax = max((np.max(v[0]) for v in visible), default=1.0)
        ymin = min((np.min(v[1]) for v in visible), default=-1.0)
        ymax = max((np.max(v[1]) for v in visible), default=1.0)
        if not np.isfinite([xmin, xmax, ymin, ymax]).all() or xmax <= xmin or ymax <= ymin:
            xmin, xmax, ymin, ymax = -1.0, 1.0, -1.0, 1.0

        # Khít khung nhìn + lề để nhãn trục không đè lên đám mây
        hw = 0.5 * (xmax - xmin) * 1.12
        hh = 0.5 * (ymax - ymin) * 1.12
        if hw / hh < self.aspect:
            hw = hh * self.aspect
        else:
            hh = hw / self.aspect
        hw *= self.zoom
        hh *= self.zoom
        xc = 0.5 * (xmin + xmax)
        yc = 0.5 * (ymin + ymax)

        x_lo, x_hi = xc - hw, xc + hw
        y_lo, y_hi = yc - hh, yc + hh
        dx = (x_hi - x_lo) / W

        lo, hi = self.lo, self.hi
        corners = np.array([[lo[0], lo[1], lo[2]], [hi[0], lo[1], lo[2]],
                            [hi[0], hi[1], lo[2]], [lo[0], hi[1], lo[2]],
                            [lo[0], lo[1], hi[2]], [hi[0], lo[1], hi[2]],
                            [hi[0], hi[1], hi[2]], [lo[0], hi[1], hi[2]]])
        edges = ((0, 1), (1, 2), (2, 3), (3, 0), (4, 5), (5, 6),
                 (6, 7), (7, 4), (0, 4), (1, 5), (2, 6), (3, 7))
        cx, cy, _ = _project3d(corners, self.azim, self.elev, self.z_up)

        for ax, im, box, labs, p, (X, Y, D) in zip(
                self.axes, self.images, self.boxes, self.labels,
                self.panels, proj):
            buf = np.zeros((H, W, 4), np.uint8)
            if hq:
                src = p["rgb"]
            else:
                # Đang kéo: nửa số điểm + bỏ sắp xếp độ sâu cho kịp khung hình.
                # Khung nhìn vẫn tính trên toàn bộ điểm (ở trên) nên không giật tỉ lệ.
                X, Y, D = _project3d(p["P_half"], self.azim, self.elev, self.z_up)
                src = p["rgb_half"]
            if X.size:
                ix = ((X - x_lo) / dx).astype(np.int32)
                iy = ((Y - y_lo) / dx).astype(np.int32)
                m = (ix >= 0) & (ix < W) & (iy >= 0) & (iy < H)
                if m.any():
                    flat = iy[m] * W + ix[m]
                    if hq:
                        order = np.argsort(D[m], kind="quicksort")  # xa trước, gần sau
                        buf.reshape(-1, 4)[flat[order]] = src[m][order]
                    else:
                        buf.reshape(-1, 4)[flat] = src[m]
            im.set_data(buf)
            im.set_extent((x_lo, x_hi, y_lo, y_hi))
            ax.set_xlim(x_lo, x_hi)
            ax.set_ylim(y_lo, y_hi)

            xs, ys = [], []
            for a, b in edges:
                xs += [cx[a], cx[b], np.nan]
                ys += [cy[a], cy[b], np.nan]
            box.set_data(xs, ys)

            # Nhãn trục đặt ở trung điểm cạnh rồi đẩy ra phía ngoài khung bao,
            # nếu để ngay trên khung thì chúng nằm đè lên đám mây.
            bx = 0.5 * (cx.min() + cx.max())
            by = 0.5 * (cy.min() + cy.max())
            off = 0.055 * (x_hi - x_lo)
            for t, (a, b) in zip(labs, ((0, 1), (1, 2), (0, 4))):
                mx = (cx[a] + cx[b]) / 2.0
                my = (cy[a] + cy[b]) / 2.0
                ex, ey = cx[b] - cx[a], cy[b] - cy[a]
                ln = float(np.hypot(ex, ey)) or 1.0
                nx, ny = -ey / ln, ex / ln
                if (mx - bx) * nx + (my - by) * ny < 0.0:
                    nx, ny = -nx, -ny
                t.set_position((mx + nx * off, my + ny * off))

        # Vẽ lại toàn hình mỗi khung thì 0,24 s/khung, mà 40% là vẽ lại chữ. Blit:
        # giữ nền (khung, tiêu đề, chú thích) và chỉ vẽ lại ảnh + khung bao.
        if self._bg is None:
            self._capture_bg()
        else:
            self._blit()

    def _artists(self):
        for im, box, labs in zip(self.images, self.boxes, self.labels):
            yield im
            yield box
            for t in labs:
                yield t

    def _capture_bg(self):
        canvas = self.fig.canvas
        arts = list(self._artists())
        for a in arts:
            a.set_visible(False)
        canvas.draw()
        self._bg = canvas.copy_from_bbox(self.fig.bbox)
        for a in arts:
            a.set_visible(True)
        self._blit()

    def _blit(self):
        canvas = self.fig.canvas
        canvas.restore_region(self._bg)
        for ax, im, box, labs in zip(self.axes, self.images, self.boxes, self.labels):
            ax.draw_artist(im)
            ax.draw_artist(box)
            for t in labs:
                ax.draw_artist(t)
        canvas.blit(self.fig.bbox)

    def _on_resize(self, event):
        self._bg = None
        self._render(hq=True)

    # -- chuột ------------------------------------------------------------
    def _on_press(self, event):
        if event.inaxes not in self.axes:
            return
        if event.dblclick:
            self.azim, self.elev = self._home
            self.zoom = 1.0
            self._render(hq=True)
            return
        if event.button == 1:
            self._drag = (event.x, event.y)

    def _on_move(self, event):
        if self._drag is None:
            return
        x0, y0 = self._drag
        self._drag = (event.x, event.y)
        self.azim = (self.azim + (event.x - x0) * 0.4) % 360.0
        self.elev = float(np.clip(self.elev - (event.y - y0) * 0.4, -89.0, 89.0))
        self._render(hq=False)

    def _on_release(self, event):
        if self._drag is not None:
            self._drag = None
            self._render(hq=True)

    def _on_scroll(self, event):
        if event.inaxes not in self.axes:
            return
        step = 0.85 if event.button == "up" else 1.0 / 0.85
        self.zoom = float(np.clip(self.zoom * step, 0.05, 8.0))
        self._render(hq=True)

    def show(self):
        plt.show()
