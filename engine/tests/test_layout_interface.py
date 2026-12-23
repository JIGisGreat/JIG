"""A widget's interface (docs/editors/layout-editor/interface-and-bindings.md#its-interface): its
outputs and events beside its parameters (F21a)."""

import pytest
from test_agents import client
from test_layouts import make_widget

FIELD = {"id": "f", "type": "textfield"}
BUTTON = {"id": "b", "type": "button"}
SOURCE = {"id": "s", "name": "Data", "workflow": ""}


def test_outputs_and_events_are_kept_as_given(tmp_path):
    output = {
        "id": "o",
        "name": "City",
        "type": "string",
        "description": "",
        "value": {"kind": "control", "component": "f"},
    }
    events = [
        {"id": "e", "name": "Search", "component": "b", "event": "press"},
        {"id": "d", "name": "Loaded", "source": "s"},
        {"id": "u", "name": "Unset"},
    ]
    with client(tmp_path) as c:
        w = make_widget(
            c, components=[FIELD, BUTTON], sources=[SOURCE], outputs=[output], events=events
        )
        assert w["outputs"] == [output]
        assert [(e["id"], e["component"], e["event"], e["source"]) for e in w["events"]] == [
            ("e", "b", "press", None),
            ("d", None, None, "s"),
            ("u", None, None, None),
        ]
        # Changed through Update Layout, each the whole list.
        res = c.patch(f"/api/layouts/{w['id']}", json={"outputs": [], "events": events[:1]})
        assert res.status_code == 200, res.text
        assert (res.json()["outputs"], len(res.json()["events"])) == ([], 1)


@pytest.mark.parametrize(
    "fields",
    [
        {"outputs": [{"id": "o", "value": {"kind": "event", "field": "time"}}]},
        {"outputs": [{"id": "o"}, {"id": "o"}]},
        {"outputs": [{"id": "o", "type": "Not A Type"}]},
        {"events": [{"id": "e", "component": "b"}]},
        {"events": [{"id": "e", "component": "b", "event": "press", "source": "s"}]},
        {"events": [{"id": "e"}, {"id": "e"}]},
    ],
)
def test_an_unsound_output_or_event_is_refused(tmp_path, fields):
    with client(tmp_path) as c:
        res = c.post("/api/layouts", json={"components": [BUTTON], **fields})
        assert res.status_code == 400, res.text


def test_version_5_reads_an_older_widget_with_no_outputs_or_events():
    from jig import layouts

    w = layouts.Layout.model_validate({"version": 3, "components": [BUTTON]})
    assert (w.version, w.outputs, w.events) == (layouts.LAYOUT_VERSION, [], [])
    assert w.model_dump(mode="json")["version"] == layouts.LAYOUT_VERSION
