"""Panels on node types (docs/graph/nodes/menus-and-panels.md#panels): declared and checked, an item
list in one, and JIG's own large nodes folded with their inputs' ids as they were."""

import pytest
from test_evaluation import registry

from jig import default_registry


def test_panels_are_described_and_checked():
    # docs/graph/nodes/menus-and-panels.md#panels: a node's folds of its inputs, each named by its
    # inputs.
    from jig.node import Input, Node, Output, Panel
    from jig.node import node as declare
    from jig.registry import Registry, RegistryError

    def made(toggle: str | None, panel: str = "coat", kind: type | str = float) -> type[Node]:
        @declare("test.panels", label="Panels", panels=(Panel("coat", "Coat", toggle=toggle),))
        class Panels(Node):
            base = Input(float, description="Base")
            coat = Input(kind, panel=panel, description="Coat")
            coat_colour = Input("colour", panel="coat", description="Coat Colour")
            out = Output(float)

            def run(self, **values) -> dict:
                return {"out": 0.0}

        return Panels

    reg = Registry()
    reg.register(made("coat"))
    d = reg.descriptor()["nodes"][0]
    assert d["panels"] == [{"id": "coat", "name": "Coat", "toggle": "coat"}]
    assert [i.get("panel") for i in d["inputs"]] == [None, "coat", "coat"]
    assert "panels" not in next(n for n in registry().descriptor()["nodes"])
    with pytest.raises(RegistryError, match="doesn't have"):
        Registry().register(made(None, panel="sheen"))
    with pytest.raises(RegistryError, match="toggle"):
        Registry().register(made("base"))  # not in the panel
    with pytest.raises(RegistryError, match="toggle"):
        Registry().register(made("coat", kind=str))


# JIG's own large nodes, folded in panels (E121), with their inputs' ids as they were before:
# a panel is drawing alone, so a saved workflow's values and links keep to the same sockets.
PANELLED = {
    "ai.agent": "model profile system message images history tools skills max_steps thinking "
    "today format schema",
    "ai.chat": "model profile system prompt images history thinking seed format schema",
    "web.request": "method url query headers body_type body text_body content_type timeout "
    "follow_redirects fail_on_error",
    "media.save": "media folder file container if_exists delimiter padding video_codec "
    "audio_codec quality speed hardware extra timeout",
    "media.extract_frames": "media mode time every rate folder file format quality overwrite "
    "timeout",
    "media.render_notes": "notes tempo steps_per_beat waveform attack decay sustain release "
    "cutoff resonance volume channel drums length",
    "communication.send_mail": "account to cc bcc subject text html attachments reply_to "
    "reply_all quote forward forward_as draft drop_attachments",
    "communication.save_draft": "account to cc bcc subject text html attachments reply_to "
    "reply_all quote forward forward_as draft drop_attachments",
    "communication.find_messages": "accounts folder from to subject text unread flagged "
    "attachments since before thread address limit",
    "document.make_pdf": "text source folder file paper script_page number_scenes margin header "
    "numbers font files_from title if_exists delimiter padding",
    "document.encrypt_pdf": "path new_password owner_password allow_printing allow_copying "
    "allow_changes to_folder name password if_exists delimiter padding",
    "system.run_command": "command arguments shell folder stdin timeout sudo password_variable "
    "fail_on_error",
}


def test_the_large_nodes_panels_keep_their_inputs_ids_and_order():
    # docs/graph/nodes/menus-and-panels.md#panels: the descriptor's inputs as they were, each
    # panel's in it.
    by = {n["id"]: n for n in default_registry().descriptor()["nodes"]}
    for type_id, ids in PANELLED.items():
        d = by[type_id]
        assert [i["id"] for i in d["inputs"]] == ids.split(), type_id
        assert d["panels"], type_id
        folded = {i.get("panel") for i in d["inputs"]} - {None}
        assert folded == {p["id"] for p in d["panels"]}, type_id
    command = {p["id"]: p.get("toggle") for p in by["system.run_command"]["panels"]}
    assert command == {"sudo": "sudo", "advanced": None}
    # Item lists in Advanced: Agent's and Chat's Options, HTTP Request's Secret Headers and Run
    # Command's Environment; Thinking stays outside on both.
    agent, chat = by["ai.agent"], by["ai.chat"]
    for d in (agent, chat, by["web.request"], by["system.run_command"]):
        assert [lst.get("panel") for lst in d["items"]] == ["advanced"], d["id"]
    for d in (agent, chat):
        assert next(i for i in d["inputs"] if i["id"] == "thinking").get("panel") is None
    assert "panels" not in by["image.wan_vace_to_video"]


def test_an_item_list_can_be_in_a_panel():
    # docs/graph/nodes/menus-and-panels.md#panels: an input list's items and its empty socket in a
    # panel.
    from jig.node import Input, Items, Node, Output, Panel
    from jig.node import node as declare
    from jig.registry import Registry, RegistryError

    def made(panel: str, output: bool = False, alone: bool = False) -> type[Node]:
        @declare("test.listed", label="Listed", panels=(Panel("more", "More"),))
        class Listed(Node):
            base = Input(float, description="Base", panel=None if alone else "more")
            values = Items(types=["float"], panel=panel, output=output)
            out = Output(float)

            def run(self, **values) -> dict:
                return {"out": 0.0}

        return Listed

    reg = Registry()
    reg.register(made("more", alone=True))  # a panel of only a list
    d = reg.descriptor()["nodes"][0]
    assert d["items"][0]["panel"] == "more" and "panel" not in d["inputs"][0]
    with pytest.raises(RegistryError, match="doesn't have"):
        Registry().register(made("gone"))
    with pytest.raises(RegistryError, match="can't be in a panel"):
        Registry().register(made("more", output=True))
