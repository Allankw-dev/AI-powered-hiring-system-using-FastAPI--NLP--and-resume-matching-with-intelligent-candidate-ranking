"""Run from the frontend/tests folder:  python test_chat_widget.py"""
import json
import pathlib
import re
import sys
import types

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
sys.modules["streamlit"] = types.ModuleType("streamlit")

import chat_widget  # noqa: E402


def test_placeholders_replaced_and_url_escaped():
    html = chat_widget.build_html('https://x.test/"; alert(1); "')
    assert "__API__" not in html and "__CSS__" not in html and "__MARKUP__" not in html
    assert json.dumps('https://x.test/"; alert(1); "') in html  # injected as a safe JS string


def test_payload_cannot_close_script_tag():
    body = chat_widget.build_html("https://x.test").split("<script>", 1)[1].rsplit("</script>", 1)[0]
    assert "</" not in body


def test_no_inline_handlers_left_in_markup():
    for needle in ("onclick", "onkeydown", "oninput"):
        assert needle not in chat_widget._MARKUP


def test_the_loader_leaves_no_gap_and_uses_the_shared_colours():
    css = (pathlib.Path(__file__).resolve().parent.parent / "assets" / "app.css").read_text(encoding="utf-8")
    assert "#hira-loader" in css and 'id="hira-loader"' in chat_widget.build_html("https://x.test")
    for name in set(re.findall(r"var\((--[\w-]+)\)", chat_widget._CSS)):
        assert f"{name}:" in css, f"{name} is not defined in app.css"


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("PASS", name)
