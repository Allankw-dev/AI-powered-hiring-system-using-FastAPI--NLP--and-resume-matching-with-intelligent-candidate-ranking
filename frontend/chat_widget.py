"""Hira chat bubble.

The widget is built by a small script that attaches it to the page body, outside the part Streamlit redraws, so an open
conversation survives clicks elsewhere. The backend URL comes from API_BASE_URL (st.secrets["API_URL"]), and all chat
text is rendered as DOM text nodes (never innerHTML), so model output can not inject HTML.
"""
import json
import re

import streamlit as st

_CSS = r""".chat-bubble-wrap { position: fixed; bottom: 24px; right: 24px; z-index: 940; }
/* This stylesheet is added to the whole page, so every rule must stay scoped to the widget. Colours come from assets/app.css. */
.chat-bubble-wrap, .ai-chat-window { font-family: var(--body); }
.ai-chat-window *, .ai-chat-window *::before, .ai-chat-window *::after { box-sizing: border-box; }
.bubble-btn { height: 52px; padding: 0 20px 0 16px; border-radius: 26px; background: var(--action); color: var(--on-action); border: 0; cursor: pointer; display: flex; align-items: center; gap: 9px; font: 700 15px var(--body); box-shadow: var(--float); transition: background-color .15s; }
.bubble-btn:hover { background: var(--action-hover); }

.ai-chat-window { position: fixed; bottom: 88px; right: 24px; z-index: 960; width: 370px; max-width: calc(100vw - 32px); height: 540px; max-height: calc(100vh - 120px); background: var(--surface); color: var(--ink); border: 1px solid var(--rule); border-radius: 16px; display: flex; flex-direction: column; overflow: hidden; box-shadow: var(--float); transform-origin: bottom right; transition: opacity .18s, transform .18s, visibility .18s; }
.ai-chat-window.ai-hidden { transform: scale(0.96); opacity: 0; pointer-events: none; visibility: hidden; }
.ai-chat-header { padding: 13px 14px 13px 16px; border-bottom: 1px solid var(--rule); display: flex; align-items: center; gap: 10px; flex-shrink: 0; }
.ai-header-name { font: 800 17px var(--display); }
.ai-header-status { font-size: 13px; color: var(--muted); margin-top: 2px; }
.ai-close-btn { background: none; border: none; cursor: pointer; color: var(--ink); font-size: 16px; padding: 8px 10px; border-radius: 8px; margin-left: auto; }
.ai-close-btn:hover { background: var(--sunken); }
.ai-note { padding: 9px 16px; font-size: 12.5px; line-height: 1.45; color: var(--muted); border-bottom: 1px solid var(--rule); }

.ai-messages { flex: 1; overflow-y: auto; padding: 14px; display: flex; flex-direction: column; gap: 10px; background: var(--page); }
.ai-msg { display: flex; }
.ai-msg.ai-user { justify-content: flex-end; }
.ai-bubble { max-width: 85%; padding: 10px 14px; border-radius: 14px; font-size: 14.5px; line-height: 1.55; overflow-wrap: anywhere; }
.ai-bubble.ai-bot { background: var(--surface); border: 1px solid var(--rule); border-bottom-left-radius: 4px; }
.ai-bubble.ai-usr { background: var(--action); color: var(--on-action); border-bottom-right-radius: 4px; }
.ai-typing { display: flex; gap: 4px; align-items: center; padding: 6px 2px; }
.ai-typing span { width: 7px; height: 7px; background: var(--p1); border-radius: 50%; animation: aiBounce 1.4s infinite; }
.ai-typing span:nth-child(2) { animation-delay: 0.2s; }
.ai-typing span:nth-child(3) { animation-delay: 0.4s; }
@keyframes aiBounce { 0%,60%,100%{transform:translateY(0)} 30%{transform:translateY(-6px)} }

.ai-quick { display: flex; flex-wrap: wrap; gap: 6px; padding: 8px 14px 12px; flex-shrink: 0; background: var(--page); }
.ai-qbtn { padding: 6px 12px; background: var(--surface); border: 1px solid var(--rule-strong); border-radius: 999px; color: var(--action); font: 13px var(--body); cursor: pointer; }
.ai-qbtn:hover { background: var(--teal-wash); }
.ai-input-area { padding: 10px 12px; border-top: 1px solid var(--rule); display: flex; gap: 8px; align-items: center; flex-shrink: 0; }
.ai-input { flex: 1; padding: 9px 12px; background: var(--surface); border: 1px solid var(--rule-strong); border-radius: 10px; color: var(--ink); font: 14.5px var(--body); outline: none; resize: none; }
.ai-input:focus { border-color: var(--action); box-shadow: 0 0 0 1px var(--action); }
.ai-input::placeholder { color: var(--muted); opacity: 1; }
.ai-send { height: 40px; padding: 0 14px; background: var(--action); border: none; border-radius: 10px; cursor: pointer; color: var(--on-action); font: 700 14px var(--body); flex-shrink: 0; }
.ai-send:hover { background: var(--action-hover); }
/* phones: stay above the bottom menu, and wait until the cookie notice is gone */
@media (max-width: 720px) {
  .chat-bubble-wrap { bottom: calc(80px + env(safe-area-inset-bottom)); right: 14px; }
  .ai-chat-window { bottom: calc(76px + env(safe-area-inset-bottom)); right: 16px; }
  body:has(.st-key-cookie_notice) .chat-bubble-wrap { display: none; }
}
@media (prefers-reduced-motion: reduce) { .ai-chat-window, .ai-typing span { transition: none; animation: none; } }"""

