# Media and containers

> Status: Implemented.

The Accordion, Form, Carousel and Masonry Grid, video, audio, maps and Calendar Month.

## Media and the other containers

The design system's media and its other containers:

- **Accordion** (Layout › Panels): a section per component inside, named by its Sections as a Tabs' tabs are, and opened by its name.
  - **First Open** opens the first at the start.
  - **Several Open** leaves the others open when one opens; off, it closes them.
  - In Edit mode every section is open, so what's in each can be picked.
- **Form** (Layout › Panels): what's inside it, and a button (its Button's label) that fires **Submit**. On a published page it's an HTML form whose controls a visitor fills in and sends into the site's submissions table. Then its Thank You shows, or its Then Go To page opens (a [Link](links.md#links): a page of the site or a web address), and Form Submitted triggers fire ([library/sites/forms.md](../../../library/sites/forms.md#forms)).
- **Carousel** (Layout › Arrange): what's inside, side by side, in a strip that slides. It's dragged, or moved by Previous and Next under it (Buttons, shown while it doesn't all fit). Each component is an Item Width wide, with Space Between them.
- **Masonry Grid** (Layout › Arrange): what's inside in so many Columns, each item under the one before without rows, so cards of different heights pack; with a Gap. Its columns are its own, not fewer on a narrow screen, since a widget's width isn't the screen's.
- **Video** and **Audio** (Display › Media): a recording from a web address or a path in the files folder, with a Title (and an Artist, or a Poster and an Aspect Ratio), playing once or on a Loop.
  - One from the web waits for its *Show video from …* or *Load audio from …*, as an Image's picture does, under the same Preferences. A Video's Poster from another site shows only once that site is allowed.
  - An Audio player fits a narrow box: its volume slider gives way to the Mute button, then its time to the time played.
- **Map** (Display › Media): OpenStreetMap's map of a Latitude and Longitude at a Zoom (1, the world, to 19, a street), with a Marker. Nothing else is embedded. It waits for its *Show map from www.openstreetmap.org*, and is shown in a sandboxed frame.
- **Calendar Month** (Controls › Date and Time): a month to pick a day on. Its value is `YYYY-MM-DD` and it fires Change, as the Date does. It starts at its Starts On's month, or this one, with Marked Days dotted: a list of days, or items with a Date field, read as a Timeline's are.
