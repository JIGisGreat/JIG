"""A model's licence and what it restricts
(docs/architecture/safeguards/generated-media.md#licences), from what its card says: a hub's
licence id (`apache-2.0`, `cc-by-nc-4.0`, or a name of its own for "other"), or Civitai's
permissions, which name no licence. `terms` gives the licence's name, its restrictions as codes
the editor words (`RESTRICTIONS`), and whether it's known at all; one without a card says so
rather than guessing, and a licence named that JIG doesn't know is terms of its own to read.

Restrictions are what a licence asks beyond keeping its notice: a permissive one (MIT, Apache)
has none."""

from __future__ import annotations

from typing import Any

from ..messages import Listed, Message

# Each restriction in words, as a model file's suggestion says it (the editor words the codes too).
RESTRICTIONS: dict[str, Message] = {
    "non_commercial": Message("not for commercial use"),
    "use_restrictions": Message("some uses forbidden by its licence"),
    "own_terms": Message("terms of its own to read"),
    "attribution": Message("credit its author"),
    "share_alike": Message("changes shared under the same licence"),
    "no_selling_images": Message("pictures it makes not to be sold"),
    "no_hosting": Message("not to be run as a paid service"),
    "no_selling_model": Message("it and its merges not to be sold"),
    "no_derivatives": Message("its merges and fine-tunes not to be shared"),
    "same_permissions": Message("merges shared under the same permissions"),
}

# Hub licence ids by what they restrict; another named is its own terms, to read.
_PERMISSIVE = {
    "apache-2.0", "mit", "bsd", "bsd-2-clause", "bsd-3-clause", "bsd-3-clause-clear", "isc",
    "cc0-1.0", "unlicense", "wtfpl", "afl-3.0", "bsl-1.0", "zlib", "postgresql", "ncsa",
    "artistic-2.0", "ecl-2.0", "pddl", "odc-by", "c-uda",
}  # fmt: skip
_KNOWN: dict[str, tuple[str, ...]] = {
    "cc-by-2.0": ("attribution",),
    "cc-by-2.5": ("attribution",),
    "cc-by-3.0": ("attribution",),
    "cc-by-4.0": ("attribution",),
    "cc-by-sa-3.0": ("attribution", "share_alike"),
    "cc-by-sa-4.0": ("attribution", "share_alike"),
    "cc-by-nc-2.0": ("non_commercial", "attribution"),
    "cc-by-nc-3.0": ("non_commercial", "attribution"),
    "cc-by-nc-4.0": ("non_commercial", "attribution"),
    "cc-by-nc-nd-3.0": ("non_commercial", "attribution", "no_derivatives"),
    "cc-by-nc-nd-4.0": ("non_commercial", "attribution", "no_derivatives"),
    "cc-by-nc-sa-2.0": ("non_commercial", "attribution", "share_alike"),
    "cc-by-nc-sa-3.0": ("non_commercial", "attribution", "share_alike"),
    "cc-by-nc-sa-4.0": ("non_commercial", "attribution", "share_alike"),
    "cc-by-nd-4.0": ("attribution", "no_derivatives"),
    "gpl-2.0": ("share_alike",),
    "gpl-3.0": ("share_alike",),
    "agpl-3.0": ("share_alike",),
    "lgpl-2.1": ("share_alike",),
    "lgpl-3.0": ("share_alike",),
    "mpl-2.0": ("share_alike",),
    "openrail": ("use_restrictions",),
    "openrail++": ("use_restrictions",),
    "creativeml-openrail-m": ("use_restrictions",),
    "bigscience-openrail-m": ("use_restrictions",),
    "bigscience-bloom-rail-1.0": ("use_restrictions",),
    "bigcode-openrail-m": ("use_restrictions",),
    "flux-1-dev-non-commercial-license": ("non_commercial", "use_restrictions"),
    "llama2": ("own_terms", "use_restrictions"),
    "llama3": ("own_terms", "use_restrictions"),
    "llama3.1": ("own_terms", "use_restrictions"),
    "llama3.2": ("own_terms", "use_restrictions"),
    "llama3.3": ("own_terms", "use_restrictions"),
    "llama4": ("own_terms", "use_restrictions"),
    "gemma": ("own_terms", "use_restrictions"),
}
# Civitai's allowCommercialUse values, and the restriction each one missing makes (RentCivit,
# run as a paid service on Civitai alone, lifts none of them elsewhere).
_CIVITAI_USES = {
    "Image": "no_selling_images",
    "Rent": "no_hosting",
    "Sell": "no_selling_model",
}
# Its levels, in order: one given alone, as its older API gives it, allows those before it too.
_CIVITAI_LEVELS = ("Image", "RentCivit", "Rent", "Sell")


