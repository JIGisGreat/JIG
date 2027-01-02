"""A site's own fields as the site nodes' inputs (docs/library/sites/a-site.md): Create Site's
sockets and Update Site's field list. No nodes of its own."""

from ...node import Input
from ..common import name_field

SIDE = [("light", "Light"), ("dark", "Dark"), ("both", "Both")]
# What a site can be started from (docs/library/sites/a-site.md#starters).
STARTERS = [("none", "None"), ("simple", "Simple Site")]


def starter_field() -> Input:
    """Create Site's Starter."""
    return Input(
        "enum",
        options=STARTERS,
        default="none",
        description="Started from: Simple Site appends Essentials' Simple Site templates (a "
        "site template with a header, a Content slot and a footer, and page, post and Posts "
        "index templates drawn in it) and makes them its Page, Post and Index Templates, "
        "unless those are given, with a sample Home and About Page and a sample post, drafts "
        "to rewrite or delete; None, nothing",
    )


def site_fields() -> list[Input]:
    return [
        name_field("site"),
        Input(
            str,
            id="address",
            default="",
            description="Where the public reaches it, https://mywebsite.com; empty if not known",
        ),
        Input(
            str,
            id="theme",
            default="",
            suggest="themes",
            description="The theme (theme:<id>) pages with none of their own are drawn in",
        ),
        Input(
            "enum",
            id="side",
            options=SIDE,
            default="light",
            description="Its theme's side; Both follows each reader's system",
        ),
        Input(
            str,
            id="posts",
            default="",
            description="The table its posts are records of; empty makes one, posts or posts_2…",
        ),
        Input(
            str,
            id="template",
            default="",
            suggest="layouts",
            description="The Web Template (layout:<id>) its posts are drawn in, unless a post "
            "names its own: given each post's Title, Body, Date, Tags, Summary, Address and "
            "Related, and the site's Latest and All Tags, by parameters of those names",
        ),
        Input(
            str,
            id="tag_template",
            default="",
            suggest="layouts",
            description="The Web Template (layout:<id>) each tag's page, at /tags/<tag>/, is "
            "drawn in, given Tag and its Posts, and Latest and All Tags, by parameters of those "
            "names; empty, no tag pages",
        ),
        Input(
            str,
            id="page_template",
            name="Page Template",
            default="",
            suggest="layouts",
            description="The Web Template (layout:<id>) its Pages are drawn in, unless a Page "
            "names its own: its Slots hold each Page's own components; empty, a Page is drawn "
            "alone",
        ),
        Input(
            str,
            id="submissions",
            default="",
            description="The table what visitors send through its pages' Forms goes into; empty "
            "makes one, submissions or submissions_2…",
        ),
        Input(
            str,
            id="post_address",
            name="Post Address",
            default="",
            description="Where a post with no address of its own is published, {year}, {month}, "
            "{day} and {slug} (its title) filled in: /news/{slug}/; empty, /{year}/{slug}/",
        ),
        Input(
            "json",
            id="menu",
            default=[],
            description="The pages a parameter Pages lists, for a menu, in order: a list of "
            "page:<layout key> (post:<id>, tag:<tag>); empty, every top Page by Order then title",
        ),
        Input(
            str,
            id="description",
            default="",
            description="What the site is, in a sentence: the description of a page with none "
            "of its own, and what a link to it shows where it's shared",
        ),
        Input(
            str,
            id="icon",
            default="",
            subtype="file_path",
            picture="shown",
            description="Its icon, shown in a browser's tab: an image resource (image:<id>) or a "
            "picture's file, kept by reference and published as a PNG",
        ),
        Input(
            str,
            id="image",
            name="Share Image",
            default="",
            subtype="file_path",
            picture="shown",
            description="The picture a link to one of its pages shows where it's shared (a "
            "post's own image field is over it): an image resource (image:<id>) or a picture's "
            "file; shown only once the site has its address, which a shared picture needs",
        ),
        Input(
            bool,
            id="source_link",
            name="Source Code Link",
            default=False,
            description="Whether its pages end with a link to JIG's source, as the GNU AGPL asks "
            "of anyone who runs a modified JIG for others",
        ),
        Input(
            str,
            id="language",
            default="",
            description="The language its pages are written in, a BCP 47 tag (en-CA, fr), which "
            "each page's html lang and its feeds say; empty, the language JIG is shown in",
        ),
        Input(
            "json",
            id="languages",
            default=[],
            description="Its other languages, beside its main Language, a list of tags (fr, "
            "pt-BR): each one's pages are under its tag lowercased (/fr/about/), New Translation "
            "making them; one with pages can't be removed",
        ),
        Input(
            str,
            id="index_template",
            name="Index Template",
            default="",
            suggest="layouts",
            description="The Web Template (layout:<id>) Posts' index page is drawn in, at its "
            "Index Address, given its Posts and Type by parameters of those names; empty, none",
        ),
        Input(
            str,
            id="index_address",
            name="Index Address",
            default="",
            description="Where Posts' index page is, once it has an Index Template; empty, /posts/",
        ),
        Input(
            "json",
            id="post_types",
            name="Post Types",
            default=[],
            description="Its streams of posts beside Posts, all at once, each an object: name "
            "(Projects), and id, table, template, address (/projects/{slug}/), index_template "
            "and index_address (/projects/), each made from its name when left out",
        ),
        Input(
            "json",
            id="tag_templates",
            name="Tag Templates",
            default=[],
            description="Tags' own templates, all at once, each an object: tag, template (its "
            "tag page's Web Template) and post_template (its posts'), each over the site's",
        ),
        Input(
            "json",
            id="type_names",
            name="Type Names",
            default={},
            description="Post types' names in each language, all at once, by type id (posts), "
            'each a name by language tag: {"posts": {"fr": "Articles"}}; a language with none '
            "says the type's own name",
        ),
    ]
