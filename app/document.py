import json
from pathlib import Path
from urllib.parse import unquote, urlsplit
import re

import gi
gi.require_version('Gtk', '3.0')
gi.require_version('GtkSource', '300')
gi.require_version('WebKit2', '4.1')
from gi.repository import Gtk, GtkSource, WebKit2, Gdk, GLib

from storage import TextFile

ROOT = Path(__file__).resolve().parent
PREVIEW = (ROOT / 'preview/index.html').as_uri()


class Document(Gtk.Paned):
    """A source buffer and its live, independently scrollable preview."""

    def __init__(self, window, file, name, mode):
        super().__init__(orientation=Gtk.Orientation.HORIZONTAL)
        self.window, self.file, self.name = window, file, name
        self.mode, self.preview, self.ready = mode, None, False
        self.pending, self.pending_anchor = 0, ''
        self.pending_print = False
        self.words = 0
        self.buffer = GtkSource.Buffer()
        self.buffer.begin_not_undoable_action()
        self.buffer.set_text(file.text)
        self.buffer.end_not_undoable_action()
        self.buffer.set_modified(False)
        self.buffer.place_cursor(self.buffer.get_start_iter())
        self.editor = GtkSource.View.new_with_buffer(self.buffer)
        self.editor.set_monospace(True)
        self.editor.set_show_line_numbers(True)
        self.editor.set_auto_indent(True)
        self.editor.set_tab_width(4)
        self.editor.set_insert_spaces_instead_of_tabs(True)
        self.editor.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
        self.editor.set_left_margin(14)
        self.editor.set_right_margin(18)
        self.editor.set_top_margin(18)
        self.editor.set_bottom_margin(24)
        self.editor.set_pixels_below_lines(3)
        self.editor.get_accessible().set_name('Markdown source')
        self.source_pane = Gtk.ScrolledWindow()
        self.source_pane.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
        self.source_pane.add(self.editor)
        self.pack1(self.source_pane, True, False)
        self.refresh_language()
        self.search_settings = GtkSource.SearchSettings(wrap_around=True)
        self.search = GtkSource.SearchContext.new(self.buffer, self.search_settings)
        self.search.connect('notify::occurrences-count', lambda *_: window.update_search(self))
        self.buffer.connect('changed', self.on_change)
        self.buffer.connect('modified-changed', lambda *_: window.update_title(self))
        self.buffer.connect('notify::cursor-position', lambda *_: window.update_status(self))
        self.connect('destroy', self.on_destroy)
        self.first_split = True
        self.connect('size-allocate', self.on_size)
        self.show_all()
        self.set_mode(mode)
        self.apply_theme()
        self.refresh()

    def text(self):
        return self.buffer.get_text(*self.buffer.get_bounds(), True)

    def refresh_language(self):
        self.name = self.file.path.name if self.file.path else self.name
        manager = GtkSource.LanguageManager.get_default()
        language = manager.guess_language(str(self.file.path), None) if self.file.path else None
        self.buffer.set_language(language or manager.get_language('markdown'))

    def apply_theme(self):
        color = self.window.get_style_context().get_color(Gtk.StateFlags.NORMAL)
        self.dark = color.red * .299 + color.green * .587 + color.blue * .114 > .65
        manager = GtkSource.StyleSchemeManager.get_default()
        scheme = manager.get_scheme('Yaru-dark' if self.dark else 'Yaru')
        self.buffer.set_style_scheme(scheme or manager.get_scheme('oblivion' if self.dark else 'classic'))
        if self.preview:
            background = Gdk.RGBA()
            background.parse('#1c211f' if self.dark else '#fcfbf8')
            self.preview.set_background_color(background)
        self.render()

    def on_size(self, widget, rect):
        if self.first_split and self.mode == 'Split' and rect.width > 300:
            self.first_split = False
            self.set_position(int(rect.width * .45))

    def ensure_preview(self):
        if self.preview:
            return
        manager = WebKit2.UserContentManager()
        manager.register_script_message_handler('link')
        manager.connect('script-message-received::link', self.on_link)
        self.preview = WebKit2.WebView(user_content_manager=manager, web_context=self.window.web_context)
        self.preview.set_settings(WebKit2.Settings(
            enable_html5_local_storage=False,
            javascript_can_open_windows_automatically=False,
            allow_universal_access_from_file_urls=False,
            hardware_acceleration_policy=WebKit2.HardwareAccelerationPolicy.NEVER))
        self.preview.connect('decide-policy', self.on_policy)
        self.preview.connect('load-changed', self.on_load)
        self.preview.connect('create', lambda *_: None)
        self.preview.connect('context-menu', lambda *_: True)
        self.pack2(self.preview, True, False)
        self.preview.show()
        self.preview.load_uri(PREVIEW)

    def on_policy(self, view, decision, kind):
        if kind in (WebKit2.PolicyDecisionType.NAVIGATION_ACTION, WebKit2.PolicyDecisionType.NEW_WINDOW_ACTION):
            action = decision.get_navigation_action()
            uri = action.get_request().get_uri()
            if kind == WebKit2.PolicyDecisionType.NEW_WINDOW_ACTION or uri != PREVIEW:
                decision.ignore()
                return True
        return False

    def on_link(self, manager, result):
        href = result.get_js_value().to_string()
        try:
            # A bare filename plus a line number also looks like a URI scheme.
            if re.fullmatch(r'[^/:?#]+:\d+(?:#.*)?', href):
                href = './' + href
            link = urlsplit(href)
            if link.scheme in ('https', 'http', 'mailto'):
                Gtk.show_uri_on_window(self.window, href, Gtk.get_current_event_time())
                return
            if link.scheme not in ('', 'file') or link.netloc not in ('', 'localhost'):
                raise ValueError('This link does not identify a local file or a web address.')
            raw = unquote(link.path)
            base = self.file.path.parent if self.file.path else Path.home()
            path = base / raw
            line = None
            # A real filename ending in a colon and digits takes precedence.
            match = re.fullmatch(r'(.+):(\d+)', raw)
            if match and not path.exists():
                path, line = base / match[1], int(match[2])
            if not path.is_file():
                raise ValueError(f'The referenced file is unavailable on this computer.\n\n{path}')
            self.window.open_path(path, line=line, anchor=unquote(link.fragment))
        except (ValueError, OSError, GLib.Error) as error:
            self.window.message('Could not open the link', str(error))

    def on_load(self, view, event):
        if event == WebKit2.LoadEvent.FINISHED:
            self.ready = True
            self.render()
            if self.pending_print:
                self.print_preview()
            if self.pending_anchor:
                self.go_to_anchor(self.pending_anchor)

    def set_mode(self, mode):
        self.mode = mode
        if mode != 'Edit':
            self.ensure_preview()
        self.source_pane.set_visible(mode != 'Read')
        if self.preview:
            self.preview.set_visible(mode != 'Edit')
        if mode != 'Edit' and self.ready:
            self.render()

    def render(self, text=None):
        if not self.ready or self.mode == 'Edit' or not hasattr(self, 'dark'):
            return
        base = self.file.path or Path.home() / 'Untitled.md'
        args = [self.text() if text is None else text, base.as_uri(), self.dark]
        # Return a primitive to WebKit; diagram layout continues asynchronously.
        self.js('window.renderDocument(...' + json.dumps(args) + '); void 0')

    def js(self, script):
        self.preview.evaluate_javascript(script, -1, None, None, None, None, None)

    def print_preview(self):
        self.pending_print = not self.ready
        if self.ready:
            self.render()
            self.js('window.printWhenReady(); void 0')

    def go_to_anchor(self, anchor):
        self.pending_anchor = '' if self.ready else anchor
        if self.ready:
            self.js('window.goToAnchor(' + json.dumps(anchor) + ')')

    def on_change(self, *_):
        if self.pending:
            GLib.source_remove(self.pending)
        self.pending = GLib.timeout_add(160, self.refresh)

    def refresh(self):
        self.pending = 0
        text = self.text()
        self.words = len(text.split())
        self.window.update_status(self)
        self.render(text)
        return False

    def on_destroy(self, *_):
        if self.pending:
            GLib.source_remove(self.pending)
            self.pending = 0

    def goto_line(self, line):
        if self.mode == 'Read':
            self.window.change_mode('Split')
        target = self.buffer.get_iter_at_line(min(max(line - 1, 0), self.buffer.get_line_count() - 1))
        self.buffer.place_cursor(target)
        self.editor.scroll_to_mark(self.buffer.get_insert(), .1, True, 0, .25)
        self.editor.grab_focus()
