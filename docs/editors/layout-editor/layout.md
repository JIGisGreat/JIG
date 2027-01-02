# Layout

> Status: Implemented (`layout-style.ts`, `theme-values.ts`).

Every component's properties end with a **Layout** section in the sidebar, the same for each. It says how big the component is, where it sits, how it looks and whether it's shown. This page covers that section, its Background and Sticky, what's left to the theme, how rows and columns lay out what's inside, grids on a phone, Visible, and background effects.

## The Layout section

The Layout section is the same for each component (a Spacer's has only its Visible and spans). It starts with [Visible](#visible). **The box is the component**: its size, shape and place are the component's own, and what it draws fills it, so a Card given a 16:9 shape is a 16:9 card (`layout-style.ts`).

- **Form**, for a control with a compact form (every one but the buttons, Colour, the file fields, Stepper and Pagination): **Compact**, one row with its label inside, at first; or **Normal**, its label above.
- **Column Span** and **Row Span**, in a grid: the columns and rows it takes, such as a hero card across the top (no more columns than the grid has). A grid's components fill their cells unless placed.
- **Overflow**, what's too big for its box (a Markdown's long text at a Fill or Fixed Height):
  - **Visible** (at first): shown past its edge;
  - **Scroll**: scrolled within its box;
  - **Hidden**: cut off at its edge.

  It's the same on a dashboard, a published page and a fixed-size page. Printed or rendered, where nothing scrolls, Scroll cuts off as Hidden does.
