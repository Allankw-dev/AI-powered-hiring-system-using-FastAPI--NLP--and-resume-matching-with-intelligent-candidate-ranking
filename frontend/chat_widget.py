"""Hira chat bubble.

Streamlit does not run <script> tags or inline event handlers that come from
st.markdown(..., unsafe_allow_html=True), so the widget is built by a tiny
script inside a zero-height components.html iframe that attaches the bubble to
the parent page. The backend URL comes from API_BASE_URL (st.secrets["API_URL"]),
and all chat text is rendered as DOM text nodes (never innerHTML), so model
output can not inject HTML.
"""
import json

import streamlit.components.v1 as components

_CSS = r""".chat-bubble-wrap { position: fixed; bottom: 24px; right: 24px; z-index: 9999; }
/* This stylesheet is injected into the whole page, so every rule must stay scoped to the widget. */
.chat-bubble-wrap, .ai-chat-window { font-family: 'Atkinson Hyperlegible', 'Segoe UI', system-ui, sans-serif; }
.ai-chat-window *, .ai-chat-window *::before, .ai-chat-window *::after { box-sizing: border-box; }

/* Bubble: a plain forest-green circle labelled AI (the old orbiting rings are hidden). */
.bubble-btn { width: 56px; height: 56px; border-radius: 50%; background: #0B6A82; border: 0; cursor: pointer; display: flex; align-items: center; justify-content: center; box-shadow: 0 4px 14px rgba(11,106,130,0.35); transition: background-color .15s; }
.bubble-btn:hover { background: #0A5568; }
.orbital-container { display: flex; align-items: center; justify-content: center; }
.ai-ring, .ai-dot, .ai-header-ring { display: none; }
.ai-core, .ai-header-core { position: static; width: auto; height: auto; background: none; box-shadow: none; animation: none; color: #fff; font-weight: 700; font-size: 17px; letter-spacing: .02em; }
.ai-core::after, .ai-header-core::after { content: "AI"; }
.ai-header-core { background: #0B6A82; width: 34px; height: 34px; border-radius: 50%; display: flex; align-items: center; justify-content: center; font-size: 13px; }
.ai-header-orbital { width: 34px; height: 34px; }

.ai-chat-window { position: fixed; bottom: 92px; right: 24px; width: 360px; max-width: calc(100vw - 32px); height: 520px; max-height: calc(100vh - 120px); background: #FFFFFF; border: 1px solid #9DB2BB; border-radius: 10px; display: flex; flex-direction: column; overflow: hidden; box-shadow: 0 12px 36px rgba(16,38,59,0.22); transform-origin: bottom right; transition: opacity .18s, transform .18s; z-index: 9998; color: #10263B; }
.ai-chat-window.ai-hidden { transform: scale(0.96); opacity: 0; pointer-events: none; }

.ai-chat-header { padding: 12px 14px; background: #D9EEF3; border-bottom: 1px solid #D5E0E4; display: flex; align-items: center; gap: 10px; flex-shrink: 0; }
.ai-header-name { font-size: 14px; font-weight: 700; color: #10263B; }
.ai-header-status { font-size: 12px; color: #465B6C; display: flex; align-items: center; gap: 4px; margin-top: 2px; }
.ai-status-dot { width: 6px; height: 6px; background: #2F7D5B; border-radius: 50%; }
.ai-close-btn { background: none; border: none; cursor: pointer; color: #10263B; font-size: 16px; padding: 6px 8px; border-radius: 6px; margin-left: auto; }
.ai-close-btn:hover { background: rgba(16,38,59,0.08); }

.ai-messages { flex: 1; overflow-y: auto; padding: 14px; display: flex; flex-direction: column; gap: 12px; background: #F4F8F9; }
.ai-msg { display: flex; gap: 8px; align-items: flex-end; }
.ai-msg.ai-user { flex-direction: row-reverse; }
.ai-avatar { width: 26px; height: 26px; border-radius: 50%; display: flex; align-items: center; justify-content: center; font-size: 12px; flex-shrink: 0; background: #D9EEF3; }
.ai-avatar.ai-uav { background: #0B6A82; }
.ai-bubble { max-width: 80%; padding: 9px 13px; border-radius: 12px; font-size: 14px; line-height: 1.55; overflow-wrap: anywhere; }
.ai-bubble.ai-bot { background: #FFFFFF; border: 1px solid #D5E0E4; color: #10263B; border-bottom-left-radius: 3px; }
.ai-bubble.ai-usr { background: #0B6A82; color: #FFFFFF; border-bottom-right-radius: 3px; }

.ai-typing { display: flex; gap: 4px; align-items: center; padding: 12px 14px; }
.ai-typing span { width: 7px; height: 7px; background: #0F7C96; border-radius: 50%; animation: aiBounce 1.4s infinite; }
.ai-typing span:nth-child(2) { animation-delay: 0.2s; }
.ai-typing span:nth-child(3) { animation-delay: 0.4s; }
@keyframes aiBounce { 0%,60%,100%{transform:translateY(0)} 30%{transform:translateY(-6px)} }

.ai-quick { display: flex; flex-wrap: wrap; gap: 6px; padding: 8px 14px 12px; flex-shrink: 0; background: #F4F8F9; }
.ai-qbtn { padding: 5px 12px; background: #FFFFFF; border: 1px solid #9DB2BB; border-radius: 999px; color: #0B6A82; font-size: 13px; cursor: pointer; font-family: inherit; }
.ai-qbtn:hover { background: #D9EEF3; }

.ai-input-area { padding: 10px 12px; border-top: 1px solid #D5E0E4; display: flex; gap: 8px; align-items: center; flex-shrink: 0; background: #FFFFFF; }
.ai-input { flex: 1; padding: 9px 12px; background: #FFFFFF; border: 1px solid #9DB2BB; border-radius: 6px; color: #10263B; font-size: 14px; outline: none; resize: none; font-family: inherit; }
.ai-input:focus { border-color: #0B6A82; box-shadow: 0 0 0 1px #0B6A82; }
.ai-input::placeholder { color: #566B7B; }
.ai-note { padding: 8px 14px; font-size: 12px; line-height: 1.45; color: #465B6C; background: #FFFFFF; border-bottom: 1px solid #D5E0E4; }
.bubble-btn:focus-visible, .ai-close-btn:focus-visible, .ai-qbtn:focus-visible, .ai-send:focus-visible, .ai-input:focus-visible { outline: 3px solid #0B6A82; outline-offset: 2px; }
.ai-send { width: 38px; height: 38px; background: #0B6A82; border: none; border-radius: 6px; cursor: pointer; color: white; font-size: 16px; flex-shrink: 0; display: flex; align-items: center; justify-content: center; }
.ai-send:hover { background: #0A5568; }
@media (prefers-reduced-motion: reduce) { .ai-chat-window, .ai-typing span { transition: none; animation: none; } }"""

