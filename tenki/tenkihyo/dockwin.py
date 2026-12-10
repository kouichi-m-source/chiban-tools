# -*- coding: utf-8 -*-
"""別ウインドウ(子ウインドウ)を、親の画面の下端に出す「受け入れバー」へドラッグして戻すための共通部品。

  OCR読み取り結果確認(review_ui.ReviewWindow)と、転記表編集の「用紙全体」(tenkihyo_app.Viewer)が使う。
  タイトルバーで動かしている間は、OS が移動を取り仕切るため「離した瞬間」の通知が取りにくい。
  そこで、動いているあいだマウスの位置とボタンの状態を短い間隔で見て、離した位置がバーの上なら戻す。"""
import sys
import time
import tkinter as tk

BAR_COLORS = (("#E8EEF7", "#44546A"), ("#1F6FEB", "#FFFFFF"))       # 受け入れバー: 通常 / 子ウインドウが重なっている間(背景, 文字)
BAR_TEXT = ("▼ 別ウインドウの画像を戻すには、そのタイトル部分を掴んで、この帯に重ねて離してください(× で閉じても戻ります)",
            "▼ ここで離すと、親ウインドウに戻ります")


def left_button_down():
    """マウスの(論理上の)左ボタンが押されているか。Windows 以外では分からないので None。"""
    if sys.platform != "win32":
        return None
    try:
        import ctypes
        u = ctypes.windll.user32
        vk = 0x02 if u.GetSystemMetrics(23) else 0x01          # SM_SWAPBUTTON: 左右入れ替え設定のとき
        return bool(u.GetAsyncKeyState(vk) & 0x8000)
    except Exception:
        return None


def make_dockbar(parent):
    return tk.Label(parent, text=BAR_TEXT[0], bg=BAR_COLORS[0][0], fg=BAR_COLORS[0][1], height=2,
                    relief="groove", borderwidth=2)


def set_bar_hot(bar, on):
    bg, fg = BAR_COLORS[bool(on)]
    bar.configure(bg=bg, fg=fg, text=BAR_TEXT[bool(on)])


def point_over_bar(bar, x, y):
    """画面上の位置(x, y)がバーの上か(見つけやすいよう、上に少し広げる)。"""
    if not bar.winfo_viewable():
        return False
    x0, y0 = bar.winfo_rootx(), bar.winfo_rooty()
    return x0 <= x <= x0 + bar.winfo_width() and y0 - 12 <= y <= y0 + bar.winfo_height()


class DragDock:
    """Toplevel に混ぜて使う。self.owner に over_bar(x, y) と bar_hot(on) があり、self.close() で親へ戻る窓。
    __init__ の最後で self.dock_init() を呼ぶ。"""

    def dock_init(self):
        self._geo = None                      # 直前の位置と大きさ(動かしているか見分ける)
        self._moving = self._resized = False
        self._last_cfg = 0.0
        self._poll_id = None
        self.bind("<Configure>", self._on_configure)

    def _on_configure(self, e):
        if e.widget is not self:
            return
        geo = (e.x, e.y, e.width, e.height)
        old, self._geo = self._geo, geo
        if old is None or geo == old:                  # 最初の配置は動かしたことにしない
            return
        self._last_cfg = time.monotonic()
        if geo[2:] != old[2:]:
            self._resized = True                       # 大きさを変えている間は戻さない
        if left_button_down() is not False and not self._moving:      # ボタンを押して動かしているときだけ見張る(キー操作などは対象外)
            self._moving = True
            self._poll()

    def _poll(self):
        self._poll_id = None
        if not self._moving:
            return
        try:
            px, py = self.winfo_pointerxy()
        except tk.TclError:
            return
        down = left_button_down()
        if down is None:                               # Windows 以外: 動きが止まったら離したとみなす
            down = time.monotonic() - self._last_cfg < 0.5
        over = (not self._resized) and self.owner.over_bar(px, py)
        self.owner.bar_hot(over)
        if down:
            self._poll_id = self.after(40, self._poll)
            return
        self._moving = self._resized = False
        self.owner.bar_hot(False)
        if over:
            self.close()

    def dock_stop(self):
        if self._poll_id is not None:
            try:
                self.after_cancel(self._poll_id)
            except tk.TclError:
                pass
            self._poll_id = None
        self._moving = False
