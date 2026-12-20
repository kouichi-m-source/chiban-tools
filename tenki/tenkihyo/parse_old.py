# -*- coding: utf-8 -*-
"""旧登記簿・土地台帳のキーワード読み取り。活字・ゴム印・タイプ部分だけを拾い、確度は「低」にして
画像と照合させる。崩し字の手書きは読めないので、行にならない領域は AI相談セットの対象にする。"""
import re
from typing import List

from .consistency import SEP
from . import layout
from .dictionary import CHIMOKU
from .model import DATE_FIELDS, DOC_DAICHO, Line, Page, Parcel, Row, adopt_date, is_nonrow_kind
from .textutil import clean_name, find_parcels, to_new_chars
from .wareki import find_dates, norm

CH_RE = "|".join(sorted(CHIMOKU, key=len, reverse=True))
STRICT_CO = re.compile(r"(株式会社|有限会社|合名会社|合資会社|組合|銀行|公社|公団|協会|法人|商事|工業|産業|興業|運輸|建設|鉱業)")
CO_RE = re.compile(r"(会社|組合|銀行|公社|公団|協会|市|県|府|省|庁|株式|有限)")


def want(fk: str, kind: str, auto_cond) -> bool:
    """利用者が原因を指定した範囲(fk)ならその指定どおり、指定がなければ中身からの自動判定。"""
    return (kind in fk.split("+")) if fk else bool(auto_cond)        # 指定は「分筆+地目変更」のように複数も可


def _merge_lines(page: Page) -> List[Line]:
    """Lite と古典籍の結果を、重なりが大きければ信頼度の高い方だけにまとめる。"""
    out: List[Line] = []
    for l in sorted(page.lines + page.lines_koten, key=lambda l: -l.conf):
        if l.conf < 0.35 or not l.text.strip():
            continue
        dup = False
        for o in out:
            ix = max(0, min(o.x1, l.x1) - max(o.x0, l.x0))
            iy = max(0, min(o.y1, l.y1) - max(o.y0, l.y0))
            a = max(1, (l.x1 - l.x0) * (l.y1 - l.y0))
            if ix * iy / a > 0.5:
                dup = True
                break
        if not dup:
            out.append(l)
    return out


