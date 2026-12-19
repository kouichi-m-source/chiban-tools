# -*- coding: utf-8 -*-
"""転記表Excelの出力。1地番=1シート・A〜G列。1行目に所在と地番、2〜3行目が見出し、4行目からデータ(雛形から複製して様式を保つ)。"""
import math
import unicodedata
from copy import copy
from pathlib import Path
from typing import Dict, Optional

import openpyxl
from openpyxl.styles import Alignment, Border, Font, PatternFill

from .config import APP_DIR, Settings
from .model import COL_KEYS, Parcel, date_memo

TEMPLATE = APP_DIR / "templates" / "転記表_様式.xlsx"
FILL = {"低": "F8CBAD", "中": "FFF2CC"}
STRIPE = "EFEFEF"                                   # 情報の入った行の、1行おきの薄いグレー
BAD = '[]:*?/\\'


DATA_ROW = 4                                        # データの開始行(1行目: 所在・地番、2〜3行目: 見出し)


def sheet_title(num: str, used) -> str:
    t = "".join("－" if c in BAD else c for c in (num or "地番不明"))[:31]
    base, i = t, 2
    while t in used:
        t = (base[:28] + f"_{i}")
        i += 1
    return t


def _width(s: str) -> int:
    return sum(2 if unicodedata.east_asian_width(c) in "FWA" else 1 for c in s)


def _fit_height(ws, r: int):
    """折り返しの行数に合わせ、元のシートと同じ 18.75pt 単位で高さを決める。"""
    lines = 1
    for c in range(1, 8):
        v = ws.cell(r, c).value
        if v:
            w = ws.column_dimensions[ws.cell(r, c).column_letter].width or 8.43
            lines = max(lines, math.ceil(_width(str(v)) / max(w * 1.0, 1)))
    if lines > 1:
        ws.row_dimensions[r].height = 18.75 * lines


def export(parcels: Dict[str, Parcel], out_path: str, settings: Settings, notes=None,
           addresses: Optional[Dict[str, str]] = None) -> str:
    """転記表Excelを新しいブックとして出力する(既存のブックへの追記はしない)。"""
    wb = openpyxl.load_workbook(TEMPLATE)
    tpl = wb["様式"]
    used = set(wb.sheetnames)
    memo = []
    for num, p in parcels.items():
        name = sheet_title(num, used)
        used.add(name)
        ws = wb.copy_worksheet(tpl)
        ws.title = name
        ws.freeze_panes = f"A{DATA_ROW}"
        addr = settings.address_prefix if addresses is None else addresses.get(num, "")
        ws["B1"] = addr                 # 1行目: 所在(1地番に1つ)と地番
        ws["D1"] = num
        wid = lambda col: ws.column_dimensions[col].width or 8.43
        n2 = max(math.ceil(_width(addr) / max(wid("B"), 1)), math.ceil(_width(num) / max(wid("D") + wid("E"), 1)), 1)
        if n2 > 1:
            ws.row_dimensions[1].height = 18.75 * n2
        last = ws.max_row
        r0 = DATA_ROW
        data_rows = [r for r in p.rows if not r.meta.get("skip")]
        for i, r in enumerate(data_rows):
            rr = r0 + i
            if rr > last:                       # 雛形の罫線範囲を超えたら、最終行の書式をコピー
                for c in range(1, 8):
                    ws.cell(rr, c)._style = copy(ws.cell(last, c)._style)
            if i % 2 == 0:                      # 情報の入った行は、1行おきに薄いグレー
                for ci in range(1, 8):
                    ws.cell(rr, ci).fill = PatternFill("solid", fgColor=STRIPE)
            ws.cell(rr, 1, r.date)
            for ci, key in enumerate(COL_KEYS[1:], start=2):
                v = getattr(r, key)
                if v:
                    ws.cell(rr, ci, v)
            if settings.paint_cells and r.conf in FILL and not r.approved:
                for ci in range(1, 8):
                    if ws.cell(rr, ci).value:
                        ws.cell(rr, ci).fill = PatternFill("solid", fgColor=FILL[r.conf])
            _fit_height(ws, rr)
        for rr in range(r0 + len(data_rows), max(last, r0 + len(data_rows)) + 1):
            for ci in range(1, 8):              # 情報の入っていない行は、罫線も塗りも付けない
                c = ws.cell(rr, ci)
                c.border = Border()
                c.fill = PatternFill(fill_type=None)
        for r in p.rows:
            dm = date_memo(r)                       # 日付が2種類以上あるときは、採用した日付とほかの日付を備考に残す
            if r.meta.get("skip") or r.flags or r.conf != "高" or r.note or dm:
                memo.append((num, r.date, r.kind() or "(列に入らない記載)", r.conf, "；".join(r.flags),
                             "；".join(x for x in (r.note, dm) if x), r.source, r.meta.get("srcfile", ""), "確認済み" if r.approved else ""))
        for s in p.skipped:
            if not any(s in m[5] for m in memo if m[0] == num):
                memo.append((num, "", "対象外の記載", "", "", s, "", "", ""))
    del wb["様式"]                                       # 雛形の複製元
    # 確認メモ(転記表の様式は崩さず、別シートに要確認事項をまとめる)
    if "確認メモ" in wb.sheetnames:
        del wb["確認メモ"]
    ms = wb.create_sheet("確認メモ")
    head = ["地番", "変更年月日", "種別", "確度", "要確認の理由", "備考・対象外の記載", "出典", "元ファイル・頁", "状態"]
    for i, h in enumerate(head, 1):
        c = ms.cell(1, i, h)
        c.font = Font(bold=True)
        c.fill = PatternFill("solid", fgColor="D9D9D9")
    for j, m in enumerate(memo, 2):
        for i, v in enumerate(m, 1):
            ms.cell(j, i, v).alignment = Alignment(wrap_text=True, vertical="top")
    for k, w in zip("ABCDEFGHI", (14, 12, 16, 6, 40, 50, 14, 28, 10)):
        ms.column_dimensions[k].width = w
    if notes:
        j = len(memo) + 3
        ms.cell(j, 1, "他の地番との突き合わせ").font = Font(bold=True)
        for n in notes:
            j += 1
            ms.cell(j, 1, n)
    ms.freeze_panes = "A2"
    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    wb.save(out_path)
    return out_path
