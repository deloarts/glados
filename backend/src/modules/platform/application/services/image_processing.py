"""
Post-processing for uploaded product images (the made-item and bought-item
"thumbnail" and "image" categories). The background is made transparent by
flood-filling the white regions connected to the image corners. The cleared
margin is then trimmed, which never removes subject pixels and keeps a small
subject from being dwarfed by padding. Finally the canvas is enlarged, never
cropped, to a square with the subject centred on a transparent backdrop.

Always returns PNG-encoded bytes, since JPEG can't carry an alpha
channel and the result must be square with a transparent background.
"""

import io
from array import array
from bisect import bisect_right

from PIL import Image
from PIL import ImageChops
from PIL import UnidentifiedImageError

__all__ = [
    "IMAGE_DECODE_ERRORS",
    "MAX_IMAGE_PIXELS",
    "ImageTooLargeError",
    "UnidentifiedImageError",
    "process_image_for_upload",
    "shrink_image",
]

# The largest image a product picture may have, in pixels: 8000 x 5000. A
# few megabytes of a highly compressible file can describe far more, and
# each copy the processing makes costs four bytes per pixel, so a larger
# one is refused before it is decoded.
MAX_IMAGE_PIXELS = 40_000_000

_WHITE_BACKGROUND_TOLERANCE = 24
_TRANSPARENT: tuple[int, int, int, int] = (0, 0, 0, 0)

# The most runs of background pixels the fill visits. A picture that needs
# more is speckle and has no plain background, so it stays as it is.
_MAX_FILL_RUNS = 2_000_000


class ImageTooLargeError(ValueError):
    """The image has more pixels than MAX_IMAGE_PIXELS."""


# What decoding an upload can raise: not an image, a broken one, or one
# with more pixels than allowed, by this module's check or Pillow's own.
IMAGE_DECODE_ERRORS: tuple[type[Exception], ...] = (
    UnidentifiedImageError,
    OSError,
    ImageTooLargeError,
    Image.DecompressionBombError,
)


def _open_rgba(data: bytes) -> Image.Image:
    """The image in `data` as RGBA, after checking its size from the header,
    so an oversized image is refused before any pixel is decoded."""
    with Image.open(io.BytesIO(data)) as opened:
        width, height = opened.size
        if width * height > MAX_IMAGE_PIXELS:
            raise ImageTooLargeError(
                f"The image is {width} x {height} pixels; at most {MAX_IMAGE_PIXELS} pixels"
                " are accepted."
            )
        return opened.convert("RGBA")


def process_image_for_upload(data: bytes) -> bytes:
    """Remove a white background and pad the canvas to a square.
    Raises one of IMAGE_DECODE_ERRORS if `data` is not a decodable image,
    even though its content type passed validation, or is too large.
    """
    image = _open_rgba(data)

    _remove_white_background(image)
    image = _trim_transparent_margin(image)
    image = _pad_to_square(image)

    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


def shrink_image(data: bytes, max_side: int) -> bytes:
    """Scale an image down, keeping its aspect ratio, until neither side
    exceeds `max_side`, and return it as PNG. A smaller image is only
    re-encoded. Used to derive a thumbnail from a full-size image, which
    the thumbnail category's smaller size limit would otherwise reject.
    Raises like `process_image_for_upload` for data that is not an image.
    """
    image = _open_rgba(data)
    image.thumbnail((max_side, max_side))

    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


def _remove_white_background(image: Image.Image) -> None:
    """Flood-fill white regions reachable from each corner to
    transparent, in place. Only background connected to an edge is
    cleared, so white pixels enclosed within the subject (e.g. text,
    highlights) are left untouched.
    """
    width, height = image.size
    if width == 0 or height == 0:
        return

    corners = ((0, 0), (width - 1, 0), (0, height - 1), (width - 1, height - 1))
    for corner in corners:
        pixel = image.getpixel(corner)
        if isinstance(pixel, tuple) and _is_near_white(pixel):
            region = _connected_region(_similar_mask(image, pixel), corner)
            if region is None:
                return
            image.paste(_TRANSPARENT, (0, 0), region)


