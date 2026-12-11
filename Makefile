PREFIX ?= /usr/local
DATA = $(DESTDIR)$(PREFIX)/share
LIB = $(DATA)/folio-markdown

.PHONY: run test install install-user deb
run:
	./bin/folio-markdown

test:
	xvfb-run -a env GDK_BACKEND=x11 /usr/bin/python3 -m unittest discover -s tests -v

install:
	install -d "$(LIB)/app" "$(LIB)/bin" "$(LIB)/examples" "$(DESTDIR)$(PREFIX)/bin"
	install -m 755 bin/folio-markdown "$(LIB)/bin/"
	install -m 644 app/*.py app/folio-markdown.svg "$(LIB)/app/"
	cp -R app/preview "$(LIB)/app/"
	install -m 644 examples/markdown-sample.md "$(LIB)/examples/"
	install -m 644 THIRD-PARTY-NOTICES.txt "$(LIB)/"
	ln -sfn "../share/folio-markdown/bin/folio-markdown" "$(DESTDIR)$(PREFIX)/bin/folio-markdown"
	install -Dm644 app/folio-markdown.svg "$(DATA)/icons/hicolor/scalable/apps/folio-markdown.svg"
	install -Dm644 packaging/local.folio.MarkdownEditor.desktop "$(DATA)/applications/local.folio.MarkdownEditor.desktop"

install-user:
	$(MAKE) install PREFIX="$(HOME)/.local"
	sed -i 's|^Exec=folio-markdown|Exec="$(HOME)/.local/bin/folio-markdown"|' "$(HOME)/.local/share/applications/local.folio.MarkdownEditor.desktop"

deb:
	/usr/bin/python3 packaging/deb.py
