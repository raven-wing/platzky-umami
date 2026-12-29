import re
import subprocess

from platzky_umami.plugin import UmamiPlugin

WEBSITE_ID = "1a2b3c4d-5e6f-4a8b-9c0d-1e2f3a4b5c6d"

# Stubs the browser globals the listener touches, runs the rendered inline script, then plays
# the scenario given as JS source. Prints the (name, props) pairs delivered to window.umami.
HARNESS = """
globalThis.window = globalThis;
globalThis.document = new EventTarget();
const delivered = [];
const track = (name, props) => delivered.push([name, props]);
const emit = (name, props) =>
  document.dispatchEvent(new CustomEvent("platzky:track", { detail: { name, props } }));
const loadUmami = () => { window.umami = { track }; };
const flush = () => document.dispatchEvent(new Event("DOMContentLoaded"));
%s
%s
console.log(JSON.stringify(delivered));
"""


def _inline_listener() -> str:
    head = UmamiPlugin({"website_id": WEBSITE_ID}).get_head_html()
    match = re.search(r"<script>(.*?)</script>", head, re.DOTALL)
    assert match is not None
    return match.group(1)


def _run(scenario: str, listener: str | None = None) -> str:
    script = HARNESS % (_inline_listener() if listener is None else listener, scenario)
    result = subprocess.run(
        ["node", "-e", script], capture_output=True, text=True, check=True, timeout=30
    )
    return result.stdout.strip()


def test_head_contains_listener_and_umami_script_tag():
    head = UmamiPlugin({"website_id": WEBSITE_ID}).get_head_html()

    assert '"platzky:track"' in head
    assert f'data-website-id="{WEBSITE_ID}"></script>' in head


def test_events_before_umami_loads_are_in_order_after_flush():
    scenario = """
emit("a", {x: 1}); emit("b", {});
loadUmami(); flush();
"""

    assert _run(scenario) == '[["a",{"x":1}],["b",{}]]'


def test_events_are_held_until_flush():
    scenario = 'emit("a", {}); loadUmami();'

    assert _run(scenario) == "[]"


def test_event_after_flush_is_delivered_immediately():
    scenario = """
loadUmami(); flush();
emit("late", {k: "v"});
"""

    assert _run(scenario) == '[["late",{"k":"v"}]]'


def test_blocked_umami_drops_events_without_throwing():
    scenario = 'emit("a", {}); flush(); emit("b", {});'

    assert _run(scenario) == "[]"


def test_detail_is_not_mutated():
    scenario = """
const detail = Object.freeze({ name: "a", props: Object.freeze({ x: 1 }) });
document.dispatchEvent(new CustomEvent("platzky:track", { detail }));
loadUmami(); flush();
"""

    assert _run(scenario) == '[["a",{"x":1}]]'


def test_harness_detects_missing_listener():
    # Pair for the cases above: without the listener nothing is delivered.
    scenario = 'emit("a", {}); loadUmami(); flush();'

    assert _run(scenario, listener="") == "[]"