def _similar_mask(image: Image.Image, colour: tuple[int, ...]) -> Image.Image:
    """255 where the channels of a pixel differ from `colour` by no more than
    the tolerance in sum, else 0."""
    red, green, blue, alpha = ImageChops.difference(
        image, Image.new("RGBA", image.size, colour)
    ).split()
    # The sum stops at 255, far above the tolerance.
    total = ImageChops.add(ImageChops.add(red, green), ImageChops.add(blue, alpha))
    return total.point([255 if v <= _WHITE_BACKGROUND_TOLERANCE else 0 for v in range(256)])


class _Runs:
    """The runs of set pixels in one row of a mask, and which were visited."""

    def __init__(self, data: bytes, row_start: int, row_end: int) -> None:
        self.starts = array("I")
        self.ends = array("I")
        position = data.find(b"\xff", row_start, row_end)
        while position != -1:
            end = data.find(b"\x00", position, row_end)
            end = row_end if end == -1 else end
            self.starts.append(position - row_start)
            self.ends.append(end - row_start)
            position = data.find(b"\xff", end, row_end)
        self.seen = bytearray(len(self.starts))


def _connected_region(mask: Image.Image, seed: tuple[int, int]) -> Image.Image | None:
    """The set pixels of `mask` reachable from `seed` over the four direct
    neighbours, as a mask of the same size. It moves from run to run instead of
    from pixel to pixel, which takes a fraction of a second for a photo. None
    when the region has more than _MAX_FILL_RUNS runs."""
    width, height = mask.size
    data = mask.tobytes()
    out = bytearray(width * height)
    rows: dict[int, _Runs] = {}

    def runs_of(y: int) -> _Runs:
        if y not in rows:
            rows[y] = _Runs(data, y * width, (y + 1) * width)
        return rows[y]

    x, y = seed
    first = bisect_right(runs_of(y).starts, x) - 1
    runs_of(y).seen[first] = 1
    stack = [(y, first)]
    visited = 0
    while stack:
        visited += 1
        if visited > _MAX_FILL_RUNS:
            return None
        y, index = stack.pop()
        start, end = rows[y].starts[index], rows[y].ends[index]
        out[y * width + start : y * width + end] = b"\xff" * (end - start)
        for neighbour in (y - 1, y + 1):
            if not 0 <= neighbour < height:
                continue
            runs = runs_of(neighbour)
            candidate = max(bisect_right(runs.starts, start) - 1, 0)
            while candidate < len(runs.starts) and runs.starts[candidate] < end:
                if runs.ends[candidate] > start and not runs.seen[candidate]:
                    runs.seen[candidate] = 1
                    stack.append((neighbour, candidate))
                candidate += 1
    return Image.frombytes("L", mask.size, bytes(out))


def _is_near_white(pixel: tuple[int, ...]) -> bool:
    r, g, b, a = pixel
    threshold = 255 - _WHITE_BACKGROUND_TOLERANCE
    return bool(a) and r >= threshold and g >= threshold and b >= threshold


def _trim_transparent_margin(image: Image.Image) -> Image.Image:
    """Crop away fully-transparent border rows/columns. Only touches
    pixels that background removal already cleared, so the subject
    itself is never cropped.
    """
    bbox = image.getchannel("A").getbbox()
    if bbox is None:
        return image
    return image.crop(bbox)


def _pad_to_square(image: Image.Image) -> Image.Image:
    width, height = image.size
    size = max(width, height)
    if width == size and height == size:
        return image

    canvas = Image.new("RGBA", (size, size), _TRANSPARENT)
    offset = ((size - width) // 2, (size - height) // 2)
    canvas.paste(image, offset, image)
    return canvas
