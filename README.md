# Folio Markdown Editor

Folio is a standalone Linux desktop editor built with GTK, GtkSourceView, and WebKitGTK. Edit Markdown in a syntax-highlighted buffer, open a live split preview, or switch to a full-width reading view with a clickable outline. The Markdown parser, Mermaid renderer, and preview fonts ship with the app and work offline.

![Folio showing the source and live preview of the sample document](https://raw.githubusercontent.com/robit-man/folio-markdown/main/docs/folio-split.png)

## Install on Ubuntu 24.04

Download the desktop package from [GitHub Releases](https://github.com/robit-man/folio-markdown/releases/latest). Install the downloaded file with apt.

```sh
sudo apt install ./folio-markdown_1.0.0_all.deb
```

Launch **Folio Markdown Editor** from the application menu, or pass one or more filenames to the launcher.

```sh
folio-markdown README.md notes.md
```

### Install with npm

The npm package contains the same desktop application. On Ubuntu 24.04, install its system libraries and then the launcher.

```sh
sudo apt install python3-gi gir1.2-gtk-3.0 gir1.2-gtksource-300 gir1.2-webkit2-4.1
npm install --global folio-markdown
folio-markdown
```

## Editing and reading

- Open multiple documents in tabs, use native file dialogs, and drag files into the window.
- Switch among **Edit**, **Split**, and **Read**. Drag the divider to adjust the split.
- Find and replace text, undo or redo edits, and see line, column, and word counts.
- Preview headings, lists, tables, images, links, fenced code, and Mermaid diagrams. Use **Expand** on a diagram to inspect it at its natural size. Print the rendered document through the desktop print dialog.
- Open web links in the system browser. Local references open in Folio, including filenames with a line suffix such as `witness.h:246`. Relative paths resolve against the current document.
- Save files atomically. Folio checks for external changes before overwriting an open file and prompts before closing unsaved edits. It reads UTF-8 and BOM-marked Unicode text and keeps the original encoding. Edited files use the document’s first line-ending style.

On the first launch without a filename, Folio opens an editable copy of [What we built](examples/what-we-built.md). Choose **Open Sample Document** in the main menu to reopen it. The sample contains a three-participant sequence diagram, a five-row table, and 22 links. Its absolute file references point to the original author’s filesystem.

| Shortcut | Action |
| --- | --- |
| Ctrl+N / Ctrl+O | New document / Open |
| Ctrl+S / Ctrl+Shift+S | Save / Save As |
| Ctrl+1 / Ctrl+2 / Ctrl+3 | Edit / Split / Read |
| Ctrl+F / Ctrl+H | Find / Find and Replace |
| F3 / Shift+F3 | Next / previous match |
| Ctrl+Z / Ctrl+Shift+Z | Undo / Redo |
| Ctrl+P | Print the preview |
| Ctrl+W / Ctrl+Q | Close tab / Quit |

## Run from source

With the desktop libraries installed, run `./bin/folio-markdown` from this checkout. To install a desktop menu entry and launcher for the current user, run `make install-user`.

`make test` runs the GTK and WebKit integration tests under Xvfb. The tests exercise the supplied document, diagram rendering and recovery from an invalid diagram, live edits, search and replace, file links, printing, and byte-preserving saves. The test runner uses `xvfb` and `xauth`.

`make deb` builds the Ubuntu package in `dist/`. To regenerate the bundled preview dependencies and their notices, run `npm ci --ignore-scripts` followed by `npm run vendor`.
