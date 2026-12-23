"""A model's licence and what it restricts (docs/architecture/safeguards/generated-media.md):
from its card or Civitai's permissions, worded once, by the engine, for every place that shows it:
Add Model's listing, a model's details and a loader's File."""

from __future__ import annotations

import asyncio

import pytest
from helpers import make_ops
from image_worker import parts
from test_image_downloads import Civitai, serve

from jig.messages import Message
from jig.nodes.common import model_files
from jig.runtimes import licences, origins

KEYS = ("licence", "restrictions", "known")


def _plain(found):
    return {k: found[k] for k in KEYS}


@pytest.mark.parametrize(
    ("card", "licence", "restrictions", "known"),
    [
        (None, None, [], False),
        ({"licence": "apache-2.0"}, "apache-2.0", [], True),
        (
            {"licence": "flux-1-dev-non-commercial-license"},
            "flux-1-dev-non-commercial-license",
            ["non_commercial", "use_restrictions"],
            True,
        ),
        ({"licence": "other"}, "other", ["own_terms"], True),
        ({"licence": "my-nc-licence"}, "my-nc-licence", ["non_commercial", "own_terms"], True),
        (
            {"permissions": {"commercial": ["Image"], "no_credit": False, "derivatives": True}},
            None,
            ["no_hosting", "no_selling_model", "attribution"],
            True,
        ),
        ({"permissions": {"commercial": []}}, None, ["non_commercial"], True),
    ],
)
def test_a_cards_licence_says_what_it_restricts(card, licence, restrictions, known):
    found = licences.terms(card)
    assert _plain(found) == {"licence": licence, "restrictions": restrictions, "known": known}
    # Worded once, by the engine: each restriction and the line, as messages the editor shows.
    assert found["words"] == [licences.RESTRICTIONS[r].said() for r in restrictions]
    assert found["line"] == licences.in_words(_plain(found)).said()


def test_the_line_lists_the_restrictions_as_a_list():
    found = licences.terms({"licence": "cc-by-nc-4.0"})
    values = found["line"]["values"]
    assert values["licence"] == "cc-by-nc-4.0"
    # A list, joined where it's shown as the language joins one.
    assert len(values["restrictions"]["list"]) == 2


@pytest.mark.parametrize(
    ("given", "commercial", "restrictions"),
    [
        # Its older API's single level allows the levels before it too.
        ("None", [], ["non_commercial"]),
        ("Image", ["Image"], ["no_hosting", "no_selling_model"]),
        ("RentCivit", ["Image", "RentCivit"], ["no_hosting", "no_selling_model"]),
        ("Rent", ["Image", "RentCivit", "Rent"], ["no_selling_model"]),
        ("Sell", ["Image", "RentCivit", "Rent", "Sell"], []),
        # A list says each one allowed.
        (["RentCivit"], ["RentCivit"], ["no_selling_images", "no_hosting", "no_selling_model"]),
    ],
)
def test_civitais_commercial_use_is_read_as_its_levels(given, commercial, restrictions):
    permissions = licences.civitai_permissions({"allowCommercialUse": given})
    assert permissions is not None and permissions["commercial"] == commercial
    assert licences.terms({"permissions": permissions})["restrictions"] == restrictions


def test_a_civitai_models_permissions_are_shown_and_kept(tmp_path, monkeypatch):
    c = Civitai()
    c.model = {"allowCommercialUse": ["Image"], "allowNoCredit": False, "allowDerivatives": True}
    serve(monkeypatch, c)
    ops = make_ops(tmp_path)
    got = asyncio.run(ops.browse_models("https://civitai.com/models/123"))
    assert got["terms"]["restrictions"] == ["no_hosting", "no_selling_model", "attribution"]
    asyncio.run(ops.pull_model("https://civitai.com/models/123"))
    [f] = asyncio.run(ops.local_models())["images"]
    assert f["origin"]["terms"] == got["terms"] == f["terms"]
    assert ops.model_terms(f["name"]) == got["terms"]


def test_a_hub_repositorys_licence_is_asked_of_its_api_as_it_is_browsed(tmp_path, monkeypatch):
    hub, _ = serve(monkeypatch)
    hub.cards["Comfy-Org/z_image_turbo"] = {"cardData": {origins.HUB_LICENCE: "cc-by-nc-4.0"}}
    ops = make_ops(tmp_path)
    got = asyncio.run(ops.browse_models("hf.co/Comfy-Org/z_image_turbo"))
    assert _plain(got["terms"]) == {
        "licence": "cc-by-nc-4.0",
        "restrictions": ["non_commercial", "attribution"],
        "known": True,
    }
    # A link to one of its files is the repository's too.
    file = (
        "https://huggingface.co/Comfy-Org/z_image_turbo/resolve/main/split_files/vae/ae.safetensors"
    )
    assert asyncio.run(ops.browse_models(file))["terms"] == got["terms"]


def test_the_hubs_card_is_asked_alongside_the_listing(tmp_path, monkeypatch):
    ops = make_ops(tmp_path)
    carded = asyncio.Event()

    async def listing(text):
        # Waits for the card: asked one after the other, it would never come.
        await asyncio.wait_for(carded.wait(), 5)
        return {"source": text, "models": []}

    async def card(src, environ, with_readme=True):
        carded.set()
        return None, {"licence": "mit"}

    monkeypatch.setattr(ops, "_browse_models", listing)
    monkeypatch.setattr(origins, "hub_card", card)
    got = asyncio.run(ops.browse_models("hf.co/someone/model"))
    assert got["terms"]["licence"] == "mit"


def test_a_model_without_a_record_says_its_licence_isnt_known(tmp_path, monkeypatch):
    ops = parts(tmp_path, monkeypatch, {"vae/ae.safetensors": 1000}, card=None)
    [f] = asyncio.run(model_files(ops, "vae"))
    assert f["value"] == "ae.safetensors"
    assert f["detail"] == Message("Licence not known: check its page")
    [listed] = asyncio.run(ops.local_models())["images"]
    assert listed["origin"] is None and listed["terms"]["known"] is False
    assert listed["terms"]["line"] == {"id": "Licence not known: check its page", "values": {}}
