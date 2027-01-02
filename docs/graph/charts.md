# Charts and graphs

> Status: **Implemented** (v0.4): the Chart component, its colours, its cleaning and Preview, the `chart` type and the Chart node with every type, maps, a widget's Chart, charts in Markdown, which agents are taught to write by the [Charts skill](../ai/skills/documents-and-data.md#the-charts-skill), and charts in Make PDF's PDFs.

A chart is a value, not a picture. It's an [Apache ECharts](https://echarts.apache.org/) option, the JSON object ECharts draws from, held by a `chart` socket. It's drawn where it's shown, so it follows the theme, shows its values on hover and stays sharp at any size. The same value can be drawn as SVG without a browser, for a PDF or a page. Blender has no charts, so JIG follows Google Sheets' chart editor for how charts are made, and ECharts' own options for what a chart can be.

## The Chart component

`Chart.svelte`, in the design system, draws an option wherever charts are shown. ECharts (Apache 2.0, about 1 MB, a third of that compressed) is loaded the first time a chart is shown, not before. It holds only the series and components JIG's charts use (`echarts.ts`): bar, line, pie, scatter, heatmap, treemap, sunburst, graph, Sankey, tree, parallel, radar, gauge, pictorial bar, theme river, custom and map, with word clouds (`echarts-wordcloud`, ISC), [JIG's own series](#jigs-own-series) and [maps](#maps), drawn on a canvas.

What an option doesn't say, a chart has (`chart-defaults.ts`):

- **Values on hover:** a tooltip, following the axis on a line or bar chart (a crosshair) and the shape under the pointer on any other, kept inside the chart so a node's edge doesn't cut it off.
- **Axes from the edges:** a chart with axes is drawn from 8 px inside its place, its labels and axis names within, with room for a title, and for a legend above or below, grown with Resolution Scale as the theme's text is (the title's 18 px too), rather than ECharts' 65 px above and 80 below, most of a preview's height.
- **A title kept clear:** a legend put at the top goes under a title, and a pie, map, network graph, Sankey diagram, tree or word cloud is drawn below the title and any legend at the top and above one at the bottom, 8 px clear, unless its own `top` is lower. A gauge, sunburst or radar, placed by its centre, isn't moved.
- **A description for screen readers**, ECharts' own, unless `aria_label` names the chart instead.
- **Stillness with Reduce Motion** (docs/editors/preferences/interface.md): no animation.
- **Movement held still too:** with Reduce Motion a word cloud isn't placed word by word, nor a network graph seen settling.
- **Long series drawn quickly:** past 2,000 points a line is thinned as it's drawn (largest triangle, three buckets) and a scatter drawn as one shape. On the development page, 100,000 points take about 250 ms as a line and 400 ms as a scatter.
- **JIG's own series' values named** in the window's language where the option leaves them null: a violin's lowest, quartiles, median and highest, and a hexagon's count.

A value that isn't an object says *Not a chart*, and one ECharts can't draw says why in its place.

### JIG's own series

ECharts draws a shape it has no series for with a custom series. A custom series' drawing is a function, and cleaning drops functions. So JIG registers its own (`chart-series.ts`, ECharts 6's `registerCustomSeries`), and an option names one as text, `"type": "custom", "renderItem": "violin"`, with what it needs in `itemPayload`:

| Series | Each item | `itemPayload` |
|---|---|---|
| `span` | `[category, from, to]`: a bar between two values, as a waterfall's steps and a Gantt chart's tasks are | `across`: the bar lies across, its category up the side |
| `violin` | `[category, lowest, lower quartile, median, upper quartile, highest]`: a box between the quartiles, a line at the median and a whisker to each end, round the outline | `outlines`: each item's outline, a list of `[value, width]`, the width 0 to 1; `slot` of `slots`: side by side with other series |
| `hexbin` | `[x, y, count]`: a hexagon, pointed at the top, coloured as the visual map says | `rx` and `ry`: its radius across and up, in the axes' units |

