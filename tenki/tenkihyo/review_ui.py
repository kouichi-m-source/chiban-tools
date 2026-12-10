# -*- coding: utf-8 -*-
"""OCR読み取り結果確認の画面(メイン画面のタブ)。元ファイルごと・ページごとに、読み取り結果と切り分けを見て直し、範囲ごとに読み直す。

  上: 範囲ごとの読み取り結果(横長の表。原因と読み取り結果は表の中で直接直せる)  /  中: 操作のボタン  /  下: ページ画像と切り分けの枠
  左: 元ファイル → ページの一覧"""
import sys
import time
from pathlib import Path
from tkinter import messagebox, ttk
import tkinter as tk

from PIL import Image, ImageTk

from . import review
from .imgview import ImageCanvas
from .model import CELL_KINDS, DOC_TYPES
from .parse_old import FIELD_NAMES
from .widgets import RoundButton, RoundToggle

AUTO = "自動"
BOX_COLORS = ("#1F6FEB", "#D9480F")           # 通常 / 選択中
BAR_COLORS = (("#E8EEF7", "#44546A"), ("#1F6FEB", "#FFFFFF"))       # 受け入れバー: 通常 / 子ウインドウが重なっている間(背景, 文字)
BAR_TEXT = ("▼ 別ウインドウの画像を戻すには、そのタイトル部分を掴んで、この帯に重ねて離してください(× で閉じても戻ります)",
            "▼ ここで離すと、親ウインドウに戻ります")


def left_button_down():
    """マウスの(論理上の)左ボタンが押されているか。Windows 以外では分からないので None。"""
    if sys.platform != "win32":
        return None
    try:
        import ctypes
        u = ctypes.windll.user32
        vk = 0x02 if u.GetSystemMetrics(23) else 0x01          # SM_SWAPBUTTON: 左右入れ替え設定のとき
        return bool(u.GetAsyncKeyState(vk) & 0x8000)
    except Exception:
        return None


class RegionView(ImageCanvas):
    """ページ画像と切り分けの枠。枠の追加(「範囲を追加」を入れてからドラッグ)・選択・右クリックのメニュー。
    メイン画面と別ウインドウで同じ部品を使い、枠の一覧(regions)と選択(sel)は OcrReview のものを共有する。"""

    def __init__(self, parent, owner, popup=False):
        super().__init__(parent)
        self.owner, self.popup = owner, popup
        self.adding = tk.BooleanVar(self, False)
        self.btn_add = None                      # 「範囲を追加」のボタン(作った側が入れる)
        self.win = None                          # 別ウインドウの中なら、そのウインドウ(「親ウインドウに戻す」用)
        self._drag0 = None

    def set_adding(self, on):
        self.adding.set(on)
        if self.btn_add is not None:
            self.btn_add._on = bool(on)
            self.btn_add._draw()
        self.cv.configure(cursor="crosshair" if on else "")

    def mode_changed(self):
        self.cv.configure(cursor="crosshair" if self.adding.get() else "")

    def overlay(self):
        o = self.owner
        for i, r in enumerate(o.regions):
            x0, y0, x1, y1 = [v * self.scale for v in r["box"]]
            on = i == o.sel
            self.cv.create_rectangle(x0, y0, x1, y1, outline=BOX_COLORS[on], width=4 if on else 2)
            self.cv.create_text(x0 + 6, y0 + 4, anchor="nw", text=str(i + 1), fill=BOX_COLORS[on],
                                font=("TkDefaultFont", 14, "bold"))

    def press(self, x, y, e):
        if self.adding.get():
            self._drag0 = (self.cv.canvasx(e.x), self.cv.canvasy(e.y))
            return
        self._drag0 = None
        hit = self.owner.hit(x, y)                    # 画像の移動はしない(ホイールで拡大縮小、スクロールバーで移動)
        if hit is not None:
            self.owner.select_region(hit)

    def move(self, x, y, e):
        if self._drag0:
            self.cv.delete("new")
            self.cv.create_rectangle(*self._drag0, self.cv.canvasx(e.x), self.cv.canvasy(e.y),
                                     outline="#2B9348", width=3, dash=(6, 3), tags="new")

    def release(self, x, y, e):
        if not self._drag0:
            return
        (ax, ay), bx, by = self._drag0, self.cv.canvasx(e.x), self.cv.canvasy(e.y)
        self._drag0 = None
        self.cv.delete("new")
        W, H = self.im.size
        x0, x1 = sorted((ax / self.scale, bx / self.scale))
        y0, y1 = sorted((ay / self.scale, by / self.scale))
        box = [max(0, int(x0)), max(0, int(y0)), min(W, int(x1)), min(H, int(y1))]
        if box[2] - box[0] < 20 or box[3] - box[1] < 20:
            return
        self.owner.add_region(box)

    def context(self, x, y, e):
        o = self.owner
        hit = o.hit(x, y)
        if hit is not None:
            o.select_region(hit)
        m = tk.Menu(self, tearoff=0)
        if hit is not None:
            m.add_command(label=f"範囲 {hit + 1} を読み直す", command=o.reread_region)
            m.add_command(label=f"範囲 {hit + 1} を削除", command=o.delete_region)
            m.add_separator()
        if not self.popup:
            m.add_command(label="別ウインドウで開く(範囲の追加などもできます)", command=o.open_window)
        else:
            m.add_command(label="全体を表示", command=self.fit)
            if self.win is not None:
                m.add_command(label="親ウインドウに戻す", command=self.win.close)
        try:
            m.tk_popup(e.x_root, e.y_root)
        finally:
            m.grab_release()


