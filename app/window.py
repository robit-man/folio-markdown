from pathlib import Path

from document import Document, ROOT
from storage import TextFile
from gi.repository import WebKit2, Gtk, Gdk, GLib, Gio, Pango

EXAMPLE = ROOT.parent / 'examples/markdown-sample.md'
MODES = ('Edit', 'Split', 'Read')


def icon(name):
    return Gtk.Image.new_from_icon_name(name + '-symbolic', Gtk.IconSize.BUTTON)


def button(label, hint, action, image=None):
    widget = Gtk.Button(label=label)
    if image:
        widget.set_image(icon(image))
        widget.set_always_show_image(True)
    widget.set_tooltip_text(hint)
    widget.get_accessible().set_name(hint)
    widget.connect('clicked', lambda *_: action())
    return widget


class Window(Gtk.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title='Folio')
        self.web_context = WebKit2.WebContext.new_ephemeral()
        self.set_default_size(1180, 810)
        self.set_size_request(560, 360)
        self.set_icon_from_file(str(ROOT / 'folio-markdown.svg'))
        self.counter = 0
        self.labels = {}
        self.mode_buttons = {}
        self.switching = False
        self.notebook = Gtk.Notebook(scrollable=True, show_border=False)
        self.notebook.connect('switch-page', self.on_switch)
        self.header = Gtk.HeaderBar(show_close_button=True)
        self.header.pack_start(button('Open', 'Open a file (Ctrl+O)', self.open_dialog, 'document-open'))
        self.header.pack_start(button(None, 'New document (Ctrl+N)', self.new, 'document-new'))
        modes = Gtk.Box()
        modes.get_style_context().add_class('linked')
        for index, mode in enumerate(MODES):
            toggle = Gtk.ToggleButton(label=mode)
            toggle.set_tooltip_text(f'{mode} view (Ctrl+{index + 1})')
            toggle.connect('clicked', self.on_mode_click, mode)
            modes.add(toggle)
            self.mode_buttons[mode] = toggle
        self.header.set_custom_title(modes)
        self.set_titlebar(self.header)
        self.install_actions(app)
        menu_button = Gtk.MenuButton()
        menu_button.set_image(icon('open-menu'))
        menu_button.set_tooltip_text('Main menu')
        menu_button.set_menu_model(self.menu_model())
        self.header.pack_end(menu_button)
        self.header.pack_end(button('Save', 'Save (Ctrl+S)', self.save))
        self.header.pack_end(button(None, 'Find (Ctrl+F)', self.find, 'edit-find'))

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.add(box)
        self.searchbar = self.build_searchbar()
        box.pack_start(self.searchbar, False, False, 0)
        box.pack_start(self.notebook, True, True, 0)
        footer = Gtk.Box(spacing=18)
        footer.get_style_context().add_class('folio-status')
        self.word_count = Gtk.Label(xalign=0)
        self.position = Gtk.Label()
        self.encoding = Gtk.Label()
        footer.pack_start(self.word_count, True, True, 0)
        footer.pack_end(self.encoding, False, False, 0)
        footer.pack_end(self.position, False, False, 0)
        box.pack_end(footer, False, False, 0)
        self.header.show_all()
        box.show_all()
        self.searchbar.hide()
        self.connect('delete-event', self.on_delete)
        self.connect('key-press-event', self.on_key)
        self.connect('style-updated', self.on_theme)
        self.connect('drag-data-received', self.on_drop)
        self.drag_dest_set(Gtk.DestDefaults.ALL, [], Gdk.DragAction.COPY)
        self.drag_dest_add_uri_targets()

    @property
    def active(self):
        return self.notebook.get_nth_page(self.notebook.get_current_page())

    def install_actions(self, app):
        actions = [
            ('new', self.new, ['<Primary>n']), ('open', self.open_dialog, ['<Primary>o']),
            ('save', self.save, ['<Primary>s']), ('save-as', lambda: self.save(as_new=True), ['<Primary><Shift>s']),
            ('print', self.print_document, ['<Primary>p']),
            ('close', self.close_tab, ['<Primary>w']), ('quit', self.close, ['<Primary>q']),
            ('find', self.find, ['<Primary>f']), ('replace', lambda: self.find(True), ['<Primary>h']),
            ('find-next', self.find_next, ['<Primary>g', 'F3']),
            ('find-prev', lambda: self.find_next(True), ['<Primary><Shift>g', '<Shift>F3']),
            ('undo', lambda: self.history(False), ['<Primary>z']),
            ('redo', lambda: self.history(True), ['<Primary><Shift>z', '<Primary>y']),
            ('sample', self.example, []),
        ]
        for i, mode in enumerate(MODES):
            actions.append((mode.lower(), lambda mode=mode: self.change_mode(mode), [f'<Primary>{i + 1}']))
        for name, callback, accelerators in actions:
            action = Gio.SimpleAction.new(name, None)
            action.connect('activate', lambda *_, cb=callback: cb())
            self.add_action(action)
            app.set_accels_for_action('win.' + name, accelerators)

    def menu_model(self):
        menu = Gio.Menu()
        for entries in [
            [('New Document', 'new'), ('Open…', 'open'), ('Save', 'save'), ('Save As…', 'save-as'), ('Print…', 'print')],
            [('Undo', 'undo'), ('Redo', 'redo'), ('Find…', 'find'), ('Find and Replace…', 'replace')],
            [('Open Sample Document', 'sample'), ('Close Tab', 'close'), ('Quit', 'quit')]
        ]:
            section = Gio.Menu()
            for label, action in entries:
                section.append(label, 'win.' + action)
            menu.append_section(None, section)
        return menu

    def new(self):
        self.counter += 1
        return self.add_document(TextFile(), f'Untitled {self.counter}.md', 'Edit')

    def example(self):
        data = TextFile.read(EXAMPLE)
        data.path = data.etag = None
        return self.add_document(data, EXAMPLE.name, 'Read')

    def add_document(self, file, name, mode):
        doc = Document(self, file, name, mode)
        tab = Gtk.Box(spacing=8)
        label = Gtk.Label(label=name, ellipsize=Pango.EllipsizeMode.MIDDLE, max_width_chars=32)
        tab.pack_start(icon('text-x-generic'), False, False, 0)
        tab.pack_start(label, True, True, 0)
        close = button(None, 'Close tab', lambda: self.close_tab(doc), 'window-close')
        close.set_relief(Gtk.ReliefStyle.NONE)
        close.get_style_context().add_class('tab-close')
        tab.pack_end(close, False, False, 0)
        tab.show_all()
        self.labels[doc] = label
        page = self.notebook.append_page(doc, tab)
        self.notebook.set_tab_reorderable(doc, True)
        self.notebook.set_current_page(page)
        self.update_title(doc)
        return doc

    def on_switch(self, notebook, doc, index):
        self.reflect_mode(doc)
        self.update_status(doc, switching=True)
        self.set_title(doc.name + ' — Folio')
        self.searchbar.hide()
        self.sync_history(doc)
        for other in self.labels:
            other.search_settings.set_search_text(None)
        GLib.idle_add(self.focus_document, doc)

    def focus_document(self, doc):
        if self.active == doc and not self.searchbar.get_visible():
            (doc.preview if doc.mode == 'Read' else doc.editor).grab_focus()
        return False

    def print_document(self):
        doc = self.active
        if doc.mode == 'Edit':
            self.change_mode('Split')
        doc.print_preview()

    def sync_history(self, doc):
        self.lookup_action('undo').set_enabled(doc.buffer.can_undo())
        self.lookup_action('redo').set_enabled(doc.buffer.can_redo())

    def update_title(self, doc):
        label = self.labels.get(doc)
        if not label:
            return
        name = ('• ' if doc.buffer.get_modified() else '') + doc.name
        label.set_text(name)
        label.set_width_chars(min(28, max(8, len(name))))
        label.set_tooltip_text(str(doc.file.path or doc.name))
        if self.active == doc:
            self.set_title(name + ' — Folio')
            self.sync_history(doc)

    def update_status(self, doc, switching=False):
        if not switching and self.active != doc:
            return
        self.word_count.set_text(f'{doc.words:,} words')
        point = doc.buffer.get_iter_at_mark(doc.buffer.get_insert())
        self.position.set_text(f'Ln {point.get_line() + 1}, Col {point.get_line_offset() + 1}')
        self.position.set_visible(doc.mode != 'Read')
        self.encoding.set_text(doc.file.encoding.upper())
        self.sync_history(doc)

    def reflect_mode(self, doc):
        self.switching = True
        for mode, widget in self.mode_buttons.items():
            widget.set_active(mode == doc.mode)
        self.switching = False

    def on_mode_click(self, widget, mode):
        if not self.switching and self.active:
            self.change_mode(mode)

    def change_mode(self, mode):
        doc = self.active
        if doc:
            doc.set_mode(mode)
            self.reflect_mode(doc)
            self.update_status(doc)
            if mode == 'Read':
                self.hide_search()
                doc.preview.grab_focus()
            else:
                doc.editor.grab_focus()

    def on_theme(self, *_):
        for doc in self.labels:
            doc.apply_theme()

    def build_searchbar(self):
        bar = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        bar.get_style_context().add_class('folio-search')
        row = Gtk.Box(spacing=5)
        bar.pack_start(row, False, False, 0)
        self.query = Gtk.SearchEntry(placeholder_text='Find in document')
        self.query.set_width_chars(22)
        self.query.connect('changed', self.query_changed)
        self.query.connect('activate', lambda *_: self.find_next())
        self.query.connect('stop-search', lambda *_: self.hide_search())
        row.pack_start(self.query, False, False, 0)
        row.pack_start(button(None, 'Previous match', lambda: self.find_next(True), 'go-up'), False, False, 0)
        row.pack_start(button(None, 'Next match', self.find_next, 'go-down'), False, False, 0)
        self.match_count = Gtk.Label(xalign=0)
        row.pack_start(self.match_count, True, True, 5)
        row.pack_end(button(None, 'Close search', self.hide_search, 'window-close'), False, False, 0)
        self.replace_row = Gtk.Box(spacing=5)
        self.replacement = Gtk.Entry(placeholder_text='Replace with')
        self.replacement.set_width_chars(22)
        self.replace_row.pack_start(self.replacement, False, False, 0)
        self.replace_row.pack_start(button('Replace', 'Replace selection', self.replace_match), False, False, 0)
        self.replace_row.pack_start(button('Replace All', 'Replace all matches', self.replace_all), False, False, 0)
        bar.pack_start(self.replace_row, False, False, 0)
        return bar

    def hide_search(self):
        self.searchbar.hide()
        if self.active:
            self.active.search_settings.set_search_text(None)
            if self.active.mode != 'Read':
                self.active.editor.grab_focus()

    def find(self, replace=False):
        doc = self.active
        if not doc:
            return
        if doc.mode == 'Read':
            self.change_mode('Split')
        selection = doc.buffer.get_selection_bounds()
        self.searchbar.show()
        self.replace_row.set_visible(replace)
        if selection:
            term = doc.buffer.get_text(*selection, True)
            if '\n' not in term:
                self.query.set_text(term)
        self.query_changed()
        self.query.grab_focus()
        self.query.select_region(0, -1)

    def query_changed(self, *_):
        if self.active and self.searchbar.get_visible():
            self.active.search_settings.set_search_text(self.query.get_text() or None)
            self.update_search(self.active)
            self.find_next(from_start=True)

    def update_search(self, doc):
        if self.active == doc and self.searchbar.get_visible():
            count = doc.search.get_occurrences_count()
            self.match_count.set_text('' if count < 0 or not self.query.get_text() else
                                      f'{count} match' if count == 1 else f'{count} matches')

    def find_next(self, backwards=False, from_start=False):
        doc = self.active
        if not self.searchbar.get_visible():
            self.find()
            return
        if not doc or not self.query.get_text():
            return
        selection = doc.buffer.get_selection_bounds()
        point = doc.buffer.get_iter_at_mark(doc.buffer.get_insert())
        if selection:
            point = selection[0 if backwards or from_start else 1]
        search = doc.search.backward if backwards else doc.search.forward
        found, start, end, _ = search(point)
        if found:
            doc.buffer.select_range(start, end)
            doc.editor.scroll_to_mark(doc.buffer.get_insert(), .15, False, 0, 0)

    def replace_match(self):
        doc = self.active
        selected = doc.buffer.get_selection_bounds()
        if selected and doc.search.get_occurrence_position(*selected) > 0:
            doc.search.replace(*selected, self.replacement.get_text(), -1)
        self.find_next()

    def replace_all(self):
        if self.query.get_text():
            self.active.search.replace_all(self.replacement.get_text(), -1)

    def history(self, redo):
        doc = self.active
        if doc.mode == 'Read':
            self.change_mode('Split')
        if redo and doc.buffer.can_redo():
            doc.buffer.redo()
        elif not redo and doc.buffer.can_undo():
            doc.buffer.undo()
        self.sync_history(doc)

    def on_key(self, widget, event):
        if event.keyval == Gdk.KEY_Escape and self.searchbar.get_visible():
            self.hide_search()
            return True
        return False

    def file_dialog(self, saving, doc=None):
        action = Gtk.FileChooserAction.SAVE if saving else Gtk.FileChooserAction.OPEN
        dialog = Gtk.FileChooserNative.new('Save Markdown file' if saving else 'Open document', self,
                                           action, '_Save' if saving else '_Open', '_Cancel')
        dialog.set_modal(True)
        if saving:
            dialog.set_do_overwrite_confirmation(True)
            dialog.set_current_name(doc.name)
        else:
            dialog.set_select_multiple(True)
        if doc and doc.file.path:
            dialog.set_current_folder(str(doc.file.path.parent))
        for name, patterns in [('Documents', ('*.md', '*.markdown', '*.mdown', '*.txt')), ('All files', ('*',))]:
            filt = Gtk.FileFilter()
            filt.set_name(name)
            for pattern in patterns:
                filt.add_pattern(pattern)
            dialog.add_filter(filt)
        paths = dialog.get_filenames() if dialog.run() == Gtk.ResponseType.ACCEPT else []
        dialog.destroy()
        return [Path(p) for p in paths]

    def open_dialog(self):
        for path in self.file_dialog(False, self.active):
            self.open_path(path)

    def open_path(self, path, line=None, anchor=''):
        try:
            path = Path(path).resolve()
            doc = next((d for d in self.labels if d.file.path == path), None)
            if doc:
                self.notebook.set_current_page(self.notebook.page_num(doc))
            else:
                data = TextFile.read(path)
                mode = 'Split' if path.suffix.lower() in ('.md', '.markdown', '.mdown') else 'Edit'
                doc = self.add_document(data, path.name, mode)
            if line is not None:
                doc.goto_line(line)
            elif anchor:
                self.change_mode('Read')
                doc.go_to_anchor(anchor)
            return doc
        except (ValueError, OSError, GLib.Error) as error:
            self.message('Could not open document', f'{path}\n\n{error}')

    def save(self, doc=None, as_new=False):
        doc = doc or self.active
        if not doc:
            return False
        path = doc.file.path
        if as_new or path is None:
            paths = self.file_dialog(True, doc)
            if not paths:
                return False
            path = paths[0].resolve()
        if any(other is not doc and other.file.path == path for other in self.labels):
            self.message('File is already open', 'Choose another filename or save from its existing tab.')
            return False
        try:
            doc.file.save(path, doc.text())
        except GLib.Error as error:
            if error.matches(Gio.io_error_quark(), Gio.IOErrorEnum.WRONG_ETAG):
                answer = self.ask('The file has changed on disk', 'Save your edits to another file.',
                                  [('Cancel', Gtk.ResponseType.CANCEL), ('Save As…', Gtk.ResponseType.ACCEPT)])
                return self.save(doc, as_new=True) if answer == Gtk.ResponseType.ACCEPT else False
            self.message('Could not save document', str(error))
            return False
        except (OSError, ValueError) as error:
            self.message('Could not save document', str(error))
            return False
        doc.refresh_language()
        doc.buffer.set_modified(False)
        self.update_title(doc)
        doc.render()
        return True

    def ask(self, title, detail, choices):
        dialog = Gtk.MessageDialog(transient_for=self, modal=True, destroy_with_parent=True,
                                   message_type=Gtk.MessageType.QUESTION, text=title)
        dialog.format_secondary_text(detail)
        for label, response in choices:
            dialog.add_button(label, response)
        dialog.set_default_response(Gtk.ResponseType.CANCEL)
        answer = dialog.run()
        dialog.destroy()
        return answer

    def message(self, title, detail):
        dialog = Gtk.MessageDialog(transient_for=self, modal=True, destroy_with_parent=True,
                                   message_type=Gtk.MessageType.INFO, buttons=Gtk.ButtonsType.CLOSE, text=title)
        dialog.format_secondary_text(detail)
        dialog.run()
        dialog.destroy()

    def may_close(self, doc):
        if not doc.buffer.get_modified():
            return True
        answer = self.ask(f'Save changes to “{doc.name}”?', 'Your edits have not been saved.',
                          [('Discard', Gtk.ResponseType.REJECT), ('Cancel', Gtk.ResponseType.CANCEL),
                           ('Save', Gtk.ResponseType.ACCEPT)])
        return answer == Gtk.ResponseType.REJECT or (answer == Gtk.ResponseType.ACCEPT and self.save(doc))

    def close_tab(self, doc=None):
        doc = doc or self.active
        if doc and self.may_close(doc):
            del self.labels[doc]
            doc.destroy()
            if not self.labels:
                self.destroy()

    def on_delete(self, *_):
        return any(not self.may_close(doc) for doc in list(self.labels))

    def on_drop(self, widget, context, x, y, data, info, time):
        opened = False
        for uri in data.get_uris() or []:
            path = Gio.File.new_for_uri(uri).get_path()
            if path:
                opened = bool(self.open_path(path)) or opened
        Gtk.drag_finish(context, opened, False, time)
