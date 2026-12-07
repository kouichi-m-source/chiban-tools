# -*- coding: utf-8 -*-
"""OCR読み取り結果確認の画面(メイン画面のタブ)。元ファイルごと・ページごとに、読み取り結果と切り分けを見て直し、範囲ごとに読み直す。

  上: 範囲ごとの読み取り結果(横長の表。原因と読み取り結果は表の中で直接直せる)  /  中: 操作のボタン  /  下: ページ画像と切り分けの枠
  左: 元ファイル → ページの一覧"""
from pathlib import Path
from tkinter import messagebox, ttk
import tkinter as tk

from PIL import Image, ImageTk

from . import review
from .model import CELL_KINDS, DOC_TYPES
from .parse_old import FIELD_NAMES
from .widgets import RoundButton, RoundToggle

AUTO = "自動"
BOX_COLORS = ("#1F6FEB", "#D9480F")           # 通常 / 選択中


class OcrReview(ttk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent)
        self.app = app
        self.pid = None
        self.regions = []
        self.sel = None                       # 選択中の範囲の番号(0始まり)
        self.im = None
        self.scale = 1.0
        self._drag0 = None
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
            self.cv.delete("all")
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
        # --- 上: 読み取り結果
        box = ttk.LabelFrame(right, text="読み取り結果(範囲ごと。行を選ぶと下の画像で枠が光ります)")
        box.pack(fill="x")
        hd = ttk.Frame(box)                                     # 表の右上: この用紙の種類
        hd.pack(side="top", fill="x")
        self.dtype = ttk.Combobox(hd, values=DOC_TYPES, width=10, state="readonly")
        self.dtype.pack(side="right", padx=(4, 6), pady=(2, 2))
        self.dtype.bind("<<ComboboxSelected>>", lambda e: self.set_doc_type())
        ttk.Label(hd, text="この用紙の種類").pack(side="right")
        self.cols = ["no", "kind", "conf", "text"] + [f"f{i}" for i in range(len(FIELD_NAMES))] + ["how"]
        self.tv = ttk.Treeview(box, columns=self.cols, show="headings", height=7, selectmode="browse")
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
        self.tv.pack(fill="x")
        self.tv.bind("<<TreeviewSelect>>", self._tv_select)
        self.tv.bind("<ButtonRelease-1>", self._tv_click)
        self.tv.bind("<Double-1>", self._tv_dclick)
        self.tv.bind("<MouseWheel>", lambda e: self._end_edit())
        # --- 中: 操作
        bar = ttk.Frame(right)
        bar.pack(fill="x", pady=(6, 2))
        RoundButton(bar, "左に回す", lambda: self.rotate(-90)).pack(side="left")
        RoundButton(bar, "右に回す", lambda: self.rotate(90)).pack(side="left", padx=(4, 12))
        self.adding = tk.BooleanVar(self, False)
        self.btn_add = RoundToggle(bar, "範囲を追加(画像をドラッグ)", self.adding, self._mode)
        self.btn_add.pack(side="left")
        RoundButton(bar, "選んだ範囲を削除", self.delete_region).pack(side="left", padx=(4, 0))
        RoundButton(bar, "自動の切り分けに戻す", self.reset_regions).pack(side="left", padx=(4, 12))
        bar2 = ttk.Frame(right)
        bar2.pack(fill="x", pady=(0, 2))
        RoundButton(bar2, "選んだ範囲を読み直す", self.reread_region).pack(side="left")
        RoundButton(bar2, "このページを読み直す", self.reread_page).pack(side="left", padx=(4, 12))
        RoundButton(bar2, "転記表に反映", self.apply).pack(side="left")
        self.note = ttk.Label(right, text="", foreground="#555")
        self.note.pack(fill="x", anchor="w")
        self.note.bind("<Configure>", lambda e: self.note.configure(wraplength=max(300, e.width - 8)))
        # --- 下: ページ画像
        fr = ttk.Frame(right)
        fr.pack(fill="both", expand=True, pady=(2, 0))
        self.cv = tk.Canvas(fr, bg="#444", highlightthickness=0)
        cx = ttk.Scrollbar(fr, orient="horizontal", command=self.cv.xview)
        cy = ttk.Scrollbar(fr, orient="vertical", command=self.cv.yview)
        self.cv.configure(xscrollcommand=cx.set, yscrollcommand=cy.set)
        cy.pack(side="right", fill="y")
        cx.pack(side="bottom", fill="x")
        self.cv.pack(fill="both", expand=True)
        self.cv.bind("<ButtonPress-1>", self._press)
        self.cv.bind("<B1-Motion>", self._move)
        self.cv.bind("<ButtonRelease-1>", self._release)
        self.cv.bind("<MouseWheel>", lambda e: self.zoom(1.15 if e.delta > 0 else 1 / 1.15))
        self.cv.bind("<Button-4>", lambda e: self.zoom(1.15))
        self.cv.bind("<Button-5>", lambda e: self.zoom(1 / 1.15))
        self.cv.bind("<Configure>", lambda e: self._redraw_if_fit())
        self.fit_mode = True
        self.status = ttk.Label(right, text="ホイールで拡大縮小 / スクロールバーで移動 / 「範囲を追加」を押してからドラッグで囲む")
        self.status.pack(fill="x", anchor="w")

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
        self.fit_mode = True
        self.fit()
        self.fill_table()
        self.dtype.set(pg.doc_type)
        if review.uses_cells(pg):
            self.note.configure(text="用紙の種類は自動で判定した結果です(表の右上の「この用紙の種類」で直せます)。「原因」は、読み取った情報が何かの指定です"
                                     "(所在・地番・転記表の各欄。自動=中身から判定)。原因・読み取り文字・転記表の欄は、表の中で直接直せます。")
        else:
            self.note.configure(text=f"この用紙は「{pg.doc_type}」と判定されています。現行登記簿は表の罫線で自動的に読むため、切り分けは使いません。"
                                     "旧登記簿・土地台帳の場合は、表の右上の「この用紙の種類」を直してください。")

    NF = len(FIELD_NAMES)

    def fill_table(self):
        pg = self.page
        self.tv.delete(*self.tv.get_children())
        if not pg:
            return
        if review.uses_cells(pg):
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
        else:
            ls = sorted(review._merge_lines(pg), key=lambda l: (l.y0, l.x0))
            self.tv.insert("", "end", iid="0", values=(1, "-", f"{int(min((l.conf for l in ls), default=0) * 100)}%",
                           " ".join(l.text for l in ls) or "(読み取れた文字なし)", *([""] * self.NF), "表の罫線で自動的に読みます"))
        if self.sel is not None and self.tv.exists(str(self.sel)):
            self.tv.selection_set(str(self.sel))

    def _tv_select(self, _=None):
        self._end_edit()
        s = self.tv.selection()
        self.sel = int(s[0]) if s and review.uses_cells(self.page) else None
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
        if not pg or not review.uses_cells(pg) or self.tv.identify_region(e.x, e.y) != "cell":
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
    def set_scale(self, s):
        self.scale = max(0.05, min(s, 6.0))
        self.draw()

    def zoom(self, k):
        self.fit_mode = False
        self.set_scale(self.scale * k)

    def fit(self):
        if not self.im:
            return
        W, H = max(1, self.cv.winfo_width()), max(1, self.cv.winfo_height())
        self.set_scale(min(W / self.im.size[0], H / self.im.size[1]))

    def _redraw_if_fit(self):
        if self.fit_mode:
            self.fit()

    def draw(self):
        if not self.im:
            return
        w, h = int(self.im.size[0] * self.scale), int(self.im.size[1] * self.scale)
        im = self.im.resize((max(1, w), max(1, h)), Image.LANCZOS if self.scale < 1 else Image.BICUBIC)
        self.tk_im = ImageTk.PhotoImage(im)
        self.cv.delete("all")
        self.cv.create_image(0, 0, anchor="nw", image=self.tk_im)
        self.cv.configure(scrollregion=(0, 0, w, h))
        if review.uses_cells(self.page):
            for i, r in enumerate(self.regions):
                x0, y0, x1, y1 = [v * self.scale for v in r["box"]]
                on = i == self.sel
                self.cv.create_rectangle(x0, y0, x1, y1, outline=BOX_COLORS[on], width=4 if on else 2)
                self.cv.create_text(x0 + 6, y0 + 4, anchor="nw", text=str(i + 1), fill=BOX_COLORS[on],
                                    font=("TkDefaultFont", 14, "bold"))

    def _mode(self):
        if self.adding.get() and self.page and not review.uses_cells(self.page):
            self.adding.set(False)
            self.btn_add._on = False
            self.btn_add._draw()
            messagebox.showinfo("範囲を追加", f"この用紙は「{self.page.doc_type}」と判定されています。現行登記簿は表の罫線で自動的に読むので、"
                                "範囲は使いません。旧登記簿・土地台帳なら、表の右上の「この用紙の種類」を直してください。", parent=self)
        self.cv.configure(cursor="crosshair" if self.adding.get() else "")

    def _press(self, e):
        x, y = self.cv.canvasx(e.x), self.cv.canvasy(e.y)
        if self.adding.get() and review.uses_cells(self.page):
            self._drag0 = (x, y)
            return
        self._drag0 = None
        hit = self._hit(x / self.scale, y / self.scale)       # 画像の移動はしない(ホイールで拡大縮小、スクロールバーで移動)
        if hit is not None and review.uses_cells(self.page):
            self.sel = hit
            self.tv.selection_set(str(hit))

    def _move(self, e):
        if self._drag0:
            self.cv.delete("new")
            self.cv.create_rectangle(*self._drag0, self.cv.canvasx(e.x), self.cv.canvasy(e.y),
                                     outline="#2B9348", width=3, dash=(6, 3), tags="new")

    def _release(self, e):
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
        self.regions.append({"box": box, "kind": ""})
        self.sel = len(self.regions) - 1
        self._commit()

    def _hit(self, x, y):
        best, area = None, None
        for i, r in enumerate(self.regions):
            b = r["box"]
            if b[0] <= x <= b[2] and b[1] <= y <= b[3]:
                a = (b[2] - b[0]) * (b[3] - b[1])
                if area is None or a < area:
                    best, area = i, a
        return best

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
        if not pg or not review.uses_cells(pg) or self.sel is None:
            messagebox.showinfo("OCR確認", "削除する範囲を、表か画像で選んでください。", parent=self)
            return
        del self.regions[self.sel]
        self.sel = None
        self._commit()

    def reset_regions(self):
        pg = self.page
        if not pg or not review.uses_cells(pg):
            return
        if pg.cells is not None and not messagebox.askokcancel(
                "自動の切り分けに戻す", "このページで直した切り分けと原因の指定を捨てて、自動の切り分けに戻します。",
                parent=self):
            return
        self.pj.review_set_cells(self.pid, None)
        self.sel = None
        self.show_page(self.pid)
        self.fill_tree_keep()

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
        if not pg or not review.uses_cells(pg) or self.sel is None:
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
