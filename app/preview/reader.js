'use strict';

const article = document.querySelector('article');
const nav = document.querySelector('nav');
const outline = document.querySelector('#outline');
const details = nav.querySelector('details');
const dialog = document.querySelector('dialog');
const narrow = matchMedia('(max-width: 839px)');
details.open = !narrow.matches;
narrow.addEventListener('change', () => { details.open = !narrow.matches; });

const md = window.markdownit({ html: false, linkify: true });
const normalFence = md.renderer.rules.fence;
md.renderer.rules.fence = (tokens, i, options, env, renderer) => {
  const token = tokens[i];
  if (token.info.trim().toLowerCase() !== 'mermaid') {
    return normalFence(tokens, i, options, env, renderer);
  }
  const source = md.utils.escapeHtml(token.content);
  return '<figure><figcaption><span>Mermaid diagram</span><button type="button" hidden>Expand</button></figcaption>' +
    '<div class="diagram"><pre><code>' + source + '</code></pre></div></figure>';
};
md.renderer.rules.table_open = () => '<div class="table-scroll"><table>';
md.renderer.rules.table_close = () => '</table></div>';
const renderImage = md.renderer.rules.image;
md.renderer.rules.image = (tokens, i, options, env, renderer) => {
  const token = tokens[i];
  try {
    token.attrSet('src', new URL(token.attrGet('src'), env.base).href);
  } catch { /* Keep the alt text for malformed image URLs. */ }
  return renderImage(tokens, i, options, env, renderer);
};

let revision = 0;
let headings = [];
let cache = new Map();
let scheduled = false;
let theme;
let anchorRequest = '';
let lastSource;
let lastBase;
function markSection() {
  const current = headings.filter(h => h.getBoundingClientRect().top <= 100).pop() || headings[0];
  for (const link of outline.children) {
    if (link.hash.slice(1) === encodeURIComponent(current?.id || '')) link.setAttribute('aria-current', 'location');
    else link.removeAttribute('aria-current');
  }
  scheduled = false;
}
window.addEventListener('scroll', () => {
  if (!scheduled) { scheduled = true; requestAnimationFrame(markSection); }
}, { passive: true });

function buildOutline() {
  headings = [...article.querySelectorAll('h1,h2,h3,h4,h5,h6')];
  const used = new Set();
  const links = headings.map(h => {
    const slug = h.textContent.trim().toLowerCase().replace(/[^\p{L}\p{N}\s_-]/gu, '').replace(/\s+/g, '-') || 'section';
    let id = slug;
    for (let suffix = 1; used.has(id); suffix++) id = slug + '-' + suffix;
    used.add(id);
    h.id = id;
    const a = document.createElement('a');
    a.href = '#' + encodeURIComponent(id);
    a.textContent = h.textContent;
    return a;
  });
  outline.replaceChildren(...links);
  nav.hidden = headings.length < 2;
  markSection();
}

function configureMermaid(dark) {
  theme = dark;
  const text = dark ? '#e4e8e2' : '#263931';
  const fill = dark ? '#2f4037' : '#eaf2eb';
  const edge = dark ? '#9cbba6' : '#497761';
  mermaid.initialize({
    startOnLoad: false, securityLevel: 'strict', suppressErrorRendering: true, theme: 'base',
    themeVariables: {
      darkMode: dark, fontFamily: 'sans-serif', primaryColor: fill,
      primaryTextColor: text, primaryBorderColor: edge, lineColor: edge,
      actorBkg: fill, actorBorder: edge, actorTextColor: text, actorLineColor: edge,
      signalColor: text, signalTextColor: text, noteBkgColor: dark ? '#403c2f' : '#f7f0d9',
      noteTextColor: text, noteBorderColor: edge
    },
    sequence: {
      useMaxWidth: true, wrap: true, wrapPadding: 18, actorMargin: 62, width: 148, mirrorActors: false,
      actorFontFamily: 'sans-serif', messageFontFamily: 'sans-serif', noteFontFamily: 'sans-serif',
      messageFontSize: 15, noteFontSize: 15
    }
  });
}

function goToAnchor(id) {
  anchorRequest = id;
  const heading = headings.find(h => h.id === id);
  if (heading) { heading.scrollIntoView(); anchorRequest = ''; }
}
window.goToAnchor = goToAnchor;

async function render(source, base, dark) {
  const version = ++revision;
  const previousScroll = window.scrollY;
  delete article.dataset.ready;
  if (theme !== dark) { configureMermaid(dark); cache.clear(); }
  lastSource = source;
  lastBase = base;
  document.documentElement.classList.toggle('dark', dark);
  article.innerHTML = md.render(source, { base });
  buildOutline();
  const nextCache = new Map();
  let i = 0;
  for (const box of article.querySelectorAll('.diagram')) {
    const code = box.querySelector('code').textContent;
    const key = i + '\n' + code;
    const id = 'diagram-' + version + '-' + i++;
    try {
      const svg = cache.get(key) || (await mermaid.render(id, code)).svg;
      if (version !== revision) return;
      nextCache.set(key, svg);
      box.innerHTML = svg;
      const graphic = box.querySelector('svg');
      const width = graphic.viewBox.baseVal.width;
      if (width > 0) graphic.style.minWidth = Math.min(width, Math.max(330, width * 0.78)) + 'px';
      const button = box.parentNode.querySelector('button');
      button.hidden = false;
      button.onclick = () => {
        // Move the SVG so its internal marker and label IDs stay unique.
        const expanded = document.querySelector('#expanded');
        const oldStyle = graphic.getAttribute('style');
        graphic.style.cssText = 'display:block;max-width:none';
        if (width > 0) graphic.style.width = width + 'px';
        expanded.replaceChildren(graphic);
        dialog.onclose = () => { graphic.setAttribute('style', oldStyle || ''); box.append(graphic); };
        dialog.showModal();
      };
    } catch (error) {
      if (version !== revision) return;
      const message = document.createElement('p');
      message.className = 'diagram-error';
      message.textContent = 'Diagram could not be rendered.';
      message.title = String(error.message || error);
      box.prepend(message);
    }
  }
  if (version !== revision) return;
  cache = nextCache;
  // The browser preserves the viewport during normal edits. Restore it when
  // replacing a diagram briefly reduced the document height.
  if (previousScroll && !window.scrollY) window.scrollTo(0, previousScroll);
  if (anchorRequest) goToAnchor(anchorRequest);
  article.dataset.ready = 'true';
}
let pendingRender = Promise.resolve();
window.renderDocument = (source, base, dark) => {
  if (lastSource !== source || lastBase !== base || theme !== dark) pendingRender = render(source, base, dark);
  return pendingRender;
};
window.printWhenReady = async () => {
  await pendingRender;
  await document.fonts.ready;
  window.print();
};
document.querySelector('#close-diagram').onclick = () => dialog.close();
document.addEventListener('click', event => {
  const a = event.target.closest('a');
  if (!a) return;
  event.preventDefault();
  const href = a.getAttribute('href') || '';
  if (href.startsWith('#')) {
    try { goToAnchor(decodeURIComponent(href.slice(1))); } catch { /* Invalid fragment. */ }
  } else if (href) {
    window.webkit.messageHandlers.link.postMessage(href);
  }
});
