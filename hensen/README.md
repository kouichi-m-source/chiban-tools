# 地番変遷図作成アプリ

地番ツール(リポジトリ直下の README を参照)のうちの1つです。転記表作成アプリは `../tenki/`、共通の仕様・見本は `../shared/` にあります。

登記簿の転記表(Excel)から、地番の分筆・合筆の変遷図を作る1ファイル完結のHTMLアプリです。

## 主な機能

- 登記簿の転記表(Excel)から、地番の分筆・合筆の変遷図を作成
- 用紙はA4縦・A4横・A3縦・A3横。印刷/PDF保存に対応。
- 1ファイル完結のHTMLアプリ(インストール不要)

## 使い方

- `index.html` をブラウザで開いて使います(インストール不要)。
- 「地番データ読み込み」で転記表(1シート=1地番、「登記地番」セルの右に地番)を読み込みます。

## サンプル

- `../shared/sample/sample-dummy.xlsx` は架空の地番によるダミー転記表(「地番データ読み込み」で試せます)。`../shared/sample/sample-dummy.json` はその読込結果(同じく「地番データ読み込み」で開く)。

## 保存ファイル(JSON)の形式

転記表アプリと共通の1つのJSONで、次の3区分に分かれています。

| 区分 | 内容 | 書き換えるアプリ |
|---|---|---|
| `common` | 転記表(Excelと同じ中身。`sheets:[{name, rows}]`) | 転記表アプリ |
| `tenki` | 転記表アプリ専用の情報 | 転記表アプリ |
| `hensen` | 変遷図のデータ・設定・作成時の`basis` | 本アプリ |

`bundle.json` の先頭に `app:"chiban-bundle"` と `ver` を持ちます。本アプリは `common`・`tenki`・画像を変更せずそのまま書き戻します。
`hensen` がなければ `common` から図を自動作成し、図を作った後に `common` が更新されていれば作り直すか確認します。

## exe版・.chiban ファイル

- 保存ファイルの拡張子は `.chiban`(zip形式の1ファイル。`bundle.json` と、転記表アプリが入れるページ画像。JSONだけの旧形式も読み込めます)。仕様は [shared/docs/chiban-format.md](../shared/docs/chiban-format.md)。
- `app/hensen_app.py`: pywebview で `index.html` を専用ウィンドウに表示する本体(上書き保存・名前を付けて保存・ダブルクリック起動)。
- インストーラーは、リポジトリ直下の `installer/` で、転記表作成アプリと1本にまとめて作ります。Python を同梱し、pywebview で `app/hensen_app.py` を動かします(以前の exe 版はやめました)。表示には Microsoft Edge WebView2 ランタイムが必要です。
- `assets/`: アイコン(`hensen-app.ico` = アプリ)。.chiban ファイルのアイコンは `../shared/assets/chiban-file.ico`。

## 使い方の画像を作り直す

画面を変えたら `python tools/make_help.py` を実行します(playwright と Pillow が必要)。架空データ `shared/sample/sample-dummy.xlsx` の画面を撮り、`index.html` に埋め込みます。実データを開いた画面は埋め込まないでください。
