"""A site started from a starter (docs/library/sites/a-site.md#starters): Essentials' web templates
appended together and made the site's, named for it, and its sample Pages and post made as
New Page and a post's record are, drafts each. Create Site's `starter` (`sites.py`)."""

from __future__ import annotations

import contextlib
import uuid
from typing import Any

from ..asset_libraries import ESSENTIALS, library_key
from ..sites import samples
from .base import Cause, OperationsBase
from .errors import Unavailable

# The starters a site is made from: Essentials' web templates appended together, each set as the
# site's template of its field (`fields`) or used by its samples (`side`, About's); and every
# part they bring, by its id in Essentials, renamed for the site, its texts by component id set
# to the site's name.
STARTERS: dict[str, dict[str, Any]] = {
    "simple": {
        "fields": {
            "page_template": "simple-page-template",
            "template": "simple-post-template",
            "index_template": "simple-posts-index",
        },
        "side": "simple-side-page-template",
    }
}
STARTER_PARTS = {
    "simple-site-header": ("Header", "brand"),
    "simple-site-footer": ("Footer", "name"),
    "simple-site-template": ("Site Template", ""),
    "simple-page-template": ("Page Template", ""),
    "simple-side-page-template": ("Side Page Template", ""),
    "simple-post-template": ("Post Template", ""),
    "simple-posts-index": ("Posts Index", ""),
}


class SiteStarterOps(OperationsBase):
    async def _site_starter(
        self, starter: str, data: dict[str, Any], cause: Cause | None
    ) -> dict[str, str]:
        """A starter's templates appended from Essentials, as Append does: what's here already
        as it shipped is used as it is, and anything changed is kept beside a fresh copy. Each
        is set as the site's template of its field, unless `data` names one, and with no Menu
        given, its sample Pages' ids are chosen and its Menu made of them and Posts' index.
        Returns the id here of every part the starter brings, by its id in Essentials, and the
        samples' ids (`home`, `about`)."""
        roles = STARTERS[starter]["fields"]
        ids = [*roles.values(), STARTERS[starter]["side"]]
        keys = [library_key("layouts", ESSENTIALS, lid) for lid in ids]
        got, here = await self._append(keys, cause)
        for field, key in zip(roles, here, strict=False):
            if not str(data.get(field) or "").strip():
                data[field] = key
        renamed = got["renamed"].get("layouts", {})
        out = {lid: renamed.get(lid, lid) for lid in STARTER_PARTS}
        out["home"], out["about"] = uuid.uuid4().hex, uuid.uuid4().hex
        if not data.get("menu"):
            data["menu"] = [f"page:layout:{out['home']}", f"page:layout:{out['about']}"]
            data["menu"].append("index:posts")
        return out

    def _starter_named(self, name: str, parts: dict[str, str], cause: Cause | None) -> None:
        """A starter's parts made the site's: each named for it (“Garden Notes Header”) and the
        header's and footer's text its name, so the next site started gets fresh copies."""
        for lid, (role, text) in STARTER_PARTS.items():
            w = self.layouts.get(parts.get(lid, ""))
            if w is None:
                continue
            changes: dict[str, Any] = {"name": f"{name} {role}"}
            if text:
                comps = [c.model_dump(mode="json") for c in w.components]
                for c in comps:
                    if c["id"] == text:
                        c["props"]["text"] = {"kind": "static", "value": name}
                changes["components"] = comps
            self.update_layout(w.key, changes, cause)

    async def _starter_samples(
        self, site: str, parts: dict[str, str], cause: Cause | None
    ) -> dict[str, list[str]]:
        """The sample Home and About Pages, drafts at `/` and `/about/` as New Page makes them,
        and a sample post, a draft record in its posts table, as New Post makes one: their
        layouts' keys and the post's record id. Without the database there's no post."""
        s = self._site(site)
        home = {**samples.home(s.name), "id": parts["home"], "type": "page"}
        side = f"layout:{parts['simple-side-page-template']}"
        about = {**samples.about(side), "id": parts["about"], "type": "page"}
        pages = []
        for doc, at in ((home, "/"), (about, "/about/")):
            made = self.create_layout(doc, cause)
            await self.set_page_site(made["key"], s.key, at, cause)
            pages.append(made["key"])
        posts: list[str] = []
        with contextlib.suppress(Unavailable):
            post = await self.create_record(s.posts, dict(samples.POST), None, cause)
            posts.append(post["id"])
        return {"pages": pages, "posts": posts}