- **Width** and **Height**, sized as Figma's auto layout sizes:
  - **Hug**: its own size (no more than what holds it).
  - **Fill**: along a row or column, a share of its free space with the others that fill (along a column, no less than what's in it, unless its Overflow scrolls or cuts it off); across it, all of it.
  - **Fixed**: in pixels.
  - **Auto** (at first): as what holds it lays it out. Across a column, as its Align says (Stretch fills); along a row, as its Justify says (Fill grows it); in a grid, its cell filled.

  At Auto these hug: a Button, an Icon Button, a Button Group, a Split Button, a Badge, an Icon, those sized in pixels (Avatar, Avatar Group, Spinner, Progress Ring, Stars, QR Code), and an Image with a Max Size. An Image without one fills.
- **Place**, where it sits in what holds it: one of nine points (Top Left to Bottom Right), or as its container aligns it (at first). In a row or a column, it takes the free space before it, or around it, to get there. So a column needs a height (its Height, an Aspect Ratio, a grid's row) for a place up or down to move it. In a grid, the cell's height is what it moves in; in a stack, the stack's.
- **Position**: **Normal** (at first), or **Sticky**, kept at the top as the page scrolls, a **Sticky Offset** in pixels below it ([below](#sticky)).
- **Margin**, on the design system's spacing scale, or Custom in pixels. A container's **Gap** takes the same.
- **How it looks:**
  - **Padding**;
  - **Background**: Theme, None, one of the theme's surfaces or tints at an **Opacity**, a **Picture** ([from the files or the image resources](components/pictures.md#pictures)), or Custom, the user's own colour ([below](#background)). A picture from the web isn't shown, since it would load without being asked.
  - **Backdrop Blur**: what's behind it blurred, as frosted glass ([below](#background)).
  - **Corners**, **Border** (a width and a colour) and **Shadow**.

  Each is on the design system's scales or Custom, **Theme** at first ([below](#the-themes-value)), and **None** for none at all. They go on the component's own surface when it draws one (a Card's, a Stat's, a Badge's, a button's, an Alert's, a Callout's, a field's, a Choice's segments), and on its box otherwise. They go over the theme's look as CSS has it: the theme gives a component its look, and a widget's setting overrides it. A button's colour is its Colour, so a Button, an Icon Button and a Button Group have no Background.
- **Effects**, a Column's, a Row's, a Grid's and a Stack's: [background effects](#background-effects) over its Background, under what's inside.
- **Aspect Ratio**: the design system's (Square, 3:2, 4:3, 4:5, 16:9, 9:16, Widescreen, Anamorphic, IMAX) or Custom. An Image's own Aspect Ratio does this for it.

A widget saved before version 3 had Stretch among the places, and a Button's Fill Width. They're read as a Width and Height of Fill, and a Width of Fill.

## Background

A **Background** is one shape wherever it's set: a component's or a container's in its Layout section, and a widget's, a Page's or a template's own in the Layout tab (`background.ts`). Each is plain CSS, so a published page carries it with no script.

**A colour** is one of the theme's surfaces or tints, or Custom, the user's own (which may have its own alpha). Under it:

- **Background Opacity** (100 % at first): how much of the colour shows. Less lets what's behind it through, the theme's colours too (`color-mix` with transparent).

**Backdrop Blur** (0 to 40 pixels, none at first), every component's that has a surface: what's behind it is blurred, as frosted glass (`backdrop-filter`). It shows only through a Background that lets something through, so give it one with less Opacity: a header over a page's picture.

**A picture** has six settings under it:

- **Dim** and **Blur**, as [Pictures](components/pictures.md#pictures) has them.
- **Picture Size**: **Cover** (at first) fills the box, cut to fit; **Contain** shows all of it; **Auto** draws it at its own size; **Custom** at a **Picture Width** in pixels, its height in proportion.
- **Picture Position**: one of nine points, Centre at first: where it sits, and what's kept when it's cut to fit.
- **Repeat**: **None** (at first), **Both Ways**, **Across** or **Down**, tiling it where it's smaller than its box.
- **Attachment**: **Scrolls with the Page** (at first), or **Fixed**, kept still in the window as the page scrolls.

**Fixed on a page.** A page that flows (a Page, a Web Template) with a Fixed picture draws it as a layer the window's size, kept in the reader's window as its effects are ([below](#background-effects)), the page's own colour under it. So a Cover picture is sized to the window, not to the page's whole length, and looks the same on a short page and a long one. Through templates, it's the innermost level whose Background is set that counts: a Page's own, or its template's. On the canvas the layer fills the view at any zoom. A page of a size, printed or rendered, scrolls its picture with it.

**Fixed on a component** is CSS's own `background-attachment: fixed`: the picture stays still and window-sized, seen through the component's box. On the canvas, zoomed to other than 100 %, it scrolls with the page.

**In the file.** `background_opacity`, `backdrop_blur`, `background_size`, `background_custom_size`, `background_position`, `background_repeat` and `background_attachment`, as properties or in the layout's `surface`, each bindable. A layout without them draws as before: all of its colour, no blur, Cover, centred, not repeated, scrolling.

## Sticky

**Position: Sticky** keeps a component its **Sticky Offset** (0 pixels at first) from the top of what scrolls as the page scrolls, over what comes after it (`position: sticky`). Every component and container has it; it's mostly for a container, a header's Row.

**It sticks only while what holds it is on screen.** A sticky component stays within its container: once the container's bottom scrolls past, it goes with it. So a header that should stay all the way down sits straight on the page, or in its Web Template, at the top level, not in a Column only as tall as the header. A Page's own component in its template's slot sticks while the slot is on screen. The published page and the Layout Editor's canvas put a page's top-level components straight in the page's column, so one there sticks for the whole page.

**On the canvas** it sticks within the sheet as the view scrolls; zoomed to other than 100 %, a little off where it sticks, as the zoom is a transform.

## The theme's value

**Theme names what the theme gives.** A look left to the theme is **Theme**, and the Component tab names what the theme gives it:

- a Card's Padding is *SM (Theme)*;
- its Background is *Surface (Theme)*, with the surface's swatch;
- a Text's Shadow is *None (Theme)*;
- a value off the scale is in pixels (*8, 12 px (Theme)*);
- a shadow or colour of the theme's own is *Its Own (Theme)*.

**Where it's read.** It's read where the canvas draws the component, so it's the page's own theme and side, and the component's own kind of control. The component's inline look is taken off for one read and put back before anything is drawn. It's read again as the component, its layout's theme or the window's look changes (`theme-values.ts`), never per field. A component the canvas doesn't draw (a Repeat with no items) shows plain Theme.

**Colours.** A colour whose Normal is the theme's own says so the same way, with the swatch of the colour the page draws:

- a Text's and an Icon's Colour is *Text (Theme)*, and a Border Colour *Border (Theme)*, the Theme Editor's names for them;
- a Button's, an Icon Button's or a Button Group's is the colour its style takes from the theme's buttons, named as one of the theme's (*Primary (Theme)*) or *Its Own (Theme)*.

These were the theme's already, so nothing saved changes. A Spinner's or a Shape's colour starts at one of the theme's colours (Accent) rather than the theme's own choice. A Text's Line Height and Letter Spacing are steps on the theme's scale, Normal among them, so they're named as they are.

**None is none at all,** not the theme's: a Card with None Padding and Border is its contents with no padding or outline. Before version 8 a component's None was the theme's, so a layout saved before is read with Theme where it had None. The layout's own Background and Padding keep theirs, which was always none.

As a website builder's inspector shows an inherited value greyed, Theme says what's inherited, and choosing it goes back to it.

## Justify and align

- **Justify**, a Row's and a Column's, places what's inside along it: Start, Centre, End, Space Between, Around or Evenly, or **Fill** (a Row's at first), which grows each item left at Auto to share the free space.
- **Align**, a Row's and a Column's, places what's inside across it: Start, Centre (a Row's at first), End, or **Stretch** (a Column's at first), which fills it with each item left at Auto.
- **Row Height**, a Grid's: Fit (each row as tall as it needs), Equal (each as tall as the tallest), or Custom in pixels.
- **A Spacer** is space in a row or column: the free space (Fill), pushing what's after it to the end, or a size on the spacing scale. Edit mode shows it hatched.

**The widget's own look.** The widget has a **Background** and **Padding** of its own, in the Layout tab (Medium at first). They're bound in its `surface`, as a component's properties are, to a value or a parameter. It pads itself, so where it's shown adds no padding around it, and its background reaches its edges. A widget's Background is **Card** at first, which None leaves out ([dashboard/placements.md](../dashboard/placements.md#widgets)).

## A grid on a phone

A Grid's **Columns on a Phone** (1 at first, no more than its Columns) are its columns on a page narrower than 600 pixels, a phone's. A component's Column Span takes no more of them. So cards side by side on a desktop stack on a phone. A [Repeat](interface-and-bindings.md#one-for-each-item) laid out as a Grid has its Columns on a Phone too, by the same rules in `RepeatWidget.svelte`.

**It's plain CSS**, so a published page needs no script:

- **On a published page**, a media query asks the reader's window.
- **In the Layout Editor**, a container query asks the flowing sheet (`page`, as wide as the [width](web-pages.md#widths-and-zoom) chosen), so the preview at a phone's width is what a phone shows.
- **On a dashboard**, a widget is on neither and keeps its Columns.

A published page isn't a container itself: Chromium styles what's inside a container again once it's laid out, and its buttons faded in from a link's colour as each page loaded. Real breakpoints are for later.

## Visible

Every component's Layout section starts with **Visible** (on at first). Off, the component isn't drawn and takes no room: what's after it closes up, on a dashboard, in a Widget area, on a page, printed and published alike.

It's a property like any other, so it's bound like one ([Bindings](interface-and-bindings.md#bindings)): to a parameter, a data source's output, or a **control**. That's how a button or a choice shows and hides something:

- **A Switch** (or anything holding a yes or no) gives it directly: on means shown.
- **A control holding something else** gives it with **Is**, the value that shows it: a Choice, a Select, a Button Group (which holds the label of the button pressed last), and Checkboxes and Multi Select (which hold lists). Is is the binding's own second field, offered from the control's typed options (the first at once) or typed. The component is shown while the control holds that value, or holds a list with it.
- **On a dashboard**, bound to one of the widget's parameters, another placement's output shows and hides it through the wires ([dashboard/apps.md](../dashboard/apps.md)): a Button's Press sending Set to it, or a logic node between.

**In Edit mode** a hidden component is still drawn, faded and hatched, so it can be clicked and selected. **H** hides the selected components and **Alt+H** shows every hidden one, as Blender's do, each one undo step; both are in the right-click menu too. They set Visible to a value, so a component whose Visible is bound is left to its binding. Out of Edit mode the canvas draws what a dashboard would.

**The component tree's eyes** hide and show, as the Outliner's do:

- Each row ends in an eye, open while the component is shown, and closed, its row faded, while it's hidden.
- A click on one hides or shows that component. A press dragged across others sets each as the first was set, all one undo step.
- A component whose Visible is bound has a dashed eye that isn't a button, its tooltip saying the binding decides. It's changed in the sidebar.

**In the file.** A component without Visible is shown, and a control binding without Is gives its value, so nothing older needed reading up. The binding's Is is `equals` in the file: a text the control's value is compared with, as text. It's `controlIs` in `src/lib/graph/bindings.ts` and `control_is` in `bindings.py`, held to the same cases, so filling a layout to render it reads it as the canvas does.

## Background effects

**Where they are.** A layout's Layout tab has **Effects** under its Background: the stack of effects an editor's background has ([window/backgrounds.md](../window/backgrounds.md#effect-settings)). They are Grid, Dots, Gradient, Rain, Particles, Falling Code, Snow, Grain and Scanlines, each with its settings, added, ordered and removed as there.

- **Who has them:** a Page, a Layout's pages, a Document Template and a Web Template. A widget hasn't, as a dashboard has its own ([dashboard/dashboards.md](../dashboard/dashboards.md#background)). A **Column**, a **Row**, a **Grid** or a **Stack** has Effects in its Layout section, over its own box: a hero section with snow falling.
- **Where they're drawn:** over the page's Background and under what's on it, alike on the canvas, in the page strip, presenting, rendered and [published](../../library/sites/publishing.md#background-effects). Reduce Motion stills them.
- **How:** by the window's own `Backdrop.svelte`, without its picture (`SurfaceEffects.svelte`).

**How far they reach:**

- A page that flows keeps its effects in the reader's window as it scrolls, as tall as the window (on the canvas, the part of the sheet in the view, at any zoom).
- A page of a size has them over the whole page, and a component over its box.
- A Page drawn in a [Web Template](web-pages.md#a-page-in-its-template) draws its own once it sets any. Otherwise it draws those of the innermost of its templates that sets any (a template's over its parent's). Its field names these as the level under it (*Template (Snow)*), as an area's background follows Preferences', and ↺ goes back to them.
- A Document Template's are drawn over its own Background, under the page's components.

**In the file.** They're kept as `effects` in the layout's `surface` or a component's properties, a stack as a background keeps one (`[{ "id": "s", "effect": "snow", "amount": "dense" }]`), a value that's never bound. Layout version 8 takes it, and Dim and Blur, as they are: a layout without them has none.
