# -*- coding: utf-8 -*-
"""辞書の書き出し(zip)から、「1文字」の画像だけを取り出して、初期辞書用のzipを作る。

使い方:  python tools/extract_glyphs.py 書き出した辞書.zip 出力.zip
  ・正しい文字が1文字の画像→文字だけを残す(2文字以上は入れない)
  ・「元ファイル・頁」の欄は空にする(実在のファイル名を公開しないため)
  ・文字→文字の辞書(words.csv)は入れない
できたzipは、アプリのメニュー「辞書」→取り込みで足し合わせられる。
画像は1文字ぶんの切り抜きでも、隣の文字や罫線が写り込んでいないか、公開前に目で確かめること。"""
import csv
import io
import re
import sys
import zipfile

NAME = re.compile(r"images/([0-9a-f]{16}\.png)")


def main(src, dst):
    keep = []
    with zipfile.ZipFile(src) as z:
        with z.open("glyphs.csv") as f:
            rows = list(csv.DictReader(io.TextIOWrapper(f, encoding="utf-8-sig", newline="")))
        names = {m.group(1) for n in z.namelist() if (m := NAME.fullmatch(n))}
        keep = [r for r in rows if len((r.get("right") or "").strip()) == 1 and r.get("image") in names]
        buf = io.StringIO(newline="")
        w = csv.writer(buf)
        w.writerow(["image", "right", "source"])
        for r in keep:
            w.writerow([r["image"], r["right"].strip(), ""])
        with zipfile.ZipFile(dst, "w", zipfile.ZIP_DEFLATED) as o:
            o.writestr("words.csv", "﻿" + "kind,wrong,right,count,source\r\n")
            o.writestr("glyphs.csv", "﻿" + buf.getvalue())
            for r in keep:
                o.writestr("images/" + r["image"], z.read("images/" + r["image"]))
    print(f"{len(keep)}件(元 {len(rows)}件)を {dst} に書き出しました")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(*sys.argv[1:])
