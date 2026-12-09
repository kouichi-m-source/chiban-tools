# -*- coding: utf-8 -*-
"""切り分けの訓練セット。OCR読み取り結果確認で枠を直したページについて、自動の枠と直した枠の違いを
分類し、重ねた画像と報告(report.txt)として書き出す。会話でClaudeに見せて、切り分けの規則を直すための材料。

実在の所在・地番が写るので、リポジトリには入れない(会話に貼るだけ)。
分類: 漏れ(自動に枠がなかった) / 空振り(文字がない所の枠・汚れ) / まとめすぎ(自動の1枠を複数に分けた) /
      割れすぎ(自動の複数枠を1つにした) / 位置・大きさの修正 / 原因の指定"""
import json
import time
from pathlib import Path
from typing import List

from PIL import Image, ImageDraw, ImageFont

from . import review

BLUE, GREEN, RED = "#1E64DC", "#1E9B46", "#DC2828"


def _area(b):
    return max(0, b[2] - b[0]) * max(0, b[3] - b[1])


def _inter(a, b):
    return _area([max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3])])


def _frac(a, b):
    """a のうち b に入っている割合。"""
    return _inter(a, b) / max(1, _area(a))


def _iou(a, b):
    i = _inter(a, b)
    return i / max(1, _area(a) + _area(b) - i)


def _lines_in(page, box):
    out = []
    for l in page.lines:
        cx, cy = (l.x0 + l.x1) / 2, (l.y0 + l.y1) / 2
        if box[0] <= cx <= box[2] and box[1] <= cy <= box[3]:
            out.append(l)
    return out


def _txt(page, box, n=40):
    t = " / ".join(l.text for l in sorted(_lines_in(page, box), key=lambda l: (l.y0, l.x0)))
    return (t[:n] + "…") if len(t) > n else t


def edited_pages(pages) -> list:
    return [p for p in pages if p.cells is not None]


def analyze(page) -> dict:
    """自動の枠(A)と直した枠(F)を比べる。"""
    A = [list(map(int, r["box"])) for r in review.auto_regions(page)]
    F = [{"box": list(map(int, c["box"])), "kind": c.get("kind") or ""} for c in page.cells]
    items = []
    fixed_in = [[j for j, f in enumerate(F) if _frac(f["box"], a) >= 0.6] for a in A]
    auto_in = [[i for i, a in enumerate(A) if _frac(a, f["box"]) >= 0.6] for f in F]
    for i, a in enumerate(A):
        fi = fixed_in[i]
        n = len(_lines_in(page, a))
        if not fi:
            if n == 0:
                items.append(("空振り", f"A{i + 1}", "文字のない所に自動の枠があった(汚れ・余白の可能性)"))
            else:
                items.append(("不要", f"A{i + 1}", f"自動の枠は消された。中の文字: {_txt(page, a)}"))
        elif len(fi) >= 2:
            items.append(("まとめすぎ", f"A{i + 1}", f"自動の1枠が複数の処理分を含んでいた → 直した枠 " + "・".join(f"F{j + 1}" for j in fi)))
        else:
            j = fi[0]
            if len(auto_in[j]) == 1 and _iou(a, F[j]["box"]) < 0.8:
                items.append(("位置・大きさ", f"A{i + 1}→F{j + 1}", "枠の位置か大きさを直した"))
    for j, f in enumerate(F):
        ai = auto_in[j]
        touched = any(_frac(f["box"], a) > 0.3 for a in A)
        if not ai and not touched:
            items.append(("漏れ", f"F{j + 1}", f"自動に枠がなかった。中の文字: {_txt(page, f['box'])}"))
        elif len(ai) >= 2:
            items.append(("割れすぎ", f"F{j + 1}", "自動の複数の枠を1つにまとめた ← " + "・".join(f"A{i + 1}" for i in ai)))
        if f["kind"]:
            items.append(("原因の指定", f"F{j + 1}", f"原因を「{f['kind']}」にした。中の文字: {_txt(page, f['box'])}"))
    out_lines = [l for l in page.lines if not any(f["box"][0] <= (l.x0 + l.x1) / 2 <= f["box"][2]
                                                  and f["box"][1] <= (l.y0 + l.y1) / 2 <= f["box"][3] for f in F)]
    return {"A": A, "F": F, "items": items, "out_lines": out_lines}


