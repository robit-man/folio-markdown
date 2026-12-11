from pathlib import Path
import sys

from window import Window, Gtk, Gdk, Gio, GLib, ROOT

APP_ID = 'local.folio.MarkdownEditor'


class Application(Gtk.Application):
    def __init__(self):
        super().__init__(application_id=APP_ID, flags=Gio.ApplicationFlags.HANDLES_OPEN)

    def do_startup(self):
        Gtk.Application.do_startup(self)
        GLib.set_application_name('Folio')
        Gtk.Window.set_default_icon_from_file(str(ROOT / 'folio-markdown.svg'))
        schema = Gio.SettingsSchemaSource.get_default().lookup('org.gnome.desktop.interface', True)
        if schema and schema.has_key('color-scheme'):
            self.interface = Gio.Settings.new_full(schema, None, None)
            self.interface.connect('changed::color-scheme', self.follow_color_scheme)
            self.follow_color_scheme(self.interface)
        css = Gtk.CssProvider()
        css.load_from_data(b"""
          .folio-status { padding: 5px 16px; border-top: 1px solid alpha(currentColor,.13); font-size: .88em; }
          .folio-search { padding: 6px 12px; }
          button.tab-close { padding: 1px; min-height: 18px; min-width: 18px; }
          headerbar .linked button { padding-left: 16px; padding-right: 16px; }
        """)
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)

    def follow_color_scheme(self, settings, *_):
        Gtk.Settings.get_default().set_property('gtk-application-prefer-dark-theme',
                                               settings.get_string('color-scheme') == 'prefer-dark')

    def do_activate(self):
        win = self.get_active_window()
        if not win:
            win = Window(self)
            marker = Path(GLib.get_user_config_dir()) / 'folio-markdown/seen-example'
            if marker.exists():
                win.new()
            else:
                win.example()
                try:
                    marker.parent.mkdir(parents=True, exist_ok=True)
                    marker.touch()
                except OSError:
                    pass
        win.present()

    def do_open(self, files, count, hint):
        win = self.get_active_window() or Window(self)
        win.show()
        for file in files:
            path = file.get_path()
            if path:
                win.open_path(path)
            else:
                win.message('Could not open document', 'Choose a file on a mounted filesystem.')
        if not win.active:
            win.new()
        win.present()


def run():
    GLib.set_prgname('folio-markdown')
    return Application().run(sys.argv)
