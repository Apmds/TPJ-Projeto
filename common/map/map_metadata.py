"""Extra data stored in the pixels of a map image.

The data goes in extra rows below the map, read as RGB bytes (3 per pixel,
row by row). The last 12 bytes of the image are a footer that says the data
is there and how long it is:

    [ data ][ zero padding ][ data length (uint32, big-endian) (4) ][ VERSION (1) ][ MAGIC (7) ]

The magic and the version are read from the end, so they keep their place
even if a later version needs a footer of another size.

The data starts at the first byte of the first extra row, and the padding
makes the footer end exactly at the last pixel. So the number of extra rows
is known from the length alone, with no need to search for anything.
"""

from PIL import Image

MAGIC = b"MADGGEZ"
VERSION = 1
FOOTER_SIZE = 4 + 1 + len(MAGIC)    # length, version, magic
BYTES_PER_PIXEL = 3                 # RGB


class MetadataError(ValueError):
    """The data in the map image (or the data to put there) is not valid."""


def data_rows(width: int, data_length: int) -> int:
    """How many rows `data_length` bytes of data take, footer included."""
    row_size = width * BYTES_PER_PIXEL
    return -(-(data_length + FOOTER_SIZE) // row_size)  # rounded up


def split(image: Image.Image) -> tuple[Image.Image, bytes | None]:
    """Separate the map from its data.

    Returns the map part as RGB and the data, or the whole image as RGB and
    None when the image has no data.
    """
    image = image.convert("RGB")
    raw = image.tobytes()
    if len(raw) < FOOTER_SIZE:
        return image, None
    if raw[-len(MAGIC):] != MAGIC:
        return image, None

    version = raw[-len(MAGIC) - 1]
    if version != VERSION:
        raise MetadataError(f"map data has version {version}, only version {VERSION} is supported")
    length = int.from_bytes(raw[-FOOTER_SIZE:-len(MAGIC) - 1], "big")

    width, height = image.size
    rows = data_rows(width, length)
    if rows >= height:
        raise MetadataError(f"map data says it is {length} bytes long, more than the image holds")

    map_height = height - rows
    start = map_height * width * BYTES_PER_PIXEL
    return image.crop((0, 0, width, map_height)), raw[start:start + length]


def attach(image: Image.Image, data: bytes) -> Image.Image:
    """A new RGB image: the map part of `image` with `data` below it.
    Any data the image already had is replaced."""
    map_part, _ = split(image)
    width, map_height = map_part.size
    rows = data_rows(width, len(data))
    padding = rows * width * BYTES_PER_PIXEL - len(data) - FOOTER_SIZE
    footer = len(data).to_bytes(4, "big") + bytes([VERSION]) + MAGIC
    raw = map_part.tobytes() + data + bytes(padding) + footer
    return Image.frombytes("RGB", (width, map_height + rows), raw)