### Colours

A chart takes its look from the design system's tokens (`chart-theme.ts`). They're read where it's drawn, and read again when the side shown, the theme or the Resolution Scale changes, since a canvas doesn't follow CSS. A chart on a layout's page follows the page's own [theme and side](../editors/layout-editor/pages.md#its-theme) as well (`setLocalLook`). A theme is made once for each look and shared by every chart in it. A chart out of view, as most of a long chat's are, takes the new theme when it's scrolled back. With 50 charts in a chat, a change of theme took 0.3 s and now takes under 0.1 s, and scrolling past them afterwards runs at a steady 60 frames a second (`npm run perf -- charts`):

- **Series** take the eight categorical colours, `--colour-chart-1` to `--colour-chart-8`, in that order: blue, orange, aqua, yellow, magenta, green, violet and red, each stepped for the light theme and the dark. The order keeps neighbours apart for colour-blind readers against both themes' surfaces (checked for colour-vision deficiency and contrast). A ninth series starts them again.
- **Magnitude** (a heatmap, a map) runs from `--colour-chart-low` to `--colour-chart-high`, light to dark blue on the light theme, the other way on the dark, so near nothing is near the surface.
- **Text** is in the theme's inks, axes and grid lines in its border colours, kept quiet, and the tooltip is a raised surface. Lines are 2 px, with a surface gap between slices and cells.

A map's places without a value are the grid lines' grey, with a line of the surface between neighbours, and the one under the pointer keeps its colour, outlined in ink.

Three of the light colours (aqua, yellow and magenta) are under 3:1 against the light surface, so a chart's legend and tooltip, never its colour alone, say which series is which.

### Safe

Charts come from agents, files and hand-written JSON. So an option is cleaned before ECharts sees it (`chart-clean.ts`), as Markdown is:

- **HTML is shown as text.** ECharts draws text on its canvas, where markup is only text, except in a tooltip: a tooltip's template has its own marks shown as text, keeping its line breaks (`<br>` or a new line), and the values filled into it ECharts escapes already. Its pointer's label is drawn on the canvas, so its template is left as written.
- **Nothing reaches CSS.** A tooltip's `extraCssText` and `className` are dropped, as is a style value with more than a value in it (`;`, braces, `url(`).
- **Pictures from the web wait**, as an Image's do (Preferences › Interface › Pictures from the Web): a symbol drawn as one (`image://…`) is a plain shape and a picture fill the theme's colour until *Show pictures from …* is clicked, or the site is allowed. A picture in the option itself (`data:image/…`) is drawn; one from anywhere else never is.
- **A title links only to the web**, in a new tab, as a link in Markdown does: a `target` or `subtarget` of `self`, `top` or `parent` would open it in JIG's own. Functions, keys that reach an object's prototype, and anything nested past 64 levels are dropped.

## The Chart node

**Chart** (Data › CSV, `nodes/data/charts.py`) draws a table's rows, as Parse CSV, Filter Rows or a model's JSON gives them, and outputs a `chart`, which JSON converts to as well ([model.md](model.md#sockets-and-types)). Google Sheets' chart editor is the model: pick the type, then the columns, and the rest has sensible defaults. Its **Type** hides the inputs a type doesn't use, as any menu does ([nodes/menus-and-panels.md](nodes/menus-and-panels.md#inputs-a-menu-uses)):

| Type | Columns | What's drawn |
|---|---|---|
| **Bar**, **Line**, **Area** | X, Values, Group | A series per column of Values, or per value of Group (the first column of Values, summed where an X repeats). Stacked puts each on the one before; Horizontal lays a bar chart's bars across, the first at the top |
| **Pie**, **Donut** | X, Values | A slice per name in X, its size the first column of Values, summed where a name repeats; slices of nothing or less are left out |
| **Scatter**, **Bubble** | X, Y, Size, Group | A point per row; a bubble's area, not its width, in proportion to Size, at most 40 px across |
| **Histogram** | Values | The first column of Values counted into Bins bars of equal width, at most 1,000; 0 chooses them as NumPy's `auto` does (the more of Sturges' rule and Freedman and Diaconis'), with round edges |
| **Heatmap** | X, Y, Values | A cell per X and Y, coloured by the first column of Values on the sequential ramp, summed where a pair repeats |
| **Streamgraph** | X, Values, Group | Series as Area's, flowing round a centre line instead of up from 0, along numbers, dates or names |
| **Waterfall** | X, Values | Each row's change, the first column of Values, as a bar from the running total before it to the one after; rises and falls each a colour. Horizontal lays it across |
| **Pictogram** | X, Values | A bar of repeated shapes per row, a series per column of Values. Horizontal lays it across |
| **Treemap**, **Sunburst** | Levels, Values | A rectangle or ring per name in each of Levels' columns, nested outermost first, each the size of its rows' first column of Values, or how many rows when there's no column of numbers. Levels empty is every column that isn't numbers; a row whose level is empty stops there |
| **Hexbin** | X, Y, Bins | The points counted into hexagons, Bins of them across (0 for 20), coloured by how many on the sequential ramp |
| **Violin** | X, Values, Group | The spread of the first column of Values for each name in X: a density's outline (a Gaussian kernel, Silverman's width) from the least to the greatest, round its quartiles and median; a series per value of Group side by side |
| **Radar** | X, Values | An axis per column of Values (three or more), a shape per row named by X, each axis from 0 to a round number at or above its biggest |
| **Parallel** | Values, Group | An axis per column of Values, of numbers, dates or names, a line per row, a series per value of Group |
| **Bullet** | X, Values, Target | A row per name in X: a bar of the first column of Values, a mark at Target, and the rest of Values as grey bands behind it, the nearest 0 darkest |
| **Gauge** | X, Values | The last row's first column of Values, named by its X, on a dial from 0 to 100, or to a round number past it |
| **Gantt** | X, Start, End, Group | A bar per row from Start to End, dates or numbers, a row of the chart per name in X, a series per value of Group |
| **Network Graph** | Source, Target, Values | A node per name in Source or Target and a link per row between them, as wide as the first column of Values summed; each node as big as its links. Past 400 nodes they're laid in a circle rather than left to settle |
| **Word Cloud** | X, Values | A word per name in X (or the first column that isn't numbers), as big as its rows' first column of Values summed, or how many rows have it; the 200 biggest |
| **Map** | X, Values, Map | A place per name or code in X (or the first column that isn't numbers), coloured by its rows' first column of Values summed, or how many rows name it, on the sequential ramp; **Map** empty is the world's countries, or a country's name or code its provinces and states ([Maps](#maps)) |

A column is a name, or a position from 0 for rows that are lists, as Get Column takes. Values and Levels are names separated by commas, and Values empty means every column of numbers the others don't use; X empty numbers the rows. A line's X of numbers or dates (ISO 8601) is an axis of them, sorted, and anything else one of categories, as a bar chart's always is. **Title** is shown above.

**Long series are thinned in the engine.** A line or area of more than 2,000 points keeps 2,000 (largest triangle, three buckets, which keeps peaks and dips), shared between its series, so a long one never reaches the window whole. A cell that's infinite or not a number (`1e400`, `nan`) is left out, as an empty one is. A line of 100,000 rows is made in about 0.3 s, and every other type in 0.1 to 0.35 s.

**The rest is ECharts' own options.** **Options** is an item list ([nodes/item-lists.md](nodes/item-lists.md)) whose items' names are paths into the option and whose sockets are their values, of any of text, number, Boolean, colour and JSON: `yAxis.name`, `series.0.smooth`, or `series.smooth` for every series. A name's `.001`, added to keep two apart, isn't read as part of its path, and a position more than 1,000 past a list's end is refused, as the items before it would be made. **Option**, linked from JSON, is a whole ECharts option merged over the chart, objects key by key and lists of objects item by item, as ECharts merges a second option; Options are set after it. With no Rows, Option is the chart, for one written by hand or by an agent.

## Maps

ECharts has no maps of its own, so JIG ships [Natural Earth](https://www.naturalearthdata.com/)'s, which are public domain: the world's countries (1:50 million, without Antarctica, a band along the bottom in any projection that keeps areas and almost never what a map's values are about) and each country's provinces and states (1:10 million), 241 maps.

- **Small enough to ship:** each map's outlines are simplified (Douglas and Peucker's), a country's to within about a 600th of its size and the world's to within 4 km, along the borders neighbours share, so a border is simplified once and drawn the same for both, and kept as TopoJSON, each shared border once: 3 MB in all, the world's 330 KB and most countries' a few. A country's places more than four times its size and 1,100 km from its middle (France's overseas regions, the Azores, Tokelau) are left off its map, or the rest would be too small to read. `scripts/maps/build.py` makes them from Natural Earth's files ([its README](../../scripts/maps/README.md)).
- **Fetched when wanted:** a map is in the window's files, `static/maps/<name>.json`, fetched and registered with ECharts (`chart-maps.ts`) the first time a chart's `map` names one: `world`, or a country's code, ISO 3166's two letters (`CA`), or Natural Earth's three where there's none.
- **Drawn in a projection**, so neither is stretched toward the poles: the world in Equal Earth, which keeps areas, and a country in Lambert's azimuthal equal-area, centred on its places. An option names another as text, since a projection is functions, which cleaning drops: `"projection": "equal-earth"`, `"azimuthal"`, or `"plain"` for longitude and latitude as they are.
- **Fitted to its box whole:** a map is as wide or as high as its box has room for and centred the other way, its shape kept, in a tall, narrow widget as in a wide one. ECharts sizes a map by its top and bottom alone, cutting it off at the sides of a narrow box, and stretches one given all four, so the window gives a map the sides an option leaves out and ECharts' `preserveAspect`, `contain` (`chart-maps.ts`); a side, size or `preserveAspect` the option sets is kept, and a map placed by a word alone (`left: 'center'`) is given the box's whole width or height to fit in.
- **Places found by any name:** the Chart node finds each row's place by its name, its code (`CA-ON`, `ON`, `CAN`), or its name in any of Natural Earth's 26 languages (`Deutschland`), ignoring case, accents and marks, from the names alone (`chart_regions.json.gz`, 0.7 MB), as the engine has no outlines. A place that isn't on the map is said under it, in the window's language, five named and the rest counted (a map series' `unplaced`, the first 100, and `unplacedCount`, all of them); when none is, the node says so. A chart that isn't the node's, a fence's or a widget's, names its places as the map does, and the window says those it doesn't have the same way, unless the series has a `nameMap` of its own.

## Preview

A `chart` value is drawn wherever values are shown by their type, and a folded preview says *Chart* (docs/editors/node-editor/nodes-and-links.md#output-previews): a Preview node, a node's opened preview, a workflow form's results and Info's outputs, 12 rem high and as wide as its place.

## In a widget

A widget's **Chart** component (Display › Data, docs/editors/layout-editor/components/display.md#the-display-components) draws its Chart property, at its Chart Height, with a Label for screen readers:

- **Bound** to a data source's output, usually a Chart node's, so the workflow makes the chart from its data and the widget shows it.
- **Written by hand** in the sidebar, as an option in JSON, kept each time what's typed is an object. **Start From** gives a starting point to write on: bar, horizontal bar, stacked bar, line, area, pie, donut, scatter or a world map, each with made-up rows (`chart-starts.ts`).
- **Data:** a list bound here, a data source's rows or a parameter's, becomes the chart's dataset, the first `dataset`'s `source` (`chart-data.ts`), so a chart written by hand draws data the widget gets. With no `encode`, ECharts reads columns in order: the first names the categories (or places, on a map, by the names the map has), and each series takes the next. The starting points are written this way, so any rows of that shape draw. Left empty, the chart keeps its own data; bound and empty (a data source that hasn't run yet), it draws a placeholder its size rather than its made-up rows, which would read as the data. Rows with no numbers in them (a folder's entries) draw nothing, so Edit mode says so (each series takes a column of numbers); outside it, as with the empty case, the placeholder is silent.

## In Markdown

Wherever JIG shows Markdown (chat, the Docs editor, the Text Editor's Live Preview and Reading, notes), a code fence whose language is `chart` and whose text is an ECharts option in JSON is drawn as a chart, 16 rem high and as wide as the text (`markdown-charts.ts`):

```chart
{
  "legend": {"top": 0},
  "dataset": {"source": [
    {"Month": "Jan", "Sales": 120, "Costs": 80},
    {"Month": "Feb", "Sales": 132, "Costs": 90},
    {"Month": "Mar", "Sales": 101, "Costs": 70}
  ]},
  "xAxis": {"type": "category"},
  "yAxis": {"type": "value"},
  "series": [{"type": "bar"}, {"type": "bar"}]
}
```

- **Code until it's a chart:** a fence whose text isn't yet an object, as a reply is still being written or when it's wrong, is shown as the code it is, and drawn once it parses. A chart already drawn isn't drawn again as the reply goes on after it.
- **At the top level:** a fence inside a list or a quote stays code, as GitHub shows one.
- **Cleaned** as any chart is ([Safe](#safe)), and the Chart component is loaded with the first one, so text without charts loads nothing more.

On GitHub and the docs site, which don't draw them, the fence is shown as its JSON. The Charts skill teaches agents to write them ([ai/skills/documents-and-data.md](../ai/skills/documents-and-data.md#the-charts-skill)).

## In a PDF

[Make PDF](../nodes/documents/pdfs.md#making-pdfs), and Convert Document to a PDF, draw a `chart` fence at the top level of their Markdown as the chart, the way the window draws it, so a report an agent writes has the charts its reply had:

- **Drawn by the renderer:** the headless Chromium that [Render Layout](../editors/layout-editor/running-and-rendering.md#rendering) uses opens the print page with the charts to draw, and it draws each with ECharts' SVG renderer (`chart-svg.ts`), cleaned, still, with its maps, in the light theme's colours, and hands them back. Typst places each as a picture, as vector paths, so it stays sharp when printed.
- **As wide as the text:** drawn at the page's text width in CSS pixels and half as high (605 by 302 on A4 with 25 mm margins), so its text is the theme's size beside the PDF's. Its title is the picture's description.
- **Code where it can't be:** without Chromium installed (Preferences › System › Runtimes), or when it can't draw them (the print page doesn't load, or Chromium fails; the log says why), a fence is written as its code, as it is when it isn't an object or ECharts can't draw it. A picture from the web in a chart isn't fetched.

A `.typ` source has each as an SVG beside it, `report pictures/chart-1.svg`. Write Document's DOCX, ODT and HTML still write the fence as its code. Every chart in a document is drawn in one load of the print page, each taken once it's drawn and hasn't changed for 30 ms (a word cloud's words come a moment after it says it's finished): 30 charts of five kinds, a world map among them, in 0.9 s from the dev server, one in 0.65 s, most of it the page loading.

## The gallery

The design system's development page, `/dev`, only while developing (`npm run dev`; a build has none), shows one chart of each kind, JIG's own series and two maps among them, and two of 100,000 points, each with the time it took, in the light or dark theme. The browser suite draws it to check every kind draws, the long ones quickly, and a picture from the web waits (`e2e/charts.spec.ts`).

