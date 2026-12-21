"""Put zone definitions into a map image, or read them back.

From the project root:

    python -m scripts.map_zones embed MAP.png ZONES.json [-o OUT.png]
    python -m scripts.map_zones extract MAP.png [-o ZONES.json]
"""

import argparse
import json
import sys

from PIL import Image

from common.map.map_data import parse_zones
from common.map.map_metadata import MetadataError, attach, split


def load_image(path: str) -> Image.Image:
    # convert reads every pixel, so the file can be overwritten afterwards
    with Image.open(path) as image:
        return image.convert("RGB")


def embed(map_path: str, zones_path: str, out_path: str | None) -> None:
    """Store the zones of a JSON file in extra rows below the map (see
    common/map_metadata.py), after checking them the same way the server does.

    Zones already in the image are replaced, so after editing the map just run
    it again. Without `out_path` the map image is overwritten.

    A prop quantity is a fixed count or a [minimum, maximum] range, and prop
    names are the ones in common/prop_types.py (PropTypeId).
    """
    with open(zones_path, encoding="utf-8") as file:
        try:
            zones = json.load(file)
        except json.JSONDecodeError as error:
            raise MetadataError(f"{zones_path} is not valid JSON: {error}") from error
    data = json.dumps(zones, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    parse_zones(data)  # raises when the server would refuse them
    attach(load_image(map_path), data).save(out_path or map_path, "PNG")


def extract(map_path: str, out_path: str | None) -> None:
    """Print the zones stored in a map, or write them to `out_path`, ready to
    edit and embed again."""
    _, data = split(load_image(map_path))
    if data is None:
        raise MetadataError(f"{map_path} has no zone data")
    text = json.dumps(json.loads(data.decode("utf-8")), indent=2, ensure_ascii=False) + "\n"
    if out_path is None:
        sys.stdout.write(text)
    else:
        with open(out_path, "w", encoding="utf-8") as file:
            file.write(text)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Put zone definitions into a map image, or read them back.")
    commands = parser.add_subparsers(dest="command", required=True)

    embed_parser = commands.add_parser("embed", help="store the zones of a JSON file in a map image")
    embed_parser.add_argument("map", help="map image (PNG)")
    embed_parser.add_argument("zones", help="zones JSON file")
    embed_parser.add_argument("-o", "--output", help="image to write (default: overwrite the map)")

    extract_parser = commands.add_parser("extract", help="print the zones stored in a map image")
    extract_parser.add_argument("map", help="map image (PNG)")
    extract_parser.add_argument("-o", "--output", help="JSON file to write (default: print)")

    args = parser.parse_args(argv)
    try:
        if args.command == "embed":
            embed(args.map, args.zones, args.output)
        else:
            extract(args.map, args.output)
    except (MetadataError, OSError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