_MARKUP = r"""<div class="chat-bubble-wrap">
    <button class="bubble-btn" id="hiraBubble" aria-label="Open chat">
        <div class="orbital-container">
            <div class="ai-ring ai-ring-1"></div>
            <div class="ai-ring ai-ring-2"></div>
            <div class="ai-ring ai-ring-3"></div>
            <div class="ai-dot ai-dot-1"></div>
            <div class="ai-dot ai-dot-2"></div>
            <div class="ai-core"></div>
        </div>
    </button>
</div>

<div class="ai-chat-window ai-hidden" id="aiChatWindow" role="dialog" aria-label="Hira, AI assistant">
    <div class="ai-chat-header">
        <div class="ai-header-orbital">
            <div class="ai-header-ring ahr1"></div>
            <div class="ai-header-ring ahr2"></div>
            <div class="ai-header-core"></div>
        </div>
        <div style="flex:1">
            <div class="ai-header-name">Hira — AI Assistant</div>
            <div class="ai-header-status"><div class="ai-status-dot"></div> AI assistant · can make mistakes</div>
        </div>
        <button class="ai-close-btn" id="hiraClose" aria-label="Close chat">✕</button>
    </div>

    <div class="ai-note">Answers come from an AI and may be wrong. Your messages are sent to an AI provider (Anthropic or Google), so please do not share personal details.</div>

    <div class="ai-messages" id="aiMessages" aria-live="polite">
        <div class="ai-msg">
            <div class="ai-avatar">🤖</div>
            <div class="ai-bubble ai-bot">
                👋 Hi! I'm <strong>Hira</strong>, your AI hiring assistant.<br><br>
                Ask me anything — resume tips, job matching, scoring, interview advice, or anything else!
            </div>
        </div>
    </div>

    <div class="ai-quick" id="aiQuickReplies">
        <button class="ai-qbtn" data-q="How does AI scoring work?">How scoring works?</button>
        <button class="ai-qbtn" data-q="Give me resume tips">Resume tips</button>
        <button class="ai-qbtn" data-q="How do I apply for jobs?">How to apply?</button>
        <button class="ai-qbtn" data-q="What are the resume consistency checks?">Resume checks</button>
    </div>

    <div class="ai-input-area">
        <textarea class="ai-input" id="aiChatInput" placeholder="Ask me anything..." rows="1"></textarea>
        <button class="ai-send" id="hiraSend" aria-label="Send">➤</button>
    </div>
</div>"""

_JS = r"""(function () {
  var API = __API__;
  var CSS = __CSS__;
  var MARKUP = __MARKUP__;

  var P, doc;
  try { P = window.parent; doc = P.document; void doc.body; } catch (e) { return; }

  // This iframe only hosts the script. Its empty slot is hidden by a CSS rule in theme.py. (Hiding it from here with
  // an inline style does not work: Streamlit reuses that DOM node for other elements later, and they would vanish too.)

  // Streamlit may reload this iframe on reruns: rebuild cleanly each time.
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
    var av = doc.createElement('div'); av.className = 'ai-avatar' + (isUser ? ' ai-uav' : '');
    av.textContent = isUser ? '\uD83D\uDC64' : '\uD83E\uDD16';
    var bubble = doc.createElement('div'); bubble.className = 'ai-bubble ' + (isUser ? 'ai-usr' : 'ai-bot');
    renderRich(bubble, text);
    wrap.appendChild(av); wrap.appendChild(bubble); msgs.appendChild(wrap);
    msgs.scrollTop = msgs.scrollHeight;
  }

  function addTyping() {
    var wrap = doc.createElement('div'); wrap.className = 'ai-msg'; wrap.id = 'aiTyping';
    wrap.innerHTML = '<div class="ai-avatar">\uD83E\uDD16</div><div class="ai-bubble ai-bot">' +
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

  // restore the conversation after a reload of this helper iframe
  state.log.forEach(function (m) { addMessage(m.t, m.u); });
  if (state.log.length) quick.style.display = 'none';
  setOpen(state.open);
})();"""


def build_html(api_url: str) -> str:
    script = (
        _JS.replace("__API__", json.dumps(api_url.rstrip("/")))
        .replace("__CSS__", json.dumps(_CSS))
        .replace("__MARKUP__", json.dumps(_MARKUP))
        .replace("</", "<\\/")  # a payload must never be able to close the <script> tag
    )
    return "<script>" + script + "</script>"


def render(api_url: str) -> None:
    doc = (
        '<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>Chat assistant loader</title></head>'
        "<body>" + build_html(api_url) + "</body></html>"
    )
    components.html(doc, height=0)
