---
id: charts
name: Charts
description: "Draw a chart or graph in a reply: a bar, line, area, pie, scatter, heatmap, map or any other kind, written as a `chart` code fence of ECharts options that JIG draws in place. Use whenever numbers would read better as a picture than as text (a trend, a comparison, shares of a whole, places on a map), or the user asks for a chart, graph, plot or visualization, even if they don't say \"ECharts\"."
author: JIG
license: CC0-1.0
catalogue: 2bf6b4d4-bf25-44b8-b577-79f93b084107
---

# Charts

JIG draws a chart wherever it shows Markdown, your replies included: a code fence whose language is `chart` and whose text is an Apache ECharts option, in JSON. It's drawn in the theme's colours, shows values on hover and follows the user's light or dark theme, so you never need a picture, a library or code to run.

## When

- The user asks for a chart, graph, plot or visualization.
- You have numbers whose shape matters: a change over time, a comparison of a few things, the shares of a whole, values by place.

Don't chart one or two numbers (say them), or a list the user will read row by row (a table is better). Say in a sentence what the chart shows, before or after it: the chart is drawn for the user, but read as text by anyone who can't see it.

## How

Write one fence per chart, its text one JSON object, and nothing else in it: no comments, no trailing commas, no JavaScript.

````markdown
```chart
{
  "title": {"text": "Sales and costs"},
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
````

- **Put the rows in a `dataset`.** With no `encode`, ECharts reads its columns in order: the first names the categories, and each series takes the next column. One row per category; keep the names short.
- **Leave out what JIG gives:** colours, fonts, the tooltip, the grid's margins and animation. Give a `title` only when the text around the chart doesn't already name it, and a `legend` (`{"top": 0}`, or `{"bottom": 0}` for a pie) when there are two series or more.
- **No functions:** a formatter is a template, `"{b}: {c} kg"`, never code; code is dropped. HTML is shown as text, and pictures from the web wait for the user.
- **Keep it small.** A few hundred points at most: summarize, bucket or sample the data first. Never make numbers up to fill a chart; chart what you have.

## Kinds

A series' `type` chooses the kind, and the rest of the option follows ECharts' own documentation.

- **Line or area:** `"type": "line"`, with `"areaStyle": {}` for an area and `"stack": "all"` on each series to stack them; bars stack the same way. Bars lie across with `"yAxis": {"type": "category"}` and `"xAxis": {"type": "value"}`.
- **Pie or donut:** one series, `{"type": "pie", "radius": "60%", "center": ["50%", "45%"]}`, or `"radius": ["35%", "60%"]` for a donut, its rows a name and a number.
- **Scatter:** `{"type": "scatter"}`, both axes `{"type": "value", "scale": true}`, each row an x and a y.
- **Heatmap, treemap, sunburst, radar, gauge, network graph, Sankey, tree, parallel, word cloud** (`"wordCloud"`): as ECharts has them.

A map of countries:

```chart
{
  "dataset": {"source": [
    {"Country": "Canada", "Visitors": 820},
    {"Country": "France", "Visitors": 330},
    {"Country": "Japan", "Visitors": 150}
  ]},
  "visualMap": {"min": 0, "max": 1000, "orient": "horizontal", "right": 0, "bottom": 0},
  "series": [{"type": "map", "map": "world", "top": 8, "bottom": 64}]
}
```

`"map"` is `"world"` for its countries, or a country's two-letter code (`"CA"`, `"US"`, `"DE"`) for its provinces or states. Name each place as Natural Earth does, in English: `"United States of America"`, `"Ontario"`, `"Bavaria"`. A place the map doesn't have is said under it.

## In a workflow or a dashboard

A chart in a reply is for this chat. For one that's made again from new data, a workflow's **Chart** node draws a table's rows, and a widget's **Chart** component shows it in a dashboard. With the JIG Docs skill, read *Charts and graphs* before building one.
