"""使い方のスクショを作り直して、index.html に埋め込む。

    python tools/make_help.py            # index.html を更新
    python tools/make_help.py --png DIR  # 画像を DIR にも書き出す(確認用)

撮るのは架空データ(sample-dummy.xlsx)だけです。実データを開いた画面は埋め込まないでください。
必要: playwright(chromium)、Pillow
"""
import base64, io, re, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
HTML = ROOT / "index.html"
SAMPLE = ROOT.parent / "shared" / "sample" / "sample-dummy.xlsx"          # 架空データ。差し替えないこと
RED = (192, 57, 43)
images = {}
png_dir = Path(sys.argv[sys.argv.index("--png") + 1]) if "--png" in sys.argv else None


def rect(page, sel, index=0):
    b = page.locator(sel).nth(index).bounding_box()
    return (b["x"], b["y"], b["x"] + b["width"], b["y"] + b["height"])


def union(*rs):
    return (min(r[0] for r in rs), min(r[1] for r in rs), max(r[2] for r in rs), max(r[3] for r in rs))


def shot(page, name, clip=None, marks=()):
    """marks: [(番号, 矩形, 番号の位置)]。位置は tl tr bl br l r t b"""
    im = Image.open(io.BytesIO(page.screenshot())).convert("RGB")
    d = ImageDraw.Draw(im)
    font = ImageFont.load_default(size=17)
    W, H = im.size
    box = [0, 0, W, H] if clip is None else [max(0, int(clip[0])), max(0, int(clip[1])), min(W, int(clip[2])), min(H, int(clip[3]))]
    for n, r, pos in marks:
        x0, y0, x1, y1 = r[0] - 3, r[1] - 3, r[2] + 3, r[3] + 3
        x0, y0 = max(box[0] + 1, x0), max(box[1] + 1, y0)
        x1, y1 = min(box[2] - 2, x1), min(box[3] - 2, y1)
        d.rounded_rectangle((x0, y0, x1, y1), radius=7, outline=RED, width=3)
        mx, my = (x0 + x1) / 2, (y0 + y1) / 2
        cx, cy = {"tl": (x0, y0), "tr": (x1, y0), "bl": (x0, y1), "br": (x1, y1),
                  "l": (x0 - 13, my), "r": (x1 + 13, my), "t": (mx, y0 - 13), "b": (mx, y1 + 13)}[pos]
        cx = min(max(cx, box[0] + 14), box[2] - 15)
        cy = min(max(cy, box[1] + 14), box[3] - 15)
        d.ellipse((cx - 13, cy - 13, cx + 13, cy + 13), fill=RED, outline=(255, 255, 255), width=2)
        d.text((cx, cy), str(n), fill=(255, 255, 255), font=font, anchor="mm")
    im = im.crop(box)
    if png_dir:
        png_dir.mkdir(parents=True, exist_ok=True)
        im.save(png_dir / f"{name}.png")
    buf = io.BytesIO()
    im.quantize(colors=128, dither=Image.Dither.NONE).save(buf, "PNG", optimize=True)
    images[name] = (im.size[0], base64.b64encode(buf.getvalue()).decode())