class ReviewWindow(tk.Toplevel):
    """OCR読み取り結果確認の画像を別ウインドウで開く。範囲の追加・削除・読み直し・回転ができる(メイン画面と同じ枠を共有)。"""

    def __init__(self, owner):
        super().__init__(owner)
        self.owner = owner
        self.geometry("1150x850")
        self.view = RegionView(self, owner, popup=True)
        self.view.win = self
        self._geo = None                      # 直前の位置と大きさ(動かしているか見分ける)
        self._moving = self._resized = False
        self._last_cfg = 0.0
        self._poll_id = None
        o = owner
        bar = ttk.Frame(self)
        bar.pack(fill="x", padx=6, pady=(6, 2))
        self.btn_add = RoundToggle(bar, "範囲を追加(画像をドラッグ)", self.view.adding, self.view.mode_changed)
        self.btn_add.pack(side="left")
        self.view.btn_add = self.btn_add
        RoundButton(bar, "選んだ範囲を読み直す", o.reread_region).pack(side="left", padx=(4, 0))
        RoundButton(bar, "選んだ範囲を削除", o.delete_region, tone="red").pack(side="left", padx=(4, 0))
        bar2 = ttk.Frame(self)
        bar2.pack(fill="x", padx=6, pady=(0, 4))
        RoundButton(bar2, "左に回す", lambda: o.rotate(-90)).pack(side="left")
        RoundButton(bar2, "右に回す", lambda: o.rotate(90)).pack(side="left", padx=(4, 0))
        RoundButton(bar2, "このページを読み直す", o.reread_page).pack(side="left", padx=(4, 12))
        RoundButton(bar2, "全体を表示", self.view.fit).pack(side="left")
        ttk.Label(self, text="ホイールで拡大縮小 / スクロールバーで移動 / 「範囲を追加」を押してからドラッグで囲む / 右クリックで範囲のメニュー(親ウインドウに戻す)\n"
                             "タイトル部分を掴んで親ウインドウ下端の帯に重ねて離すか、× で閉じると、親ウインドウに戻ります",
                  foreground="#555").pack(side="bottom", fill="x", padx=6, pady=2)
        self.view.pack(fill="both", expand=True, padx=6, pady=(0, 2))
        self.protocol("WM_DELETE_WINDOW", self.close)
        self.bind("<Configure>", self._on_configure)
        self.sync()

    def sync(self):
        """メイン画面で開いているページに合わせる。"""
        o = self.owner
        pg = o.page
        self.title("OCR読み取り結果確認(別ウインドウ)" + (f" - {Path(pg.file).name} {pg.index}頁" if pg else ""))
        if o.im is not None:
            self.view.set_image(o.im)
        else:
            self.view.clear()

    # ---- タイトルバーで動かしたとき: 親ウインドウ下端の受け入れバーの上で離したら戻る
    def _on_configure(self, e):
        if e.widget is not self:
            return
        geo = (e.x, e.y, e.width, e.height)
        old, self._geo = self._geo, geo
        if old is None or geo == old:                  # 最初の配置は動かしたことにしない
            return
        self._last_cfg = time.monotonic()
        if geo[2:] != old[2:]:
            self._resized = True                       # 大きさを変えている間は戻さない
        if left_button_down() is not False and not self._moving:      # ボタンを押して動かしているときだけ見張る(キー操作などは対象外)
            self._moving = True
            self._poll()

    def _poll(self):
        self._poll_id = None
        if not self._moving:
            return
        try:
            px, py = self.winfo_pointerxy()
        except tk.TclError:
            return
        down = left_button_down()
        if down is None:                               # Windows 以外: 動きが止まったら離したとみなす
            down = time.monotonic() - self._last_cfg < 0.5
        over = (not self._resized) and self.owner.over_bar(px, py)
        self.owner.bar_hot(over)
        if down:
            self._poll_id = self.after(40, self._poll)
            return
        self._moving = self._resized = False
        self.owner.bar_hot(False)
        if over:
            self.close()

    def close(self):
        """閉じて、親ウインドウに合流する(画像と操作のボタンが親の画面に戻る)。"""
        if self._poll_id is not None:
            try:
                self.after_cancel(self._poll_id)
            except tk.TclError:
                pass
            self._poll_id = None
        self._moving = False
        if self in self.owner.windows:
            self.owner.windows.remove(self)
        self.destroy()
        self.owner.windows_changed()


