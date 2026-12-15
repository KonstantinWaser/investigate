"""The quick-capture popup: one static page, shown by the tray in a minimal browser window.

One input takes typed text, pasted text and links, pasted images and dropped files. It posts to
the same submit endpoint every other client uses and closes the window once the Run is accepted.
Nothing from any Run is put into this page.
"""

from __future__ import annotations

import base64
import hashlib

from investigate import theme
from investigate.webpages import _CSS

_CSS_EXTRA = """\
.cp .depthpick{display:flex;gap:8px;align-items:center;font:700 15px/1.2 "Courier Prime",monospace}
.cp .depthpick select{font-weight:700}
.ft .grow{white-space:nowrap;flex:1;color:var(--mu);font:400 13.5px/1.4 "Courier Prime",monospace}
"""

_JS = """\
const box = document.getElementById('box'), list = document.getElementById('files');
const msg = document.getElementById('msg'), go = document.getElementById('go');
const picked = [];
function show() {
  list.textContent = '';
  picked.forEach((f, i) => {
    const li = document.createElement('li');
    li.append(f.name + ' ');
    const x = document.createElement('button');
    x.textContent = 'entfernen'; x.type = 'button';
    x.onclick = () => { picked.splice(i, 1); show(); };
    li.append(x); list.append(li);
  });
}
function add(files) {
  for (const f of files) {
    const generic = !f.name || f.name === 'image.png';
    const name = generic
      ? 'pasted-image-' + (picked.length + 1) + '.' + (f.type.split('/')[1] || 'png')
      : f.name;
    picked.push(new File([f], name, {type: f.type}));
  }
  show();
}
box.addEventListener('paste', e => {
  const files = [...(e.clipboardData ? e.clipboardData.files : [])];
  if (files.length) { e.preventDefault(); add(files); }
});
// One set of drag handlers, on the window only: a drop on the box bubbles up to it, so a second
// registration on the box would attach every file twice.
window.addEventListener('dragover', e => { e.preventDefault(); box.classList.add('over'); });
window.addEventListener('dragleave', () => box.classList.remove('over'));
window.addEventListener('drop', e => {
  box.classList.remove('over');
  const data = e.dataTransfer;
  if (!data) return;
  if (data.files && data.files.length) {
    e.preventDefault();
    add([...data.files]);
    return;
  }
  // A dragged link or text goes into the box. Anything else is left to the browser.
  const nl = String.fromCharCode(10);
  const text = (data.getData('text/uri-list') || data.getData('text/plain'))
    .split(nl).filter(l => l.trim() && !l.startsWith('#')).join(nl);
  if (text) {
    e.preventDefault();
    box.value += (box.value && !box.value.endsWith(nl) ? nl : '') + text;
  }
});
async function submit() {
  if (go.disabled) return;  // a submit is already in flight
  const form = new FormData();
  form.append('text', box.value);
  form.append('depth', document.getElementById('depth').value);
  picked.forEach(f => form.append('attachments', f, f.name));
  go.disabled = true; msg.textContent = '';
  try {
    const resp = await fetch('/api/runs', {method: 'POST', body: form});
    const data = await resp.json().catch(() => ({}));
    if (!resp.ok) throw new Error(data.error || 'Der Server antwortete ' + resp.status);
    window.close();
    setTimeout(() => {
      document.body.textContent = 'Abgeschickt. Du kannst dieses Fenster schließen.';
    }, 300);
  } catch (err) { msg.textContent = err.message; go.disabled = false; }
}
go.onclick = submit;
document.addEventListener('keydown', e => {
  if (e.key === 'Escape') window.close();
  if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) submit();
});
box.focus();
"""


def _hash(text: str) -> str:
    return "'sha256-" + base64.b64encode(hashlib.sha256(text.encode()).digest()).decode() + "'"


def capture_csp() -> str:
    """Allows exactly this page's script and style, posting to ourselves, and no framing."""
    return (
        f"default-src 'none'; script-src {_hash(_JS)}; style-src {_hash(_CSS + _CSS_EXTRA)}; "
        "font-src data:; connect-src 'self'; img-src blob: 'self'; manifest-src 'self'; "
        "form-action 'self'; frame-ancestors 'none'; base-uri 'none'"
    )


def capture_page(depth: str = "") -> str:
    """`depth` is the Depth to preselect (quick, standard or deep); anything else means standard."""
    chosen = depth if depth in theme.DEPTH_MINUTES else "standard"
    options = "".join(
        f'<option value="{d}"{" selected" if d == chosen else ""}>{theme.DEPTH_LABELS[d]}, '
        f"{m} Min.</option>"
        for d, m in theme.DEPTH_MINUTES.items()
    )
    body = (
        '<main class="cp"><div class="card"><h1>Neue Recherche</h1>'
        '<textarea id="box" aria-label="Eingabe" '
        'placeholder="Tippen, Text, Links oder Bilder einfügen oder Dateien hier ablegen" '
        "autofocus></textarea>"
        '<ul id="files"></ul>'
        '<div class="ft"><div class="msg" id="msg" role="status" aria-live="polite"></div>'
        '<label class="depthpick">Tiefe <select id="depth" aria-label="Tiefe">'
        f"{options}</select></label>"
        '<span class="grow">Strg+Enter zum Abschicken</span>'
        '<button id="go" type="button" class="btn">Abschicken</button></div></div></main>'
        f"<script>{_JS}</script>"
    )
    return theme.document("Neue Recherche", body, extra_css=_CSS_EXTRA, nav=theme.chrome("capture"))
