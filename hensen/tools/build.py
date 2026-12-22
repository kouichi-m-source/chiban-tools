"""src/ の部品を1つにまとめて index.html を作る。

    python tools/build.py          # index.html を作り直す
    python tools/build.py --check  # index.html が src/ と一致するか確かめる(CI用)

index.html は生成物です。直すときは src/ を直してから、このスクリプトを実行してください。
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"
OUT = ROOT / "index.html"
INCLUDE = re.compile(r"@@include ([\w./-]+)@@")


def _part(m):
    text = (SRC / m.group(1)).read_text(encoding="utf-8-sig")
    if re.search(r"</(script|style)\s*>", text, re.I) and m.group(1).startswith("vendor/"):
        raise SystemExit(f"{m.group(1)} に閉じタグがあるため、埋め込めません")
    return text


def build() -> str:
    return INCLUDE.sub(_part, (SRC / "index.template.html").read_text(encoding="utf-8"))


def main():
    sys.stdout.reconfigure(encoding="utf-8")      # Windows の既定の文字コードだと日本語を出せない
    html = build()
    if "--check" in sys.argv:
        if OUT.read_text(encoding="utf-8") != html:
            raise SystemExit("index.html が src/ と一致しません。python tools/build.py を実行してください")
        print("index.html は src/ と一致しています")
        return
    OUT.write_text(html, encoding="utf-8", newline="\n")
    print(f"{OUT.name} を作りました")


if __name__ == "__main__":
    main()
