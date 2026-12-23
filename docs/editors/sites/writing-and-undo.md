# Writing a post and undo

> Status: Implemented.

This page covers writing a post in place of the list, and what undo puts back.

## Writing a post

**A post written** opens in place of the list: its **title**, and its **body** in Markdown drawn as Live Preview (the Text Editor's, [text-editor/README.md](../text-editor/README.md)), with its other fields in the sidebar. **All Pages**, or Esc, goes back to the list.

- Each change is sent to its record a moment after typing settles, as Update Record, and is an undo step.
- A record changed elsewhere (by an agent, or the Database editor) is read again when nothing typed here is waiting.
- **Publish** (or **Publish Changes**, once it's published) sends what's waiting and draws it.

**New Post** makes a draft in the site's posts table, titled *Untitled Post*, and opens it.

- A site with no posts table says so as New Post is chosen.
- One with no Post Template says so as Publish is: "choose its Post Template in the Sites editor's Settings".
- A refused publish leaves the post saved, and the header says so rather than Not saved.

## Undo

The site's fields and its posts' are saved as they change, and each change is an undo step ([window/saving-and-undo.md](../window/saving-and-undo.md#undo)). Undo sets a site's or a post's fields back, moves a move back (taking away only the redirects moving back leaves, as the move reports them), puts a Page's parent and address back, sets a visibility back, deletes a new post or site (a Simple Site with its sample Pages and post, made again by redo), and puts a draft's delete back.

**Publishing a draft** is undone by making it a draft again, and scheduling one by that and its date put back. **Unpublishing** is undone by publishing it again, drawn as it is now.

**Drawing anew isn't undone**, as a run isn't: publishing over a page that's there, Publish Changes, and Publish Again. A Page replaced so is a draft of the site again, to publish anew. **Delete Site** asks first, saying its Pages and templates stay as layouts, and isn't undone, since what it published is files drawn when they were.

**Deleting what a site uses** (a template, a theme, a published Page's layout) asks first, naming the site, and takes it out of what uses it in the same step, which Undo puts back whole ([library/sites](../../library/sites/building-a-site.md#what-a-site-uses)).

**A failed undo or redo** is reported, and leaves the header's Saved alone: nothing was written.
