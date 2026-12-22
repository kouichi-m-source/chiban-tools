# 他者の部品

このリポジトリは、次の部品を利用しています。ライセンスの全文と最新の表記は、各配布元を参照してください。公開版を作る前に、同梱する版の表記と照らして確認します。

## OCRエンジン(転記表作成アプリ。リポジトリには含めず、セットアップ時に取得)

| 名前 | 提供 | ライセンス |
|---|---|---|
| NDLOCR-Lite | 国立国会図書館 | CC BY 4.0 |
| NDL古典籍OCR-Lite | 国立国会図書館 | CC BY 4.0 |

## 転記表作成アプリの初期辞書(`tenki/assets/dict_builtin/`)

| 名前 | 提供 | 条件 |
|---|---|---|
| Koin変体仮名外字明朝(フリー版)2 の文字一覧PDFから切り出した、変体仮名134字の画像 | Koin 氏(著作権は作者) | 配布物の readme によると、私用・商用を問わず印刷物やホームページでの使用は自由、再配布も自由。ファイルの修正・改造は不可(配布物そのもの=フォント・PDFは、このリポジトリに含めない)。作者に責任を負わせない |

## 転記表作成アプリが使うPythonライブラリ(`tenki/requirements.txt`)

pillow / pypdfium2 / openpyxl / numpy / opencv-python-headless / onnxruntime / lxml / networkx / pyyaml / tqdm / protobuf / dill / ordered-set / pyparsing / reportlab / pypdf / matplotlib / yaspin / markdown-it-py(版は `tenki/requirements.txt` のとおり)

## 地番変遷図作成アプリが使う部品

| 名前 | 用途 |
|---|---|
| pywebview(`hensen/app/requirements.txt`) | HTMLを専用ウィンドウに表示する |
| SheetJS(xlsx.js。`hensen/src/vendor/xlsx.full.min.js`。ビルドで `hensen/index.html` に埋め込み) | Excelの読み書き |

## インストーラー

| 名前 | 用途 |
|---|---|
| Inno Setup | インストーラーの作成 |
| Python(python.org の配布版) | 2つのアプリを動かす。インストーラーに1組同梱 |
| Microsoft Visual C++ ランタイムの DLL | 一部のライブラリが使う。Python の隣に同梱(Microsoft の再配布条件に従う) |
