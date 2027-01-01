"""Dashboard nodes: dashboards, layouts, themes, fonts, sites and their posts as data."""

from . import (
    dashboards,
    fonts,
    layouts,
    posts,
    rendering,
    site_drafts,
    site_languages,
    sites,
    themes,
)

MODULES = (dashboards, layouts, rendering, themes, fonts, sites, site_drafts, site_languages, posts)
