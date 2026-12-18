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
  "ver": 2,
  "meta": { "savedAt": "2026-12-04T02:00:00.000Z" },
  "common": { "sheets": [ { "name": "9901-7", "address": "○○県○○市○○町一丁目", "parcel": "9901-7", "rows": [ [セル, セル, …], … ] } ] },
  "tenki":  { /* 転記表アプリ専用(作業の解析結果など)。変遷図アプリは触らず、そのまま持ち越す */ },
  "hensen": { "ver": 4, "basis": "…", "data": { /* 図 */ }, "settings": { /* 色・用紙など */ } }
}
```

- `common` = 転記表(Excelの各シートを二次元配列にしたもの。「転記表Excelを出力」と同じ中身)。**書き換えるのは転記表アプリだけ**。
- `tenki` = 転記表アプリ専用の情報。**書き換えるのは転記表アプリだけ**。
- `hensen` = 変遷図アプリ専用。**書き換えるのは変遷図アプリだけ**。`basis` は図を作ったときの `common` の指紋。

### 地番ごとの所在と地番(ver 3。ver 2 までは「登記地番」の行があった)

- 転記表の1シート=1地番。シートの行は次の並び(転記表Excelもこの形)。
  | 行 | 内容 |
  |---|---|
  | 1 | A1「所在」、B1 = 所在、C1「地番」、D1 = 地番 |
  | 2〜3 | 見出し(表題部／権利部(甲区)、変更年月日・合筆・分筆…) |
  | 4〜 | 行(データ) |
- **1つの地番に所在は1つ**。複数の所在が読めたときは、転記表アプリが先頭を入れ、ほかは候補(`tenki` 内)に残す。
- `common.sheets[]` の `address` / `parcel` は B1 / D1 と同じ値(読むときに行を数え直さなくてよい)。ver 2(1行目が「登記地番」、2行目が所在・地番、データは5行目から)と ver 1(1行目が「登記地番」、2行目が見出し、データは4行目から。`address` / `parcel` なし)のファイルも読める。
  読むときは、1行目の A 列が「所在」なら ver 3、「登記地番」なら次の行の A 列が「所在」かどうかで ver 2 / ver 1 として扱う。
- 変遷図アプリは、図の各箱(`hensen.data.boxes[]`)に、その地番の所在を `addr` として持つ。自由に置いた文字は `hensen.data.texts[]`(`text, fs, frame, under, reserve, p, dx, y`)。図の題名にだけ、使われている所在を重複なしで「/」で並べる。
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
