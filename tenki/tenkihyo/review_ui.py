# -*- coding: utf-8 -*-
"""OCR読み取り結果確認の画面(メイン画面のタブ)。元ファイルごと・ページごとに、読み取り結果と切り分けを見て直し、範囲ごとに読み直す。

  上: 範囲ごとの読み取り結果(横長の表。原因と読み取り結果は表の中で直接直せる)  /  中: 操作のボタン  /  下: ページ画像と切り分けの枠
  左: 元ファイル → ページの一覧"""
from pathlib import Path
from tkinter import messagebox, ttk
import tkinter as tk

from PIL import Image, ImageTk

from . import review
from .dockwin import DragDock, make_dockbar, point_over_bar, set_bar_hot
from .imgview import ImageCanvas
from .model import ATTR_KINDS, CELL_KINDS, is_nonrow_kind, kind_parts, DATE_NAMES, DOC_TYPES, SHARED_COLS, SHARED_NAMES
from .parse_old import ADOPTED, FIELD_COLS
from .widgets import GridLines, RoundButton, RoundToggle

AUTO = "自動"
BOX_COLORS = ("#1F6FEB", "#D9480F")           # 通常 / 選択中


def review_fields(row) -> dict:
    """転記表の行を、共通の列の名前ごとの文字にする。"""
    from .parse_old import row_fields
    return row_fields(row)


PREVIEW_FG = "#8A929C"          # 仮表示(まだ転記表の行になっていない分け方)の文字色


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


