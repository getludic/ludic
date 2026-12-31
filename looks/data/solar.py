"""The numbers of our roofs and what we wrote down. Do not change this file."""

from dataclasses import dataclass
from datetime import date

NAME = "Sun Valley Cooperative"
CLAIM = "Three roofs, 212 households, our own electricity"
TODAY = date(2026, 9, 30)  # Use this as the date of today.
MEMBERS = 212
HOUSEHOLD_YEAR = 3200  # So many kWh one household needs in a year


@dataclass(frozen=True)
class Roof:
    name: str
    since: str
    panels: int
    peak_kw: float
    state: str  # "working", "less than expected" or "off"
    note: str


ROOFS = [
    Roof("School", "May 2023", 164, 65.6, "working",
         "It feeds the school kitchen first, the rest goes to the grid."),
    Roof("Fire station", "June 2023", 96, 38.4, "less than expected",
         "One of the two inverters has been off since 21 September. The new one comes "
         "on 6 October."),
    Roof("Brenner cowshed", "March 2024", 210, 84.0, "working",
         "The cows do not mind. In winter the snow slides down by itself."),
]  # fmt: skip

MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August",
          "September", "October", "November", "December"]  # fmt: skip

# What each roof made in each month, in kWh. This year ends with September.
MADE: dict[int, dict[str, list[int]]] = {
    2025: {
        "School": [1710, 2890, 5320, 7180, 8460, 8890, 9120, 7940, 5870, 3650, 1880,
                   1290],
        "Fire station": [980, 1690, 3110, 4210, 4960, 5180, 5330, 4650, 3420, 2140,
                         750, 740],
        "Brenner cowshed": [2240, 3760, 6890, 9240, 10870, 11420, 11760, 10180, 7510,
                            4690, 2430, 1660],
    },
    2026: {
        "School": [1590, 3120, 5710, 7020, 8930, 9240, 8870, 8310, 6040],
        "Fire station": [910, 1830, 3340, 4120, 5230, 5410, 5190, 4860, 2310],
        "Brenner cowshed": [2070, 4050, 7380, 9030, 11490, 11890, 11410, 10650, 7730],
    },
}  # fmt: skip

# Where the money of last year went, in euros
EARNED = 21_460
MONEY = [
    ("Back to the members", 12_720, "€60 for each household"),
    ("Saved for repairs", 4_300, "An inverter lives for about twelve years"),
    ("Insurance and the meter", 2_640, "For all three roofs"),
    ("For the fourth roof", 1_800, "We need €18,000 of our own money"),
]

QUESTIONS = [
    ("Do the panels work when it snows?",
     "When they are covered, they make almost nothing. In our valley that is about ten "
     "days in a year, and the snow slides off as soon as the sun comes out. Cold and "
     "sunny days are even better for them than hot ones."),
    ("Does the electricity come to my house?",
     "It goes to the grid and flows to whoever is nearest. You get your share of the "
     "money, not of the electricity."),
    ("What happens when a roof is off?",
     "The others go on. Ruth and Walter look at the numbers every Sunday and call the "
     "electrician if one of them is too low."),
]  # fmt: skip

FOURTH_ROOF = (
    "Next year we want to put 120 panels on the roof of the sports hall. We are "
    "looking for 40 more households. A share costs €250, you can have up to four, "
    "and you get your money back when you leave."
)
MEETING = "Come to the next meeting on 22 October at 19:00 in the school library."
CONTACT = "Ruth Amsler, ruth@sun-valley.example, +44 1632 960 730"
