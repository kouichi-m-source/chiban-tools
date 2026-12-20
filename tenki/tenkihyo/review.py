# -*- coding: utf-8 -*-
"""OCR確認画面の下請け: ページの向きの修正、切り分け(範囲)の取得、ページ・範囲ごとの読み直し。"""
import re
import unicodedata
from pathlib import Path
from typing import Callable, List, Optional, Tuple

from PIL import Image

from .classify import classify_page
from .config import Settings
from .ingest import rotate_page
from .model import is_attr_kind, is_nonrow_kind, kind_parts, DOC_DAICHO, DOC_GENBO, DOC_OTHER, Line, Page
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


def _head_kind(text: str) -> str:
    """ページ上部の見出しの文字から、所在か地番かを仮に判定する(違えば利用者が原因セルで直す)。どちらでもなければ対象外。"""
    t = norm(text)
    if re.search(r"[甲乙丙丁戊]区|表題部|登記簿|全部事項|土地台帳", t) and not re.search(r"[都道府県市町村郡]|丁目|大字", t):
        return "対象外"
    has_addr = bool(re.search(r"[都道府県市町村郡]|丁目|大字|\S区", t))
    has_no = bool(re.search(r"\d+\s*番|\d+\s*-\s*\d+|地番", t))
    if has_addr:
        return "所在+地番" if _tail_parcel(text) else "所在"          # 所在と地番が同じ行にあるとき
    if has_no:
        return "地番"
    return "対象外"


def _header_regions(page: Page, regions: List[dict]) -> List[dict]:
    """最初の枠より上にあって、どの枠にも入っていない文字(所在・地番がある見出し部分)を、範囲にして返す。
    欄外の文字のうち、見出し部分だけを対象にする(所在・地番はここにあるため)。"""
    if not regions:
        return []
    top = min(r["box"][1] for r in regions)
    inside = lambda l: any(b[0] <= (l.x0 + l.x1) / 2 < b[2] and b[1] <= (l.y0 + l.y1) / 2 < b[3]
                           for b in (r["box"] for r in regions))
    ls = sorted([l for l in _merge_lines(page) if l.y1 <= top + 5 and not inside(l)], key=lambda l: (l.y0, l.x0))
    out, cur = [], []
    for l in ls:                                   # 縦に近い行を1つの塊にする
        if cur and l.y0 > max(x.y0 + 0.5 * (x.y1 - x.y0) for x in cur):       # 同じ高さに並ぶ文字だけを1つの範囲にする
            out.append(cur)
            cur = []
        cur.append(l)
    if cur:
        out.append(cur)
    res = []
    for g in out:
        box = [max(0, int(min(l.x0 for l in g)) - 10), max(0, int(min(l.y0 for l in g)) - 8),
               int(max(l.x1 for l in g)) + 10, min(int(max(l.y1 for l in g)) + 8, int(top))]
        if box[3] > box[1] and box[2] > box[0]:
            res.append({"box": box, "kind": _head_kind(" ".join(l.text for l in g))})
    return res


def auto_regions(page: Page) -> List[dict]:
    """自動で見つけた切り分け [{"box": [x0,y0,x1,y1], "kind": ""}](読む順)。
    転記表の行を作るときと同じ切り分け(parse_old.page_units)なので、転記表編集の画面の四角と一致する。"""
    if page.doc_type == DOC_GENBO:
        regs = [{"box": [int(v) for v in r.box], "kind": ""} for r in _cert_rows(page)]
    else:
        lines = sorted(_merge_lines(page), key=lambda l: (l.y0, l.x0))
        try:
            units = page_units(page, lines)
        except Exception:
            units = []
        regs = [{"box": [int(v) for v in u[1]], "kind": u[5]} for u in units]        # 文字のない枠は「対象外」
    try:
        return _header_regions(page, regs) + regs          # 見出し部分(所在・地番の候補)を先頭に出す
    except Exception:
        return regs


def _region_previews_base(page: Page, regions: List[dict]):
    """範囲ごとに [(転記表の欄の値 {欄名: 文字}, 扱い)] を返す。所在・地番・対象外は欄を持たない。
    扱いは「行になる」「行にならない(理由)」「所在」「地番」「対象外」。"""
    if page.doc_type == DOC_GENBO and page.cells is None:       # 自動のまま: 転記表の行の範囲と、その行の欄の値
        by_box = {tuple(int(v) for v in r.box): r for r in _cert_rows(page)}
        out = []
        for rg in regions:
            if is_nonrow_kind(rg.get("kind")):
                out.append(({}, rg["kind"]))
                continue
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
        if is_nonrow_kind(fk):
            out.append(({}, "文字なし(対象外)" if fk == "対象外" and not lines_in(page, rg["box"]) else fk))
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


