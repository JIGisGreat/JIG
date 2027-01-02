# Text and headings

> Status: Implemented.

Text, Heading and Markdown, and the type settings they share.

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
