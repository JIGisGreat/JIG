"""Sites (docs/library/sites/a-site.md): the document and the store. A site is a document in
`data/sites/<id>.json`, key `site:<id>`, not an asset; what it publishes is in its folder,
`data/public/<id>/` (`files.py`)."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from ..storage import ID_PATTERN, ReadCache, write_atomic
from .forms import Form
from .language import Translation
from .page_address import ASSETS as ASSETS
from .page_address import FORM_PATH as FORM_PATH
from .page_address import MISSING as MISSING
from .page_address import OWN_FILES as OWN_FILES
from .page_address import PART as PART
from .page_address import PART_MOST as PART_MOST
from .page_address import address_of as address_of
from .post_types import POSTS, POSTS_NAME, PostType, TagTemplate

SITE_FORMAT = "jig.site"
# The format's version: 2 since a site keeps its draft Pages and its posts' address (E125, `b82b`),
# 3 since its description, icon and share image (E127), 4 since its post types, Posts' index page
# and its tags' own templates (E133), its Pages' parents (E139), its Source Code Link (H138), and
# its Pages' Order and its Language (E146), added before 4 was released; 5 since its other
# languages, its pages' translations (E158) and post types' names by language (H212). An older
# site has none of them, so only its number changes as it's read; a newer one is refused, as an
# older JIG would drop them.
SITE_VERSION = 5
SITE_PREFIX = "site:"


class Published(BaseModel):
    """A page published at an address: the Page it was drawn from, with what, when, the files in
    `assets/` it uses, and the components a reader can't use yet. Frozen, as the store's copies
    of a site share their pages: a changed one is a copy put in its place (`Site.replace`, H87)."""

    model_config = ConfigDict(frozen=True)

    address: str
    layout: str
    title: str = ""
    values: dict[str, Any] = Field(default_factory=dict)
    published: str = ""
    assets: list[str] = Field(default_factory=list)
    still: list[str] = Field(default_factory=list)
    # A post's: its record's id, and what it held when published (`post_hash`), to tell when
    # it's changed since (docs/library/sites/posts.md).
    post: str = ""
    hash: str = ""
    # Its description; and a post's date and tags, what the lists of others show of it.
    description: str = ""
    date: str = ""
    tags: list[str] = Field(default_factory=list)
    # A post's: the record fields its template takes, which the lists' items give too
    # (`spans.own_fields`).
    fields: dict[str, Any] = Field(default_factory=dict)
    # Its parameters given what spans pages, by id (`latest`, `related`…), and what they were
    # given, as a hash, to tell when it's to be drawn again; a tag page's tag
    # (docs/library/sites/posts.md#what-spans-pages).
    spans: dict[str, str] = Field(default_factory=dict)
    spanned: str = ""
    tag: str = ""
    # Its Forms, what each takes, which the public server checks a submission against
    # (docs/library/sites/forms.md#forms).
    forms: list[Form] = Field(default_factory=list)
    # Unlisted: published at its address but left out of every list, tag page, the feed and
    # the search index, and asked not to be indexed (docs/library/sites/publishing.md#visibility).
    unlisted: bool = False
    # What it was drawn from, its layout and theme, as a hash: it's behind once they change.
    drawn: str = ""
    # A Page's: the Web Template it was drawn in, by key, its own components in its slots; empty
    # for none (docs/library/sites/building-a-site.md#slots).
    template: str = ""
    # What the engine gave a template's slots, by name: a post's Body, for Content.
    slots: dict[str, str] = Field(default_factory=dict)
    # The site's pages it links to, by target (`page:<key>`…), and the address each resolved to
    # when it was drawn, '' for one not published: it's drawn again once one differs
    # (docs/library/sites/publishing.md#links-to-the-sites-pages).
    links: dict[str, str] = Field(default_factory=dict)
    # A post's own share picture: its file in `assets/`, or a web address as its record gave it
    # (docs/library/sites/publishing-basics.md#what-a-pages-head-says).
    image: str = ""
    # A post's post type, by id, '' for Posts; an index page's, the post type it lists
    # (docs/library/sites/posts.md#post-types).
    post_type: str = ""
    index: str = ""
    # What its head names as its versions in the site's other languages, by `hreflang`, as a
    # hash, '' for none: said again in place once they change
    # (docs/library/sites/languages.md#published-in-each-language).
    alternates: str = ""


class Draft(BaseModel):
    """A Page of the site's not yet published: its layout, by key, and the address it's to be
    published at (docs/library/sites/a-site.md#a-sites-pages)."""

    model_config = ConfigDict(frozen=True)

    layout: str
    address: str


# Where a post with no address of its own is published: its year and its title's slug, at first
# (docs/library/sites/posts.md).
POST_ADDRESS = "/{year}/{slug}/"
# Where Posts' index page is, once it has an Index Template.
INDEX_ADDRESS = "/posts/"


class Site(BaseModel):
    format: Literal["jig.site"] = SITE_FORMAT
    version: int = SITE_VERSION
    id: str = Field(pattern=ID_PATTERN.pattern)
    name: str = "Site"
    # Where the public reaches it, for whole addresses; empty until it's known.
    address: str = ""
    # What a page with no theme of its own is drawn in: its theme, on one side, or both, each
    # reader's system choosing (docs/library/sites/publishing-basics.md#light-and-dark).
    theme: str | None = None
    side: Literal["light", "dark", "both"] = "light"
    # Its posts: the table in the user database they're records of, and the Web Template
    # each is drawn in unless it names its own (docs/library/sites/posts.md).
    posts: str = ""
    template: str | None = None
    # The Web Template its tag pages are drawn in; none, none are.
    tag_template: str | None = None
    # The Web Template its Pages are drawn in unless one names its own; none, a Page is drawn
    # alone (docs/library/sites/building-a-site.md#slots).
    page_template: str | None = None
    # The table what visitors send through its pages' Forms goes into
    # (docs/library/sites/forms.md#forms).
    submissions: str = ""
    # The pages its Pages list holds, by target, in order; none, every top Page by Order then title
    # (docs/library/sites/publishing.md#links-to-the-sites-pages).
    menu: list[str] = Field(default_factory=list)
    # Where its posts are published when one has no address of its own: `{year}`, `{month}`,
    # `{day}` and `{slug}` filled in (docs/library/sites/posts.md).
    post_address: str = POST_ADDRESS
    # Posts' index page, listing them, drawn in `index_template` at `index_address`; its other
    # post types, each with its own of everything Posts has; and its tags' own templates
    # (docs/library/sites/posts.md#post-types).
    index_template: str | None = None
    index_address: str = INDEX_ADDRESS
    post_types: list[PostType] = Field(default_factory=list)
    tag_templates: list[TagTemplate] = Field(default_factory=list)
    # What its pages' heads say of it
    # (docs/library/sites/publishing-basics.md#what-a-pages-head-says): its description, for a page
    # with none of its own; its icon and share picture, each an image resource (`image:<id>`) or a
    # file, kept by reference.
    description: str = ""
    icon: str = ""
    image: str = ""
    # Whether its pages end with a link to JIG's source, as AGPLv3 §13 asks of a modified JIG
    # (docs/library/sites/publishing-basics.md#source-code-link).
    source_link: bool = False
    # The language its pages are written in, a BCP 47 tag (`en-CA`), which their `<html lang>`
    # and its feeds say; empty, the language JIG's drawn in
    # (docs/library/sites/publishing-basics.md#language).
    language: str = ""
    # Its other languages, each a tag whose pages are under its prefix (`/fr/`), and each Page's
    # and post's language and original, by target, those in the main language with none
    # (docs/library/sites/languages.md).
    languages: list[str] = Field(default_factory=list)
    translations: dict[str, Translation] = Field(default_factory=dict)
    # A post type's name by its id, then a language's tag, over its own (`translations.type_name`).
    type_names: dict[str, dict[str, str]] = Field(default_factory=dict)
    # What JIG keeps of them, not set by hand: the icon's and share picture's files in `assets/`
    # (`icon`, `image`), what its pages' heads were last written with, as a hash, and its missing
    # page's files and what it was drawn from (publishing-basics.md#a-missing-page).
    kept: dict[str, str] = Field(default_factory=dict)
    headed: str = ""
    missing: list[str] = Field(default_factory=list)
    missing_drawn: str = ""
    pages: list[Published] = Field(default_factory=list)
    # Its Pages not yet published, each with the address it's to have: a Page belongs to one
    # site (docs/library/sites/a-site.md#a-sites-pages).
    drafts: list[Draft] = Field(default_factory=list)
    # Each Page's parent Page, both by layout key: a Page with none is at the top
    # (docs/library/sites/a-site.md#subpages). `tree.py` reads it.
    parents: dict[str, str] = Field(default_factory=dict)
    # Each Page's Order, by layout key, which its siblings and the Pages list are sorted by, then
    # title; a Page with none is 0 (docs/library/sites/a-site.md#order).
    order: dict[str, int] = Field(default_factory=dict)
    # The addresses pages were moved from, each to where it went.
    redirects: dict[str, str] = Field(default_factory=dict)

    @field_validator("name")
    @classmethod
    def _named(cls, v: str) -> str:
        return v.strip() or "Site"

    @field_validator("version")
    @classmethod
    def _version(cls, v: int) -> int:
        # Version 1 is read up as it is; a newer JIG's site isn't read, so it isn't written over.
        if v > SITE_VERSION:
            raise ValueError(f"a site of version {v} is a newer JIG's")
        return SITE_VERSION

    def own_assets(self) -> set[str]:
        """The files in `assets/` the site uses of its own, besides its pages': its icon, its
        share picture and its missing page's."""
        return {*self.kept.values(), *self.missing}

    @property
    def key(self) -> str:
        return f"{SITE_PREFIX}{self.id}"

    def page(self, address: str) -> Published | None:
        return next((p for p in self.pages if p.address == address), None)

    def known(self, address: str) -> str:
        """`address` as the site has it already, a page's, a redirect's or a draft's, when one
        differs from it only in case; else `address`. Addresses are told apart ignoring case, as
        a disk that ignores case would take `/About/` and `/about/` for one folder
        (docs/library/sites/publishing.md#publishing-a-page)."""
        want = address.casefold()
        for at in (
            *(p.address for p in self.pages),
            *self.redirects,
            *(d.address for d in self.drafts),
        ):
            if at.casefold() == want:
                return at
        return address

    def replace(self, was: Published, **changes: Any) -> Published:
        """The page `was` changed, in its place; the changed one."""
        now = was.model_copy(update=changes)
        self.pages = [now if p is was else p for p in self.pages]
        return now

    def draft(self, layout: str) -> Draft | None:
        """A Page of the site's not yet published, by its layout's key."""
        return next((d for d in self.drafts if d.layout == layout), None)

    def post_page(self, rid: str) -> Published | None:
        """Where a post is published, if it is."""
        return next((p for p in self.pages if rid and p.post == rid), None)

    def types(self) -> list[PostType]:
        """Its post types, Posts first, made of the site's own fields."""
        posts = PostType(
            id=POSTS,
            name=POSTS_NAME,
            table=self.posts,
            template=self.template,
            address=self.post_address,
            index_template=self.index_template,
            index_address=self.index_address,
        )
        return [posts, *self.post_types]

    def post_type(self, tid: str) -> PostType | None:
        """A post type by id, Posts for ''."""
        want = tid or POSTS
        return next((t for t in self.types() if t.id == want), None)

    def type_for(self, rid: str) -> PostType | None:
        """The post type a post's record is of: the one whose table it's in, or, for a table
        changed since, the one its page was published as."""
        table = str(rid or "").split(":", 1)[0]
        found = next((t for t in self.types() if t.table and t.table == table), None)
        if found is None and (p := self.post_page(rid)) is not None:
            found = self.post_type(p.post_type)
        return found


def site_id(key: str) -> str:
    """The id a site key (`site:<id>`) or a bare id names."""
    return key.strip().removeprefix(SITE_PREFIX)


def free_table(base: str, taken: set[str]) -> str:
    """A table for a new site: `base`, or `base_2` and on when another site has it."""
    return next(
        t for n in range(1, len(taken) + 2) if (t := base if n == 1 else f"{base}_{n}") not in taken
    )


def _read(path: Path) -> Site | None:
    """A site's document, parsed by pydantic's own JSON reader."""
    try:
        return Site.model_validate_json(path.read_bytes())
    except (ValidationError, OSError, ValueError):
        return None


def _own(s: Site) -> Site:
    """A copy of a site to change: its list of pages and its redirects, the pages themselves
    shared, since they're frozen."""
    return s.model_copy(
        update={
            "pages": list(s.pages),
            "redirects": dict(s.redirects),
            "drafts": list(s.drafts),
            "parents": dict(s.parents),
            "order": dict(s.order),
            "languages": list(s.languages),
            "translations": dict(s.translations),
        }
    )


class SiteStore:
    """Sites, one file each in `data/sites/`, and what each publishes in `data/public/<id>/`.
    Each document is kept as last read or written until its file changes (`ReadCache`), a copy
    given to each caller: at 500 pages it's over a megabyte, and a pass that draws them all again
    read and wrote it for each (H87). One saved `later` is kept only here until `flush`, a file
    beside it, `<id>.unsaved`, saying so till then: one left by a JIG that stopped mid-pass says
    the pages it drew aren't in the document (`cut_short`)."""

    def __init__(self, folder: Path, public: Path):
        self.folder = folder
        self.public = public
        self._kept: ReadCache[Site | None] = ReadCache()
        self._later: dict[str, Site] = {}

    def _path(self, sid: str) -> Path:
        if not ID_PATTERN.fullmatch(sid):
            raise ValueError(f"invalid site id {sid!r}")
        return self.folder / f"{sid}.json"

    def files(self, sid: str) -> Path:
        """The site's folder, what the public server serves."""
        if not ID_PATTERN.fullmatch(sid):
            raise ValueError(f"invalid site id {sid!r}")
        return self.public / sid

    def _known(self, sid: str, path: Path) -> Site | None:
        """The site as saved `later`, or as last read or written."""
        later = self._later.get(sid)
        return later if later is not None else self._kept.get(path, _read)

    def list(self) -> list[Site]:
        if not self.folder.is_dir():
            return []
        files = sorted(self.folder.glob("*.json"))
        self._kept.keep(files)
        found = (self._known(p.stem, p) for p in files)
        return [_own(s) for s in found if s is not None]

    def get(self, ref: str) -> Site | None:
        sid = site_id(ref)
        try:
            path = self._path(sid)
        except ValueError:
            return None
        s = self._known(sid, path)
        return _own(s) if s is not None else None

    def put(self, s: Site, later: bool = False) -> None:
        """The site saved; `later`, kept here only, for `flush` to save with what follows."""
        kept = _own(s)
        path = self._path(s.id)
        if later:
            if s.id not in self._later:
                self._unsaved(s.id).touch()
            self._later[s.id] = kept
            return
        write_atomic(path, s.model_dump_json(indent=2))
        self._kept.hold(path, kept)
        # What a pass drew is saved with it, but not what one JIG stopped in drew.
        if self._later.pop(s.id, None) is not None:
            self.settled(s.id)

    def _unsaved(self, sid: str) -> Path:
        return self.folder / f"{sid}.unsaved"

    def cut_short(self, sid: str) -> bool:
        """Whether a pass drew the site's pages again but JIG stopped before saving them: its
        folder has files its document doesn't list, which only drawing its pages again puts
        right."""
        return sid not in self._later and self._unsaved(sid).exists()

    def settled(self, sid: str) -> None:
        """The site's document lists all its folder has again."""
        self._unsaved(sid).unlink(missing_ok=True)

    def flush(self, sid: str) -> bool:
        """What was saved `later` written; whether there was any."""
        later = self._later.get(sid)
        if later is None:
            return False
        self.put(later)
        return True

    def delete(self, sid: str) -> bool:
        path = self._path(site_id(sid))
        self._kept.forget(path)
        self._later.pop(path.stem, None)
        self.settled(path.stem)
        if not path.is_file():
            return False
        path.unlink()
        return True
