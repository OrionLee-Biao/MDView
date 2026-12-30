"""GTK document windows, editing and WebKit navigation."""

import json
from pathlib import Path
from urllib.parse import unquote, urlsplit

import gi
from gi.repository import Gio, GLib

from . import PAGE
from .file_watch import FileWatch, revision
from .rendering.renderer import render

gi.require_version('Gdk', '3.0')
gi.require_version('Gtk', '3.0')
gi.require_version('WebKit2', '4.1')
from gi.repository import Gdk, Gtk
from gi.repository import WebKit2 as W

WELCOME = PAGE / '欢迎.md'


SMALL_DOCUMENT = 64 * 1024
DEFAULT_ACCELERATION = W.Settings().get_hardware_acceleration_policy()


def new_webview(related=None):
    # Start cheaply for text, then choose the document's policy before navigation.
    settings = W.Settings(hardware_acceleration_policy=W.HardwareAccelerationPolicy.NEVER)
    return W.WebView(
        related_view=related, settings=settings, user_content_manager=W.UserContentManager()
    )


class Reader:
    """One desktop process, independent windows and one short-lived empty WebView."""

    def __init__(self, app):
        self.app = app
        self.viewers = []
        self.spare = None
        app.connect('activate', lambda _: self.show_document(WELCOME))
        app.connect('open', self.open_files)

    def open_files(self, app, files, *_):
        for file in files:
            if file.is_native():
                self.show_document(Path(file.get_path()))

    def show_document(self, path):
        view, self.spare = self.spare, None
        if view is None and self.viewers:
            view = new_webview(self.viewers[-1].view)
        viewer = Viewer(path, view)
        self.app.hold()
        self.viewers.append(viewer)
        viewer.win.connect('destroy', self.closed, viewer)
        viewer.win.present()

    def closed(self, win, viewer):
        self.viewers.remove(viewer)
        if not self.viewers and self.app.get_inactivity_timeout():
            self.spare = new_webview(viewer.view)
        self.app.release()


