import colorsys
from collections.abc import Iterable
from functools import lru_cache
from math import atan2, cos, hypot, sin


def hex_to_rgb(hex_color: str) -> tuple[int, int, int]:
    """Convert hex color to RGB.

    Args:
        hex_color (str): Hex color to convert.

    Returns:
        tuple[int, int, int]: RGB color.
    """
    if hex_color.startswith("#"):
        hex_color = hex_color[1:]

    if len(hex_color) == 3:
        hex_color = (
            f"{hex_color[0]}{hex_color[0]}"
            f"{hex_color[1]}{hex_color[1]}"
            f"{hex_color[2]}{hex_color[2]}"
        )

    if len(hex_color) != 6:
        # In an f-string, a value of a theme would write the name of its variable
        raise ValueError("Invalid hex color: " + hex_color)

    return int(hex_color[:2], 16), int(hex_color[2:4], 16), int(hex_color[4:6], 16)


def rgb_to_hex(rgb: tuple[float, float, float]) -> str:
    """Convert RGB color to hex.

    Args:
        rgb (tuple[float, float, float]): RGB color to convert.

    Returns:
        str: Hex color.
    """
    return "#" + "".join(f"{min(255, max(0, int(value))):02x}" for value in rgb)


def _to_linear(rgb: tuple[int, int, int]) -> tuple[float, ...]:
    return tuple(
        value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4
        for value in (channel / 255 for channel in rgb)
    )


def _relative_luminance(rgb: tuple[int, int, int]) -> float:
    """Compute the relative luminance as defined by WCAG 2."""
    red, green, blue = _to_linear(rgb)
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue


def get_contrast(first: str, second: str) -> float:
    """Get the contrast of two colors as defined by WCAG 2, from 1 to 21."""
    colors = (first, second)
    dark, light = sorted(_relative_luminance(hex_to_rgb(color)) for color in colors)
    return (light + 0.05) / (dark + 0.05)


def _to_oklch(color: str) -> tuple[float, float, float]:
    """Get the lightness from 0 to 1, the chroma and the hue as people see them."""
    r, g, b = _to_linear(hex_to_rgb(color))
    x = (0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b) ** (1 / 3)
    y = (0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b) ** (1 / 3)
    z = (0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b) ** (1 / 3)
    lightness = 0.2104542553 * x + 0.7936177850 * y - 0.0040720468 * z
    a = 1.9779984951 * x - 2.4285922050 * y + 0.4505937099 * z
    b = 0.0259040371 * x + 0.7827717662 * y - 0.8086757660 * z
    return lightness, hypot(a, b), atan2(b, a)


def _from_oklch(lightness: float, chroma: float, hue: float) -> str:
    """Get the color, with less chroma if screens cannot show it."""
    while True:
        a, b = chroma * cos(hue), chroma * sin(hue)
        x = (lightness + 0.3963377774 * a + 0.2158037573 * b) ** 3
        y = (lightness - 0.1055613458 * a - 0.0638541728 * b) ** 3
        z = (lightness - 0.0894841775 * a - 1.2914855480 * b) ** 3
        rgb = (
            4.0767416621 * x - 3.3077115913 * y + 0.2309699292 * z,
            -1.2684380046 * x + 2.6097574011 * y - 0.3413193965 * z,
            -0.0041960863 * x - 0.7034186147 * y + 1.7076147010 * z,
        )
        if chroma < 0.001 or all(-0.001 <= value <= 1.001 for value in rgb):
            break
        chroma *= 0.95
    channels = (min(1, max(0, value)) for value in rgb)
    red, green, blue = (
        255 * (12.92 * x if x <= 0.0031308 else 1.055 * x ** (1 / 2.4) - 0.055) + 0.5
        for x in channels
    )
    return rgb_to_hex((red, green, blue))


def make_shade(color: str, lightness: float, max_chroma: float, gain: float = 1) -> str:
    """Get a color of the same hue with another lightness and chroma."""
    _, chroma, hue = _to_oklch(color)
    return _from_oklch(lightness, min(chroma * gain, max_chroma), hue)


def mix(color: str, other: str, share: float = 0.5) -> str:
    """Mix two colors as ``color-mix(in srgb, ...)`` does, with a share of the first."""
    pairs = zip(hex_to_rgb(color), hex_to_rgb(other), strict=True)
    red, green, blue = (x * share + y * (1 - share) + 0.5 for x, y in pairs)
    return rgb_to_hex((red, green, blue))


