# -*- coding: utf-8 -*-
"""OCR確認画面の下請け: ページの向きの修正、切り分け(範囲)の取得、ページ・範囲ごとの読み直し。"""
from pathlib import Path
from typing import Callable, List, Optional, Tuple

from PIL import Image

from .classify import classify_page
from .config import Settings
from .ingest import rotate_page
from .model import DOC_DAICHO, DOC_GENBO, DOC_OTHER, Line, Page
from .ocr import KOTEN, LITE, Engine, EngineMissing
from .parse_current import parse_certificate
from .parse_old import (SEC_OTHER, SEC_OTSU, _merge_lines, apply_vals, page_cells, page_units, row_fields,
                        unit_row)
from .textutil import find_parcels, norm_hyphen
from .wareki import kan_text_to_arabic, norm


def uses_cells(page: Page) -> bool:
    """どの用紙でも切り分けの枠を出して、直せる。現行登記簿は、自動のときは転記表の行にした範囲を枠にして、
    利用者が枠を直したページだけは、その枠から行を作り直す(旧登記簿・台帳と同じ)。"""
    return True


def _cert_rows(page: Page):
    """現行登記簿のページから自動で作った転記表の行(範囲つき)。"""
    try:
        pc = parse_certificate([page])
    except Exception:
        return []
    return [r for r in pc.rows if r.box and r.page == page.pid]


def auto_regions(page: Page) -> List[dict]:
    """自動で見つけた切り分け [{"box": [x0,y0,x1,y1], "kind": ""}](読む順)。
    転記表の行を作るときと同じ切り分け(parse_old.page_units)なので、転記表編集の画面の四角と一致する。"""
    if page.doc_type == DOC_GENBO:
        return [{"box": [int(v) for v in r.box], "kind": ""} for r in _cert_rows(page)]
    lines = sorted(_merge_lines(page), key=lambda l: (l.y0, l.x0))
    try:
        units = page_units(page, lines)
    except Exception:
        units = []
    return [{"box": [int(v) for v in u[1]], "kind": ""} for u in units]


def region_previews(page: Page, regions: List[dict]):
    """範囲ごとに [(転記表の欄の値 {欄名: 文字}, 扱い)] を返す。所在・地番・対象外は欄を持たない。
    扱いは「行になる」「行にならない(理由)」「所在」「地番」「対象外」。"""
    if page.doc_type == DOC_GENBO and page.cells is None:       # 自動のまま: 転記表の行の範囲と、その行の欄の値
        by_box = {tuple(int(v) for v in r.box): r for r in _cert_rows(page)}
        out = []
        for rg in regions:
            r = by_box.get(tuple(int(v) for v in rg["box"]))
            out.append((row_fields(r), "行になる(自動)") if r else ({}, "行にならない"))
        return out
    lines = sorted(_merge_lines(page), key=lambda l: (l.y0, l.x0))
    is_dai = page.doc_type == DOC_DAICHO
    try:
        units = {tuple(int(v) for v in u[1]): u for u in page_units(page, lines)}
    except Exception:
        units = {}
    out = []
    for i, rg in enumerate(regions, 1):
        box = tuple(int(v) for v in rg["box"])
        fk = rg.get("kind") or ""
        if fk in ("所在", "地番", "対象外"):
            out.append(({}, fk))
            continue
        u = units.get(box)
        if u:
            bl, _, sct, order_no, reg = u[0], u[1], u[2], u[3], u[4]
        else:
            bl, sct, order_no, reg = lines_in(page, box), "", i, ""
        if not bl:
            out.append(({}, "行にならない(文字なし)"))
            continue
        r = unit_row(page, bl, box, sct, order_no, reg, fk, is_dai)
        vals = rg.get("vals") or {}
        if vals:
            r = apply_vals(page, r, vals, box, order_no, fk, bl)
        if r is None:
            why = "乙区など(転記しない)" if sct in (SEC_OTSU, SEC_OTHER) else "内容が転記表の欄に当てはまらない"
            out.append(({}, "行にならない(" + why + ")"))
        else:
            out.append((row_fields(r), "行になる"))
    return out


def current_regions(page: Page) -> List[dict]:
    """いま使われる切り分け。利用者が直していれば直した方、なければ自動。"""
    if page.cells is not None:
        return [dict(c) for c in page.cells]
    return auto_regions(page)


def lines_in(page: Page, box) -> List[Line]:
    ls = [l for l in _merge_lines(page)
          if box[0] <= (l.x0 + l.x1) / 2 < box[2] and box[1] <= (l.y0 + l.y1) / 2 < box[3]]
    return sorted(ls, key=lambda l: (l.y0, l.x0))


def region_text(page: Page, box) -> Tuple[str, float]:
    """範囲の中の読み取り結果(1本の文字列)と、いちばん低い確度。"""
    ls = lines_in(page, box)
    if not ls:
        return "", 0.0
    return " ".join(norm(l.text) for l in ls), min(l.conf for l in ls)


