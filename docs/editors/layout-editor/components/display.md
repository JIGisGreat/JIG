# Display components

> Status: Implemented.

What a layout shows: status, data, lists and media displays, shapes, and the placeholders drawn while there's no value yet.

## The display components

In the Add menu, Display's text components come first, its own items, two steps from Add: Text, Heading, Markdown and Badge ([Text](text.md#text-and-headings)). The rest are in categories: Status, Data, Lists and Media. Layout › Arrange has a **Divider** (a line, Thin to Thick) beside the Spacer.

- **Status:** Alert (a feedback colour, a title, a line and an Action Label, a link that fires its **Action** event, as a Button's Press does), Callout, Empty State (an icon, a title and a line) and Spinner.
- **Data:**
  - **Meter:** a value in a range, green where its Best says (Low, Middle or High) and red at the far end.
  - **Progress Ring.**
  - **Stars:** a score, halves too, and how many it's out of. Rating is the control that sets one.
  - **Chart:** a chart a data source made, or one written in the sidebar from a starting point, its Data a list drawn as its dataset ([graph/charts.md](../../../graph/charts.md#in-a-widget)).
- **Lists:** Table (a list of objects; its columns, or else the first row's fields), List (each item a line, one with a Title and a Link as its title, linked), Timeline, Feed Item (one entry: a name or icon, a title, a line, a time, unread or not), Link List and Tag Group (a Badge per item).
  - A list's items are objects whose fields are read by name, as a [Repeat](../interface-and-bindings.md#one-for-each-item)'s are: a Timeline's Title, Date, Description, Icon and Colour; a link's Label, Link, Icon and Badge; a tag's Text and Colour.
  - Or the items are text, read as the first of those fields.
  - A List's, Link List's or Timeline's Source can be Posts, a site's posts ([library/sites](../../../library/sites/building-a-site.md#posts-lists)), as a Repeat's can: those published, or inside JIG its drafts and scheduled ones too, of its Site in a layout that isn't a site's ([inside JIG](../../../library/sites/building-a-site.md#posts-lists-inside-jig)).
- **Media:** Avatar (a picture, or the name's initial, or an icon, with a dot, count or status badge), Avatar Group (a Name and Picture per item, overlapping, those past At Most counted), Thumbnail (a picture in a frame of a set shape, with a caption), QR Code and [Shape](#shapes).
  - A Thumbnail's picture from the web waits for its *Show picture from …*, as an Image's does.
  - An avatar's picture from the web shows its initial instead, unless Preferences allows the site.
- **Links**: a Link List's, a Feed Item's, a Thumbnail's, an Image's, a Button's and an Icon Button's, and a Form's Then Go To ([below](links.md#links)).

## Placeholders

Some displays can have no value yet: an **Image** without a picture, or a **Video** or **Audio** player with nothing to play (one fed a song a data source hasn't made yet). Each draws a placeholder its size where it will be, so nothing moves when the value comes:

- an Image or Video: a dashed box with its icon, at its Aspect Ratio (an Image without one at 4:3 until its picture comes);
- Audio: the player itself, dimmed, with nothing to play.

In Edit mode the placeholder says what's missing.

## Shapes

A **Shape** (Display › Media) is a rectangle, an ellipse or a line filling its box (`Shape.svelte`, the design system's). It's for what a page shows that isn't text or a picture: a band of colour behind a title, a frame, a rule, an arrow pointing at something, as Canva's and PowerPoint's shapes are.

- **Colour:** a rectangle's or an ellipse's fill, or a line's colour. **Outline:** a rectangle's or an ellipse's. Each is None, one of the theme's (Primary, Accent, the feedback colours, Normal and Quiet as text has them, Border, and the surfaces), or Custom.
- **Thickness**, the line's or the outline's in pixels, and **Dashes**: Solid, Dashed or Dotted.
- A rectangle's **Corners**, rounded in pixels. A line's **Direction**: Across or Down its middle, or corner to corner; and **Arrows** at either end or both.
- **Opacity**, in percent, so what's under it shows: a tint over a picture.

Its box is its own fill and outline, so its Layout has no Padding, Background, Corners, Border or Shadow. On a page it's the size it's given. In a widget's flow, a rectangle or an ellipse is at least a band's height.