class ReviewWindow(DragDock, tk.Toplevel):
    """OCR読み取り結果確認の画像を別ウインドウで開く。範囲の追加・削除・読み直し・回転ができる(メイン画面と同じ枠を共有)。"""

    def __init__(self, owner):
        super().__init__(owner)
        self.owner = owner
        self.geometry("1150x850")
        self.view = RegionView(self, owner, popup=True)
        self.view.win = self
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
        RoundButton(bar2, "親ウインドウに戻す", self.close).pack(side="left", padx=(12, 0))
        ttk.Label(self, text="ホイールで拡大縮小 / スクロールバーで移動 / 「範囲を追加」を押してからドラッグで囲む / 右クリックで範囲のメニュー(親ウインドウに戻す)\n"
                             "タイトル部分を掴んで親ウインドウ下端の帯に重ねて離すか、× で閉じると、親ウインドウに戻ります",
                  foreground="#555").pack(side="bottom", fill="x", padx=6, pady=2)
        self.view.pack(fill="both", expand=True, padx=6, pady=(0, 2))
        self.protocol("WM_DELETE_WINDOW", self.close)
        self.dock_init()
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

    def close(self):
        """閉じて、親ウインドウに合流する(画像と操作のボタンが親の画面に戻る)。"""
        self.dock_stop()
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
        self.cols = ["no", "kind", "conf"] + [f"f{i}" for i in range(len(SHARED_NAMES))] + ["how", "text"]
        self.tv = ttk.Treeview(box, columns=self.cols, show="headings", height=5, selectmode="browse")
        heads = [("番号", 44), ("原因(押して選ぶ)", 130), ("確度", 52)] + list(SHARED_COLS)
        heads += [("扱い", 230), ("読み取り文字(ダブルクリックで直す)", 420)]       # 長い文字は一番右
        for c, (t, w) in zip(self.cols, heads):
            self.tv.heading(c, text=t, anchor="w")
            self.tv.column(c, width=w, stretch=(c == "text"), anchor="w")
        sx = ttk.Scrollbar(box, orient="horizontal", command=self.tv.xview)
        sv = ttk.Scrollbar(box, orient="vertical", command=self.tv.yview)
        self.tv.configure(xscrollcommand=sx.set, yscrollcommand=sv.set)
        GridLines(self.tv, yscroll=sv, xscroll=sx, bold_span=("f0", "f3"), accent_col="f0", head_bg=True)                  # セルを分ける薄い線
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
        self.dockbar = make_dockbar(right)
        # 上段: 範囲の操作 / 下段: 向きとページ全体の読み直し(「切り分けを反映」は上部のボタン)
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
        RoundButton(bar2, "別ウインドウで開く", self.open_window).pack(side="left", padx=(4, 0))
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

    NF = len(SHARED_NAMES)
    KEY_OF = {n: k for k, n in FIELD_COLS}              # 欄の名前 → 行の項目名(変更年月日は自動なので含まない)

    def fill_table(self):
        pg = self.page
        self.tv.delete(*self.tv.get_children())
        if not pg:
            return
        try:
            prev = review.region_previews(pg, self.regions)
        except Exception:
            prev = [({}, "")] * len(self.regions)
        self.tv.tag_configure("warn", foreground="#B45309")      # 要確認(所在・地番が複数)
        self.tv.tag_configure("prev", foreground=PREVIEW_FG)     # 転記表の行がまだない範囲は、仮の分け方を薄い文字で出す
        for i, r in enumerate(self.regions):
            t, cf = review.region_text(pg, r["box"])
            kind = r.get("kind") or ""
            fields, how = prev[i] if i < len(prev) else ({}, "")
            link = None if is_nonrow_kind(kind) else self.pj.row_at(self.pid, r["box"])
            if link:                                       # 転記表の行がある範囲は、その行の値を出す(転記表編集の表と同じ値)
                fields, how = review_fields(link[1]), "転記表の行と連動"
            if is_nonrow_kind(kind):
                fv = [""] * self.NF                      # 値は「読み取り文字」の1枠だけ
            else:
                fv = [fields.get(n, "") for n in SHARED_NAMES]
            if kind:
                kl = kind
            else:
                det = [n for n in fields if n not in SHARED_NAMES[:4]]
                kl = f"{AUTO}({'+'.join(det)})" if det else AUTO
            tags = ("warn",) if how.startswith("要確認") else (("prev",) if (not link and any(fv)) else ())
            if tags:
                how = "仮の分け方(薄い文字。「切り分けを反映」で行になる)" if how.startswith("行になる") else how
            self.tv.insert("", "end", iid=str(i), tags=tags, values=(
                i + 1, kl, f"{int(cf * 100)}%" if t else "-", *fv, how, t or "(読み取れた文字なし)"))
        if self.sel is not None and self.tv.exists(str(self.sel)):
            self.tv.selection_set(str(self.sel))
        self.app.update_apply_button()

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
        if c[1] == 4 + self.NF:                                   # 読み取り文字(一番右): ダブルクリックで直す
            self.after_idle(lambda: self._edit_text(c[0]))
        elif 3 <= c[1] < 3 + self.NF:                             # 転記表の欄: ダブルクリックで直す
            if is_nonrow_kind(self.regions[c[0]].get("kind") or ""):
                return
            self.after_idle(lambda: self._edit_field(c[0], c[1] - 3))

    def _pick_kind(self, i, x, y):
        """原因を選ぶ一覧(押した場所に出る)。"""
        if i >= len(self.regions):
            return
        m = tk.Menu(self, tearoff=0)
        cur = self.regions[i].get("kind") or ""

        cur_set = kind_parts(cur)
        ORDER = [k for k in CELL_KINDS if k != "対象外"]

        def commit(kind):
            self.regions[i]["kind"] = kind
            self.regions[i].pop("vals", None)                    # 原因を変えたら、欄で直した値は捨てる
            self.sel = i
            self._commit()

        def toggle(v):
            """所在・地番のグループと、ほかの原因のグループは、同時には選べない(片方を選ぶと、もう片方は外れる)。"""
            grp_attr = v in ATTR_KINDS
            now = [k for k in cur_set if (k in ATTR_KINDS) == grp_attr and k != "対象外"]
            now = [k for k in now if k != v] if v in now else now + [v]
            commit("+".join(k for k in ORDER if k in now))
        m.add_command(label=("● " if not cur else "    ") + AUTO, command=lambda: commit(""))
        m.add_command(label=("● " if cur == "対象外" else "    ") + "対象外", command=lambda: commit("対象外"))
        m.add_separator()
        for v in ATTR_KINDS:
            m.add_command(label=("☑ " if v in cur_set else "☐ ") + v + "(両方も可。ページの所在・地番を取る)",
                          command=lambda v=v: toggle(v))
        m.add_separator()
        for v in ORDER:
            if v not in ATTR_KINDS:
                m.add_command(label=("☑ " if v in cur_set else "☐ ") + v + "(複数を同時に選べる)",
                              command=lambda v=v: toggle(v))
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
                self.app.status.set("読み取り結果を直しました(「切り分けを反映」で行を作り直します。直した文字の確度は高です)")
                self.fill_table()
        self._entry_over(i, f"#{5 + self.NF}", old, done)

    def _edit_field(self, i, k):
        name = SHARED_NAMES[k]
        if name == ADOPTED:
            self.app.status.set("変更年月日は、登記日 → 原因日 → 受付日 の順で自動に決まります。3つの日付のほうを直してください")
            return
        old = self.tv.set(str(i), f"f{k}")

        def done(save, v):
            if not save or v.strip() == old:
                return
            link = self.pj.row_at(self.pid, self.regions[i]["box"])
            if link:                                      # 転記表の行がある: 行を直す(転記表編集の表にすぐ出る)
                num, row = link
                self.pj.edit(num, row.rid, **{self.KEY_OF[name]: v.strip()})
                self.sel = i
                self.fill_table()
                self.app.refresh_rows()
                self.app.status.set(f"「{name}」の欄を直しました(転記表の行にも反映済みです)")
            else:                                         # 行がない範囲: 欄の値を持たせ、「切り分けを反映」で行にする
                self.regions[i].setdefault("vals", {})[name] = v.strip()
                self.sel = i
                self._commit()
                self.app.status.set(f"「{name}」の欄を直しました(「切り分けを反映」で行になります)")
        self._entry_over(i, f"#{4 + k}", old, done)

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
            messagebox.showinfo("OCR確認", "別ウインドウで開くページを、左の一覧から選んでください。", parent=self)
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
        """画面上の位置(x, y)が受け入れバーの上か(このタブが見えているときだけ)。"""
        return self._hidden and getattr(self.app, "_pos", 0.0) < 0.5 and point_over_bar(self.dockbar, x, y)

    def bar_hot(self, on):
        set_bar_hot(self.dockbar, on)

    # ------------------------------------------------------------ 操作
    def _commit(self):
        """切り分けの修正を保存して、表と画像を更新する。"""
        self.pj.review_set_cells(self.pid, self.regions)
        self.app.status.set("切り分けを修正しました(「切り分けを反映」で行を作り直します)")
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
            self.app.status.set(f"範囲を読み直しました({n}行)。「切り分けを反映」で行を作り直します")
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
            self.app.status.set("ページを読み直しました。「切り分けを反映」で行を作り直します")
            if self.winfo_exists():
                self.fill_tree_keep()
                if self.pid == pid:
                    self.show_page(pid, keep_sel=True)
        self.app._run_bg(lambda: self.pj.review_reread_page(pid), done)

    def apply(self):
        """枠(切り分け)を変えたページの行を、いまの枠と読み取り結果で作り直す。ほかのページの行は変わらない。"""
        if self.app._blocked():
            return
        if not self.pj.dirty_pages:
            self.app.status.set("枠を変えたページがないので、反映するものはありません")
            return
        n = self.pj.hand_rows_on_dirty()
        if n:
            ans = messagebox.askyesnocancel(
                "切り分けを反映", f"枠を変えたページに、手で直した行が {n} 行あります。\n"
                "はい: 手直しを捨てて、いまの枠から作り直す\nいいえ: 手直しの行は残して、ほかを作り直す\nキャンセル: 反映しない",
                parent=self)
            if ans is None:
                return
            if ans:
                self.pj.discard_hand_rows_on_dirty()
        self.app.status.set("切り分けを反映しています")

        def done(_, err):
            if err:
                messagebox.showerror("反映に失敗しました", str(err), parent=self)
                return
            self.app._after_replace()
            self.app.status.set(f"切り分けを反映しました。{len(self.pj.parcels)}地番、"
                                f"未読領域 {sum(1 for s in self.pj.spots if not s.rid)}箇所")
        self.app._run_bg(lambda: self.pj.analyze(self.app._progress), done)