def rotate_reset(page: Page, degrees_cw: int) -> None:
    """ページ画像を回す。向きが変わるので、文字の読み取り結果と切り分けは破棄する(読み直しは手動)。"""
    rotate_page(page, degrees_cw)
    page.lines, page.lines_koten, page.cells = [], [], None


def set_region_text(page: Page, box, text: str) -> None:
    """範囲の読み取り結果を、人が直した文字にする(範囲の中の行を1行に置き換える。確度は高)。"""
    x0, y0, x1, y1 = [int(v) for v in box]

    def inside(l: Line) -> bool:
        return x0 <= (l.x0 + l.x1) / 2 < x1 and y0 <= (l.y0 + l.y1) / 2 < y1
    page.lines = [l for l in page.lines if not inside(l)]
    page.lines_koten = [l for l in page.lines_koten if not inside(l)]
    text = (text or "").strip()
    if text:
        page.lines.append(Line(text, 1.0, x0, y0, x1, y1))


def attr_texts(page: Page, kind: str) -> List[str]:
    """原因(属性)を kind(所在・地番)に指定した範囲の、読み取り結果の文字。"""
    out = []
    for c in page.cells or []:
        if c.get("kind") == kind:
            t, _ = region_text(page, c["box"])
            if t:
                out.append(t)
    return out


def apply_page_attrs(pages: List[Page]) -> None:
    """範囲に「地番」と指定されていれば、その文字をページの地番にする(人の指定なので推測の印は外す)。"""
    for p in pages:
        for t in attr_texts(p, "地番"):
            t = norm_hyphen(kan_text_to_arabic(t)).replace("番", "-").replace("の", "-")
            r = find_parcels(t)
            num = r[0][0] if r else (__import__("re").search(r"\d+(?:-\d+){0,2}", t) or [None])[0]
            if num:
                p.parcel, p.parcel_guess = num.strip("-"), False
                break


def _engines(s: Settings):
    lite, koten = Engine(LITE, s), Engine(KOTEN, s)
    if not lite.available():
        raise EngineMissing("OCRエンジン(NDLOCR-Lite)が未導入です。setup_windows.bat を実行してください。")
    return lite, koten


def _drop_cache(cache: Path, stem: str):
    for key in (LITE, KOTEN):
        for ext in (".json", ".key"):
            try:
                (cache / key / (stem + ext)).unlink()
            except OSError:
                pass


def reread_page(s: Settings, page: Page, work: Path, log: Optional[Callable[[str], None]] = None) -> None:
    """ページ全体を読み直す(切り分けは変えない)。"""
    lite, koten = _engines(s)
    cache = Path(work) / "cache"
    im = Path(page.image)
    _drop_cache(cache, im.stem)
    old_type, old_excl = page.doc_type, page.excluded
    page.lines = lite.run([im], cache / "lite", log).get(im.stem, [])
    classify_page(page)
    if koten.available() and page.doc_type != DOC_GENBO and not page.excluded:
        page.lines_koten = koten.run([im], cache / "koten", log).get(im.stem, [])
        classify_page(page)
    if page.doc_type == DOC_OTHER and old_type != DOC_OTHER:     # 読み直しで種類が分からなくなったら、元の判定を保つ
        page.doc_type = old_type
    page.excluded = old_excl


def reread_region(s: Settings, page: Page, box, work: Path,
                  log: Optional[Callable[[str], None]] = None) -> int:
    """範囲だけを切り出して読み直し、その範囲の読み取り結果を差し替える。戻り値: 読み取った行数"""
    lite, koten = _engines(s)
    x0, y0, x1, y1 = [int(v) for v in box]
    d = Path(work) / "review"
    d.mkdir(parents=True, exist_ok=True)
    crop = d / f"{page.pid}_{x0}_{y0}_{x1}_{y1}.png"
    Image.open(page.image).convert("RGB").crop((x0, y0, x1, y1)).save(crop)
    cache = Path(work) / "review_cache"

    def shift(ls: List[Line]) -> List[Line]:
        return [Line(l.text, l.conf, l.x0 + x0, l.y0 + y0, l.x1 + x0, l.y1 + y0, l.vertical) for l in ls]

    def inside(l: Line) -> bool:
        return x0 <= (l.x0 + l.x1) / 2 < x1 and y0 <= (l.y0 + l.y1) / 2 < y1

    _drop_cache(cache, crop.stem)
    new = shift(lite.run([crop], cache / "lite", log).get(crop.stem, []))
    page.lines = [l for l in page.lines if not inside(l)] + new
    n = len(new)
    if koten.available() and page.doc_type != DOC_GENBO:
        nk = shift(koten.run([crop], cache / "koten", log).get(crop.stem, []))
        page.lines_koten = [l for l in page.lines_koten if not inside(l)] + nk
        n = max(n, len(nk))
    return n
