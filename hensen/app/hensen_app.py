"""地番変遷図アプリ(exe版)。index.html を専用ウィンドウで表示し、.chiban の開く/保存を受け持つ。
HTML 側は window.pywebview.api があるときだけ、ここの関数を使う(ブラウザで開いたときは従来どおり)。"""
import base64
import json
import os
import sys
import zipfile
from pathlib import Path

EXTS = ('.chiban', '.json')
MAX_BYTES = 64 * 1024 * 1024
BUNDLE = 'bundle.json'
OWN = ('hensen', 'meta', 'app', 'ver')   # このアプリが書く部分。ほか(common・tenki・画像)は持ち越す
XLS_EXTS = ('.xlsx', '.xlsm', '.xls')
TYPES = ('地番データ (*.chiban;*.json)', 'すべてのファイル (*.*)')
OPEN_TYPES = ('地番データと転記表Excel (*.chiban;*.json;*.xlsx;*.xlsm;*.xls)', 'すべてのファイル (*.*)')


def resource_path(name):
    base = getattr(sys, '_MEIPASS', os.path.dirname(os.path.abspath(__file__)))
    p = os.path.join(base, name)
    return p if os.path.exists(p) else os.path.join(os.path.dirname(base), name)


def dialog_kind(webview, which):
    """pywebview の版による違いを吸収する(新: FileDialog.OPEN / 旧: OPEN_DIALOG)。"""
    fd = getattr(webview, 'FileDialog', None)
    if fd is not None and hasattr(fd, which):
        return getattr(fd, which)
    return getattr(webview, which + '_DIALOG')


