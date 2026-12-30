"""All that we wrote about Hivebook. Do not change this file."""

from dataclasses import dataclass

NAME = "Hivebook"
CLAIM = "The notebook for your hives that does not get wet"
INTRODUCTION = (
    "You open a hive, you see the queen, the brood and the stores, and by the evening "
    "you no longer know which hive it was. Hivebook remembers it. You say or tap what "
    "you see, right at the hive and with gloves on, and at home you find it on your "
    "computer, sorted by hive and by season."
)

# What it does
FEATURES = [
    ("Works without a signal",
     "Everything is stored in your phone and sent home when you are back on the wifi."),
    ("Made for gloves",
     "Large buttons, or you just talk and Hivebook writes it down."),
    ("Reminds you in time",
     "Of the next inspection, of the end of a treatment, and of the queen that you "
     "have not seen for three weeks."),
    ("The register of treatments",
     "What the authorities want to see, as a document that you print once a year."),
    ("Honey by hive",
     "You see which hives give the most, and what the lime trees did for you."),
    ("Your notes stay yours",
     "You can take all of them with you at any time as a table for Excel."),
]  # fmt: skip

HOW_IT_STARTS = [
    "Put it into your phone and give your hives names or numbers.",
    "Go to your bees as always, and tell Hivebook what you see.",
    "In the winter, sit down with a tea and look at the whole season.",
]


@dataclass(frozen=True)
class Price:
    name: str
    price: str
    for_whom: str
    includes: list[str]


PRICES = [
    Price("Garden", "€0", "Up to 3 hives, for ever",
          ["All notes and reminders", "One phone"]),
    Price("Apiary", "€29 a year", "Up to 50 hives, the first season is free",
          ["Everything from Garden", "The register of treatments", "Honey by hive",
           "Phone, tablet and computer"]),
    Price("Club", "€190 a year", "For associations with up to 30 members",
          ["Everything from Apiary for each member",
           "A shared calendar of treatments", "One evening of training with us"]),
]  # fmt: skip

QUESTIONS = [
    ("Does it work where there is no signal?",
     "Yes. You can work the whole day without it. When your phone is on the wifi "
     "again, it sends everything to your computer by itself."),
    ("I am not good with computers. Will I manage?",
     "Our oldest customer is 84 and has 22 hives. If you can send a message to your "
     "grandchildren, you can use Hivebook. And if something does not work, you call "
     "us and one of the three of us picks up."),
    ("What happens after the free season?",
     "Nothing by itself. We ask you whether you want to go on. If not, you take your "
     "notes with you and pay nothing."),
    ("Which phones does it work on?",
     "On iPhones and Android phones that are not older than about seven years."),
    ("Can two of us use it for the same hives?",
     "Yes, with Apiary you can add one more person, for example your husband, your "
     "wife or a neighbour who helps you."),
    ("Who can see my notes?",
     "Only you. They are stored in Slovenia, and we do not sell anything to anybody."),
    ("Can I bring my old notes from Excel?",
     "Send us the file, and we will do it for you. It takes us about two days."),
]  # fmt: skip

WHO_WE_ARE = (
    "We are Maja, Luka and Oskar from Radovljica. We have 61 hives together, and "
    "Hivebook began as a program for ourselves."
)
QUOTE = (
    "I had forty years of notebooks in a drawer and never looked into them. Now I "
    "know why hive number seven always swarms.",
    "Franc, 71, beekeeper with 34 hives",
)
EMAIL = "bees@hivebook.example"
PHONE = "+386 1 555 01 47"
