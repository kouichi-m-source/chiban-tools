# -*- coding: utf-8 -*-
"""Koin変体仮名外字明朝(フリー版)2 の「文字一覧」PDFから、変体仮名の字形を1字ずつ切り出し、
アプリに組み込む初期登録(assets/dict_builtin)を作る開発用の道具。アプリの画面には出ない。

使い方:  python tools/build_builtin_glyphs.py KH明朝f2文字一覧p.pdf
  ・poppler の pdftotext / pdftoppm が要る(PATH に置く)
  ・PDF の文字(読み・字母・S-JISコード)の位置から、字形の範囲を決める
  ・出力: assets/dict_builtin/glyphs.csv(image,right,source)と images/*.png
  ・「元ファイル・頁」の欄には「変体仮名表 F1B0」のような表のコードだけを入れる

元の配布物: Koin 氏の「Koin変体仮名外字明朝(フリー版)2」。利用条件は THIRD_PARTY_NOTICES.md を参照。
配布物そのもの(フォント・PDF)はリポジトリに入れない。"""
import csv
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from tenkihyo.dictionary import _glyph_png  # noqa: E402

DPI = 400
S = DPI / 72
SIDE = 96                       # 登録する字形の辺の上限(px)
OUT = Path(__file__).resolve().parent.parent / "assets" / "dict_builtin"
WORD = re.compile(r'<word xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" yMax="([\d.]+)">(.*?)</word>')


def main(pdf):
    pdf = str(Path(pdf).resolve())
    tmp = Path(tempfile.mkdtemp())
    subprocess.run(["pdftotext", "-bbox", pdf, str(tmp / "bbox.html")], check=True)
    subprocess.run(["pdftoppm", "-r", str(DPI), "-png", pdf, str(tmp / "p")], check=True)
    pages = (tmp / "bbox.html").read_text(encoding="utf-8").split("<page ")[1:]
    pngs = sorted(tmp.glob("p-*.png"))
    items = []
    for p, png in zip(pages, pngs):
        ws = [(float(a), float(b), float(c), float(d), w) for a, b, c, d, w in WORD.findall(p)]
        img = np.asarray(Image.open(png).convert("L"))
        codes = [w for w in ws if re.fullmatch(r"F[0-9A-F]{3}", w[4])]
        kana = [w for w in ws if re.fullmatch(r"[ぁ-ゖ]+", w[4])]
        kanji = [w for w in ws if len(w[4]) == 1 and re.fullmatch(r"[㐀-鿿]", w[4])]
        for c in codes:
            cx = (c[0] + c[2]) / 2
            read = max((k for k in kana if abs((k[0] + k[2]) / 2 - cx) < 15 and k[3] < c[1]), key=lambda k: k[3])
            y0, y1 = read[3] + 1.0, c[1] - 1.0               # 読みの下〜コードの上
            px0, px1, py0, py1 = int((cx - 31) * S), int((cx + 31) * S), int(y0 * S), int(y1 * S)
            sub = img[py0:py1, px0:px1] < 140
            lab, n = ndimage.label(sub, structure=np.ones((3, 3)))
            kb = [k for k in kanji if abs((k[0] + k[2]) / 2 - cx) < 31 and y0 - 2 <= k[1] and k[3] <= y1 + 2]
            keep = np.zeros_like(sub)
            for i in range(1, n + 1):
                ys, xs = np.where(lab == i)
                if ys.max() - ys.min() + 1 >= 0.92 * sub.shape[0] or xs.max() - xs.min() + 1 >= 0.92 * sub.shape[1]:
                    continue                                   # 表の罫線
                mx, my = (xs.mean() + px0) / S, (ys.mean() + py0) / S
                if any(k[0] - 1 <= mx <= k[2] + 1 and k[1] - 1 <= my <= k[3] + 1 for k in kb):
                    continue                                   # 字母(元の漢字)
                keep[lab == i] = True
            gray = np.where(ndimage.binary_dilation(keep, iterations=2), img[py0:py1, px0:px1], 255).astype("uint8")
            yy, xx = np.where(keep)
            g = Image.fromarray(gray).crop((max(xx.min() - 6, 0), max(yy.min() - 6, 0), xx.max() + 7, yy.max() + 7))
            g.thumbnail((SIDE, SIDE), Image.LANCZOS)
            items.append((read[4], c[4], g))
    (OUT / "images").mkdir(parents=True, exist_ok=True)
    for old in (OUT / "images").glob("*.png"):
        old.unlink()
    with open(OUT / "glyphs.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["image", "right", "source"])
        for right, code, g in items:
            name, data = _glyph_png(g)
            (OUT / "images" / name).write_bytes(data)
            w.writerow([name, right, "変体仮名表 " + code])
    print(f"{len(items)}字を {OUT} に書き出しました")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
