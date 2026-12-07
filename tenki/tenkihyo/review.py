# -*- coding: utf-8 -*-
"""OCR確認画面の下請け: ページの向きの修正、切り分け(範囲)の取得、ページ・範囲ごとの読み直し。"""
from pathlib import Path
from typing import Callable, List, Optional, Tuple

from PIL import Image

from .classify import classify_page
from .config import Settings
from .ingest import rotate_page
from .model import DOC_GENBO, DOC_OTHER, Line, Page
from .ocr import KOTEN, LITE, Engine, EngineMissing
from .parse_old import SEC_OTHER, SEC_OTSU, _merge_lines, page_cells
from .wareki import norm


def uses_cells(page: Page) -> bool:
    """切り分けを使うのは旧登記簿・土地台帳。現行登記簿は表の罫線で自動的に読む。"""
    return page.doc_type != DOC_GENBO


def auto_regions(page: Page) -> List[dict]:
    """自動で見つけた切り分け [{"box": [x0,y0,x1,y1], "kind": ""}](読む順)。"""
    lines = sorted(_merge_lines(page), key=lambda l: (l.y0, l.x0))
    try:
        cells = page_cells(page, lines)
    except Exception:
        cells = []
    return [{"box": [int(v) for v in c[0]], "kind": ""} for c in cells if c[1] not in (SEC_OTSU, SEC_OTHER)]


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