def is_dark(color: str) -> bool:
    """Check that white text can be read on the color."""
    return get_contrast(color, "#ffffff") > 4.5


@lru_cache(maxsize=1024)
def get_next_shade(
    color: str, contrast: float = 1.119, brand: str | None = None, share: float = 0.06
) -> str:
    """Get the color of an area on this one, darker or on a dark color lighter.

    By default, the two are as different as the gray #f2f2f2 and white. With a brand,
    the area has more color than what is around it: the same one with a little of the
    brand, which decides only if the other one is nearly gray.
    """
    lightness, chroma, hue = _to_oklch(color)
    if brand is not None:
        _, other, angle = _to_oklch(brand)
        a = 2.5 * chroma * cos(hue) + share * other * cos(angle)
        b = 2.5 * chroma * sin(hue) + share * other * sin(angle)
        chroma, hue = min(hypot(a, b), max(chroma, 0.035)), atan2(b, a)
    step = 0.002 if is_dark(color) else -0.002
    shade = color
    while get_contrast(shade, color) < contrast:
        lightness += step
        shade = _from_oklch(lightness, chroma, hue)
    return shade


def find_shade(
    color: str,
    backgrounds: Iterable[str],
    is_dark: bool,
    shift: float = 0,
    contrast: float = 4.5,
) -> str:
    """Find the nearest shade that can be read on all backgrounds.

    Args:
        color: The color, which is the result if it can be read and there is no shift.
        backgrounds: The colors behind the text.
        is_dark: Whether the backgrounds are dark, so the shade has to be lighter.
        shift: How much the lightness changes at least.
        contrast: The lowest one, which is 3 for a line.
    """
    lightness, chroma, hue = _to_oklch(color)
    step = 0.01 if is_dark else -0.01
    lightness += shift if is_dark else -shift
    shade = _from_oklch(lightness, chroma, hue) if shift else color
    while min(get_contrast(shade, other) for other in backgrounds) < contrast:
        lightness += step
        if not 0 < lightness < 1:
            return "#ffffff" if is_dark else "#000000"
        shade = _from_oklch(lightness, chroma, hue)
    return shade


def pick_readable_color_for(color: str) -> str:
    """Pick white or black text for the given background color.

    White is used if it has the contrast of at least 4.5:1 required by WCAG 2.
    Otherwise the contrast of black is always higher than that.

    Args:
        color (str): Background color to find the text color for.

    Returns:
        str: White or black.
    """
    return "#fff" if get_contrast(color, "#fff") >= 4.5 else "#000"


def scale_color(color: str, factor: float = 0.5) -> str:
    """Scale a color by a given factor.

    Args:
        color (str): Color to scale.
        factor (float, optional): Scaling factor. Defaults to 0.5.

    Returns:
        str: Scaled color.
    """
    rgb = color if isinstance(color, tuple) else hex_to_rgb(color)
    if max(rgb) + min(rgb) == 2:
        rgb = (2, 2, 2)  # Nearly black, colorsys would divide by zero
    hue, luminance, saturation = colorsys.rgb_to_hls(*rgb)

    if factor < 1:
        new_luminance = luminance * factor
    else:
        new_luminance = luminance + (255 - luminance) * (factor - 1)

    result = colorsys.hls_to_rgb(hue, min(255, max(1, new_luminance)), saturation)
    return rgb_to_hex(result)


def darken_color(color: str, factor: float = 0.5) -> str:
    """Darken a color by a given factor.

    Args:
        color (str): Color to darken.
        factor (float, optional): Darkening factor. Defaults to 0.5.

    Returns:
        : Darkened color.
    """
    return scale_color(color, min(1, max(0, 1 - factor)))


def lighten_color(color: str, factor: float = 0.5) -> str:
    """Lighten a color by a given factor.

    Args:
        color (str): Color to lighten.
        factor (float, optional): Lightening factor. Defaults to 0.5.

    Returns:
        : Lightened color.
    """
    return scale_color(color, max(1, min(2, 1 + factor)))


def clamp(min: str, val: str, max: str) -> str:
    return f"clamp({min}, {val}, {max})"
