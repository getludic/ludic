"""What we wrote down for the website. Do not change this file."""

from dataclasses import dataclass
from datetime import date

NAME = "Two Spokes"
CLAIM = "We repair bicycles in the old stable behind the station"
ABOUT = (
    "We are Ragna and Oskar Lund. Our grandfather repaired tractors, we repair "
    "bicycles. We work with used parts whenever they are good enough, and we show you "
    "the old part when you come to pick your bicycle up."
)
HONEST = (
    "If the repair costs more than your bicycle is worth, we tell you before we start. "
    "Looking at it costs nothing, and we never do more than we agreed on with you."
)


@dataclass(frozen=True)
class Repair:
    name: str
    includes: str
    price: str
    takes: str


REPAIRS: dict[str, list[Repair]] = {
    "Wheels and tyres": [
        Repair("Puncture", "New tube, and we look for what made the hole", "€14",
               "while you wait"),
        Repair("New tyre", "The tyre is extra, from €22", "€10", "while you wait"),
        Repair("Wobbly wheel", "We true the wheel and tighten the spokes", "€24",
               "1 day"),
        Repair("Broken spokes", "Up to three spokes, trued afterwards", "€32",
               "2 days"),
    ],
    "Brakes and gears": [
        Repair("Brakes adjusted", "Both brakes, new cables if they need them", "€18",
               "1 day"),
        Repair("New brake pads", "Front and back, pads included", "€29", "1 day"),
        Repair("Gears adjusted", "They change without noise again", "€20", "1 day"),
        Repair("New chain and cassette", "Parts included, for 7 to 10 gears", "€78",
               "3 days"),
    ],
    "The whole bicycle": [
        Repair("Small service", "Brakes, gears, tyres, screws and oil", "€49",
               "2 days"),
        Repair("Big service", "We take it apart, clean it and grease every bearing",
               "€135", "1 week"),
        Repair("Back from the cellar", "For bicycles that have stood for years. We "
               "first tell you what it needs", "from €60", "1 to 2 weeks"),
    ],
}  # fmt: skip

# What people hear or feel, what it often is, and what they can try at home
SIGNS = [
    ("It clicks with every turn of the pedals", "Often a loose pedal or a dry chain",
     "Put oil on the chain, turn it ten times and wipe it off. If it still clicks, "
     "bring it."),
    ("It squeals when I brake", "Dirt or fat on the rim, or worn pads",
     "Clean the rims with a cloth and warm water. If you can see metal in the pads, "
     "stop riding it."),
    ("The chain jumps", "The chain and the cassette are worn",
     "You cannot do much at home. Do not wait, it gets more expensive."),
    ("The tyre is flat again after a few days", "Something sharp is still in the tyre",
     "Feel along the inside of the tyre with your fingers, slowly."),
]  # fmt: skip


@dataclass(frozen=True)
class Winter:
    name: str
    months: str
    price: str
    instead_of: str
    includes: list[str]


WINTER = Winter(
    "Winter sleep",
    "November to February",
    "€85",
    "€135",
    [
        "The big service, when we have the time to do it properly",
        "A dry and locked place until the first of April",
        "We bring it to your door in Westerby in spring",
    ],
)

HOURS = [
    ("Monday", "closed"),
    ("Tuesday", "8:00 – 18:00"),
    ("Wednesday", "8:00 – 18:00"),
    ("Thursday", "12:00 – 20:00"),
    ("Friday", "8:00 – 18:00"),
    ("Saturday", "9:00 – 13:00"),
    ("Sunday", "closed"),
]
ADDRESS = ["Two Spokes", "Stable Yard 3", "Westerby"]
HOW_TO_FIND_US = (
    "Leave the station on the side of platform 4 and go through the green gate. You "
    "can also lock your bicycle to the rail in the yard before we open and put the key "
    "in the red box."
)
PHONE = "+44 1632 960 271"
EMAIL = "hello@two-spokes.example"

TODAY = date(2026, 10, 14)  # Use this as the date of today, it is a Wednesday.
PLACES_A_DAY = 4


@dataclass(frozen=True)
class Booking:
    day: date
    name: str
    contact: str
    problem: str


BOOKINGS: list[Booking] = [  # New ones are added here.
    Booking(date(2026, 10, 15), "Signe Holm", "+44 1632 960 803", "Puncture"),
    Booking(date(2026, 10, 15), "Peter Aas", "peter@aas.example", "Small service"),
    Booking(date(2026, 10, 15), "Rukhsana Mir", "+44 1632 960 455", "It clicks"),
    Booking(date(2026, 10, 15), "Jon Bakke", "+44 1632 960 912", "Brakes"),
    Booking(date(2026, 10, 16), "Yusuf Demir", "+44 1632 960 337", "New chain"),
    Booking(date(2026, 10, 17), "Clara Voss", "clara@voss.example", "Big service"),
    Booking(date(2026, 10, 17), "Lars Engen", "+44 1632 960 620", "The chain jumps"),
]
