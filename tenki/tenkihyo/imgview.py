# -*- coding: utf-8 -*-
"""画像を見せる共通の部品。ホイールで拡大縮小、スクロールバーで移動(ドラッグでは動かさない)。

  転記表編集の「用紙全体」(該当箇所へ寄せて表示)と、OCR読み取り結果確認の画像(範囲の枠つき)、
  別ウインドウの画像が、これを土台にする。"""
import tkinter as tk
from tkinter import ttk

from PIL import Image, ImageDraw, ImageTk

MAX_PIXELS = 36_000_000          # 拡大しすぎてメモリを使い切らないための上限(縦×横)


class ImageCanvas(ttk.Frame):
    """画像1枚を表示するキャンバス。サブクラスは overlay() で枠などを描き、press/move/release で操作を受ける。

    mode: "fit"=全体を収める / "goto"=指定の範囲へ寄せる / "free"=利用者が拡大縮小した"""

    def __init__(self, parent, bg="#444444"):
        super().__init__(parent)
        self.im = None
        self.scale = 1.0
        self.mode = "fit"
        self.focus_box = None
        self.tk_im = None
        self.cv = tk.Canvas(self, bg=bg, highlightthickness=0)
        cx = ttk.Scrollbar(self, orient="horizontal", command=self.cv.xview)
        cy = ttk.Scrollbar(self, orient="vertical", command=self.cv.yview)
        self.cv.configure(xscrollcommand=cx.set, yscrollcommand=cy.set)
        cy.pack(side="right", fill="y")
        cx.pack(side="bottom", fill="x")
        self.cv.pack(fill="both", expand=True)
        self.cv.bind("<ButtonPress-1>", self._p)
        self.cv.bind("<B1-Motion>", self._m)
        self.cv.bind("<ButtonRelease-1>", self._r)
        self.cv.bind("<ButtonRelease-3>", self._ctx)
        self.cv.bind("<MouseWheel>", lambda e: self.zoom(1.15 if e.delta > 0 else 1 / 1.15, e.x, e.y))
        self.cv.bind("<Button-4>", lambda e: self.zoom(1.15, e.x, e.y))
        self.cv.bind("<Button-5>", lambda e: self.zoom(1 / 1.15, e.x, e.y))
        self.cv.bind("<Configure>", lambda e: self._resized())

    # ---- サブクラスが書き換える所
    def overlay(self):
        """画像の上に枠などを描く(self.scale 倍のキャンバス座標で)。"""

    def press(self, x, y, e):
        """x, y は画像の座標。"""

    def move(self, x, y, e):
        pass

    def release(self, x, y, e):
        pass

    def context(self, x, y, e):
        """右クリック。x, y は画像の座標。"""

    # ---- 座標
    def _img_xy(self, e):
        return self.cv.canvasx(e.x) / self.scale, self.cv.canvasy(e.y) / self.scale

    def _p(self, e):
        if self.im:
            self.press(*self._img_xy(e), e)

    def _m(self, e):
        if self.im:
            self.move(*self._img_xy(e), e)

    def _r(self, e):
        if self.im:
            self.release(*self._img_xy(e), e)

    def _ctx(self, e):
        if self.im:
            self.context(*self._img_xy(e), e)

    # ---- 表示
    def set_image(self, im, box=None, goto=False):
        """画像を差し替える。goto=True なら box(画像の座標)へ寄せて、False なら全体を収める。"""
        self.im = im
        self.focus_box = tuple(box) if box else None
        self.mode = "goto" if goto and box else "fit"
        self.after_idle(self._apply_mode)

    def clear(self):
        self.im = None
        self.cv.delete("all")

    def _size(self):
        return max(1, self.cv.winfo_width()), max(1, self.cv.winfo_height())

    def _resized(self):
        if self.mode != "free":
            self._apply_mode()

    def _apply_mode(self):
        if not self.im:
            return
        if self.mode == "goto" and self.focus_box:
            self.goto(self.focus_box, keep_mode=True)
        else:
            self.fit()

    def _max_scale(self):
        W, H = self.im.size
        return min(6.0, (MAX_PIXELS / max(1, W * H)) ** 0.5)

    def set_scale(self, s):
        self.scale = max(0.03, min(s, self._max_scale()))
        self.draw()

    def draw(self):
        if not self.im:
            return
        w, h = int(self.im.size[0] * self.scale), int(self.im.size[1] * self.scale)
        im = self.im.resize((max(1, w), max(1, h)), Image.LANCZOS if self.scale < 1 else Image.BICUBIC)
        self.tk_im = ImageTk.PhotoImage(im)
        self.cv.delete("all")
        self.cv.create_image(0, 0, anchor="nw", image=self.tk_im)
        self.cv.configure(scrollregion=(0, 0, w, h))
        self.overlay()

    def refresh(self):
        """枠だけ変わったとき(画像の大きさは変わらない)の描き直し。"""
        self.draw()

    def fit(self):
        if not self.im:
            return
        W, H = self._size()
        self.set_scale(min(W / self.im.size[0], H / self.im.size[1]))
        self.cv.xview_moveto(0)
        self.cv.yview_moveto(0)

    def goto(self, box, keep_mode=False):
        """box(画像の座標)が画面の中ほどに大きく見えるように寄せる。"""
        if not self.im:
            return
        if not keep_mode:
            self.mode = "goto"
            self.focus_box = tuple(box)
        x0, y0, x1, y1 = box
        W, H = self._size()
        s = min(W * 0.9 / max(1, x1 - x0), H * 0.9 / max(1, y1 - y0))
        self.set_scale(max(0.1, min(s, 2.5)))
        iw, ih = self.im.size[0] * self.scale, self.im.size[1] * self.scale
        cx, cy = (x0 + x1) / 2 * self.scale, (y0 + y1) / 2 * self.scale
        self.cv.xview_moveto(max(0.0, min(1.0, (cx - W / 2) / max(1.0, iw))))
        self.cv.yview_moveto(max(0.0, min(1.0, (cy - H / 2) / max(1.0, ih))))

    def zoom(self, k, ex=None, ey=None):
        """カーソルの位置を動かさずに拡大縮小する。"""
        if not self.im:
            return
        self.mode = "free"
        if ex is None:
            ex, ey = self._size()[0] // 2, self._size()[1] // 2
        px, py = self.cv.canvasx(ex) / self.scale, self.cv.canvasy(ey) / self.scale
        self.set_scale(self.scale * k)
        iw, ih = self.im.size[0] * self.scale, self.im.size[1] * self.scale
        self.cv.xview_moveto(max(0.0, (px * self.scale - ex) / max(1.0, iw)))
        self.cv.yview_moveto(max(0.0, (py * self.scale - ey) / max(1.0, ih)))


class PageView(ImageCanvas):
    """用紙全体を表示し、該当箇所に赤枠をつけて、その場所を大きく見せる。右クリックのメニューは on_menu(x, y, e) へ。"""

    def __init__(self, parent, on_menu=None):
        super().__init__(parent)
        self.on_menu = on_menu

    def show(self, im, box):
        self.set_image(im, box, goto=bool(box))

    def overlay(self):
        if self.focus_box:
            x0, y0, x1, y1 = [v * self.scale for v in self.focus_box]
            self.cv.create_rectangle(x0, y0, x1, y1, outline="#DC1E1E", width=max(2, int(3 * min(self.scale, 2) + 1)))

    def context(self, x, y, e):
        if self.on_menu:
            self.on_menu(x, y, e)
