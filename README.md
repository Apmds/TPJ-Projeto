# Hidey Pew-Pew

# Map zones

A map is a PNG where each pixel is one tile: black is wall, grey `(128, 128, 128)` is ground, white is background, and every zone has its own color. The zones (their color and the props spawned in them) are stored inside the image itself, in extra pixel rows below the map. Edit them with `scripts/map_zones.py`, from the project root:

```bash
# read the zones of a map into a JSON file
python -m scripts.map_zones extract server/assets/map/map.png -o zones.json
# ...edit zones.json, then put them back (overwrites the map, or use -o OUT.png)
python -m scripts.map_zones embed server/assets/map/map.png zones.json
```

```json
{"zones": [
  {"name": "bedroom", "color": [255, 255, 0],
   "props": {"CHEST": 1, "CHAIR": [0, 2]}}
]}
```

A prop quantity is a fixed count or a `[minimum, maximum]` range picked each round; prop names come from `PropTypeId` in `common/prop_types.py`.

After editing the map in an image editor, run `embed` again: it replaces the old zone data. Keep the map a lossless RGB or RGBA PNG (no indexed/palette colors, no JPEG), or the zone data gets corrupted.

# Credits

Some or all of the assets in this project are made by **Cup Nooble**, and have been modified for use in this project.

Assets -From : Sprout Lands -By : Cup Nooble

- Asset pack: Sprout Lands - Sprites - Basic pack
- Author: [Cup Nooble](https://cupnooble.carrd.co)

### License (Sprout Lands - Basic Pack)

- The assets can be modified.
- The assets can be used in any kind of non-commercial project, except anything to do with NFTs or AI training.
- The asset pack itself can not be redistributed or resold on other platforms, even if slightly modified. Projects made with the assets (games, software, etc.) can be redistributed, including as open source.
- Credit is required: Cup Nooble.
