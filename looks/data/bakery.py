"""What we wrote down for the website. Do not change this file."""

from dataclasses import dataclass
from datetime import date

NAME = "Marlow's Bakery"
SINCE = 1987
CLAIM = "Bread from a wood oven, every morning except Monday"
ABOUT = (
    "Our parents opened the bakery in 1987 in the old post office. We still use their "
    "oven and their sourdough, which is older than some of us. We bake at night, so "
    "the bread is warm when we open, and when it is gone, it is gone. Everything is "
    "made here by five people from flour that is milled eleven kilometres away."
)


@dataclass(frozen=True)
class Item:
    name: str
    description: str
    price: str
    days: str = "every day"


# What we bake, in groups
GOODS: dict[str, list[Item]] = {
    "Bread": [
        Item("Alderbrook loaf", "Our wheat and rye sourdough, 1 kg", "€4.90"),
        Item("Dark rye", "Pure rye, stays fresh for a week, 1 kg", "€5.40",
             "Wednesday and Saturday"),
        Item("Spelt with walnuts", "With walnuts from our own tree, 750 g", "€5.80",
             "Friday and Saturday"),
        Item("Baguette", "Baked twice a day", "€2.20"),
    ],
    "Rolls and savoury": [
        Item("Poppy seed roll", "", "€0.70"),
        Item("Pretzel", "With coarse salt", "€1.10"),
        Item("Cheese and leek pie", "A slice that is enough for lunch", "€3.90",
             "Tuesday to Friday"),
    ],
    "Sweet": [
        Item("Cinnamon bun", "Sold out by nine on most Saturdays", "€2.40"),
        Item("Plum tart", "A slice, from August until there are no plums", "€3.20"),
        Item("Honey cake", "Grandmother Edith's recipe, a slice", "€3.60"),
        Item("Butter croissant", "", "€1.90"),
    ],
}  # fmt: skip


@dataclass(frozen=True)
class Cake:
    name: str
    description: str
    price: str
    people: str
    days_before: int  # We have to know so many days before


# For celebrations
CAKES = [
    Cake("Birthday cake", "Sponge with cream and fruit of the season, with a name on "
         "it if you like", "from €38", "10 to 16 people", 4),
    Cake("Wedding cake", "Two to four floors, we agree on everything when you come to "
         "taste it", "from €190", "40 to 120 people", 30),
    Cake("Honey cake as a whole", "The one from the shop, only much larger", "€46",
         "about 20 people", 3),
    Cake("Savoury table", "Small pies, filled rolls and pretzels on wooden boards",
         "€6.50 for a person", "from 15 people", 7),
]  # fmt: skip

HOURS = [
    ("Monday", "closed"),
    ("Tuesday", "6:30 – 17:00"),
    ("Wednesday", "6:30 – 17:00"),
    ("Thursday", "6:30 – 17:00"),
    ("Friday", "6:30 – 18:00"),
    ("Saturday", "6:30 – 12:00"),
    ("Sunday", "8:00 – 11:00"),
]
HOURS_NOTE = "From 24 December to 1 January we sleep."

ADDRESS = ["Marlow's Bakery", "14 Mill Lane", "Alderbrook"]
HOW_TO_FIND_US = (
    "We are in the old post office, two minutes from the square, next to the bridge. "
    "You can park for free behind the church, in Mill Lane only for ten minutes. The "
    "bus 12 stops in front of the door."
)
PHONE = "+44 1632 960 114"
EMAIL = "hello@marlows-bakery.example"

TODAY = date(2026, 9, 10)  # Use this as the date of today.


@dataclass(frozen=True)
class Order:
    name: str
    phone: str
    day: date
    cake: str
    people: int
    note: str = ""


ORDERS: list[Order] = []  # New orders are added here.
