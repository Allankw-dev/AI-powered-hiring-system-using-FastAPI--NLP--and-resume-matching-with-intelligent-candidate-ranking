"""The drag-and-drop board: waiting, shortlisted, not selected (and withdrawn, which nobody can move).

Streamlit has no drag and drop, so this is a small component. It only reports "card X was dropped on column Y"; the
page decides whether that happens and draws the board again. ``rev`` goes up on every report, so a move that failed or
was cancelled puts its card back. Every card also has a "Move to" menu, for keyboards, screen readers and phones.

Names and jobs are placed as text (never as HTML), so nothing a candidate typed can run here.
"""
import streamlit as st

import insights
import theme
from safe import plain

COLUMNS = (("waiting", "Waiting"), ("shortlisted", "Shortlisted"), ("rejected", "Not selected"), ("withdrawn", "Withdrawn"))

_HTML = """
<p id="help" class="sr">Drag a card to another column, or use its Move to menu.</p>
<div id="board"></div>
"""

_CSS = """
:host { display: block; font-family: var(--body); color: var(--ink); }
.sr { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); }
#board { display: grid; grid-template-columns: repeat(var(--columns, 3), minmax(15rem, 1fr)); gap: .9rem; align-items: start; overflow-x: auto; padding: 3px; }
section { background: var(--sunken); border-radius: 14px; padding: .8rem .7rem; min-height: 14rem; outline: 2px dashed transparent; outline-offset: -2px; transition: background-color .15s, outline-color .15s; }
section.over { background: var(--teal-wash); outline-color: var(--action); }
h3 { font: 700 1.05rem var(--display); margin: 0 .25rem .7rem; display: flex; justify-content: space-between; }
h3 span { color: var(--muted); font-variant-numeric: tabular-nums; }
ul { list-style: none; margin: 0; padding: 0; display: grid; gap: .55rem; max-height: 34rem; overflow-y: auto; }
li { background: var(--surface); border: 1px solid var(--rule); border-radius: 10px; padding: .75rem .8rem; }
li[draggable="true"] { cursor: grab; }
li[draggable="true"]:hover { border-color: var(--rule-strong); }
li.dragging { opacity: .45; }
li.moving { opacity: .6; }
#board { transition: opacity .2s .15s; }
#board[inert] { opacity: .7; }
.top { display: flex; justify-content: space-between; gap: .6rem; align-items: baseline; }
.name { font-weight: 700; overflow-wrap: anywhere; }
.score { font: 800 1.25rem var(--display); font-variant-numeric: tabular-nums; }
.job { color: var(--muted); font-size: .86rem; margin-top: .1rem; overflow-wrap: anywhere; }
.bar { display: flex; gap: 2px; height: 8px; margin: .55rem 0 .6rem; }
.bar span { background: var(--sunken); border-radius: 3px; overflow: hidden; }
.bar i { display: block; height: 100%; }
select { width: 100%; font: .86rem var(--body); color: var(--ink); background: var(--surface); border: 1px solid var(--rule-strong); border-radius: 8px; padding: .4rem .5rem; }
select:focus-visible { outline: 3px solid var(--focus); outline-offset: 2px; }
.none { color: var(--muted); font-size: .9rem; margin: 0 .25rem; }
@media (max-width: 720px) { #board { grid-template-columns: 1fr; } section { min-height: 0; } ul { max-height: none; } }
@media (prefers-reduced-motion: reduce) { section, #board { transition: none; } }
"""