def civitai_permissions(found: dict[str, Any]) -> dict[str, Any] | None:
    """Civitai's permissions for a model, as its API gives them on the model, for its card; None
    when it gives none."""
    uses = found.get("allowCommercialUse")
    if uses is None and not any(
        k in found for k in ("allowDerivatives", "allowDifferentLicense", "allowNoCredit")
    ):
        return None
    if isinstance(uses, str):
        level = _CIVITAI_LEVELS.index(uses) + 1 if uses in _CIVITAI_LEVELS else 0
        uses = list(_CIVITAI_LEVELS[:level])
    return {
        "commercial": [str(u) for u in uses or []],
        "derivatives": found.get("allowDerivatives") is not False,
        "different_licence": found.get("allowDifferentLicense") is not False,
        "no_credit": found.get("allowNoCredit") is not False,
    }


def _of_civitai(permissions: dict[str, Any]) -> list[str]:
    uses = set(permissions.get("commercial") or [])
    if not uses & set(_CIVITAI_LEVELS):
        found = ["non_commercial"]
    else:
        found = [r for use, r in _CIVITAI_USES.items() if use not in uses]
    if not permissions.get("no_credit", True):
        found.append("attribution")
    if not permissions.get("derivatives", True):
        found.append("no_derivatives")
    elif not permissions.get("different_licence", True):
        found.append("same_permissions")
    return found


def terms(card: dict[str, Any] | None) -> dict[str, Any]:
    """What a model's card says of its licence: `{licence, restrictions, known}`, `licence` its
    name as the card gives it (None from Civitai, which names none), `restrictions` codes of
    RESTRICTIONS, `known` whether either was told; and as the editor shows them, the one place
    they're worded: `words`, each restriction's message, and `line`, `in_words`' (as `said()`
    sends them)."""
    found = _terms(card or {})
    return {
        **found,
        "words": [RESTRICTIONS[r].said() for r in found["restrictions"]],
        "line": in_words(found).said(),
    }


def of_origin(origin: dict[str, Any] | None) -> dict[str, Any]:
    """A model's `terms`, from its record (`origins.read`), or unknown without one."""
    return origin["terms"] if origin else terms(None)


def _terms(card: dict[str, Any]) -> dict[str, Any]:
    if isinstance(card.get("permissions"), dict):
        return {"licence": None, "restrictions": _of_civitai(card["permissions"]), "known": True}
    licence = str(card.get("licence") or "").strip()
    if not licence:
        return {"licence": None, "restrictions": [], "known": False}
    key = licence.lower()
    if key in _PERMISSIVE:
        return {"licence": licence, "restrictions": [], "known": True}
    if key in _KNOWN:
        return {"licence": licence, "restrictions": list(_KNOWN[key]), "known": True}
    if "non-commercial" in key or "noncommercial" in key or "-nc-" in f"{key}-":
        return {"licence": licence, "restrictions": ["non_commercial", "own_terms"], "known": True}
    # A licence of its own (a model's "other"), named but not one JIG knows: its terms to read.
    return {"licence": licence, "restrictions": ["own_terms"], "known": True}


def in_words(found: dict[str, Any]) -> Message:
    """`terms` as a line for a model file's suggestion: "Licence: cc-by-nc-4.0, not for
    commercial use", or that it isn't known."""
    if not found["known"]:
        return Message("Licence not known: check its page")
    said = [RESTRICTIONS[r] for r in found["restrictions"]]
    if found["licence"] and said:
        return Message(
            "Licence: {licence}, {restrictions}",
            licence=found["licence"],
            restrictions=Listed(said),
        )
    if found["licence"]:
        return Message("Licence: {licence}", licence=found["licence"])
    if said:
        return Message("Permissions: {restrictions}", restrictions=Listed(said))
    return Message("No restrictions given")
