# installer

2つのアプリを1本で入れるインストーラー(Inno Setup)です。

- `ChibanToolsSetup.iss` … インストーラーの設定。Python を1組同梱し、転記表作成アプリ(`tenki/`)と地番変遷図作成アプリ(`hensen/`)で共用します。
- `installed.txt` … インストーラーが `tenki` のフォルダに置く印。これがあると、辞書などをインストール先の外(`%LOCALAPPDATA%\ChibanTools\tenki-data`)に保存します。

作り方は `.github/workflows/build-installer.yml`(Actions の「build-installer」を手動実行、または `v*` タグの push)。