class OcrReview(ttk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent)
        self.app = app
        self.pid = None
        self.regions = []
        self.sel = None                       # 選択中の範囲の番号(0始まり)
        self.im = None
        self.windows = []                     # 別ウインドウで開いている画像
        self._hidden = False                  # 別ウインドウがあるあいだ、親の画像と操作のボタンを外している
        self._sash = None
        self._edit = None                     # 表の中で編集中の部品
        self._build()
        self.fill_tree()

    @property
    def pj(self):
        return self.app.pj

    def refresh(self):
        """タブを開いたときや、読み取り・開き直しのあとに、一覧と表示を作り直す。"""
        cur = self.pid
        self.fill_tree()
        if cur and self.pj.page_of(cur):
            self.tree.selection_set(cur)
            self.show_page(cur, keep_sel=True)
        else:
            self.pid, self.im = None, None
            self.view.clear()
            for w in self.windows:
                w.sync()
            self.tv.delete(*self.tv.get_children())
            self._select_first()

    # ------------------------------------------------------------ 画面
    def _build(self):
        body = ttk.PanedWindow(self, orient="horizontal")
        body.pack(fill="both", expand=True, padx=6, pady=6)
        left = ttk.LabelFrame(body, text="元ファイル / ページ")
        body.add(left, weight=0)
        self.tree = ttk.Treeview(left, show="tree", selectmode="browse", height=30)
        sy = ttk.Scrollbar(left, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=sy.set)
        sy.pack(side="right", fill="y")
        self.tree.pack(fill="both", expand=True)
        self.tree.column("#0", width=270)
        self.tree.bind("<<TreeviewSelect>>", self._tree_select)

        right = ttk.Frame(body)
        body.add(right, weight=1)
        # 上(表)と下(ボタン+画像)の境目はドラッグで動かせる(高さを変えられる)
        vp = self.vp = ttk.PanedWindow(right, orient="vertical")
        vp.pack(fill="both", expand=True)
        # --- 上: 読み取り結果
        box = ttk.LabelFrame(vp, text="読み取り結果(範囲ごと。行を選ぶと下の画像で枠が光ります)")
        vp.add(box, weight=1)
        hd = ttk.Frame(box)                                     # 表の右上: この用紙の種類
        hd.pack(side="top", fill="x")
        self.dtype = ttk.Combobox(hd, values=DOC_TYPES, width=10, state="readonly")
        self.dtype.pack(side="right", padx=(4, 6), pady=(2, 2))
        self.dtype.bind("<<ComboboxSelected>>", lambda e: self.set_doc_type())
        ttk.Label(hd, text="この用紙の種類").pack(side="right")
        self.cols = ["no", "kind", "conf", "text"] + [f"f{i}" for i in range(len(FIELD_NAMES))] + ["how"]
        self.tv = ttk.Treeview(box, columns=self.cols, show="headings", height=5, selectmode="browse")
        heads = [("番号", 44), ("原因(押して選ぶ)", 130), ("確度", 52), ("読み取り文字(ダブルクリックで直す)", 330)]
        heads += [(n, 110) for n in FIELD_NAMES] + [("扱い", 230)]
        for c, (t, w) in zip(self.cols, heads):
            self.tv.heading(c, text=t, anchor="w")
            self.tv.column(c, width=w, stretch=False, anchor="w")
        sx = ttk.Scrollbar(box, orient="horizontal", command=self.tv.xview)
        sv = ttk.Scrollbar(box, orient="vertical", command=self.tv.yview)
        self.tv.configure(xscrollcommand=sx.set, yscrollcommand=sv.set)
        sv.pack(side="right", fill="y")
        sx.pack(side="bottom", fill="x")
        self.tv.pack(fill="both", expand=True)
        self.tv.bind("<<TreeviewSelect>>", self._tv_select)
        self.tv.bind("<ButtonRelease-1>", self._tv_click)
        self.tv.bind("<Double-1>", self._tv_dclick)
        self.tv.bind("<MouseWheel>", lambda e: self._end_edit())
        # --- 下: 操作のボタンと、ページ画像
        low = self.low = ttk.Frame(vp)
        vp.add(low, weight=3)
        # 別ウインドウがあるあいだ、下の画像と操作のボタンの代わりに出す受け入れバー(ここへ子ウインドウを重ねて離すと戻る)
        self.dockbar = tk.Label(right, text=BAR_TEXT[0], bg=BAR_COLORS[0][0], fg=BAR_COLORS[0][1], height=2,
                                relief="groove", borderwidth=2)
        # 上段: 範囲の操作 / 下段: 向きとページ全体の読み直し(「転記表に反映」は上部のボタン)
        bar = ttk.Frame(low)
        bar.pack(fill="x", pady=(6, 2))
        self.view = RegionView(low, self)
        self.btn_add = RoundToggle(bar, "範囲を追加(画像をドラッグ)", self.view.adding, self.view.mode_changed)
        self.btn_add.pack(side="left")
        self.view.btn_add = self.btn_add
        RoundButton(bar, "選んだ範囲を読み直す", self.reread_region).pack(side="left", padx=(4, 0))
        RoundButton(bar, "選んだ範囲を削除", self.delete_region, tone="red").pack(side="left", padx=(4, 0))
        bar2 = ttk.Frame(low)
        bar2.pack(fill="x", pady=(0, 2))
        RoundButton(bar2, "左に回す", lambda: self.rotate(-90)).pack(side="left")
        RoundButton(bar2, "右に回す", lambda: self.rotate(90)).pack(side="left", padx=(4, 0))
        RoundButton(bar2, "このページを読み直す", self.reread_page).pack(side="left", padx=(4, 0))
        self.note = ttk.Label(low, text="", foreground="#555")
        self.note.pack(fill="x", anchor="w")
        self.note.bind("<Configure>", lambda e: self.note.configure(wraplength=max(300, e.width - 8)))
        self.status = ttk.Label(low, text="ホイールで拡大縮小 / スクロールバーで移動 / 「範囲を追加」を押してからドラッグで囲む / 右クリックで別ウインドウ")
        self.status.pack(side="bottom", fill="x", anchor="w")
        self.view.pack(fill="both", expand=True, pady=(2, 0))
        self.cv = self.view.cv

    # ------------------------------------------------------------ 一覧
    def fill_tree(self):
        self.tree.delete(*self.tree.get_children())
        files = {}
        for p in self.pj.pages:
            files.setdefault(p.file, []).append(p)
        for i, (f, ps) in enumerate(files.items()):
            fid = f"f{i}"
            self.tree.insert("", "end", iid=fid, text=f"{Path(f).name}({len(ps)}頁)", open=True)
            for p in ps:
                flag = "" if p.lines or p.lines_koten else "  ※未読"
                if p.excluded:
                    flag += "  [除外]"
                if p.cells is not None:
                    flag += "  [修正済]"
                self.tree.insert(fid, "end", iid=p.pid, text=f"{p.index}頁  {p.doc_type}{flag}")

    def _select_first(self):
        for p in self.pj.pages:
            self.tree.selection_set(p.pid)
            self.tree.see(p.pid)
            break

    def _tree_select(self, _=None):
        s = self.tree.selection()
        if s and s[0].startswith("p") and s[0] != self.pid:     # 同じページの再選択(一覧の更新)では表示を作り直さない
            self.show_page(s[0])

    # ------------------------------------------------------------ ページの表示
    @property
    def page(self):
        return self.pj.page_of(self.pid) if self.pid else None

    def show_page(self, pid, keep_sel=False):
        self.pid = pid
        pg = self.page
        if not pg:
            return
        self.im = Image.open(pg.image).convert("RGB")
        self.regions = review.current_regions(pg)
        if not keep_sel:
            self.sel = None
        self.view.set_image(self.im)
        for w in self.windows:
            w.sync()
        self.fill_table()
        self.dtype.set(pg.doc_type)
        t = ("用紙の種類は自動で判定した結果です(表の右上の「この用紙の種類」で直せます)。「原因」は、読み取った情報が何かの指定です"
             "(所在・地番・転記表の各欄。自動=中身から判定)。原因・読み取り文字・転記表の欄は、表の中で直接直せます。")
        if pg.doc_type == "現行登記簿":
            t += "現行登記簿は、自動のときは転記表の行にした範囲を枠で示します。枠を直した(追加・削除・原因の指定など)ページは、その枠から行を作り直します。"
        self.note.configure(text=t)

    NF = len(FIELD_NAMES)

    def fill_table(self):
        pg = self.page
        self.tv.delete(*self.tv.get_children())
        if not pg:
            return
        try:
            prev = review.region_previews(pg, self.regions)
        except Exception:
            prev = [({}, "")] * len(self.regions)
        for i, r in enumerate(self.regions):
            t, cf = review.region_text(pg, r["box"])
            kind = r.get("kind") or ""
            fields, how = prev[i] if i < len(prev) else ({}, "")
            if kind in ("所在", "地番"):
                fv = [""] * self.NF                      # 値は「読み取り文字」の1枠だけ
            elif kind == "対象外":
                fv = [""] * self.NF
            else:
                fv = [fields.get(n, "") for n in FIELD_NAMES]
            if kind:
                kl = kind
            else:
                det = [n for n in fields if n != "変更年月日"]
                kl = f"{AUTO}({det[0]})" if det else AUTO
            self.tv.insert("", "end", iid=str(i), values=(
                i + 1, kl, f"{int(cf * 100)}%" if t else "-", t or "(読み取れた文字なし)", *fv, how))
        if self.sel is not None and self.tv.exists(str(self.sel)):
            self.tv.selection_set(str(self.sel))

    def _tv_select(self, _=None):
        self._end_edit()
        s = self.tv.selection()
        self.sel = int(s[0]) if s else None
        self.draw()

    # ------------------------------------------------------------ 表の中での直接編集
    def _end_edit(self, commit=False):
        w, self._edit = self._edit, None
        if w is not None:
            try:
                w.destroy()
            except tk.TclError:
                pass

    def _cell_at(self, e):
        pg = self.page
        if not pg or self.tv.identify_region(e.x, e.y) != "cell":
            return None
        row = self.tv.identify_row(e.y)
        if not row:
            return None
        return int(row), int(self.tv.identify_column(e.x)[1:]) - 1         # (範囲の番号, 列の位置 0始まり)

    def _tv_click(self, e):
        c = self._cell_at(e)
        if c and c[1] == 1 and self._edit is None:              # 原因: 1回押すと選択肢の一覧が出る
            self._pick_kind(c[0], e.x_root, e.y_root)

    def _tv_dclick(self, e):
        c = self._cell_at(e)
        if not c or c[0] >= len(self.regions):
            return
        self._end_edit()
        if c[1] == 3:                                             # 読み取り文字: ダブルクリックで直す
            self.after_idle(lambda: self._edit_text(c[0]))
        elif 4 <= c[1] < 4 + self.NF:                             # 転記表の欄: ダブルクリックで直す
            if (self.regions[c[0]].get("kind") or "") in ("所在", "地番", "対象外"):
                return
            self.after_idle(lambda: self._edit_field(c[0], c[1] - 4))

    def _pick_kind(self, i, x, y):
        """原因を選ぶ一覧(押した場所に出る)。"""
        if i >= len(self.regions):
            return
        m = tk.Menu(self, tearoff=0)
        cur = self.regions[i].get("kind") or ""

        def chosen(v):
            self.regions[i]["kind"] = "" if v == AUTO else v
            self.regions[i].pop("vals", None)                    # 原因を変えたら、欄で直した値は捨てる
            self.sel = i
            self._commit()
        for v in [AUTO] + CELL_KINDS:
            m.add_command(label=("● " if (v == AUTO and not cur) or v == cur else "    ") + v,
                          command=lambda v=v: chosen(v))
        try:
            m.tk_popup(x, y)
        finally:
            m.grab_release()

    def _entry_over(self, i, col, initial, on_done):
        bb = self.tv.bbox(str(i), col)
        if not bb:
            return
        x = max(bb[0], 0)
        en = ttk.Entry(self.tv)
        en.insert(0, initial)
        en.place(x=x, y=bb[1], width=max(120, min(bb[2], self.tv.winfo_width() - x - 4)), height=bb[3])
        self._edit = en

        def done(save):
            v = en.get()
            self._end_edit()
            on_done(save, v)
        en.bind("<Return>", lambda e: done(True))
        en.bind("<Escape>", lambda e: done(False))
        en.after(300, lambda: en.winfo_exists() and en.bind("<FocusOut>", lambda e: done(True)))   # 他へ移ったら確定
        en.focus_set()
        en.select_range(0, "end")

    def _edit_text(self, i):
        pg = self.page
        if i >= len(self.regions) or not pg:
            return
        old, _ = review.region_text(pg, self.regions[i]["box"])

        def done(save, v):
            if save and v.strip() != old:
                self.pj.review_set_text(self.pid, self.regions[i]["box"], v)
                self.app.status.set("読み取り結果を直しました(「転記表に反映」で行に反映します。直した文字の確度は高です)")
                self.fill_table()
        self._entry_over(i, "#4", old, done)

    def _edit_field(self, i, k):
        name = FIELD_NAMES[k]
        old = self.tv.set(str(i), f"f{k}")

        def done(save, v):
            if save and v.strip() != old:
                self.regions[i].setdefault("vals", {})[name] = v.strip()
                self.sel = i
                self._commit()
                self.app.status.set(f"「{name}」の欄を直しました(「転記表に反映」で行に反映します)")
        self._entry_over(i, f"#{5 + k}", old, done)

    # ------------------------------------------------------------ 用紙の種類
    def set_doc_type(self):
        pg = self.page
        if not pg or self.app._blocked():
            return
        v, pid = self.dtype.get(), self.pid
        if v == pg.doc_type:
            return
        self.app.status.set(f"用紙の種類を「{v}」にして解析し直しています")

        def done(_, err):
            if err:
                messagebox.showerror("変更に失敗しました", str(err), parent=self)
                return
            self.app._after_replace()
            self.app.status.set(f"用紙の種類を「{v}」にしました")
        self.app._run_bg(lambda: self.pj.set_page(pid, doc_type=v), done)

    # ------------------------------------------------------------ 画像と枠
    def draw(self):
        self.view.refresh()
        for w in self.windows:
            w.view.refresh()

    def hit(self, x, y):
        best, area = None, None
        for i, r in enumerate(self.regions):
            b = r["box"]
            if b[0] <= x <= b[2] and b[1] <= y <= b[3]:
                a = (b[2] - b[0]) * (b[3] - b[1])
                if area is None or a < area:
                    best, area = i, a
        return best

    def select_region(self, i):
        self.sel = i
        self.tv.selection_set(str(i))
        self.tv.see(str(i))
        self.draw()

    def add_region(self, box):
        self.regions.append({"box": box, "kind": ""})
        self.sel = len(self.regions) - 1
        self._commit()

    def open_window(self):
        """画像を別ウインドウで開く(何枚でも開ける)。"""
        if not self.page:
            return
        w = ReviewWindow(self)
        self.windows.append(w)
        self.windows_changed()

    def windows_changed(self):
        """別ウインドウがあるあいだは、親から画像と操作のボタンを外して表を下まで広げ、下端に受け入れバーを出す。
        全部閉じる(戻す)と、元の配置に戻る。"""
        out = bool(self.windows)
        if out and not self._hidden:
            try:
                self._sash = self.vp.sashpos(0)
            except tk.TclError:
                self._sash = None
            self.vp.forget(self.low)
            self.bar_hot(False)
            self.dockbar.pack(side="bottom", fill="x", padx=2, pady=(4, 2), before=self.vp)
            self._hidden = True
        elif not out and self._hidden:
            self.dockbar.pack_forget()
            self.vp.add(self.low, weight=3)
            self._hidden = False
            if self._sash:
                self.after(60, self._restore_sash)

    def _restore_sash(self):
        try:
            self.vp.sashpos(0, self._sash)
        except tk.TclError:
            pass

    def over_bar(self, x, y):
        """画面上の位置(x, y)が受け入れバーの上か(見つけやすいよう、上に少し広げる)。"""
        b = self.dockbar
        if not self._hidden or not b.winfo_viewable():
            return False
        x0, y0 = b.winfo_rootx(), b.winfo_rooty()
        return x0 <= x <= x0 + b.winfo_width() and y0 - 12 <= y <= y0 + b.winfo_height()

    def bar_hot(self, on):
        bg, fg = BAR_COLORS[bool(on)]
        self.dockbar.configure(bg=bg, fg=fg, text=BAR_TEXT[bool(on)])

    # ------------------------------------------------------------ 操作
    def _commit(self):
        """切り分けの修正を保存して、表と画像を更新する。"""
        self.pj.review_set_cells(self.pid, self.regions)
        self.app.status.set("切り分けを修正しました(「転記表に反映」で行に反映します)")
        self.fill_tree_keep()
        self.fill_table()
        self.draw()

    def fill_tree_keep(self):
        cur = self.pid
        self.fill_tree()
        if cur and self.tree.exists(cur):
            self.tree.selection_set(cur)

    def delete_region(self):
        pg = self.page
        if not pg or self.sel is None:
            messagebox.showinfo("OCR確認", "削除する範囲を、表か画像で選んでください。", parent=self)
            return
        del self.regions[self.sel]
        self.sel = None
        self._commit()

    def rotate(self, deg):
        pg = self.page
        if not pg or self.app._blocked():
            return
        if (pg.lines or pg.lines_koten or pg.cells is not None) and not messagebox.askokcancel(
                "向きを直す", "向きを変えると、このページの読み取り結果と切り分けが消えます。\n"
                "向きを直したあと、切り分けを直して「このページを読み直す」を押してください。", parent=self):
            return
        self.pj.review_rotate(self.pid, deg)
        self.sel = None
        self.show_page(self.pid)
        self.fill_tree_keep()
        self.app.status.set("向きを直しました(読み直しは手動です)")

    def reread_region(self):
        pg = self.page
        if not pg or self.sel is None:
            messagebox.showinfo("OCR確認", "読み直す範囲を、表か画像で選んでください。", parent=self)
            return
        if self.app._blocked():
            return
        box, pid = list(self.regions[self.sel]["box"]), self.pid
        self.app.status.set("選んだ範囲を読み直しています")

        def done(n, err):
            if err:
                messagebox.showerror("読み直しに失敗しました", str(err), parent=self)
                return
            self.app.status.set(f"範囲を読み直しました({n}行)。「転記表に反映」で行に反映します")
            if self.winfo_exists() and self.pid == pid:
                self.fill_table()
        self.app._run_bg(lambda: self.pj.review_reread_region(pid, box), done)

    def reread_page(self):
        pg = self.page
        if not pg or self.app._blocked():
            return
        pid = self.pid
        self.app.status.set("ページを読み直しています")

        def done(_, err):
            if err:
                messagebox.showerror("読み直しに失敗しました", str(err), parent=self)
                return
            self.app.status.set("ページを読み直しました。「転記表に反映」で行に反映します")
            if self.winfo_exists():
                self.fill_tree_keep()
                if self.pid == pid:
                    self.show_page(pid, keep_sel=True)
        self.app._run_bg(lambda: self.pj.review_reread_page(pid), done)

    def apply(self):
        """読み取り結果と切り分けを使って、転記表の行を作り直す(確認済み・手入力の行は残る)。"""
        if self.app._blocked():
            return
        self.app.status.set("転記表に反映しています")

        def done(_, err):
            if err:
                messagebox.showerror("反映に失敗しました", str(err), parent=self)
                return
            self.app._after_replace()
            self.app.status.set(f"転記表に反映しました。{len(self.pj.parcels)}地番、"
                                f"未読領域 {sum(1 for s in self.pj.spots if not s.rid)}箇所")
        self.app._run_bg(lambda: self.pj.analyze(self.app._progress), done)