def main():
    with sync_playwright() as p:
        browser = p.chromium.launch()
        errors = []

        def fresh(w=1180, h=760):
            ctx = browser.new_context(viewport={"width": w, "height": h})
            pg = ctx.new_page()
            pg.on("pageerror", lambda e: errors.append(str(e)))
            pg.goto(HTML.as_uri())
            pg.wait_for_timeout(400)
            return pg

        def load(pg, keep_report=False):
            with pg.expect_file_chooser() as fc:
                pg.click("#btnLoad")
            fc.value.set_files(str(SAMPLE))
            pg.wait_for_timeout(1200)
            if not keep_report and pg.locator("#rep").evaluate("e=>e.open"):
                pg.click("#repOk")
            pg.wait_for_timeout(300)

        def tab(pg, t):
            pg.click(f"#tabs button[data-t={t}]")
            pg.wait_for_timeout(300)

        pg = fresh()
        pg.on("dialog", lambda d: d.accept())
        # 読み込み
        shot(pg, "load_buttons", (0, 0, 560, 100), [(1, rect(pg, "#btnLoad"), "b")])
        load(pg, keep_report=True)
        r = rect(pg, "#rep")
        shot(pg, "load_report", (r[0] - 4, r[1] - 4, r[2] + 4, r[3] + 4), [(1, rect(pg, "#repOk"), "r")])
        pg.click("#repOk")
        pg.wait_for_timeout(400)

        # 画面全体
        tab(pg, "data")
        shot(pg, "overview", None, [
            (1, union(rect(pg, "#mFileBtn"), rect(pg, "#mHelpBtn")), "r"),
            (2, union(rect(pg, "#btnLoad"), rect(pg, "#btnPrint")), "b"),
            (3, union(rect(pg, ".zctl"), rect(pg, "#btnPaper")), "t"),
            (4, rect(pg, "#main"), "tl"),
            (5, rect(pg, "#phandle"), "l"),
            (6, rect(pg, "#panel"), "tl"),
        ])

        # 図の確認
        page1 = rect(pg, ".pwrap")
        shot(pg, "figure", (page1[0], page1[1], page1[2], page1[1] + 560))
        shot(pg, "view_tools", (560, 36, 1180, 235), [
            (1, rect(pg, ".zctl"), "b"),
            (2, (rect(pg, "#phandle")[0], 110, rect(pg, "#phandle")[2], 215), "l"),
            (3, (rect(pg, "#pgrip")[0], 100, rect(pg, "#pgrip")[2], 225), "r"),
        ])

        # データを直す
        panel = rect(pg, "#panel")
        shot(pg, "data_tab", (panel[0], panel[1], panel[2], 760), [
            (1, rect(pg, "#ttl"), "tr"),
            (2, rect(pg, ".tbsw"), "tr"),
            (3, union(rect(pg, "#tpop"), rect(pg, "#tadd"), rect(pg, "#tpaste")), "tr"),
            (4, rect(pg, ".tblwrap.data"), "tr"),
        ])
        pg.click("#tpaste")
        pg.wait_for_timeout(300)
        r = rect(pg, "#dlg")
        shot(pg, "paste", (r[0] - 4, r[1] - 4, r[2] + 4, r[3] + 4))
        pg.click("#dlgNo")

        # 図から直す: 地番ボックスの文字をダブルクリック / 右クリック
        def text_el(label):
            return pg.locator("#pages [data-e^='boxes:'][data-f]").filter(has_text=label).first
        t = text_el("9904")
        t.dblclick()
        pg.wait_for_timeout(300)
        b = rect(pg, "#inl")
        shot(pg, "inline", (b[0] - 170, b[1] - 60, b[2] + 170, b[3] + 60), [(1, b, "tr")])
        pg.keyboard.press("Escape")
        pg.wait_for_timeout(200)
        t = text_el("9904")
        bb = t.bounding_box()
        pg.mouse.click(bb["x"] + bb["width"] / 2, bb["y"] + bb["height"] / 2, button="right")
        pg.wait_for_timeout(500)
        if pg.locator("#pick").count():
            pg.locator("#pick button").first.click()
            pg.wait_for_timeout(500)
        pg.wait_for_timeout(700)
        row = rect(pg, "tr.rsel")
        bb = rect(pg, "#pages [data-e^='boxes:'][data-f]:text-is('9904')")
        shot(pg, "select", (bb[0] - 200, min(bb[1], row[1]) - 90, 1180, max(bb[3], row[3]) + 90),
             [(1, bb, "t"), (2, (panel[0] + 4, row[1], panel[2] - 4, row[3]), "tl")])

        # グループ
        pg2 = fresh()
        pg2.on("dialog", lambda d: d.accept())
        load(pg2)
        tab(pg2, "grp")
        panel = rect(pg2, "#panel")
        last = pg2.locator("#glist .grow").count() - 1
        bottom = rect(pg2, "#gspl")[3] + 14
        shot(pg2, "groups", (panel[0], panel[1], panel[2], min(760, bottom)), [
            (1, union(rect(pg2, "#gauto"), rect(pg2, "#gnear")), "tr"),
            (2, rect(pg2, "#glist .hd"), "l"),
            (3, union(rect(pg2, "[data-gup]"), rect(pg2, "[data-gdn]")), "t"),
            (4, rect(pg2, "[data-gmg]"), "r"),
            (5, union(rect(pg2, "#gsprow"), rect(pg2, "#gspl")), "r"),
        ])

        # 表示設定
        tab(pg2, "set")
        pg2.set_viewport_size({"width": 1180, "height": 1000})
        grp = pg2.locator("#tabbody .grp").first
        grp.scroll_into_view_if_needed()
        g = rect(pg2, "#tabbody .grp")
        shot(pg2, "look", (panel[0], g[1] - 8, panel[2], min(1000, g[3] + 8)), [
            (1, rect(pg2, "[data-lookrst]"), "l"), (2, rect(pg2, "#rstLook"), "r")])
        pg2.set_viewport_size({"width": 1180, "height": 760})
        h = pg2.locator("#tabbody .grp", has=pg2.locator("h3", has_text="所有者の日付表記"))
        h.evaluate("e=>e.scrollIntoView({block:'start'})")
        pg2.wait_for_timeout(200)
        b = h.bounding_box()
        shot(pg2, "dates", (panel[0], b["y"] - 6, panel[2], b["y"] + b["height"] + 6))

        # 用紙
        pg2.click("#btnPaper")
        pg2.wait_for_timeout(200)
        m = rect(pg2, "#paperMenu")
        shot(pg2, "paper", (m[0] - 20, 36, 1180, m[3] + 12), [(1, rect(pg2, "#btnPaper"), "l")])
        pg2.keyboard.press("Escape")

        # 複数枚と行き先タグ: ページ区切りの行を指定して、矢印がページをまたぐ形にする
        pg3 = fresh(1180, 900)
        load(pg3)
        tab(pg3, "set")
        pg3.fill("#tabbody [data-k=breaks]", "14")
        pg3.wait_for_timeout(300)
        pg3.click("#phandle")
        pg3.fill("#zoomn", "80")
        pg3.press("#zoomn", "Enter")
        pg3.wait_for_timeout(600)
        assert pg3.locator(".pwrap").count() >= 2, "複数枚になりません"
        a = rect(pg3, ".pwrap", 0)
        tag = pg3.locator("#pages .pwrap").first.locator("text", has_text="枚目)").first.bounding_box()
        r = (tag["x"] - 4, tag["y"] - 2, tag["x"] + tag["width"] + 4, tag["y"] + tag["height"] + 2)
        shot(pg3, "pages", (a[0], a[1], a[2], r[3] + 60), [(1, r, "b")])

        # 自由文字: 「文字を追加」→図をクリック→ドラッグで動かす。表で枠・線・行確保を切り替える
        pgf = fresh(1280, 800)
        load(pgf)
        pgf.click("#btnText")
        b0 = rect(pgf, "#pages [data-e='boxes:0']")
        pgf.mouse.click(b0[0] - 200, b0[1] + 2)
        pgf.wait_for_timeout(300)
        pgf.keyboard.type("見本町一丁目")
        pgf.keyboard.press("Enter")
        pgf.wait_for_timeout(200)
        pgf.evaluate("tblNow='texts';tabNow='data';drawPanel()")
        pgf.select_option("select[data-c=line]", "bot")
        pgf.check("input[data-c=frame]")
        pgf.wait_for_timeout(300)
        te = rect(pgf, "#pages text[data-e='texts:0']")
        panel = rect(pgf, "#panel")
        shot(pgf, "free_text", None, [
            (1, rect(pgf, "#btnText"), "b"),
            (2, (te[0] - 10, te[1] - 6, te[2] + 10, te[3] + 6), "t"),
            (3, rect(pgf, ".tblwrap.data"), "tr"),
        ])

        # 保存
        pg4 = fresh()
        load(pg4)
        pg4.evaluate("say('保存しました: 地番データ.chiban', 'ok')")       # 保存したあとの表示を見せる
        pg4.wait_for_timeout(1900)
        shot(pg4, "save_button", (0, 0, 640, 100), [(1, rect(pg4, "#btnSave"), "b"), (2, rect(pg4, "#msg"), "b")])
        pg4.click("#mFileBtn")
        pg4.wait_for_timeout(200)
        shot(pg4, "save_menu", (0, 0, 420, 235), [(2, union(rect(pg4, "#miSave"), rect(pg4, "#miSaveAs")), "r")])

        browser.close()
        if errors:
            raise SystemExit("画面のエラー: " + "; ".join(errors))

    body = ",\n".join(f" {k}:[{w},'{d}']" for k, (w, d) in images.items())
    src = HTML.read_text(encoding="utf-8")
    block = ("/* HELP_IMG begin (tools/make_help.py が作る。手で書き換えない) */\n"
             f"const HELP_IMG={{\n{body}\n}};\n/* HELP_IMG end */")
    new, count = re.subn(r"/\* HELP_IMG begin.*?/\* HELP_IMG end \*/", lambda m: block, src, flags=re.S)
    if count != 1:
        raise SystemExit("index.html に HELP_IMG の目印がありません")
    HTML.write_text(new, encoding="utf-8", newline="")
    print(f"{len(images)} 枚 / {sum(len(d) for _, d in images.values()) // 1024} KB")


if __name__ == "__main__":
    main()