class Viewer:
    def __init__(self, path=None, view=None):
        win = self.win = Gtk.Window(default_width=1080, default_height=800)
        win.connect('destroy', self.destroyed)
        win.connect('key-press-event', self.keys)
        self.theme = 'auto'
        self.sidebar = True
        self.path = self.stamp = None
        self.restore_y = 0
        self._build_toolbar()
        self._build_webview(view)
        self._build_search()
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        box.pack_start(self.search_row, False, False, 0)
        box.pack_start(self.view, True, True, 0)
        win.add(box)
        self.file_watch = None
        # Start WebKit navigation while GTK realizes the window and toolbar.
        if path is not None:
            self.open(path)
        win.show_all()

    def destroyed(self, win):
        if self.file_watch:
            self.file_watch.close()
            self.file_watch = None
        self.path = None
        manager = self.view.get_user_content_manager()
        manager.disconnect_by_func(self.sync_paper)
        manager.disconnect_by_func(self.copy_code)

    def _build_toolbar(self):
        bar = self.bar = Gtk.HeaderBar(show_close_button=True, title='MDView')
        self.win.set_titlebar(bar)

        def button(icon, tip, fn):
            b = Gtk.Button.new_from_icon_name(icon, Gtk.IconSize.BUTTON)
            b.set_tooltip_text(tip)
            b.connect('clicked', lambda *_: fn())
            bar.pack_start(b)

        button('document-open-symbolic', '打开 Ctrl+O', self.choose)
        button('document-edit-symbolic', '编辑 Markdown 源码 Ctrl+E', self.edit_file)
        button('sidebar-show-symbolic', '目录', self.toggle)
        button('weather-clear-night-symbolic', '切换浅色 / 深色', self.cycle)
        button('edit-find-symbolic', '查找 Ctrl+F', self.search)

    def _build_search(self):
        self.search_row = Gtk.Box(no_show_all=True, spacing=4)
        self.entry = Gtk.SearchEntry()
        self.entry.connect('stop-search', lambda *_: self.close_search())
        self.close_button = Gtk.Button.new_from_icon_name(
            'window-close-symbolic', Gtk.IconSize.BUTTON
        )
        self.close_button.set_tooltip_text('关闭搜索 Esc')
        self.close_button.connect('clicked', lambda *_: self.close_search())
        self.search_row.pack_start(self.entry, True, True, 0)
        self.search_row.pack_end(self.close_button, False, False, 0)
        self.find = self.view.get_find_controller()
        self.entry.connect('search-changed', self.query)
        self.entry.connect('activate', lambda *_: self.find.search_next())

    def _build_webview(self, view):
        view = self.view = view if view is not None else new_webview()
        # Painting an empty WebView can block GTK waiting for the web process.
        view.set_no_show_all(True)
        view.get_settings().set_allow_file_access_from_file_urls(True)
        view.get_settings().set_enable_write_console_messages_to_stdout(True)
        view.connect('decide-policy', self.policy)
        view.connect('scroll-event', self.scroll)
        view.connect('load-changed', self.loaded)
        manager = view.get_user_content_manager()
        manager.register_script_message_handler('paper')
        manager.connect('script-message-received::paper', self.sync_paper)
        manager.register_script_message_handler('copy')
        manager.connect('script-message-received::copy', self.copy_code)

    def copy_code(self, manager, result):
        clipboard = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD)
        clipboard.set_text(result.get_js_value().to_string(), -1)

    def js(self, script, callback=None):
        self.view.evaluate_javascript(script, -1, None, None, None, callback)

    def loaded(self, v, event):
        if event == W.LoadEvent.COMMITTED and not v.get_visible():
            v.show()
            if not self.entry.get_visible():
                v.grab_focus()
        elif event == W.LoadEvent.FINISHED and self.restore_y:
            # Text can already be scrolled while images load. Never undo that movement.
            self.js(f'if (window.scrollY === 0) window.scrollTo(0, {self.restore_y})')
            self.restore_y = 0

    def toggle(self):
        self.sidebar = not self.sidebar
        self.js("document.body.classList.toggle('sidebar')")

    def sync_paper(self, manager, result):
        # Fast scrolling can expose the WebView backing color between tiles.
        color = Gdk.RGBA()
        if color.parse(result.get_js_value().to_string()):
            self.view.set_background_color(color)

    def cycle(self):
        def remember(view, result):
            self.theme = view.evaluate_javascript_finish(result).to_string()

        self.js('cycleTheme()', remember)

    def edit_file(self):
        if not self.path:
            return
        file = Gio.File.new_for_path(str(self.path))
        try:
            _, raw, etag = file.load_contents(None)
            text = raw.decode('utf-8-sig')
            if '\x00' in text:
                raise ValueError('文件包含二进制内容，无法安全编辑。')
        except (GLib.Error, ValueError) as err:
            self.alert(self.win, str(err))
            return
        dlg = Gtk.Dialog(
            title='编辑 · ' + self.path.name,
            transient_for=self.win,
            modal=True,
            destroy_with_parent=True,
        )
        dlg.set_default_size(850, 650)
        dlg.add_button('取消', Gtk.ResponseType.CANCEL)
        dlg.add_button('保存并返回  Ctrl+S', Gtk.ResponseType.OK)
        scroll = Gtk.ScrolledWindow()
        editor = Gtk.TextView(
            monospace=True,
            wrap_mode=Gtk.WrapMode.WORD_CHAR,
            left_margin=20,
            right_margin=20,
            top_margin=16,
            bottom_margin=16,
        )
        buf = editor.get_buffer()
        buf.set_text(text.replace('\r\n', '\n'))
        buf.place_cursor(buf.get_start_iter())
        buf.set_modified(False)
        scroll.add(editor)
        dlg.get_content_area().pack_start(scroll, True, True, 0)

        def shortcut(_, e):
            if e.state & Gdk.ModifierType.CONTROL_MASK and e.keyval == Gdk.KEY_s:
                dlg.response(Gtk.ResponseType.OK)
                return True
            return False

        dlg.connect('key-press-event', shortcut)
        dlg.show_all()
        editor.grab_focus()
        try:
            while True:
                response = dlg.run()
                if not buf.get_modified():
                    break
                if response != Gtk.ResponseType.OK:
                    if self.alert(dlg, '放弃未保存的修改？', True):
                        break
                    continue
                updated = buf.get_text(*buf.get_bounds(), True)
                if '\r\n' in text and '\n' not in text.replace('\r\n', ''):
                    updated = updated.replace('\n', '\r\n')
                data = updated.encode('utf-8-sig' if raw.startswith(b'\xef\xbb\xbf') else 'utf-8')
                try:
                    if not file.query_exists(None):
                        raise FileNotFoundError('原文件已移走，未保存。')
                    file.replace_contents(data, etag, False, Gio.FileCreateFlags.NONE, None)
                    break
                except (GLib.Error, OSError) as err:
                    self.alert(dlg, '保存失败，请先复制保留修改。\n' + str(err))
        finally:
            dlg.destroy()
        self._reload_if_changed()

    def alert(self, parent, text, confirm=False):
        msg = Gtk.MessageDialog(
            transient_for=parent,
            modal=True,
            text=text,
            buttons=Gtk.ButtonsType.YES_NO if confirm else Gtk.ButtonsType.CLOSE,
        )
        response = msg.run()
        msg.destroy()
        return response == Gtk.ResponseType.YES

    def close_search(self):
        self.search_row.hide()
        self.entry.hide()
        self.find.search_finish()
        self.view.grab_focus()

    def search(self):
        if self.search_row.get_visible():
            self.close_search()
            return
        self.close_button.show()
        self.entry.show()
        self.search_row.show()
        self.entry.grab_focus()
        self.query(self.entry)

    def query(self, e):
        if e.get_visible() and e.get_text():
            self.find.search(
                e.get_text(), W.FindOptions.CASE_INSENSITIVE | W.FindOptions.WRAP_AROUND, 10000
            )
        else:
            self.find.search_finish()

    def zoom(self, d):
        self.view.set_zoom_level(max(0.5, min(3, self.view.get_zoom_level() + d)) if d else 1)

    def scroll(self, v, e):
        if not e.state & Gdk.ModifierType.CONTROL_MASK:
            return False
        dy = (
            e.get_scroll_deltas()[2]
            if e.direction == Gdk.ScrollDirection.SMOOTH
            else (-1 if e.direction == Gdk.ScrollDirection.UP else 1)
        )
        if dy:
            self.zoom(-0.1 if dy > 0 else 0.1)
        return True

    def keys(self, w, e):
        k = Gdk.keyval_name(e.keyval)
        if k == 'Escape' and self.search_row.get_visible():
            self.close_search()
            return True
        if not e.state & Gdk.ModifierType.CONTROL_MASK:
            return False
        actions = {
            'o': self.choose,
            'e': self.edit_file,
            'f': self.search,
            'w': w.destroy,
            'plus': lambda: self.zoom(0.1),
            'equal': lambda: self.zoom(0.1),
            'minus': lambda: self.zoom(-0.1),
            '0': lambda: self.zoom(0),
        }
        if k in actions:
            actions[k]()
            return True
        return False

    def choose(self):
        dlg = Gtk.FileChooserNative.new(
            '打开 Markdown', self.win, Gtk.FileChooserAction.OPEN, '打开', '取消'
        )
        if dlg.run() == Gtk.ResponseType.ACCEPT:
            self.open(Path(dlg.get_filename()))
        dlg.destroy()

    def policy(self, v, d, t):
        if t not in (
            W.PolicyDecisionType.NAVIGATION_ACTION,
            W.PolicyDecisionType.NEW_WINDOW_ACTION,
        ):
            return False
        action = d.get_navigation_action()
        if action.get_navigation_type() != W.NavigationType.LINK_CLICKED:
            return False
        d.ignore()
        uri = action.get_request().get_uri()
        url = urlsplit(uri)
        if url.scheme in ('http', 'https'):
            Gtk.show_uri_on_window(self.win, uri, Gdk.CURRENT_TIME)
        elif url.scheme == 'file':
            p = Path(unquote(url.path))
            if p.suffix.lower() in ('.md', '.markdown'):
                self.open(p)
            elif url.fragment:
                self.js(
                    'document.getElementById('
                    + json.dumps(unquote(url.fragment))
                    + ')?.scrollIntoView()'
                )
        return True

    def open(self, p, y=0):
        p = p.resolve()
        try:
            info = p.stat()
            text = p.read_text(encoding='utf-8-sig', errors='replace')
        except OSError as err:
            self.alert(self.win, str(err))
            return
        if p != self.path:
            if self.file_watch:
                self.file_watch.close()
            self.file_watch = FileWatch(p, self._reload_if_changed)
        self.path, self.stamp, self.restore_y = p, revision(info), y
        self.bar.set_title(p.name)
        html = render(text, self.theme, self.sidebar)
        policy = DEFAULT_ACCELERATION
        if info.st_size <= SMALL_DOCUMENT and '<img ' not in html:
            policy = W.HardwareAccelerationPolicy.NEVER
        self.view.get_settings().set_hardware_acceleration_policy(policy)
        self.view.load_html(html, p.parent.as_uri() + '/')

    def _reload_if_changed(self):
        watch, stamp = self.file_watch, self.stamp
        try:
            if not self.path or revision(self.path.stat()) == stamp:
                return
        except OSError:
            # The next creation event will retry a temporarily missing file.
            return

        def reload(view, result):
            if watch is self.file_watch and stamp == self.stamp:
                self.open(self.path, view.evaluate_javascript_finish(result).to_int32())

        self.js('scrollY', reload)
