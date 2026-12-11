"""Build an architecture-independent Ubuntu desktop package from bundled assets."""
import json
from pathlib import Path
import subprocess
import tempfile

root = Path(__file__).resolve().parents[1]
meta = json.loads((root / 'package.json').read_text())
target = root / 'dist' / f'folio-markdown_{meta["version"]}_all.deb'
target.parent.mkdir(exist_ok=True)
with tempfile.TemporaryDirectory(prefix='folio-deb-') as temp:
    stage = Path(temp)
    subprocess.run(['make', 'install', 'PREFIX=/usr', f'DESTDIR={stage}'], cwd=root, check=True)
    control = stage / 'DEBIAN/control'
    control.parent.mkdir()
    control.write_text(f'''Package: folio-markdown
Version: {meta["version"]}
Architecture: all
Section: editors
Priority: optional
Maintainer: robit-man <robit-man@users.noreply.github.com>
Depends: python3 (>= 3.10), python3-gi, gir1.2-gtk-3.0, gir1.2-gtksource-300, gir1.2-webkit2-4.1
Description: Desktop Markdown editor with live previews and offline Mermaid diagrams
''')
    subprocess.run(['dpkg-deb', '--root-owner-group', '--build', stage, target], check=True)
