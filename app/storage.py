"""Text file decoding and atomic saves for the desktop editor."""
import codecs
from dataclasses import dataclass
from pathlib import Path
import re

from gi.repository import Gio


@dataclass
class TextFile:
    path: Path | None = None
    etag: str | None = None
    encoding: str = 'utf-8'
    bom: bytes = b''
    newline: str = '\n'
    original: str = ''

    @property
    def text(self):
        return self.original.replace('\r\n', '\n').replace('\r', '\n')

    @classmethod
    def read(cls, path):
        path = Path(path).resolve()
        _, data, etag = Gio.File.new_for_path(str(path)).load_contents(None)
        encoding, bom = 'utf-8', b''
        for marker, charset in [(codecs.BOM_UTF32_LE, 'utf-32-le'), (codecs.BOM_UTF32_BE, 'utf-32-be'),
                                (codecs.BOM_UTF8, 'utf-8'), (codecs.BOM_UTF16_LE, 'utf-16-le'),
                                (codecs.BOM_UTF16_BE, 'utf-16-be')]:
            if data.startswith(marker):
                encoding, bom = charset, marker
                break
        text = data[len(bom):].decode(encoding)
        if '\x00' in text:
            raise ValueError('This file contains binary data.')
        first_break = re.search(r'\r\n|\r|\n', text)
        return cls(path, etag, encoding, bom, first_break[0] if first_break else '\n', text)

    def save(self, path, text):
        path = Path(path).resolve()
        content = self.original if text == self.text else text.replace('\n', self.newline)
        data = self.bom + content.encode(self.encoding)
        file = Gio.File.new_for_path(str(path))
        expected = self.etag if self.path == path else None
        _, etag = file.replace_contents(data, expected, False, Gio.FileCreateFlags.NONE, None)
        self.path, self.etag, self.original = path, etag, content
