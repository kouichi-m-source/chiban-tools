# .chiban ファイル仕様(転記表アプリ・変遷図アプリ共通)

拡張子 `.chiban`。**zip 形式の 1 ファイル**で、画像も含めて全部入りで持つ。

```
○○.chiban (zip)
 ├ bundle.json      ← 下記のJSON(UTF-8)
 └ pages/…png       ← ページ画像(転記表アプリが入れる。変遷図アプリは触らず持ち越す)
```

昔の形式(JSONだけの `.chiban` / `.json`)も、変遷図アプリは読み込める。保存すると zip 形式になる。

## bundle.json

```json
{
  "app": "chiban-bundle",
  "ver": 1,
  "meta": { "savedAt": "2026-12-04T02:00:00.000Z" },
  "common": { "sheets": [ { "name": "9901-7", "rows": [ [セル, セル, …], … ] } ] },
  "tenki":  { /* 転記表アプリ専用(作業の解析結果など)。変遷図アプリは触らず、そのまま持ち越す */ },
  "hensen": { "ver": 4, "basis": "…", "data": { /* 図 */ }, "settings": { /* 色・用紙など */ } }
}
```

- `common` = 転記表(Excelの各シートを二次元配列にしたもの。「転記表Excelを出力」と同じ中身)。**書き換えるのは転記表アプリだけ**。
- `tenki` = 転記表アプリ専用の情報。**書き換えるのは転記表アプリだけ**。
- `hensen` = 変遷図アプリ専用。**書き換えるのは変遷図アプリだけ**。`basis` は図を作ったときの `common` の指紋。
- `pages/` の画像 = 転記表アプリが入れる。
- 各アプリは、自分の持ち分以外(未知のキー・画像も)を**そのまま書き戻す**。保存の直前にディスク上のファイルを読み直し、自分の持ち分だけを差し替える(相手が先に保存した内容を消さないため)。
- `app` が `chiban-bundle` 以外のファイルは読み込まない。

## Windows への登録(両アプリのインストーラーで同じ内容にする)

既定のアプリは決めず(`.chiban` の既定値は空)、「プログラムから開く」で選ぶ運用。

| 項目 | 内容 |
|---|---|
| アイコン | `%APPDATA%\ChibanCommon\chiban-file.ico`(両アプリで共有。`shared/assets/chiban-file.ico`) |
| `HKCU\Software\Classes\.chiban\DefaultIcon` | 上記 ico のパス |
| `HKCU\Software\Classes\.chiban\OpenWithProgids` | 値名 = 各アプリの ProgID(変遷図は `ChibanHensen.File`、転記表は別名にする) |
| ProgID の `shell\open\command` | `"アプリのexe" "%1"` |

`installer/hensen.iss` が変遷図側の実装例。転記表アプリのインストーラーにも、ProgID だけ変えて同じ記述を入れる。
