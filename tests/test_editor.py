"""Exercise the real GTK editor and WebKit renderer with the bundled document."""
import codecs
import json
from pathlib import Path
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'app'))
from main import Application
from window import Window, Gtk, Gio, GLib, EXAMPLE
from storage import TextFile


def wait_for(condition, seconds=15):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        while Gtk.events_pending():
            Gtk.main_iteration_do(False)
        if condition():
            return
        time.sleep(.015)
    raise AssertionError('Timed out waiting for ' + str(condition))


def javascript(view, expression):
    results = []
    def finished(view, task, _):
        try:
            value = view.evaluate_javascript_finish(task)
            results.append((True, json.loads(value.to_string())))
        except (ValueError, GLib.Error) as error:
            results.append((False, error))

    view.evaluate_javascript('JSON.stringify(' + expression + ')', -1, None, None, None, finished, None)
    wait_for(lambda: results)
    if not results[0][0]:
        raise results[0][1]
    return results[0][1]


class StorageTest(unittest.TestCase):
    def test_unicode_and_line_endings(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'notes.md'
            for bom, encoding in [(b'', 'utf-8'), (codecs.BOM_UTF8, 'utf-8'), (codecs.BOM_UTF16_LE, 'utf-16-le')]:
                raw = bom + 'one\r\ntwö\n三'.encode(encoding)
                path.write_bytes(raw)
                document = TextFile.read(path)
                self.assertEqual(document.text, 'one\ntwö\n三')
                document.save(path, document.text)
                self.assertEqual(path.read_bytes(), raw)
                document.save(path, 'ü\na\n')
                self.assertEqual(path.read_bytes(), bom + 'ü\r\na\r\n'.encode(encoding))

    def test_external_change_is_preserved(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'note.md'
            path.write_text('old')
            document = TextFile.read(path)
            time.sleep(.02)
            path.write_text('someone else’s edit')
            with self.assertRaises(GLib.Error) as error:
                document.save(path, 'my edit')
            self.assertTrue(error.exception.matches(Gio.io_error_quark(), Gio.IOErrorEnum.WRONG_ETAG))
            self.assertEqual(path.read_text(), 'someone else’s edit')


class DesktopTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = Application()
        cls.app.set_flags(Gio.ApplicationFlags.NON_UNIQUE)
        cls.app.register(None)

    def setUp(self):
        self.win = Window(self.app)
        self.win.show()
        self.addCleanup(self.win.destroy)

    def ready(self, doc):
        wait_for(lambda: doc.ready)
        wait_for(lambda: javascript(doc.preview, "document.querySelector('article').dataset.ready === 'true'"))

    def test_whole_sample(self):
        doc = self.win.example()
        requests = []
        doc.preview.connect('resource-load-started', lambda v, r, req: requests.append(req.get_uri()))
        self.ready(doc)
        data = javascript(doc.preview, """(() => {
          const a = document.querySelector('article'), svg = a.querySelector('figure svg');
          return {
            title: a.querySelector('h1').textContent, sections: a.querySelectorAll('h2').length,
            ordered: a.querySelectorAll('ol > li').length, bullets: a.querySelectorAll('ul > li').length,
            rows: a.querySelectorAll('tbody tr').length, columns: a.querySelectorAll('thead th').length,
            links: [...a.querySelectorAll('a')].map(link => link.getAttribute('href')),
            diagram: !!svg, labels: svg?.textContent, messages: svg?.querySelectorAll('.messageLine0, .messageLine1').length,
            strong: a.querySelector('strong').textContent, inline: a.querySelector('a code').textContent,
            outline: document.querySelectorAll('#outline a').length,
            end: a.lastElementChild.textContent, overflow: document.documentElement.scrollWidth > innerWidth
          }
        })()""")
        self.assertEqual(data['title'], 'What we built')
        self.assertEqual((data['sections'], data['ordered'], data['bullets']), (4, 3, 3))
        self.assertEqual((data['rows'], data['columns'], data['outline']), (5, 2, 5))
        self.assertEqual(len(data['links']), 22)
        self.assertIn('/home/roko/Documents/Projects/Adjacent/esp-tty/node.ino:1465', data['links'])
        self.assertEqual(data['strong'], 'same private 64-hex key')
        self.assertEqual(data['inline'], 'robit/esp-tty-microvalidator')
        self.assertTrue(data['diagram'])
        self.assertEqual(data['messages'], 8)
        for label in ('NOCLIP operator', "User's ESP32-C6", 'LittleFS', 'Signed storage receipt'):
            self.assertIn(label, data['labels'])
        self.assertTrue(data['end'].endswith('hardware users control.'))
        self.assertFalse(data['overflow'])
        self.assertFalse(any(uri.startswith(('http:', 'https:')) for uri in requests))
        doc.js("document.querySelector('figure button').click()")
        self.assertTrue(javascript(doc.preview, "!!document.querySelector('dialog[open] svg')"))
        doc.js("document.querySelector('#close-diagram').click()")
        wait_for(lambda: javascript(doc.preview, "!!document.querySelector('figure svg')"))
        self.win.change_mode('Split')
        wait_for(lambda: javascript(doc.preview, 'innerWidth < 840'))
        self.assertFalse(javascript(doc.preview, 'document.documentElement.scrollWidth > innerWidth'))
        with tempfile.TemporaryDirectory() as folder:
            destination = Path(folder) / 'roundtrip.md'
            with patch.object(self.win, 'file_dialog', return_value=[destination]):
                self.assertTrue(self.win.save())
            self.assertEqual(destination.read_bytes(), EXAMPLE.read_bytes())

    def test_edit_find_save_and_follow_local_link(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'draft.md'
            path.write_text('# Before\n\ncat cat\n\n[Source](notes%20file.txt:3)')
            target = path.parent / 'notes file.txt'
            target.write_text('one\ntwo\nthree\n')
            doc = self.win.open_path(path)
            self.ready(doc)
            self.win.find(replace=True)
            self.win.query.set_text('cat')
            self.win.replacement.set_text('dog')
            self.win.replace_all()
            self.assertIn('dog dog', doc.text())
            self.win.history(False)
            self.assertIn('cat cat', doc.text())
            self.win.history(True)
            self.assertIn('dog dog', doc.text())
            self.win.hide_search()
            wait_for(lambda: javascript(doc.preview, "document.querySelector('article').textContent.includes('dog dog')"))
            with patch.object(self.win, 'ask', return_value=Gtk.ResponseType.CANCEL):
                self.win.close_tab(doc)
                self.assertIs(self.win.active, doc)
            self.assertTrue(self.win.save())
            self.assertIn('dog dog', path.read_text())
            doc.js("document.querySelector('article a').click()")
            wait_for(lambda: self.win.active != doc)
            linked = self.win.active
            self.assertEqual(linked.file.path, target)
            self.assertEqual(linked.buffer.get_iter_at_mark(linked.buffer.get_insert()).get_line(), 2)
            self.win.close_tab()
            self.assertIs(self.win.active, doc)
            self.assertFalse(doc.buffer.get_modified())

    def test_print_from_edit_mode(self):
        doc = self.win.new()
        doc.buffer.set_text('# Printed document')
        doc.ensure_preview()
        printed = []
        def capture_print(view, operation):
            printed.append(operation)
            return True
        doc.preview.connect('print', capture_print)
        self.win.print_document()
        wait_for(lambda: printed)
        self.assertEqual(javascript(doc.preview, "document.querySelector('h1').textContent"), 'Printed document')

    def test_invalid_then_corrected_diagram(self):
        doc = self.win.new()
        self.win.change_mode('Split')
        doc.buffer.set_text('# A\n\n```mermaid\nnot-a-diagram\n```\n\nStill readable')
        self.ready(doc)
        wait_for(lambda: javascript(doc.preview, "!!document.querySelector('.diagram-error')"))
        self.assertTrue(javascript(doc.preview, "document.querySelector('article').textContent.includes('Still readable')"))
        doc.buffer.set_text('# B\n\n```mermaid\nflowchart LR\n  A --> B\n```')
        wait_for(lambda: javascript(doc.preview, "!!document.querySelector('.diagram svg')"))
        self.assertEqual(javascript(doc.preview, "document.querySelector('h1').textContent"), 'B')
