"""A site's operations, joined: its parts in the order `Operations` has them (the guide's Sites
list, engine/CLAUDE.md), so `__init__.py` names one base for them all."""

from __future__ import annotations

from .forms import FormOps
from .page_looks import PageLookOps
from .post_field_renames import PostFieldRenameOps
from .post_keys import PostFieldOps
from .post_lists import PostListOps
from .post_pictures import PostPictureOps
from .post_types import PostTypeOps
from .post_watching import PostWatchOps
from .site_again import SiteAgainOps
from .site_drafts import SiteDraftOps
from .site_files import SiteFileOps
from .site_languages import SiteLanguageOps
from .site_moves import SiteMoveOps
from .site_pages import SitePageOps
from .site_starters import SiteStarterOps
from .site_tags import SiteTagOps
from .site_tree import SiteTreeOps
from .sites import SiteOps
from .span_pages import SpanPageOps
from .spans import SpanOps


class SitePartOps(
    SiteOps,
    PostWatchOps,
    PostFieldOps,
    PostFieldRenameOps,
    PostListOps,
    PostPictureOps,
    PostTypeOps,
    SpanOps,
    SpanPageOps,
    SitePageOps,
    SiteMoveOps,
    SiteAgainOps,
    SiteDraftOps,
    SiteTreeOps,
    SiteLanguageOps,
    SiteTagOps,
    SiteStarterOps,
    SiteFileOps,
    PageLookOps,
    FormOps,
):
    """Sites, their posts and tags, their pages, files and forms."""
