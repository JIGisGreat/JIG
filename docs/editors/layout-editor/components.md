# Components

> Status: Implemented; Planned: more components and a gallery (`src/lib/editors/layout/`).

A layout is built from the design system's components. [The layout document](layout-document.md#what-it-holds) lists them all by group. This page covers those with more to say: the display components, links and pictures, the media and other containers, the other controls, how typed values are checked, text and headings, shapes and file fields.

## The display components

In the Add menu, Display's text components come first, its own items, two steps from Add: Text, Heading, Markdown and Badge ([Text](#text)). The rest are in categories: Status, Data, Lists and Media. Layout › Arrange has a **Divider** (a line, Thin to Thick) beside the Spacer.

- **Status:** Alert (a feedback colour, a title, a line and an Action Label, a link that fires its **Action** event, as a Button's Press does), Callout, Empty State (an icon, a title and a line) and Spinner.
- **Data:**
  - **Meter:** a value in a range, green where its Best says (Low, Middle or High) and red at the far end.
  - **Progress Ring.**
  - **Stars:** a score, halves too, and how many it's out of. Rating is the control that sets one.
  - **Chart:** a chart a data source made, or one written in the sidebar from a starting point, its Data a list drawn as its dataset ([graph/charts.md](../../graph/charts.md#in-a-widget)).
- **Lists:** Table (a list of objects; its columns, or else the first row's fields), List (each item a line, one with a Title and a Link as its title, linked), Timeline, Feed Item (one entry: a name or icon, a title, a line, a time, unread or not), Link List and Tag Group (a Badge per item).
  - A list's items are objects whose fields are read by name, as a [Repeat](interface-and-bindings.md#one-for-each-item)'s are: a Timeline's Title, Date, Description, Icon and Colour; a link's Label, Link, Icon and Badge; a tag's Text and Colour.
  - Or the items are text, read as the first of those fields.
  - A List's, Link List's or Timeline's Source can be Posts, a site's posts ([library/sites](../../library/sites/building-a-site.md#posts-lists)), as a Repeat's can: those published, or inside JIG its drafts and scheduled ones too, of its Site in a layout that isn't a site's ([inside JIG](../../library/sites/building-a-site.md#posts-lists-inside-jig)).
- **Media:** Avatar (a picture, or the name's initial, or an icon, with a dot, count or status badge), Avatar Group (a Name and Picture per item, overlapping, those past At Most counted), Thumbnail (a picture in a frame of a set shape, with a caption), QR Code and [Shape](#shapes).
  - A Thumbnail's picture from the web waits for its *Show picture from …*, as an Image's does.
  - An avatar's picture from the web shows its initial instead, unless Preferences allows the site.
- **Links**: a Link List's, a Feed Item's, a Thumbnail's, an Image's, a Button's and an Icon Button's, and a Form's Then Go To ([below](#links)).

## Links

A **Link** is set in the sidebar as one of two kinds:

- **Web Address:** http(s) or mailto, opened in a new tab.
- **A Page of This Site:** picked from a list of the site's pages, Pages first, the home page (`/`) first of all, marked with a house, then posts and tag pages, each with its address. A page is kept by what it is (`page:<layout key>`), so the link follows the page when it moves. Once published, it's linked in the same tab ([library/sites/publishing.md](../../library/sites/publishing.md#links-to-the-sites-pages)).

**Which site's pages.** The list is the site that's published the Page being edited; for a Web Template, each site that draws in it; with none known, every site's. A page picked that isn't published is marked *(not published)*: it links nowhere until it is. In the app (a dashboard, a widget), a page of a site links nowhere, and anything else typed is drawn, not linked.

**A Form's Then Go To** is set the same way. A page picked is where the published form sends a visitor, followed when the page moves. A web address typed sends them there, and an address in the site (`/thanks/`) still works ([library/sites/forms.md](../../library/sites/forms.md#forms)).

**A Link List's items** are edited as a list, each a Label and a Link, added, removed and moved up or down. Or they're bound to a list, as any property is (a site's [Pages](../../library/sites/publishing.md#links-to-the-sites-pages), for a menu).

- **Direction** lays them Down, or Across and wrapping, as a menu.
- **Breadcrumbs** draws it as a trail: across, in small, quieter text, with a › between the items (‹ right to left). The last item is the page it's on, as plain text with `aria-current="page"` rather than a link. The whole is in a `nav` named *Breadcrumbs*, the same in the app and on a published page.

**An Image with a Link** is a link around the picture, as a Thumbnail's is: a header's logo going to the home page. It's the same Link, checked the same way: a web address opens in a new tab anywhere, a page of the site in the same tab once published, and anything else (a `javascript:` address) is drawn without a link. Its Alt Text is the link's name, read out. In Edit mode a click selects it.

**Buttons with a Link.** A **Button** or **Icon Button** with a Link is a link drawn as the button on a published page. In the app its Press fires as before, a web address opens in a new tab, and a page of a site does nothing.

**Markdown's links.** On a published page, a **Markdown** component's links to the site work too: relative ones, `/about/` (the site's own address, made relative), and `page:<layout key>`. In the app, and everywhere else Markdown is drawn, only http(s) and mailto are links.

## Pictures

**Picking one.** An **Image**'s Source, a Video's Poster and every **Background**'s Picture (a component's, a widget's, a Page's, a template's) are picked with the file dialog's **Files** or **Resources**, the images kept as resources ([graph/images/image-values.md](../../graph/images/image-values.md#images-as-resources)). Or they're typed: a path in the files folder, or, for an Image or a Poster, a web address.

**A resource is kept by its reference** (`image:<id>`), so renaming it or filing it in another catalogue leaves it shown. The field shows it by its name; typing there replaces it with what's typed. A layout naming one is among its [users](../resource-manager.md#users), and a page published with one carries a copy of the picture in its site ([library/sites/publishing.md](../../library/sites/publishing.md#pictures)).

**Dim and Blur.** A **Background**'s Picture, a component's or a layout's own, has these two settings under it, then its Picture Size, Picture Position, Repeat and Attachment ([layout.md](layout.md#background)):

- **Dim** (0 to 100 %, none at first) fades it into the page's own colour, as an editor's background fades into the editor's ([window/backgrounds.md](../window/backgrounds.md)), so what's over it reads.
- **Blur** (0 to 40 pixels) softens it within its edges and corners, under what's inside.

Both are plain CSS, so a published page carries them with nothing else: `picture-look.ts` draws a layer of the page's colour over the picture, and sets `--picture-blur`, which `styles/utilities/background.css` blurs it by, from a layer behind what's inside. A Page drawn in a Web Template takes its own Dim and Blur for its own picture (none where it sets none), never its template's; a page with another Background leaves the template's showing.

**An Image's own settings:**

- **Alt Text:** what it shows, in words, read to those who can't see it and published as its `alt`. Left empty, the picture is taken as only for its look, and a screen reader passes over it.
- **Opacity** (100% at first) lets what's behind it through.
- **Blur** (0 to 40 pixels) softens it within its box, not spreading past it.

These are a background's Dim and Blur, drawn by the same code ([window/backgrounds.md](../window/backgrounds.md)), with Opacity in place of Dim, since an Image is over a page rather than over an editor's colour.

## Media and the other containers

The design system's media and its other containers:

- **Accordion** (Layout › Panels): a section per component inside, named by its Sections as a Tabs' tabs are, and opened by its name.
  - **First Open** opens the first at the start.
  - **Several Open** leaves the others open when one opens; off, it closes them.
  - In Edit mode every section is open, so what's in each can be picked.
- **Form** (Layout › Panels): what's inside it, and a button (its Button's label) that fires **Submit**. On a published page it's an HTML form whose controls a visitor fills in and sends into the site's submissions table. Then its Thank You shows, or its Then Go To page opens (a [Link](#links): a page of the site or a web address), and Form Submitted triggers fire ([library/sites/forms.md](../../library/sites/forms.md#forms)).
- **Carousel** (Layout › Arrange): what's inside, side by side, in a strip that slides. It's dragged, or moved by Previous and Next under it (Buttons, shown while it doesn't all fit). Each component is an Item Width wide, with Space Between them.
- **Masonry Grid** (Layout › Arrange): what's inside in so many Columns, each item under the one before without rows, so cards of different heights pack; with a Gap. Its columns are its own, not fewer on a narrow screen, since a widget's width isn't the screen's.
- **Video** and **Audio** (Display › Media): a recording from a web address or a path in the files folder, with a Title (and an Artist, or a Poster and an Aspect Ratio), playing once or on a Loop.
  - One from the web waits for its *Show video from …* or *Load audio from …*, as an Image's picture does, under the same Preferences. A Video's Poster from another site shows only once that site is allowed.
  - An Audio player fits a narrow box: its volume slider gives way to the Mute button, then its time to the time played.
- **Map** (Display › Media): OpenStreetMap's map of a Latitude and Longitude at a Zoom (1, the world, to 19, a street), with a Marker. Nothing else is embedded. It waits for its *Show map from www.openstreetmap.org*, and is shown in a sandboxed frame.
- **Calendar Month** (Controls › Date and Time): a month to pick a day on. Its value is `YYYY-MM-DD` and it fires Change, as the Date does. It starts at its Starts On's month, or this one, with Marked Days dotted: a list of days, or items with a Date field, read as a Timeline's are.

## Placeholders

Some displays can have no value yet: an **Image** without a picture, or a **Video** or **Audio** player with nothing to play (one fed a song a data source hasn't made yet). Each draws a placeholder its size where it will be, so nothing moves when the value comes:

- an Image or Video: a dashed box with its icon, at its Aspect Ratio (an Image without one at 4:3 until its picture comes);
- Audio: the player itself, dimmed, with nothing to play.

In Edit mode the placeholder says what's missing.

## The other controls

The design system's other controls:

- **Icon Button** (Controls › Actions): only an icon. Its Label is its tooltip and its name. It fires **Press**, or goes to its [Link](#links). Plain at first.
- **Button Group** and **Split Button** (Controls › Actions): a Button Group's Buttons side by side, joined or apart; a Split Button's Label with a Menu of others beside it. Each fires **Press** and holds the label of the one pressed, so the data sources it runs can read which. Their buttons are separated by commas, or a list of text, or items with a Label and an Icon.
- **Search** (Controls › Text): words to search for. It fires Change once typing settles or on Enter, as a list's search sends them. On a published page, it searches the site's posts ([sites.md](../../library/sites/posts.md#search)).
- **Colour** (Controls › Choice): a colour picked or typed, as `#rrggbb`.
- **Options** of a Select, Multi-select, Choice and Checkboxes, and the values a list control holds: separated by commas, or a list of text or of items (`display-items.ts`).
  - Each item is read by its Value (or ID, Key) and its Label (or Title, Name, Text), either standing for the other. So List Models' Models gives its models' values and names.
  - Each value is offered once.
  - An item with neither is left out, and in the Layout Editor the control says how many were.
- **Stepper** and **Pagination** (Controls › Navigation): a Stepper's Steps one under another (text, or items with a Label and a Description), those before the current one done; and a Pagination's page numbers. Each holds a number from 1, the current step or the page shown, set by clicking one, and fires Change.

## Checking what's typed

**Each control checks what its kind and properties imply** (`checks.ts`):

- an Email's shape (`name@example.com`);
- a Web Address's (`http://` or `https://`, or none);
- a Number Field's or a Counter's Min and Max and Whole Numbers;
- a Date's or a Calendar Month's real day, as `YYYY-MM-DD`;
- a Time's `HH:MM`;
- a Phone's whole number with its country's code;
- a Colour's `#rrggbb`;
- a Code's length and characters.

**Required.** A control that can hold nothing has **Required** too, after its own properties: a Switch must be on, a Rating given a star, a list given an item. Those that always hold something don't: a Slider, a Range, a Number Field, a Colour, the buttons, a Stepper and Pagination. Nor does Search, since an empty search is still a search.

**Showing what's wrong.** It shows under the control, in both forms, once the control is touched: once the user leaves it or fires its event, or an event that reads it waits for it. An empty Required field doesn't start out red. Where the control's design-system component takes an `error`, its field is outlined too.

**An event waits while a control it reads is wrong.** That's the control firing it, the controls given to the data sources it runs, and those given by the widget's outputs, which its [answer](../chat/widgets.md#answering) and its [wires](../dashboard/apps.md) carry. Nothing runs and nothing is sent, and each wrong control shows why. This is for the user, not for safety, which stays where values are used: a workflow still checks what it's given, and a value bound from elsewhere isn't held back.

## Text

**Text, Heading and Markdown** (`text-components.ts`, drawn by `TextWidget.svelte`) take the same type settings. A Text's type is the design system's (`src/lib/styles/tokens/typography.css`):

- **Size** on the type scale, 2XS to 5XL (SM at first), or **Custom**, in pixels, for a slide's title or a poster's;
- **Weight**, Light to Black (Regular at first), and **Font**: Body, Display, Mono or Quote;
- **Italic**, **Underline** and **Strikethrough**, and **Transform** (Uppercase, Lowercase, Capitalize);
- **Line Height** (None to Loose) and **Letter Spacing** (Tightest to Widest), Normal at first;
- **Align**: Left, Centre, Right or Justify; and **Vertical Align**: Top, Middle or Bottom, where it sits in a box taller than it, as a page's text boxes do.

**A Heading** is a title, drawn as a real heading, `<h1>` to `<h6>`, by its **Level**, 1 to 6 (2 at first), so a screen reader and a search engine read the page's outline from it. Its Text is bound as a Text's is.

- Its look is the theme's heading styles (`styles/base/typography/headings.css`: the Display font, bold, a size for each level), so Size, Weight, Font, Line Height, Letter Spacing, Colour and Align start at **Theme**. Each can be set as a Text's is, over the theme's.
- **One Level 1 per page** reads best, the page's title, with Level 2 for its sections and so on down. It's a convention, not enforced.

**A Markdown** takes the same settings, each at **Theme** at first, as Markdown draws it: set on its body, its headings keeping their sizes beside it (a `#` heading half as large again as the text), and its links their own colour. Align centres every paragraph and heading; a Font of Mono sets all of it in the theme's mono font.

A widget saved before these had a Bold and four sizes. Bold is read as the Bold Weight, Large as LG, and Huge as 3XL and Semibold (unless Bold). A Bold bound to a parameter or an output is dropped, since a weight isn't true or false.

## Shapes

A **Shape** (Display › Media) is a rectangle, an ellipse or a line filling its box (`Shape.svelte`, the design system's). It's for what a page shows that isn't text or a picture: a band of colour behind a title, a frame, a rule, an arrow pointing at something, as Canva's and PowerPoint's shapes are.

- **Colour:** a rectangle's or an ellipse's fill, or a line's colour. **Outline:** a rectangle's or an ellipse's. Each is None, one of the theme's (Primary, Accent, the feedback colours, Normal and Quiet as text has them, Border, and the surfaces), or Custom.
- **Thickness**, the line's or the outline's in pixels, and **Dashes**: Solid, Dashed or Dotted.
- A rectangle's **Corners**, rounded in pixels. A line's **Direction**: Across or Down its middle, or corner to corner; and **Arrows** at either end or both.
- **Opacity**, in percent, so what's under it shows: a tint over a picture.

Its box is its own fill and outline, so its Layout has no Padding, Background, Corners, Border or Shadow. On a page it's the size it's given. In a widget's flow, a rectangle or an ellipse is at least a band's height.

## File fields

The Image Field and File Field hold a file's path, as a node's path input does. The file is either:

- chosen with the file dialog (a picture from the files or the image resources); or
- brought from the user's computer, by its button, by its drop zone while none is chosen (the design system's Dropzone, which Drop Zone turns off), or by a drop anywhere on it. It goes into a folder in the files folder (Uploads To, *Uploads* at first), its name numbered if it's taken.

The Image Field shows the picture.
