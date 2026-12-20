# -*- coding: utf-8 -*-
"""データの形。転記表の1行(Row)、1ページ(Page)、地番ごとのまとまり(Parcel)。"""
from dataclasses import dataclass, field
from typing import Dict, List, Optional

# 転記表の列(元の転記表と同じ7列)
COLS = ["変更年月日", "合筆", "分筆", "地目変更", "換地処分", "所有権移転", "表示変更"]
COL_KEYS = ["date", "merge", "split", "chimoku", "kanchi", "owner", "hyoji"]
CONF_ORDER = {"低": 0, "中": 1, "高": 2}
# 日付は3種を区別して持つ。転記表Excelや変遷図に出す変更年月日は1つで、登記日 → 原因日 → 受付日 の順で最初にあるものを採用する
DATE_KEYS = ("date_toki", "date_gen", "date_uke")                 # 採用の優先順位
DATE_NAMES = {"date_toki": "登記日", "date_gen": "原因日", "date_uke": "受付日"}
DATE_FIELDS = [(DATE_NAMES[k], k) for k in DATE_KEYS]             # [(表示名, キー)] 優先順位の順
# OCR読み取り結果確認の表と、転記表編集の表に共通の列(名前・並び・幅)。変更年月日は3つの日付から自動で決まる表示専用の列
SHARED_COLS = [("変更年月日", 92), ("登記日", 84), ("原因日", 84), ("受付日", 84), ("合筆", 90), ("分筆", 100),
               ("地目変更", 80), ("換地処分", 80), ("所有権移転", 150), ("表示変更", 110)]
SHARED_NAMES = [n for n, _ in SHARED_COLS]

DOC_GENBO = "現行登記簿"
DOC_KYUU = "旧登記簿"
DOC_DAICHO = "土地台帳"
DOC_OTHER = "不明"
DOC_TYPES = [DOC_GENBO, DOC_KYUU, DOC_DAICHO, DOC_OTHER]
# 切り分けした範囲の「原因」(読み取った情報の属性: 転記表のどの欄か、または所在・地番)。空=中身から自動判定
ATTR_KINDS = ("所在", "地番")                  # ページの属性を取る範囲(転記表の行にならない)。両方を付けて「所在+地番」も可


def kind_parts(kind) -> list:
    return [k for k in (kind or "").split("+") if k]


def is_attr_kind(kind) -> bool:
    """「所在」「地番」「所在+地番」のいずれか。"""
    p = kind_parts(kind)
    return bool(p) and all(k in ATTR_KINDS for k in p)


def is_nonrow_kind(kind) -> bool:
    """転記表の行にしない指定(対象外、または所在・地番)。"""
    return kind == "対象外" or is_attr_kind(kind)


CELL_KINDS = ["所在", "地番", "分筆", "合筆", "地目変更", "換地処分", "所有権移転", "表示変更", "対象外"]


@dataclass
class Line:
    """OCRが読んだ1行(座標つき)。"""
    text: str
    conf: float
    x0: int
    y0: int
    x1: int
    y1: int
    vertical: bool = False


@dataclass
class Page:
    pid: str                      # p0001 のような通し番号
    file: str                     # 元ファイル
    index: int                    # 元ファイル内のページ番号(1始まり)
    image: str                    # 取り込み後の画像(PNG)
    dpi: int = 0
    rotation: int = 0             # 適用した回転(度, 時計回り)
    doc_type: str = DOC_OTHER
    section: str = ""             # 表題部 / 甲区 / 乙区 など
    parcel: str = ""              # 地番(半角ハイフン)
    parcel_guess: bool = False    # 前後のページから推測したか
    excluded: bool = False
    exclude_reason: str = ""
    lines: List[Line] = field(default_factory=list)
    lines_koten: List[Line] = field(default_factory=list)
    note: str = ""
    # 利用者が直した切り分け [{"box": [x0,y0,x1,y1], "kind": 原因(空=自動判定)}]。None=自動の切り分けを使う
    cells: Optional[List[dict]] = None


@dataclass
class Row:
    """転記表の1行。"""
    date: str = ""                # 変更年月日(採用した日付。下の3つから自動で決まる。直接は直さない)
    date_uke: str = ""            # 受付日
    date_gen: str = ""            # 原因日
    date_toki: str = ""           # 登記日
    merge: str = ""
    split: str = ""
    chimoku: str = ""
    kanchi: str = ""
    owner: str = ""
    hyoji: str = ""
    note: str = ""
    conf: str = "中"              # 高/中/低
    source: str = ""              # 例: "現行 p0001" "旧 p0003"
    flags: List[str] = field(default_factory=list)     # 要確認の理由
    approved: bool = False        # 人が確認済みか
    meta: Dict = field(default_factory=dict)           # split_targets, split_from, merge_in, merge_to など
    rid: int = 0
    page: str = ""                # 出典ページ(画像の切り取り用)
    box: Optional[tuple] = None   # 出典の座標 (x0,y0,x1,y1)

    def kind(self) -> str:
        for k, c in (("split", "分筆"), ("merge", "合筆"), ("chimoku", "地目変更"),
                     ("kanchi", "換地処分"), ("owner", "所有権移転"), ("hyoji", "表示変更")):
            if getattr(self, k):
                return c
        return ""


def adopt_date(r: "Row") -> str:
    """変更年月日を、登記日 → 原因日 → 受付日 の順で最初にある日付にする(月日が空なら年だけ等、読めた分だけ採用)。
    3つとも空なら、いまの変更年月日はそのまま(以前のファイルの行など)。"""
    for k in DATE_KEYS:
        v = getattr(r, k)
        if v:
            r.date = v
            break
    return r.date


def date_memo(r: "Row") -> str:
    """日付が2種類以上あるときの、Excelの確認メモ(備考)用の文。採用した日付と、ほかの日付を残す。"""
    have = [(DATE_NAMES[k], getattr(r, k)) for k in DATE_KEYS if getattr(r, k)]
    if len(have) < 2:
        return ""
    return f"変更年月日は{have[0][0]}を採用(" + " / ".join(f"{n} {v}" for n, v in have) + ")"


def copy_dates(src: "Row", dst: "Row") -> None:
    dst.date = src.date
    for k in DATE_KEYS:
        setattr(dst, k, getattr(src, k))


@dataclass
class Parcel:
    number: str
    rows: List[Row] = field(default_factory=list)
    pages: List[str] = field(default_factory=list)
    address: str = ""             # 所在(分かれば。1地番に1つ)
    address_alts: List[str] = field(default_factory=list)   # 所在がほかにも読めたときの候補(採用しなかったもの)
    log: List[str] = field(default_factory=list)
    skipped: List[str] = field(default_factory=list)   # 転記表の対象外として除いた記載(工場財団など)
