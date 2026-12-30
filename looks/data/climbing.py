"""The people and the courses of today. Do not change this file."""

from dataclasses import dataclass

NAME = "Northwall Climbing Hall"
TODAY = "Thursday 10 September 2026"
NOW = "16:45"  # Use this as the time of now.


@dataclass
class Visitor:
    id: int
    name: str
    time: str
    comes_for: str
    paid: bool
    borrows: list[str]
    note: str = ""
    checked_in: str | None = None  # The time when they were checked in


VISITORS = [
    Visitor(1, "Amelia Novak", "15:00", "Climbing", True, [], "", "14:52"),
    Visitor(2, "Bartholomew Featherstonehaugh", "15:00", "Climbing", True,
            ["Shoes 44", "Harness L"], "", "15:06"),
    Visitor(3, "Chidi Okafor", "15:30", "Bouldering", True, ["Shoes 42"], "", "15:31"),
    Visitor(4, "Dana Lindqvist", "16:00", "Children from 6 to 9", True, [],
            "Brings Elsa (7) and Nils (9), picks them up at 17:00", "15:58"),
    Visitor(5, "Emre Yilmaz", "16:00", "Climbing", False, ["Harness M"],
            "Owes €14 from last week"),
    Visitor(6, "Fiona MacAllister", "16:30", "Bouldering", True, []),
    Visitor(7, "Grace Kim", "17:00", "First steps on the wall", True,
            ["Shoes 38", "Harness S"], "First visit, needs the safety introduction"),
    Visitor(8, "Hugo Kim", "17:00", "First steps on the wall", True,
            ["Shoes 43", "Harness M"], "First visit, needs the safety introduction"),
    Visitor(9, "Ines Carvalho", "17:00", "First steps on the wall", False,
            ["Shoes 39", "Harness S"], "First visit, needs the safety introduction"),
    Visitor(10, "Jakub Wrona", "17:30", "Climbing", True, []),
    Visitor(11, "Kim Sørensen", "18:00", "Lead climbing", True, ["Rope"],
            "Sore shoulder, tell the trainer"),
    Visitor(12, "Leila Haddad", "18:00", "Lead climbing", True, []),
    Visitor(13, "Mateo Ruiz", "18:30", "Bouldering", False, ["Shoes 45"]),
    Visitor(14, "Nora Lindqvist", "19:00", "Technique for the advanced", True, []),
]  # fmt: skip


@dataclass(frozen=True)
class Course:
    name: str
    day: str
    time: str
    trainer: str
    places: int
    taken: int
    price: str
    description: str

    @property
    def free(self) -> int:
        return self.places - self.taken


COURSES = [
    Course("Children from 6 to 9", "Today", "16:00 – 17:00", "Petra", 8, 8, "€12",
           "Games on the low wall, parents can wait in the café"),
    Course("First steps on the wall", "Today", "17:00 – 18:30", "Tom", 6, 3, "€25",
           "Knots, belaying and the first routes, equipment included"),
    Course("Lead climbing", "Today", "18:00 – 20:00", "Ayesha", 6, 5, "€32",
           "For people who climb 5a with a rope from above"),
    Course("Technique for the advanced", "Today", "19:00 – 20:30", "Tom", 8, 2, "€28",
           "Feet, balance and overhangs"),
    Course("Bouldering for beginners", "Tomorrow", "17:00 – 18:30", "Petra", 10, 10,
           "€18", "Falling, the grades and the first problems"),
    Course("Families", "Saturday", "10:00 – 12:00", "Ayesha", 12, 7, "€40 for a family",
           "One adult secures one child"),
    Course("Yoga for climbers", "Sunday", "9:00 – 10:00", "Marguerite", 15, 4, "€10",
           "In the small hall, bring a mat"),
]  # fmt: skip
