"""Our houses, our people and what is broken now. Do not change this file."""

from dataclasses import dataclass, field
from datetime import datetime

NAME = "Harbour Street Housing"
OFFICE = "Beata"
CARETAKERS = {
    "Milan": "Water and heating",
    "Zdenka": "Electricity and lifts",
    "Olu": "Doors, windows and everything made of wood",
}
HOUSES = [
    "Harbour Street 2",
    "Harbour Street 4",
    "Harbour Street 6",
    "Ropemaker Lane 1",
    "Ropemaker Lane 3",
    "Ropemaker Lane 11",
    "Lighthouse Road 20",
    "Lighthouse Road 22",
    "Customs Square 5",
    "Customs Square 7",
    "Old Dock 9",
]
# How bad it is, the worst first, and how soon somebody has to be there
URGENCY = {
    "Dangerous": "today",
    "Urgent": "within 2 days",
    "Normal": "within 2 weeks",
}
STATES = ["New", "Given to somebody", "Being repaired", "Waiting for a part", "Done"]
NOW = datetime(2026, 11, 17, 7, 40)  # Use this as the time of now, it is a Tuesday.


@dataclass
class Fault:
    id: int
    what: str
    house: str
    where: str
    urgency: str
    reported_by: str
    phone: str
    reported: datetime
    state: str = "New"
    caretaker: str | None = None
    waiting_for: str = ""
    log: list[tuple[datetime, str, str]] = field(default_factory=list)


FAULTS = [
    Fault(101, "The lift stops between the floors", "Harbour Street 4", "Lift",
          "Dangerous", "Mrs Adeyemi", "+44 1632 960 501", datetime(2026, 11, 17, 7, 5)),
    Fault(102, "No hot water since yesterday evening", "Ropemaker Lane 11",
          "Whole house", "Urgent", "Jonas Petrauskas", "+44 1632 960 502",
          datetime(2026, 11, 17, 6, 50)),
    Fault(103, "The front door does not lock", "Customs Square 7", "Entrance",
          "Urgent", "Hana Suzuki", "+44 1632 960 503", datetime(2026, 11, 16, 17, 20)),
    Fault(98, "Water drips from the ceiling of the bathroom", "Harbour Street 2",
          "2nd floor, flat 8", "Urgent", "Tomasz Zielinski", "+44 1632 960 504",
          datetime(2026, 11, 16, 9, 15), "Being repaired", "Milan", "", [
              (datetime(2026, 11, 16, 9, 30), "Beata", "Given to Milan"),
              (datetime(2026, 11, 16, 13, 5), "Milan", "Closed the water for flat 11, "
               "the drain there leaks. I go on tomorrow."),
          ]),
    Fault(95, "The light on the stairs goes off after two seconds",
          "Lighthouse Road 22", "Stairs, 1st to 3rd floor", "Normal", "Mr Whitcombe",
          "+44 1632 960 505", datetime(2026, 11, 12, 10, 0), "Waiting for a part",
          "Zdenka", "Time switch, comes on Thursday 19 November", [
              (datetime(2026, 11, 12, 10, 10), "Beata", "Given to Zdenka"),
              (datetime(2026, 11, 13, 8, 40), "Zdenka", "The time switch is broken, I "
               "ordered a new one."),
          ]),
    Fault(91, "A window in the staircase does not close and it rains in",
          "Ropemaker Lane 3", "Staircase, 4th floor", "Normal", "Lucia Ferrante",
          "+44 1632 960 506", datetime(2026, 10, 29, 15, 45), "Given to somebody",
          "Olu", "", [(datetime(2026, 10, 30, 7, 50), "Beata", "Given to Olu")]),
    Fault(97, "The radiator in the children's room stays cold", "Old Dock 9",
          "Ground floor, flat 1", "Urgent", "Farid Rahimi", "+44 1632 960 507",
          datetime(2026, 11, 13, 16, 30), "Given to somebody", "Milan", "",
          [(datetime(2026, 11, 13, 16, 40), "Beata", "Given to Milan")]),
    Fault(94, "The mailbox was broken open", "Harbour Street 6", "Entrance, box 14",
          "Normal", "Agnes Thorne", "+44 1632 960 508", datetime(2026, 11, 11, 11, 25),
          "Given to somebody", "Olu", "",
          [(datetime(2026, 11, 11, 11, 30), "Beata", "Given to Olu")]),
    Fault(99, "The bell of flat 5 does not ring", "Customs Square 5",
          "1st floor, flat 5", "Normal", "Dmitri Volkov", "+44 1632 960 509",
          datetime(2026, 11, 16, 11, 10), "Given to somebody", "Zdenka", "",
          [(datetime(2026, 11, 16, 11, 15), "Beata", "Given to Zdenka")]),
    Fault(92, "The tap in the laundry drips", "Lighthouse Road 20", "Cellar, laundry",
          "Normal", "Mrs O'Connell", "+44 1632 960 510", datetime(2026, 11, 9, 9, 0),
          "Done", "Milan", "", [
              (datetime(2026, 11, 9, 9, 10), "Beata", "Given to Milan"),
              (datetime(2026, 11, 10, 14, 20), "Milan", "New washer in the tap."),
          ]),
    Fault(96, "The handrail is loose", "Ropemaker Lane 1", "Stairs, ground floor",
          "Dangerous", "Sofia Lindgren", "+44 1632 960 511",
          datetime(2026, 11, 13, 8, 15), "Done", "Olu", "", [
              (datetime(2026, 11, 13, 8, 20), "Beata", "Given to Olu"),
              (datetime(2026, 11, 13, 10, 45), "Olu", "Two new anchors, it holds."),
          ]),
]  # fmt: skip