def _parcel_nums(text: str) -> List[str]:
    """文字の中の地番(複数あれば全部)。「123番4」「123-4」など。"""
    t = norm_hyphen(kan_text_to_arabic(text)).replace("番", "-").replace("の", "-")
    r = [p.strip("-") for p, _ in find_parcels(t)]
    if not r:
        m = re.search(r"\d+(?:-\d+){0,2}", t)
        r = [m[0].strip("-")] if m else []
    return list(dict.fromkeys(x for x in r if x))


def _addr_key(text: str) -> str:
    t = unicodedata.normalize("NFKC", text or "")
    t = re.sub(r"全部事項証明書|\(土地\)|\s+", "", t)
    t = re.sub(r"\d+(?:-\d+){0,2}$", "", t)                  # 末尾の地番は所在ではない
    return re.sub(r"\d+番\d*$", "", t)


def _tail_parcel(text: str) -> List[str]:
    """所在の行の末尾にくっついている地番(例「…町1丁目123-4」の123-4)。"""
    t = re.sub(r"全部事項証明書|\(土地\)|\s+", "", unicodedata.normalize("NFKC", text or ""))
    m = re.search(r"(\d+(?:-\d+){1,2}|\d+番\d*)$", t)
    return _parcel_nums(m[0]) if m and re.search(r"[町村丁目字区市]", t[:m.start()]) else []


def attr_candidates(page: Page, regions: Optional[List[dict]] = None):
    """所在・地番に指定された(自動で仮に決めたものを含む)範囲から、所在と地番の候補を集める。
    戻り値: (所在 [(範囲の番号, 所在の文字)], 地番 [(範囲の番号, 地番)])。対象外の範囲は含めない。"""
    regs = regions if regions is not None else current_regions(page)
    addrs, parcels = [], []
    for i, rg in enumerate(regs):
        ks = kind_parts(rg.get("kind"))
        if not is_attr_kind(rg.get("kind")):
            continue
        t, _ = region_text(page, rg["box"])
        if not t:
            continue
        if "所在" in ks and _addr_key(t):
            addrs.append((i, _addr_key(t)))
        if "地番" in ks:
            ns = (_tail_parcel(t) if "所在" in ks else []) or _parcel_nums(t)     # 所在と同じ行なら、行末の地番
            parcels += [(i, n) for n in ns]
    return addrs, parcels


def attr_conflicts(page: Page, regions: List[dict]) -> dict:
    """所在・地番が、違うものが複数読めたときの {範囲の番号: 理由}。同じなら空。
    人が、いらないものを「対象外」にして1つにする。"""
    addrs, parcels = attr_candidates(page, regions)
    out = {}
    keys = [k for _, k in addrs]
    same = all(a.endswith(b) or b.endswith(a) for a in keys for b in keys)        # 県名の有無だけの違いは同じとみなす
    if len(keys) > 1 and not same:
        for i, _ in addrs:
            out[i] = "要確認: 所在が違うものが複数あります(いらないほうを「対象外」に)"
    if len({n for _, n in parcels}) > 1:
        for i in dict.fromkeys(i for i, _ in parcels):
            out[i] = (out[i] + " / " if i in out else "") + "要確認: 地番が複数あります(最新だけ残し、ほかは「対象外」に)"
    return out


def region_previews(page: Page, regions: List[dict]):
    """範囲ごとの [(転記表の欄の値, 扱い)]。所在・地番が複数あって違うときは、扱いに「要確認」を出す。"""
    out = _region_previews_base(page, regions)
    try:
        for i, why in attr_conflicts(page, regions).items():
            if i < len(out):
                out[i] = (out[i][0], why)
    except Exception:
        pass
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
        if kind in kind_parts(c.get("kind")):
            t, _ = region_text(page, c["box"])
            if t:
                out.append(t)
    return out


def apply_page_attrs(pages: List[Page]) -> None:
    """所在・地番の範囲から読んだ地番を、ページの地番にする。同じものだけなら採用し、違う複数があるときは決めない
    (人が「対象外」で1つにするまで、いまの地番のまま)。人の指定なので推測の印は外す。"""
    for p in pages:
        if not p.cells:
            continue
        _, parcels = attr_candidates(p, [dict(c) for c in p.cells])
        nums = list(dict.fromkeys(n for _, n in parcels))
        if len(nums) == 1:
            p.parcel, p.parcel_guess = nums[0], False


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
