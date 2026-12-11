import { copyFile, mkdir } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
import path from 'node:path';

const root = fileURLToPath(new URL('../', import.meta.url));
const target = path.join(root, 'app/preview/vendor');
await mkdir(target, { recursive: true });
const files = [
  ['markdown-it/dist/markdown-it.min.js', 'markdown-it.min.js'],
  ['mermaid/dist/mermaid.min.js', 'mermaid.min.js'],
  ['markdown-it/LICENSE', 'markdown-it.LICENSE'],
  ['mermaid/LICENSE', 'mermaid.LICENSE'],
];
for (const [family, weights] of [['baskervville', [400]], ['source-sans-3', [400, 600, 700]]]) {
  files.push([`@fontsource/${family}/LICENSE`, `${family}.LICENSE`]);
  for (const weight of weights) {
    const name = `${family}-latin-${weight}-normal.woff2`;
    files.push([`@fontsource/${family}/files/${name}`, name]);
  }
}
for (const [source, filename] of files) {
  await copyFile(path.join(root, 'node_modules', source), path.join(target, filename));
}

// Keep license texts alongside the prebuilt upstream browser distributions.
const { readFile, readdir, writeFile } = await import('node:fs/promises');
const lock = JSON.parse(await readFile(path.join(root, 'package-lock.json'), 'utf8'));
const notices = [];
for (const dir of Object.keys(lock.packages).filter(Boolean).sort()) {
  const folder = path.join(root, dir);
  const meta = JSON.parse(await readFile(path.join(folder, 'package.json'), 'utf8'));
  const entries = (await readdir(folder, { withFileTypes: true }))
    .filter(entry => entry.isFile() && /^(licen[cs]e|copying|notice)([. -]|$)/i.test(entry.name))
    .sort((a, b) => a.name.localeCompare(b.name));
  const texts = [];
  for (const entry of entries) texts.push(await readFile(path.join(folder, entry.name), 'utf8'));
  notices.push(`${meta.name} ${meta.version}\n${texts.join('\n').trim() || meta.license || ''}`);
}
await writeFile(path.join(root, 'THIRD-PARTY-NOTICES.txt'), notices.join('\n\n' + '='.repeat(70) + '\n\n') + '\n');