_JS = r"""
const make = (tag, className, text) => {
  const el = document.createElement(tag);
  if (className) el.className = className;
  if (text !== undefined) el.textContent = text;
  return el;
};

export default function ({ data, parentElement, setTriggerValue }) {
  const board = parentElement.querySelector('#board');
  if (!board || !data) return;
  board.style.setProperty('--columns', data.columns.length);
  let dragged = null;
  board.inert = false;

  const move = (card, to) => {
    if (!card || card.column === to) return;
    board.inert = true;  // one move at a time: the page answers with a fresh board, which can be used again
    card.element.classList.add('moving');
    setTriggerValue('move', { id: card.id, to, rev: data.rev });
  };

  board.replaceChildren(...data.columns.map(column => {
    const section = make('section');
    const heading = make('h3', '', column.title);
    heading.append(make('span', '', String(column.cards.length)));
    const list = make('ul');
    list.setAttribute('aria-label', column.title);

    column.cards.forEach(item => {
      const element = make('li');
      const card = { id: item.id, column: column.id, element };
      const top = make('div', 'top');
      top.append(make('span', 'name', item.name), make('span', 'score', item.score));
      const bar = make('div', 'bar');
      bar.setAttribute('aria-hidden', 'true');
      item.parts.forEach((part, i) => {
        const track = make('span');
        track.style.flex = `${part.weight} 1 0`;
        const fill = make('i');
        fill.style.width = `${part.value}%`;
        fill.style.background = `var(--p${i + 1})`;
        track.append(fill);
        bar.append(track);
      });
      element.append(top, make('div', 'job', item.job), bar);

      if (column.movable) {
        element.draggable = true;
        element.ondragstart = event => {
          dragged = card;
          event.dataTransfer.effectAllowed = 'move';
          event.dataTransfer.setData('text/plain', item.name);
          element.classList.add('dragging');
        };
        element.ondragend = () => { dragged = null; element.classList.remove('dragging'); };

        const menu = make('select');
        menu.setAttribute('aria-label', `Move ${item.name} to`);
        menu.append(new Option('Move to...', ''));
        data.columns.filter(c => c.movable && c.id !== column.id).forEach(c => menu.append(new Option(c.title, c.id)));
        menu.onchange = () => { if (menu.value) move(card, menu.value); };
        element.append(menu);
      }
      list.append(element);
    });

    if (column.movable) {
      section.ondragover = event => { if (dragged && dragged.column !== column.id) { event.preventDefault(); section.classList.add('over'); } };
      section.ondragleave = event => { if (!section.contains(event.relatedTarget)) section.classList.remove('over'); };
      section.ondrop = event => { event.preventDefault(); section.classList.remove('over'); move(dragged, column.id); };
    }
    section.append(heading, column.cards.length ? list : make('p', 'none', column.movable ? 'Drop a card here.' : 'Nobody.'));
    return section;
  }));
}
"""
_component = st.components.v2.component("ah_board", html=_HTML, css=_CSS, js=_JS)


def columns(people: list[dict], blind: bool) -> list[dict]:
    """The board's content. The withdrawn column only appears when somebody withdrew."""
    grouped = {key: [] for key, _title in COLUMNS}
    for c in people:
        grouped[insights.status_group(c.get("status"))].append({
            "id": c["application_id"],
            "name": insights.blind_name(c["application_id"]) if blind else plain(c.get("applicant_name", "")),
            "job": plain(c.get("job_title", "")),
            "score": theme.show(c.get("overall_score")),
            "parts": [{"weight": weight, "value": float(c.get(key) or 0)} for key, _label, weight in theme.FACTORS],
        })
    return [
        {"id": key, "title": title, "movable": key != "withdrawn", "cards": grouped[key]}
        for key, title in COLUMNS if key != "withdrawn" or grouped[key]
    ]


def render(people: list[dict], blind: bool):
    """Draw the board. Returns (application id, new column) when a card was just moved, otherwise None."""
    rev = st.session_state.setdefault("board_rev", 0)
    result = _component(key="board", data={"rev": rev, "columns": columns(people, blind)}, on_move_change=lambda: None)
    move = result.move
    if not move or move.get("rev") != rev:
        return None
    st.session_state["board_rev"] = rev + 1
    target = next((c for c in people if c["application_id"] == move.get("id")), None)
    allowed = {key for key, _title in COLUMNS if key != "withdrawn"}
    if target is None or move.get("to") not in allowed or insights.status_group(target.get("status")) == "withdrawn":
        return None
    return target["application_id"], move["to"]
