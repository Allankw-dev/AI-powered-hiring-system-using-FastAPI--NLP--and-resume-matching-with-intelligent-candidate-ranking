"""The light / dark / device switch in the footer.

Streamlit remembers a visitor's theme per page address in the browser's local storage. This writes the choice for every
page of the app and reloads once, so Streamlit's own widgets and our stylesheet change together. (Nothing is stored
until somebody uses the switch.) The key's version is part of Streamlit 1.67, which requirements.txt pins.
"""
import streamlit as st

import router

_HTML = """
<div class="switch" role="group" aria-label="Colour theme">
  <button type="button" data-theme="System">Device</button>
  <button type="button" data-theme="Light">Light</button>
  <button type="button" data-theme="Dark">Dark</button>
</div>
"""
_CSS = """
.switch { display: inline-flex; gap: 2px; padding: 3px; border-radius: 10px; background: var(--sunken); }
button { font: 700 .88rem var(--body); color: var(--muted); background: transparent; border: 0; border-radius: 8px; padding: .45rem .8rem; cursor: pointer; }
button:hover { color: var(--ink); }
button[aria-pressed="true"] { background: var(--surface); color: var(--ink); }
button:focus-visible { outline: 3px solid var(--focus); outline-offset: 2px; }
"""
_JS = r"""
export default function ({ data, parentElement }) {
  const here = location.pathname.replace(/\/$/, '');
  const page = data.addresses.filter(a => a && here.endsWith('/' + a)).sort((a, b) => b.length - a.length)[0];
  const base = page ? here.slice(0, -page.length) : here + '/';
  const keyFor = path => `stActiveTheme-${path}-v2`;
  let chosen = 'System';
  try { chosen = JSON.parse(localStorage.getItem(keyFor(location.pathname))) || 'System'; } catch (e) { /* storage is blocked */ }
  parentElement.querySelectorAll('button').forEach(button => {
    button.setAttribute('aria-pressed', String(button.dataset.theme === chosen));
    button.onclick = () => {
      if (button.dataset.theme === chosen) return;
      try {
        data.addresses.forEach(a => localStorage.setItem(keyFor(base + a), JSON.stringify(button.dataset.theme)));
        location.reload();
      } catch (e) { /* storage is blocked: the device setting stays in use */ }
    };
  });
}
"""
_component = st.components.v2.component("ah_theme_switch", html=_HTML, css=_CSS, js=_JS)


def render() -> None:
    _component(key="theme_switch", data={"addresses": [path for path, _title, _icon in router.ROUTES.values()]}, width="content")
