"""Sites (docs/library/sites/README.md): pages people outside JIG can read, drawn when they're
published into a folder of plain files. `store.py` the document and `SiteStore`, `files.py` what's
written in a site's folder, `head.py` what a page's head says and `site_files.py` the sitemap and
robots.txt. The operations are `operations/sites.py`."""

from .files import (
    Snapshot,
    move_page,
    page_file,
    remove_page,
    set_unlisted,
    sweep,
    write_asset,
    write_missing,
    write_own,
    write_page,
    write_redirect,
)
from .language import Translation, language_of
from .store import (
    ASSETS,
    POST_ADDRESS,
    SITE_PREFIX,
    Draft,
    Published,
    Site,
    SiteStore,
    address_of,
    free_table,
    site_id,
)

__all__ = [
    "ASSETS",
    "POST_ADDRESS",
    "SITE_PREFIX",
    "Draft",
    "Published",
    "Site",
    "SiteStore",
    "Snapshot",
    "Translation",
    "address_of",
    "free_table",
    "language_of",
    "move_page",
    "remove_page",
    "set_unlisted",
    "site_id",
    "sweep",
    "page_file",
    "write_asset",
    "write_missing",
    "write_own",
    "write_page",
    "write_redirect",
]
