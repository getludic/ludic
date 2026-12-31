"""The one color that each customer gives. Everything else is from the look."""

from ludic.styles.themes import Colors

COLORS = {
    "bakery": "#8a4516",  # The crust of a bread
    "beekeepers": "#f5b82e",  # Honey, a light color
    "climbing": "#1c5c46",
    "solar": "#1769aa",
    "bicycles": "#d1432b",
    "caretakers": "#2f4b7c",
    "everything": "#6d3fc0",
}


def get_colors(customer: str) -> Colors:
    return Colors(primary=COLORS[customer])
