# Map charts' outlines

`build.py` makes the outlines map charts draw (docs/graph/charts.md#maps) from [Natural Earth](https://www.naturalearthdata.com/)'s, which are public domain, and the names the Chart node finds places by. It's run by hand when Natural Earth changes, and what it writes is committed:

- `static/maps/world.json`, the world's countries, and `static/maps/<code>.json`, each country's provinces and states, as TopoJSON, for the window;
- `engine/jig/nodes/data/chart_regions.json.gz`, every map's places with their codes and names, for the engine.

It needs two of Natural Earth's GeoJSON files, from release 5.1.2 of its repository, in a folder of their own:

```sh
mkdir -p /tmp/ne && cd /tmp/ne
for f in ne_50m_admin_0_countries ne_10m_admin_1_states_provinces; do
  curl -fLO "https://raw.githubusercontent.com/nvkelso/natural-earth-vector/v5.1.2/geojson/$f.geojson"
done
cd - && python3 -I scripts/maps/build.py /tmp/ne
```

It takes about ten seconds with Python's standard library alone, and prints the places it leaves off each country's map for being far from the rest. Its settings are at the top: how closely outlines are kept (`WORLD_TOLERANCE`, `SHARE`, `LEAST`), and how far is far (`FAR`, `LEAST_AWAY`).

- **Codes:** a country's is ISO 3166's two letters (Natural Earth's `ISO_A2`, or `ISO_A2_EH` where that's -99, as France's and Norway's are), or Natural Earth's own three (`ADM0_A3`) for a place without one (Somaliland, Northern Cyprus); a province's is ISO 3166-2's (`iso_3166_2`), or Natural Earth's `adm1_code`.
- **Names:** each place's name is Natural Earth's English one, and a second place of the same name in a map takes its code after it.