def rule_ys(image_path: str):
    """画像から横罫線のy位置を探す。[y, ...](見つからなければ空)"""
    try:
        import cv2
        import numpy as np
    except Exception:
        return []
    g = cv2.imread(image_path, cv2.IMREAD_GRAYSCALE)
    if g is None:
        return []
    H, W = g.shape
    sc = 1500.0 / max(H, W) if max(H, W) > 1500 else 1.0
    if sc < 1:
        g = cv2.resize(g, (int(W * sc), int(H * sc)), interpolation=cv2.INTER_AREA)
    h, w = g.shape
    bw = cv2.adaptiveThreshold(g, 255, cv2.ADAPTIVE_THRESH_MEAN_C, cv2.THRESH_BINARY_INV, 31, 12)
    k = cv2.getStructuringElement(cv2.MORPH_RECT, (max(15, w // 14), 1))
    hz = cv2.morphologyEx(bw, cv2.MORPH_OPEN, k)
    prof = (hz > 0).sum(axis=1)
    ys, run = [], []
    for y in range(h):
        if prof[y] >= w * 0.18:
            run.append(y)
        elif run:
            ys.append(sum(run) / len(run))
            run = []
    if run:
        ys.append(sum(run) / len(run))
    merged = []
    for y in ys:
        if merged and y - merged[-1] < 14 * max(sc, 0.5):
            merged[-1] = (merged[-1] + y) / 2
        else:
            merged.append(y)
    return [y / sc for y in merged]


def _bands(page: Page, lines: List[Line]):
    """1記載ごとの縦の範囲 [(y0,y1)]。罫線で区切り、見つからなければ行の間隔で区切る。"""
    if not lines:
        return []
    H = max(l.y1 for l in lines)
    ys = [y for y in rule_ys(page.image)]
    cuts = [-1] + ys + [10 ** 6]
    bands = [(cuts[i], cuts[i + 1]) for i in range(len(cuts) - 1) if cuts[i + 1] - cuts[i] > 25]
    used = [b for b in bands if any(b[0] <= (l.y0 + l.y1) / 2 < b[1] for l in lines)]
    if len(ys) >= 3 and len(used) >= 2:
        return used
    # 罫線が検出できないページ: 縦に大きく空いた所で区切る
    ls = sorted(lines, key=lambda l: l.y0)
    gap = max(60, 2.5 * sorted(l.y1 - l.y0 for l in ls)[len(ls) // 2])
    out, cur = [], [ls[0]]
    for l in ls[1:]:
        if l.y0 - max(c.y1 for c in cur) > gap:
            out.append((min(c.y0 for c in cur) - 1, max(c.y1 for c in cur) + 1))
            cur = []
        cur.append(l)
    out.append((min(c.y0 for c in cur) - 1, max(c.y1 for c in cur) + 1))
    return out


def _pick_dates(blines: List[Line], prefer: str = ""):
    """範囲内の日付を、受付日・原因日・登記日に振り分ける。戻り値 ((登記日, 原因日, 受付日), 振り分けられなかった日付の説明)
    日付のあとに「受付」があれば受付日、「登記」があれば登記日、前に「原因」があれば原因日。
    どれとも分からない日付は、原因日が空ならその日付を原因日にする(旧登記簿・台帳の日付は多くが原因の日付のため)。"""
    found = []          # (code, 種類)
    for l in blines:
        t = norm(l.text)
        for code, span, *_ in find_dates(l.text):
            tail = t[span[1]:span[1] + 6] if span[1] <= len(t) else ""
            head = t[max(0, span[0] - 6):span[0]]
            if "受付" in tail:
                kind = "受付"
            elif "登記" in tail[:3] and "受付" not in head:
                kind = "登記"
            elif "原因" in head or "原因" in t[:4]:
                kind = "原因"
            else:
                kind = "他"
            found.append((code, kind))
    if not found:
        return ("", "", ""), ""
    toki = next((c for c, k in found if k == "登記"), "")
    gen = next((c for c, k in found if k == "原因"), "")
    uke = next((c for c, k in found if k == "受付"), "")
    if not gen:
        gen = next((c for c, k in found if k == "他"), "")
    used = {toki, gen, uke}
    others = [f"{k} {c}" for c, k in found if c not in used]
    return (toki, gen, uke), "；".join(dict.fromkeys(others))


SEC_HYO, SEC_KOU, SEC_OTSU = "表題部", "甲区", "乙区"


def _half_section(lines: List[Line], hx: tuple, y_top: int, y_lim: int, fallback: str) -> str:
    """見開きの片側の見出しから、表題部/甲区/乙区を判定する。「部題表」(右から読む)・「甲」「乙」が目印。"""
    head = [norm(l.text) for l in lines if hx[0] <= (l.x0 + l.x1) / 2 <= hx[1] and y_top - 5 <= l.y0 <= y_lim]
    j = "".join(head)
    if re.search(r"部題表|表題部|題表|部題", j):
        return SEC_HYO
    if any(t.strip("()（） ") in ("甲", "甲区", "甲部") for t in head):
        return SEC_KOU
    if any(t.strip("()（） ") in ("乙", "乙区", "乙部") for t in head):
        return SEC_OTSU
    return fallback


SEC_OTHER = "他"          # 乙・丙・丁・戊区など、所有権以外の権利部(転記しない)

_HEAD_KEYS = (
    (SEC_HYO, re.compile(r"部題表|表題部|題表|部題")),
    (SEC_KOU, re.compile(r"^[(（]?甲[)）]?区?$|甲区|甲部|権有所|所有権|有所")),
    (SEC_OTHER, re.compile(r"^[(（]?[乙丙丁戊][)）]?[区部]?$|乙区|丙区|丁区|戊区|地上|永小作|役地|先取|質権|抵当|賃借")),
)


def _heading_kind(text: str) -> str:
    t = norm(text).replace(" ", "")
    for sct, rx in _HEAD_KEYS:
        if rx.search(t):
            return sct
    return ""


def _block_section(heads, x0: int, x1: int, fallback: str) -> str:
    """マスの上の見出し(表題部・甲・乙・丙・丁…)から、そのマスの区分を決める。heads: [(区分, 左, 右)]"""
    best, bo = "", 0
    for sct, hx0, hx1 in heads:
        ov = min(x1, hx1) - max(x0, hx0)
        if ov > bo and ov >= 0.3 * min(x1 - x0, hx1 - hx0):
            best, bo = sct, ov
    return best or fallback


# 見出しの文字が読めない時の手がかり: 区ごとに出てくる言葉(崩し字のOCRでも拾えるものだけ)
_WORDS = {
    SEC_HYO: re.compile(r"番地|分割|合併|合筆|分筆|地番|宅地|山林|畑|原野|雑種|反別|畝|坪|地目|地積|字|郡|村|町名|表示|変更|地目|数枚"),
    SEC_KOU: re.compile(r"所有|取得|移転|買収|売買|相続|譲渡|贈与|保存|商号|名称|名稱|株式|會社|会社|権利保全|交換"),
    SEC_OTHER: re.compile(r"地代|存続|期間|利息|債|貸|抵当|質|賃借|地上|永小作|据置|返済|弁済|元金|支払|担保|賃料"),
}


def _score_section(lines: List[Line], x0: int, x1: int, y0: int, y1: int) -> str:
    txt = to_new_chars("".join(norm(l.text) for l in lines if x0 <= (l.x0 + l.x1) / 2 < x1
                               and y0 <= (l.y0 + l.y1) / 2 < y1 and l.conf >= 0.45))
    sc = {k: len(rx.findall(txt)) for k, rx in _WORDS.items()}
    ranked = sorted(sc.items(), key=lambda kv: -kv[1])
    if ranked[0][1] >= 2 and ranked[0][1] - ranked[1][1] >= 2:
        return ranked[0][0]
    return ""


def _equalize_columns(out: list) -> None:
    """縦長の列で作る様式(旧登記簿の表題部など)で、上の枠が空欄のため下の部分だけが見つかった列を、
    同じ半分(見開きの左右)の中の全高の列と同じ高さにそろえる(横の位置と幅はそのまま)。
    out の各要素 [box, 区分, 番号, 領域, 黒の割合, 半分]。全高の列が3つ未満(行で作る様式)なら何もしない。"""
    by_half = {}
    for o in out:
        by_half.setdefault(o[5], []).append(o)
    for cells in by_half.values():
        top = min(o[0][1] for o in cells)
        bot = max(o[0][3] for o in cells)
        span = max(1, bot - top)
        full = [o for o in cells if (o[0][3] - o[0][1]) >= 0.9 * span]
        if len(full) < 3:
            continue
        fw = sorted(o[0][2] - o[0][0] for o in full)[len(full) // 2]        # 全高の列の幅(中央値)
        for o in cells:
            x0, y0, x1, y1 = o[0]
            if (y1 - y0) >= 0.9 * span or not (0.6 * fw <= x1 - x0 <= 1.6 * fw):
                continue
            if any(q is not o and min(q[0][2], x1) - max(q[0][0], x0) > 0.5 * (x1 - x0) for q in cells):
                continue                                         # 同じ列に別の枠が重なっている(段に分かれた列)
            cx = (x0 + x1) / 2
            ref = [q for q in full if 0.6 * fw <= q[0][2] - q[0][0] <= 1.6 * fw]
            right = [q for q in ref if (q[0][0] + q[0][2]) / 2 > cx]
            q = (min(right, key=lambda q: (q[0][0] + q[0][2]) / 2 - cx) if right
                 else min(ref, key=lambda q: cx - (q[0][0] + q[0][2]) / 2) if ref else None)
            if q is not None:
                o[0] = (x0, q[0][1], x1, q[0][3])


def page_cells(pg: Page, lines: List[Line]):
    """旧登記簿・台帳のマス一覧 [(box, 区分, 読む順の番号, 領域, 黒の割合)]。見つからなければ空(従来の帯に戻る)。
    区分: 表題部/甲区/他(乙・丙・丁・戊など)/""(不明)。領域: 台帳の「地目地積」「所有権」。
      ・罫線の外(欄外)は含めない
      ・見開きは半ページずつ、右→左の順。区分は見出し(部題表・甲・乙…)、読めなければ中身の言葉で判定する
        (1ページを4つに分けた様式は、背の高い縦罫線でブロックに分けて判定する)
      ・台帳は、上段(地目・地積)と下段(権利者)を別々に右→左へ読む。右端の所在・見出しの欄は除く"""
    geo = layout._analyze(pg.image)
    if not geo.ok:
        return []
    halves = layout.half_ranges(pg.image, geo)
    inv = 1.0 / geo.sc
    y_top = int(geo.top * inv)
    y_bot = int(geo.bot * inv)
    y_lim = int((geo.top + 0.22 * (geo.bot - geo.top)) * inv)
    fb = pg.section if pg.section in (SEC_HYO, SEC_KOU, SEC_OTSU) else ""
    dai = pg.doc_type == DOC_DAICHO
    secs = [_half_section(lines, hx, y_top, y_lim, "") for hx in halves]
    heads = []
    for l in lines:
        if y_top - 10 <= l.y0 <= y_lim:
            k = _heading_kind(l.text)
            if k:
                heads.append((k, l.x0, l.x1))
    # ブロック(半ページ、または背の高い縦罫線で区切られた範囲)ごとの区分
    blocks = []         # (x0, x1, 区分)
    br = layout.block_ranges(geo)
    per_half = {}
    for bx0, bx1, hi in br:
        per_half[hi] = per_half.get(hi, 0) + 1
    for bx0, bx1, hi in br:
        bx0, bx1 = int(bx0 * inv), int(bx1 * inv)
        sct = _block_section(heads, bx0, bx1, "")
        if not sct and per_half.get(hi) == 1:
            sct = secs[hi] if hi < len(secs) else ""
        if not sct and not dai:
            sct = _score_section(lines, bx0, bx1, y_top, y_bot)
        if not sct:
            sct = fb if len(halves) == 1 and not dai else ""
        blocks.append((bx0, bx1, "他" if sct == SEC_OTSU else sct))
    cells = layout.find_cells(pg.image, geo=geo)
    out = []
    n_by = {}
    for c in cells:
        x0, y0, x1, y1 = c.box
        cx = (x0 + x1) / 2
        sct = next((b[2] for b in blocks if b[0] <= cx < b[1]), "")
        parts = [(c.box, "")]
        if dai and (y1 - y0) > 200:         # 台帳の縦長の列: 上が地目・地積、下が所有権(全体の約6割の位置で分ける)
            ym = int(y0 + 0.58 * (y1 - y0))
            parts = [((x0, y0, x1, ym), "地目地積"), ((x0, ym, x1, y1), "所有権")]
        for box, reg in parts:
            out.append([box, sct, 0, reg, c.ink, c.half])
    if not dai:
        _equalize_columns(out)
    if dai and out:
        # 台帳の右端の列は所在・欄の名前(「名称」「年月日・事故・所有」など)の欄: 読み取りの対象にしない
        for reg in ("地目地積", "所有権"):
            col = [o for o in out if o[3] == reg and o[5] == 0]
            if len(col) >= 4:
                out.remove(max(col, key=lambda o: o[0][2]))
    res = []
    for o in out:
        n_by[o[1]] = n_by.get(o[1], 0) + 1
        res.append((o[0], o[1], n_by[o[1]], o[3], o[4]))
    return res


def page_units(pg: Page, lines: List[Line]):
    """転記表の行を作る単位(切り分け) [(行の集まり, 範囲, 区分, 読む順, 領域, 原因の指定, 利用者が直した欄の値)]。
    OCR読み取り結果確認の画面も同じものを使うので、2つの画面で四角が一致する。"""
    units = []          # (行の集まり, 範囲, 区分, 順位, 領域, 原因の指定)
    seq = {}
    if pg.cells is not None:                # 利用者が切り分けを直したページ: その範囲をそのまま使う
        for i, c in enumerate(pg.cells, 1):
            box = tuple(int(v) for v in c["box"])
            bl = [l for l in lines if box[0] <= (l.x0 + l.x1) / 2 < box[2] and box[1] <= (l.y0 + l.y1) / 2 < box[3]]
            if bl:
                units.append((bl, box, "", i, "", c.get("kind", ""), c.get("vals") or {}))
    else:
        try:
            cells = page_cells(pg, lines)
        except Exception:
            cells = []
        blank = []
        for box, sct, n, reg, ink in cells:
            bl = [l for l in lines if box[0] <= (l.x0 + l.x1) / 2 < box[2] and box[1] <= (l.y0 + l.y1) / 2 < box[3]]
            if bl:
                seq[sct] = seq.get(sct, 0) + 1               # 文字のあるマスだけ数える(読む順)
                units.append((bl, tuple(box), sct, seq[sct], reg, "", {}))
            elif sct not in (SEC_OTSU, SEC_OTHER):
                blank.append(([], tuple(box), sct, 0, reg, "対象外", {}))     # 文字のない枠も範囲に出す(対象外)
        if len(units) < 3:                      # マスが見つからない・少なすぎる: 従来どおり横罫線の帯で区切る
            units = []
            for (y0, y1) in _bands(pg, lines):
                bl = [l for l in lines if y0 <= (l.y0 + l.y1) / 2 < y1]
                if bl:
                    box = (min(l.x0 for l in bl) - 60, max(y0, min(l.y0 for l in bl) - 30),
                           max(l.x1 for l in bl) + 60, min(y1 if y1 < 10 ** 6 else 10 ** 9, max(l.y1 for l in bl) + 30))
                    units.append((bl, box, "", 0, "", "", {}))
        else:
            units += blank
    return units


ADOPTED = "変更年月日"                          # 3つの日付から自動で決まる(表示だけ。直接は直さない)
FIELD_COLS = tuple((k, n) for n, k in DATE_FIELDS) + (("merge", "合筆"), ("split", "分筆"), ("chimoku", "地目変更"),
              ("kanchi", "換地処分"), ("owner", "所有権移転"), ("hyoji", "表示変更"))
FIELD_NAMES = [n for _, n in FIELD_COLS]


def row_fields(r) -> dict:
    """行(Row)を、転記表の欄の名前ごとの文字にする。分筆は地番の読みから「○から分筆」「○に分筆」の形で見せる。"""
    if r is None:
        return {}
    out = {ADOPTED: r.date}
    for k, n in FIELD_COLS:
        v = getattr(r, k, "") or ""
        if k == "split" and not v:
            if r.meta.get("split_from"):
                v = f"{r.meta['split_from']}から分筆"
            elif r.meta.get("split_targets"):
                v = SEP.join(r.meta["split_targets"]) + "に分筆"
        out[n] = v
    return {n: v for n, v in out.items() if v}


def apply_vals(pg: Page, r, vals: dict, box, order_no, fk, bl):
    """利用者が表の中で直した欄の値で、行を上書きする。読み取れず行にならなかった範囲も、値があれば行にする。"""
    if r is None:
        r = Row(conf="低")
        r.source = f"{pg.doc_type} {pg.pid}"
        r.page = pg.pid
        r.box = tuple(int(v) for v in box)
        if order_no:
            r.meta["order"] = str(order_no)
        if fk:
            r.meta["region_kind"] = fk
    for k, n in FIELD_COLS:
        if n in vals:
            setattr(r, k, vals[n].strip())
            if k.startswith("date_"):
                adopt_date(r)
            if k == "split":
                r.meta.pop("split_from", None)
                r.meta.pop("split_targets", None)
            if k == "merge":
                r.meta.pop("merge_in", None)
    if vals.get(ADOPTED) and not any(vals.get(n) for _, n in DATE_FIELDS):    # 以前の保存ファイルの「変更年月日」の直し
        r.date = vals[ADOPTED].strip()
    r.meta.pop("skip", None)
    r.flags = [f for f in r.flags if "読み取れない" not in f and "読み取り" not in f]
    r.flags.append("表の中で直した値")
    return r


def unit_row(pg: Page, bl, box, sct, order_no, reg, fk, is_dai):
    """1つの切り分けから転記表の行を作る。行にならなければ None。"""
    t = to_new_chars("".join(norm(l.text) for l in bl))
    r = None
    prefer = "genin"
    if is_nonrow_kind(fk):
        return None                        # 転記しない範囲、またはページの所在・地番(行にはしない)
    if sct in (SEC_OTSU, SEC_OTHER):
        return None                        # 乙・丙・丁・戊区(所有権以外)は転記しない
    if "法務省令" in t and "移記" in t:        # 様式変更に伴う移記の記載は転記しない
        return None
    r = Row(conf="低")                      # 当てはまる原因は全部拾う(1つの記載で複数の原因が同時にあるため、1行に複数の欄を入れる)
    hit = False
    if want(fk, "分筆", "分筆" in t):
        hit = True
        head = t.split("分筆")[0]
        ps = [p for p, _ in find_parcels(head)]
        if "から分筆" in t and ps:
            r.meta["split_from"] = ps[0]
        elif ps:
            r.meta["split_targets"] = ps
        else:
            r.flags.append("分筆の地番を読み取れない")
    if want(fk, "合筆", "合筆" in t):
        hit = True
        ps = [p for p, _ in find_parcels(t.split("合筆")[0])]
        r.merge = (SEP.join(ps) + "を") if ps else ""
        r.meta["merge_in"] = ps
        if not ps:
            r.flags.append("合筆の地番を読み取れない")
    if want(fk, "換地処分", "換地" in t):
        hit = True
        r.kanchi = t[:40]
    if want(fk, "地目変更", "地目" in t and re.search(CH_RE, t)):
        hit = True
        m = re.findall(CH_RE, t.split("地目")[-1]) or re.findall(CH_RE, t)
        r.chimoku = m[-1] if m else ""
        if not m:
            r.flags.append("地目を読み取れない")
    if want(fk, "所有権移転",
            (re.search(r"所有権(移転|保存)|所有者|買収|売買|相続", t)
             or (sct == SEC_KOU and any(STRICT_CO.search(norm(l.text)) for l in bl)))
            and (not is_dai or sct == SEC_KOU or reg == "所有権")):
        hit = True
        prefer = "uketsuke"
        nm = ""
        for rx in (STRICT_CO, CO_RE):          # まず会社名・団体名らしい行、なければ広く
            for l in bl:
                if rx.search(l.text) and len(norm(l.text)) >= 4 and not re.search(r"所有権|原因|受付", l.text):
                    nm = clean_name(re.sub(r"^所有者", "", norm(l.text)))
                    break
            if nm:
                break
        r.owner = nm
        if not nm:
            r.flags.append("所有者名を読み取れない(手書きの可能性)")
    if fk and "表示変更" in fk.split("+"):
        hit = True
        r.hyoji = t[:40]
    if not hit and not fk and is_dai and (sct == SEC_KOU or reg in ("所有権", "")) and any(STRICT_CO.search(norm(l.text)) for l in bl):
        hit = True
        prefer = "uketsuke"
        r.owner = next(clean_name(norm(l.text))[:30] for l in bl if STRICT_CO.search(norm(l.text)))
        r.note = "台帳の所有者欄の候補"
    if not hit:
        r = None
    if r is None:
        return None
    (r.date_toki, r.date_gen, r.date_uke), others = _pick_dates(bl, prefer)
    adopt_date(r)
    if others:
        r.note = (r.note + " " if r.note else "") + "ほかの日付: " + others
    if not r.date:
        r.flags.append("日付を読み取れない")
    if fk:
        r.meta["region_kind"] = fk
    r.source = f"{pg.doc_type} {pg.pid}"
    r.page = pg.pid
    r.box = tuple(int(v) for v in box)
    if order_no:
        r.meta["order"] = str(order_no)         # 読む順(右上→左下)の通し番号。順位番号の代わりに内部で持つ
    r.flags.append("旧登記簿/台帳の自動読取(罫線で囲まれた1記載=1行)。画像と照合")
    if pg.note.startswith("地番の候補が複数"):
        r.flags.append(pg.note)
    elif pg.parcel_guess:
        r.flags.append("地番がページから読めず、前のページから推測")
    if min(l.conf for l in bl) < 0.5:
        r.flags.append("OCR信頼度が低い行を含む")
    if not (r.chimoku or r.split or r.merge or r.kanchi or r.owner or r.hyoji
            or r.meta.get("split_targets") or r.meta.get("split_from")):
        r.meta["skip"] = True          # 表の列に入る内容が読めていない: 転記表には出さず、AI相談の候補にする
        r.note = (r.note + " " if r.note else "") + "読み取れず(" + t[:30] + ")"
    return r


def parse_old_pages(pages: List[Page], number: str) -> List[Row]:
    """旧登記簿・土地台帳。罫線で囲まれた1記載につき1行(複数の日付があっても1行)。"""
    rows: List[Row] = []
    for pg in pages:
        if pg.excluded:
            continue
        lines = sorted(_merge_lines(pg), key=lambda l: (l.y0, l.x0))
        if not lines:
            continue
        is_dai = pg.doc_type == DOC_DAICHO
        for bl, box, sct, order_no, reg, fk, vals in page_units(pg, lines):
            r = unit_row(pg, bl, box, sct, order_no, reg, fk, is_dai)
            if vals and not is_nonrow_kind(fk):
                r = apply_vals(pg, r, vals, box, order_no, fk, bl)
            if r is not None:
                rows.append(r)
    return rows


def doubt_spots(pages: List[Page]):
    """機械で読めなかった領域(信頼度が低い行の塊・ほぼ文字が無い台帳ページ)を AI相談の候補として返す。
    戻り値: [(Page, box, 理由)]"""
    out = []
    for pg in pages:
        if pg.excluded:
            continue
        lines = [l for l in (pg.lines + pg.lines_koten)]
        good = [l for l in lines if l.conf >= 0.6]
        cells = []
        if pg.cells is not None:              # 利用者が直した切り分け
            cells = [(tuple(c["box"]), "", i, "", 1.0) for i, c in enumerate(pg.cells, 1)
                     if c.get("kind") != "対象外"]
        else:
            try:
                cells = [c for c in page_cells(pg, _merge_lines(pg)) if c[1] not in (SEC_OTSU, SEC_OTHER)]
            except Exception:
                cells = []
        if (pg.doc_type == DOC_DAICHO or len(good) < 8) and len(cells) >= 3:
            # マスごとに切り出す(手書きなどで機械が読めないマスだけ。文字の量=黒い部分の割合が少ないマスは除く)
            cnt = 0
            for box, sct, n, reg, ink in cells:
                if ink < 0.04 or cnt >= 60:
                    continue
                txt = "".join(norm(l.text) for l in lines if l.conf >= 0.6 and
                              box[0] <= (l.x0 + l.x1) / 2 < box[2] and box[1] <= (l.y0 + l.y1) / 2 < box[3])
                if len(txt) >= 12:
                    continue
                cnt += 1
                out.append((pg, tuple(box), "マスごとの切り出し(手書き・崩し字で機械が読めない)"
                            + (f"：{reg}" if reg else "") + (f"({sct})" if sct else "")))
            if cnt:
                continue
        if pg.doc_type == DOC_DAICHO or len(good) < 8:
            out.append((pg, None, "ページ全体(手書き・崩し字で機械が読めない)"))
            continue
        bad = sorted([l for l in lines if l.conf < 0.5 and len(l.text) >= 2], key=lambda l: l.y0)
        grp: List[List[Line]] = []
        for l in bad:
            if grp and l.y0 - grp[-1][-1].y1 < 60:
                grp[-1].append(l)
            else:
                grp.append([l])
        for g in grp:
            out.append((pg, (min(l.x0 for l in g) - 20, min(l.y0 for l in g) - 30,
                             max(l.x1 for l in g) + 20, max(l.y1 for l in g) + 30), "信頼度の低い行の塊"))
    return out