_MARKUP = r"""<div class="chat-bubble-wrap">
    <button class="bubble-btn" id="hiraBubble" aria-label="Open the AI chat assistant">
        <svg width="20" height="20" viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round" aria-hidden="true"><path d="M3 3h14v10H9l-4 4v-4H3z"/></svg>
        Ask AI
    </button>
</div>

<div class="ai-chat-window ai-hidden" id="aiChatWindow" role="dialog" aria-label="Hira, AI assistant">
    <div class="ai-chat-header">
        <div>
            <div class="ai-header-name">Hira</div>
            <div class="ai-header-status">AI assistant, can make mistakes</div>
        </div>
        <button class="ai-close-btn" id="hiraClose" aria-label="Close chat">✕</button>
    </div>

    <div class="ai-note">Answers come from an AI and may be wrong. Your messages are sent to an AI provider (Anthropic or Google), so please do not share personal details.</div>

    <div class="ai-messages" id="aiMessages" aria-live="polite">
        <div class="ai-msg">
            <div class="ai-bubble ai-bot">Hi, I'm <strong>Hira</strong>, an AI assistant. Ask me about resumes, how scoring works, or preparing for an interview.</div>
        </div>
    </div>

    <div class="ai-quick" id="aiQuickReplies">
        <button class="ai-qbtn" data-q="How does AI scoring work?">How does scoring work?</button>
        <button class="ai-qbtn" data-q="Give me resume tips">Resume tips</button>
        <button class="ai-qbtn" data-q="How do I apply for jobs?">How do I apply?</button>
        <button class="ai-qbtn" data-q="What are the resume consistency checks?">Resume checks</button>
    </div>

    <div class="ai-input-area">
        <textarea class="ai-input" id="aiChatInput" placeholder="Ask a question" aria-label="Your question" rows="1"></textarea>
        <button class="ai-send" id="hiraSend">Send</button>
    </div>
</div>"""