class Api:
    """JS から呼ばれる。読み書きは「ユーザーが選んだ/起動時に渡されたファイル」だけに限る。"""

    def __init__(self, argv=None):
        self._window = None
        self._allowed = None          # 上書き保存してよい場所(最後に開いた/保存した/起動時のファイル)
        self._src = None              # いま開いているファイル(画像・転記表部分の持ち越し元)
        self._startup = None
        for a in (argv or []):
            if a.lower().endswith(EXTS) and os.path.isfile(a):
                self._startup = os.path.abspath(a)
                break

    def set_window(self, w):
        self._window = w

    @staticmethod
    def _pick(r):
        if not r:
            return None
        return r[0] if isinstance(r, (list, tuple)) else r

    def _load_bundle_text(self, p):
        """.chiban(zip: bundle.json + pages/*)か、昔の .chiban / .json(JSONだけ)から、JSONの文字列を取り出す。"""
        if zipfile.is_zipfile(p):
            with zipfile.ZipFile(p) as z:
                if BUNDLE not in z.namelist():
                    raise ValueError('この形式のファイルは開けません(bundle.json がありません)')
                if z.getinfo(BUNDLE).file_size > MAX_BYTES:
                    raise ValueError('データ部分が大きすぎます')
                return z.read(BUNDLE).decode('utf-8-sig')
        if p.stat().st_size > MAX_BYTES:
            raise ValueError('ファイルが大きすぎます')
        return p.read_text(encoding='utf-8-sig')

    def _read(self, path):
        p = Path(path)
        if p.suffix.lower() not in EXTS:
            return {'ok': False, 'error': '拡張子が .chiban / .json のファイルだけ開けます'}
        text = self._load_bundle_text(p)
        self._allowed = self._src = str(p)
        return {'ok': True, 'text': text, 'name': p.name, 'path': str(p)}

    def _read_excel(self, path):
        """転記表Excelは中身を渡すだけ。上書き保存先・持ち越し元は変えない(HTML側が reset_source を呼ぶ)。"""
        p = Path(path)
        if p.stat().st_size > MAX_BYTES:
            raise ValueError('ファイルが大きすぎます')
        return {'ok': True, 'kind': 'xlsx', 'data': base64.b64encode(p.read_bytes()).decode('ascii'), 'name': p.name}

    def reset_source(self):
        """Excel読込など「新しい書類」にしたとき。以前のファイルの画像・転記表部分を持ち越さない。"""
        self._src = None
        self._allowed = None
        return {'ok': True}

    def startup_file(self):
        try:
            if not self._startup:
                return {'ok': False}
            return self._read(self._startup)
        except Exception as e:                       # noqa: BLE001
            return {'ok': False, 'error': str(e)}

    def open_file(self):
        try:
            import webview
            r = self._pick(self._window.create_file_dialog(dialog_kind(webview, 'OPEN'), allow_multiple=False, file_types=OPEN_TYPES))
            if not r:
                return {'ok': False}
            return self._read_excel(r) if Path(r).suffix.lower() in XLS_EXTS else self._read(r)
        except Exception as e:                       # noqa: BLE001
            return {'ok': False, 'error': str(e)}

    def _write_chiban(self, p, text):
        """bundle.json を作り直して zip に書く。保存の直前にもとのファイルを読み直し、
        他のアプリが書いた部分(common・tenki・画像)はそのまま持ち越す。"""
        obj = json.loads(text)
        src = Path(self._src) if self._src and os.path.isfile(self._src) else None
        zin = None
        if src is not None:
            if zipfile.is_zipfile(src):
                zin = zipfile.ZipFile(src)
                disk = json.loads(zin.read(BUNDLE).decode('utf-8-sig')) if BUNDLE in zin.namelist() else {}
            else:
                disk = json.loads(src.read_text(encoding='utf-8-sig'))
            for k, v in disk.items():
                if k not in OWN:
                    obj[k] = v
        tmp = p.with_name(p.name + '.tmp')
        try:
            with zipfile.ZipFile(tmp, 'w') as zo:
                zo.writestr(BUNDLE, json.dumps(obj, ensure_ascii=False, indent=1), compress_type=zipfile.ZIP_DEFLATED)
                if zin is not None:
                    for info in zin.infolist():
                        if info.filename != BUNDLE and not info.is_dir():
                            zo.writestr(info, zin.read(info), compress_type=info.compress_type)
        finally:
            if zin is not None:
                zin.close()
        os.replace(tmp, p)

    def save_file(self, name, text, path=''):
        try:
            if len(text.encode('utf-8')) > MAX_BYTES:
                return {'ok': False, 'error': 'データが大きすぎます'}
            target = path if (path and self._allowed and os.path.abspath(path) == os.path.abspath(self._allowed)) else ''
            # 元ファイルが消えていると、画像と転記表の作業データを持ち越せない
            lost = bool(self._src) and not os.path.isfile(self._src)
            if target and lost:
                return {'ok': False, 'error': '元のファイルが見つからないため、上書きを止めました。元の場所にファイルを戻してください。'
                                              '戻せないときは「名前を付けて保存」を使ってください。'}
            if not target:
                import webview
                nm = name if name.lower().endswith(EXTS) else name + '.chiban'
                target = self._pick(self._window.create_file_dialog(dialog_kind(webview, 'SAVE'), save_filename=nm, file_types=TYPES))
                if not target:
                    return {'ok': False}
            p = Path(target)
            if p.suffix.lower() not in EXTS:
                p = p.with_suffix('.chiban')
            if lost and not self._window.create_confirmation_dialog(
                    '保存の確認', '元のファイルが見つかりません。\n画像と転記表の作業データは入りませんが、保存しますか?'):
                return {'ok': False}
            self._write_chiban(p, text)
            self._allowed = self._src = str(p)
            return {'ok': True, 'name': p.name, 'path': str(p)}
        except Exception as e:                       # noqa: BLE001
            return {'ok': False, 'error': str(e)}


def main():
    import webview
    api = Api(sys.argv[1:])
    w = webview.create_window('地番変遷図作成', resource_path('index.html'), js_api=api, width=1500, height=950, min_size=(900, 600))
    api.set_window(w)
    webview.start()


if __name__ == '__main__':
    main()