def _font(sz):
    for p in ("C:/Windows/Fonts/meiryo.ttc", "C:/Windows/Fonts/YuGothM.ttc", "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"):
        try:
            return ImageFont.truetype(p, sz)
        except OSError:
            continue
    return ImageFont.load_default()


def overlay(page, res, path, long_side=2200):
    im = Image.open(page.image).convert("RGB")
    d = ImageDraw.Draw(im, "RGBA")
    f = _font(max(18, im.size[0] // 60))
    w = max(3, im.size[0] // 500)
    for i, a in enumerate(res["A"]):
        d.rectangle(a, outline=BLUE, width=w)
        d.text((a[0] + 4, a[1] + 2), f"A{i + 1}", fill=BLUE, font=f)
    for j, fx in enumerate(res["F"]):
        b = fx["box"]
        d.rectangle([b[0] + w * 2, b[1] + w * 2, b[2] - w * 2, b[3] - w * 2], outline=GREEN, width=w)
        d.text((b[2] - 70, b[1] + 2), f"F{j + 1}", fill=GREEN, font=f)
    for it in res["items"]:
        if it[0] in ("空振り", "不要"):
            a = res["A"][int(it[1][1:]) - 1]
            d.rectangle(a, outline=RED, width=w + 2)
    for l in res["out_lines"]:
        d.rectangle([l.x0, l.y0, l.x1, l.y1], outline="#E08A00", width=max(1, w // 2))
    k = min(1.0, long_side / max(im.size))
    if k < 1:
        im = im.resize((int(im.size[0] * k), int(im.size[1] * k)), Image.LANCZOS)
    im.save(path)


def write_set(pages, folder) -> dict:
    """直したページ(page.cells がある)を書き出す。戻り値: {"dir", "pages", "counts"}"""
    pg = edited_pages(pages)
    root = Path(folder) / ("切り分け訓練セット_" + time.strftime("%Y%m%d-%H%M%S"))
    (root / "noise").mkdir(parents=True, exist_ok=True)
    counts, rep = {}, []
    meta = []
    for n, p in enumerate(pg, 1):
        res = analyze(p)
        name = f"page{n:02d}"
        overlay(p, res, root / f"{name}.png")
        rep.append(f"■ {name}  {Path(p.file).name} {p.index}頁  用紙の種類: {p.doc_type}  自動の枠 {len(res['A'])} → 直した枠 {len(res['F'])}")
        for kind, ref, msg in res["items"]:
            counts[kind] = counts.get(kind, 0) + 1
            rep.append(f"  [{kind}] {ref}: {msg}")
        if res["out_lines"]:
            rep.append(f"  [枠の外の文字] {len(res['out_lines'])}行(画像の橙色の枠): " +
                       " / ".join(l.text[:16] for l in res["out_lines"][:8]))
        im = None
        for kind, ref, msg in res["items"]:
            if kind == "空振り":
                im = im or Image.open(p.image).convert("RGB")
                a = res["A"][int(ref[1:]) - 1]
                im.crop(a).save(root / "noise" / f"{name}_{ref}.png")
        rep.append("")
        meta.append({"page": name, "doc_type": p.doc_type, "auto": res["A"], "fixed": res["F"],
                     "items": [list(i[:2]) for i in res["items"]]})
    head = ["切り分け訓練セット(会話に貼る用。実在の情報が写るので、リポジトリには入れないでください)",
            "画像: 青=自動の枠(A) / 緑=直した枠(F) / 赤=自動の枠のうち消されたもの / 橙=どの枠にも入らなかった文字",
            "集計: " + (" ".join(f"{k} {v}" for k, v in counts.items()) or "違いなし"), ""]
    (root / "report.txt").write_text("\n".join(head + rep), encoding="utf-8")
    (root / "boxes.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    return {"dir": str(root), "pages": len(pg), "counts": counts}
