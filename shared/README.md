# shared

転記表作成アプリ(`../tenki/`)と地番変遷図作成アプリ(`../hensen/`)が共有するものを置きます。

- `docs/chiban-format.md`: `.chiban` ファイルの仕様。どちらかのアプリで読み書きの仕様を変えたら、先にここを直します。
- `assets/`: `.chiban` ファイルのアイコン(`chiban-file.ico`。表示用に同じ絵を `chiban-file.png` でも置いています)。インストーラーが `%APPDATA%\ChibanCommon\` に置きます。
- `sample/`: 架空の地番だけの見本(`sample-dummy.xlsx` と、その読み込み結果 `sample-dummy.json`)。実データは入れません。
