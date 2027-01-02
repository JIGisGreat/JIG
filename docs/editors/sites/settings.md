# Settings and post types

> Status: Implemented.

This page covers the Settings view, the site's own fields in tabs of cards, and its post types and tag templates.

## Settings

The **Settings** view is the site's own fields in four tabs of cards, as Preferences' pages are (`SiteSettings.svelte`, each card a `SettingsCard.svelte`). The tab shown is the area's. Each change is an Update Site and an undo step as it's made.

- **Site:**
  - **Site:** its name, address, **Description** and **Language** ([library/sites](../../library/sites/publishing-basics.md#language)), which shows JIG's own language, by its name, while it's empty, and **Other Languages**, tags separated by commas (`fr, pt-BR`), each one's pages under its tag ([library/sites](../../library/sites/languages.md#a-sites-languages)). Language is greyed, saying why, while a page is published in another. Other Languages refused (a tag that isn't one, or a language with pages) keeps what was typed, marked not saved, so one slip doesn't lose the rest. Two sites sharing an address from before it was refused each name the other, and a site whose address is inside another's, or the other's inside its, is warned of with which is read there, each with a button to show it ([library/sites](../../library/sites/public-server.md#which-site)). A refused name, address or language is a warning, saying why, and leaves the header saved.
  - **Look:** its theme and side: Light, Dark, or **Both**, each reader's system choosing ([library/sites](../../library/sites/publishing-basics.md#light-and-dark)). The theme's first choice, no theme, is **None (JIG Default)**, apart from the built-in JIG Default listed after it.
  - **Forms:** its submissions' table.
  - **Where It's Read:** its web address and folder, and why the public server failed to start, if it did.
- **Pages:** the model's sentence; its **Page Template**, the web template its Pages are drawn in unless a Page names its own or No Template; and its **Menu**.
- **Posts:**
  - **Posts:** its table; **Post Template**, unless a post names its own; **Tag Template**, each tag's page, at `/tags/<tag>/` (with none, there are none); **Post Address**, where a post with no address of its own is published, `/{year}/{slug}/` at first, `/news/{slug}/` say (posts published already keep theirs); and **Index Template** and **Index Address**, a page listing them.
  - **Post Types** and **Tag Templates** ([Post types](#post-types)), and **Names by Language**, each type's name in each of the site's languages ([A post type's name](../../library/sites/languages.md#a-post-types-name)), once the site has its Language.
- **Sharing:**
  - **Icon and Sharing:** its **Icon** and **Share Image** ([below](#icon-and-sharing)).
  - **Source Code:** the site's **Source Code Link**, a switch, off at first, that ends every page with a link to JIG's source ([library/sites](../../library/sites/publishing-basics.md#source-code-link)).

### Icon and Sharing

**The Icon** is what a browser's tab shows. **The Share Image** is what a link to one of the site's pages shows where it's shared ([library/sites](../../library/sites/publishing-basics.md#what-a-pages-head-says)).

- Each is picked in the file dialog, from the files or the image resources, and shown by name (`SitePictureField.svelte`).
- A pick is sent at once. A path typed is sent once the field is left or given Enter, so one half typed isn't refused.
- The Share Image's hint says it needs the site's address until there is one, as a shared picture needs a whole address.

**Templates offered** are web templates. A site's Document Template from before web templates were told apart is shown as one, "(Document Template)", and kept until another is chosen ([library/sites](../../library/sites/building-a-site.md#web-templates-and-document-templates)).

**A change the engine refuses** (a Post Address without `{slug}`) is said, and the field goes back to what's saved, the header still saved.

**Changing the theme or a template** changes only what's published next. Look says how many pages that leaves behind, with **Publish Them Again**.

**The Menu** is the pages a parameter named Pages lists, for a header's menu, in their order. Each is moved up or down or removed, and one is added from its pages, a draft too, listed once it's published. With none, Pages lists every top Page by Order then title ([library/sites](../../library/sites/publishing.md#links-to-the-sites-pages)).

## Post types

The site's [post types](../../library/sites/posts.md#post-types) are listed under Posts in the toolbar, each with how many it holds, as a site's own program lists its custom post types in its admin menu. View lists them too.

**Each is set** in Settings' **Post Types** section: its Name, Table, Post Template (none, the site's), Address, Index Template and Index Address, each change the whole list sent with Update Site, an undo step.

**Add Post Type** asks for its name in a small dialog.

- It refuses a name whose id (its name made an address's part) a type or Posts has already, or `all`, which is reserved, and says so there. Cancel adds nothing.
- The engine makes its id, table and addresses from the name, and the section says where each type's feed is, and the feed of every type's posts together.
- **Remove** takes one away. The engine refuses this, and says so, while the type has posts published.

Posts' own Index Template and Index Address are in the Posts section.

**Tag templates** are Settings' **Tag Templates** section: a tag typed in **Add a Tag**, then its **Tag Page Template** (none means the site's) and **Its Posts' Template** (none means their post type's) chosen, or removed. The Tags view's Tag tab sets the same two for its tag ([The editor](the-editor.md#views)).

A post's own **Template**, in its sidebar, is **Default** at first: its first tag's post template, else its post type's, else the site's.
