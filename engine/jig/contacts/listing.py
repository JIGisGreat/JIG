"""How contacts are listed (docs/communication/contacts.md#operations-and-nodes): by the database,
which filters, ranks, sorts and takes the page asked for (`ContactStore.listed`). A contact keeps
what that needs as it's saved (`ordered`): its name's order (`name_key`, indexed, the order Find
Contacts has always given), and its name in lowercase and its searched words for a search's rank.
Each address book's contacts and its groups' are counted in `contact_count` by an event on
`contact` (`COUNTED`), so listing address books doesn't count them."""

from __future__ import annotations

import re
import unicodedata
from typing import Any

COUNTED = """
DEFINE TABLE IF NOT EXISTS contact_count SCHEMALESS;
DEFINE EVENT IF NOT EXISTS contact_counted ON TABLE contact
WHEN $event != 'UPDATE' OR $before.book != $after.book OR $before.groups != $after.groups
THEN {
    IF $before.book {
        FOR $g IN array::concat([''], array::distinct($before.groups ?? [])) {
            UPSERT type::record('contact_count', [$before.book, $g])
                SET book = $before.book, name = $g, n = (n ?? 0) - 1;
        };
    };
    IF $after.book {
        FOR $g IN array::concat([''], array::distinct($after.groups ?? [])) {
            UPSERT type::record('contact_count', [$after.book, $g])
                SET book = $after.book, name = $g, n = (n ?? 0) + 1;
        };
    };
};
IF !record::exists(contact_count:counted) {
    DELETE contact_count;
    FOR $c IN (SELECT book, count() AS n FROM contact GROUP BY book) {
        CREATE type::record('contact_count', [$c.book, '']) SET book = $c.book, name = '', n = $c.n;
    };
    FOR $c IN (
        SELECT book, name, count() AS n FROM (
            SELECT book, name FROM (
                SELECT book, array::distinct(groups) AS name FROM contact
                WHERE array::len(groups ?? []) > 0
            ) SPLIT name
        ) GROUP BY book, name
    ) {
        CREATE type::record('contact_count', [$c.book, $c.name]) CONTENT $c;
    };
    CREATE contact_count:counted;
};
"""
# What a listing gives of each contact: everything but its vCard and photo, and whether it has one.
LISTED = "*, (photo != NONE AND photo != NULL AND photo != '') AS has_photo"
OMITTED = "OMIT vcf, photo"
# What the Contacts editor's order gives of each (`ContactStore.order`).
OUTLINE = "[ref, data.name, data.organization, book]"
# A search's rank (`rank`): its name is it, starts with it, has a word starting with it ($word,
# when the text could be one word: no space or separator in it); then anything else with it.
RANK = (
    "(IF name_lower = $text THEN 0 ELSE IF string::starts_with(name_lower, $text) THEN 1 "
    "ELSE IF $word AND string::contains(words, $spaced) THEN 2 ELSE 3 END) AS rank"
)
# What separates a contact's searched words.
SEPARATORS = r"[\s,.@-]+"


def filtered(books: list[str], group: str, text: str) -> tuple[str, dict[str, Any]]:
    """A listing's WHERE and its variables (`ContactStore.listed`)."""
    clause = "book IN $books"
    clause += " AND $group IN groups" if group else ""
    clause += " AND string::contains(search, $text)" if text else ""
    word = not re.search(SEPARATORS, text)
    values = {"books": books, "group": group, "text": text, "word": word, "spaced": " " + text}
    return clause, values


def ordered(data: dict[str, Any], search: str) -> dict[str, str]:
    """What the database lists and ranks a contact by: its name's order (`name_key`), and its
    name in lowercase and its searched words, each after a space, for a search's rank."""
    words = (w for w in re.split(SEPARATORS, search) if w)
    return {
        "name_key": name_key(data["name"]),
        "name_lower": data["name"].lower(),
        "words": "".join(" " + w for w in words),
    }


def name_key(name: str) -> str:
    """Where a name goes in a list by name, as text the database sorts by its characters: its
    letters without their accents and case first, so "Élise" is among the E's, then with its
    accents and case, then as written, so names that differ only by those keep one order. The
    three are joined by a character below any other in them, so one that's the start of another
    comes first, as it would alone."""
    name = name.replace("\x00", "").replace("\x01", "")
    folded = name.strip().casefold()
    base = "".join(c for c in unicodedata.normalize("NFKD", folded) if not unicodedata.combining(c))
    return f"{base}\x01{folded}\x01{name}"