_JS = r"""(function () {
  var API = __API__;
  var CSS = __CSS__;
  var MARKUP = __MARKUP__;

  var P = window, doc = document;

  // Streamlit may run this again (for example after moving to another page): rebuild cleanly each time.
  ['hira-root', 'hira-style'].forEach(function (id) {
    var old = doc.getElementById(id); if (old) old.remove();
  });
  var state = P.__hira = P.__hira || { open: false, history: [], log: [] };

  var style = doc.createElement('style'); style.id = 'hira-style'; style.textContent = CSS;
  doc.head.appendChild(style);
  var root = doc.createElement('div'); root.id = 'hira-root'; root.innerHTML = MARKUP;
  doc.body.appendChild(root);

  function $(id) { return doc.getElementById(id); }
  var win = $('aiChatWindow'), msgs = $('aiMessages'), input = $('aiChatInput'),
      quick = $('aiQuickReplies');
  var busy = false;

  function setOpen(v) {
    state.open = v;
    win.classList.toggle('ai-hidden', !v);
    if (v) input.focus();
  }

  // Safe rich text: only text nodes, <br> and <strong> are ever created.
  function renderRich(el, text) {
    String(text).split('\n').forEach(function (line, i) {
      if (i) el.appendChild(doc.createElement('br'));
      line.split(/\*\*(.+?)\*\*/g).forEach(function (part, j) {
        if (!part) return;
        if (j % 2) { var s = doc.createElement('strong'); s.textContent = part; el.appendChild(s); }
        else { el.appendChild(doc.createTextNode(part)); }
      });
    });
  }

  function addMessage(text, isUser) {
    var wrap = doc.createElement('div'); wrap.className = 'ai-msg' + (isUser ? ' ai-user' : '');
    var bubble = doc.createElement('div'); bubble.className = 'ai-bubble ' + (isUser ? 'ai-usr' : 'ai-bot');
    renderRich(bubble, text);
    wrap.appendChild(bubble); msgs.appendChild(wrap);
    msgs.scrollTop = msgs.scrollHeight;
  }

  function addTyping() {
    var wrap = doc.createElement('div'); wrap.className = 'ai-msg'; wrap.id = 'aiTyping';
    wrap.innerHTML = '<div class="ai-bubble ai-bot">' +
      '<div class="ai-typing"><span></span><span></span><span></span></div></div>';
    msgs.appendChild(wrap); msgs.scrollTop = msgs.scrollHeight;
    return wrap;
  }

  async function ask(message) {
    state.history.push({ role: 'user', content: message });
    try {
      var res = await P.fetch(API + '/chat', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ message: message, history: state.history.slice(0, -1).slice(-10) })
      });
      var data = await res.json().catch(function () { return {}; });
      if (!res.ok || typeof data.reply !== 'string') {
        state.history.pop();
        return (typeof data.detail === 'string' && data.detail) ||
               "Sorry, I'm having trouble right now. Please try again!";
      }
      state.history.push({ role: 'assistant', content: data.reply });
      return data.reply;
    } catch (e) {
      state.history.pop();
      return "Sorry, I'm having trouble connecting. Please try again!";
    }
  }

  async function send(text) {
    text = (text || '').trim();
    if (!text || busy) return;
    busy = true;
    addMessage(text, true); state.log.push({ u: true, t: text });
    input.value = ''; input.style.height = 'auto'; quick.style.display = 'none';
    var typing = addTyping();
    var reply = await ask(text);
    typing.remove();
    addMessage(reply, false); state.log.push({ u: false, t: reply });
    state.log = state.log.slice(-50);
    busy = false;
  }

  $('hiraBubble').addEventListener('click', function () { setOpen(!state.open); });
  $('hiraClose').addEventListener('click', function () { setOpen(false); });
  // Keyboard users: Escape closes the chat and returns focus to the chat button.
  win.addEventListener('keydown', function (e) {
    if (e.key === 'Escape') { setOpen(false); $('hiraBubble').focus(); }
  });
  $('hiraSend').addEventListener('click', function () { send(input.value); });
  input.addEventListener('keydown', function (e) {
    if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); send(input.value); }
  });
  input.addEventListener('input', function () {
    input.style.height = 'auto'; input.style.height = Math.min(input.scrollHeight, 80) + 'px';
  });
  Array.prototype.forEach.call(root.querySelectorAll('.ai-qbtn'), function (b) {
    b.addEventListener('click', function () { send(b.getAttribute('data-q')); });
  });

  // restore the conversation after a rebuild
  state.log.forEach(function (m) { addMessage(m.t, m.u); });
  if (state.log.length) quick.style.display = 'none';
  setOpen(state.open);
})();"""


def build_html(api_url: str) -> str:
    script = (
        _JS.replace("__API__", json.dumps(api_url.rstrip("/")))
        .replace("__CSS__", json.dumps(_CSS))
        .replace("__MARKUP__", json.dumps(_MARKUP))
    )
    # Written as \\u003c, "<" means the same inside a JavaScript string, but nothing can close the <script> tag, and the
    # browser-side sanitizer (which drops any script that seems to contain tags) leaves it alone.
    script = re.sub(r"<(?=[/!\w])", r"\\u003c", script)
    return '<div id="hira-loader"><script>' + script + "</script></div>"


def render(api_url: str) -> None:
    # Safe to run as JavaScript: the only thing that varies is our own API address, and it is JSON-encoded.
    st.html(build_html(api_url), unsafe_allow_javascript=True)
