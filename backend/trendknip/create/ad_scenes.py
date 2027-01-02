"""What an ad shows when it has real pictures: concrete, visible, and found in any stock.

One for each of ``ads.TRADES``, in the same order. Few words, the most telling first: they go
to the search of a website with stock videos, or to a service that makes the video.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Seen:
    #: Somebody who runs into the problem, and what it does to them.
    problem: str
    worry: str
    #: The work itself: from a distance, and close to the hands.
    work: str
    hands: str
    #: How it feels afterwards, alone and together.
    glad: str
    people: str
    #: The thing that it is about, and where it is.
    thing: str
    place: str


SEEN = (
    Seen("woman disappointed looking at phone", "woman scrolling phone couch",
         "woman takes photo with phone", "hands editing photo on phone",
         "woman smiling at phone", "friends looking at phone together",
         "phone camera photographing flowers", "people taking photos city"),
    Seen("people walking past bakery", "woman hurrying morning street",
         "baker kneading dough bakery", "hands taking bread from oven",
         "woman eating croissant smiling", "customers buying bread bakery",
         "fresh bread on shelf", "bakery shop window"),
    Seen("flat bicycle tire", "man waiting at bus stop",
         "mechanic repairing bicycle workshop", "hands fixing bicycle chain",
         "woman riding bicycle smiling", "friends cycling together city",
         "bicycle wheel close", "bicycle shop"),
    Seen("woman looking in mirror hair", "woman tying messy hair",
         "hairdresser cutting hair salon", "scissors cutting hair",
         "woman happy new haircut", "hairdresser talking with client",
         "hair styling tools salon", "hair salon interior"),
    Seen("overgrown garden weeds", "man tired garden work",
         "gardener working in garden", "hands planting flowers soil",
         "woman relaxing garden chair", "family eating in garden",
         "blooming garden flowers", "beautiful green garden"),
    Seen("dog alone looking at door", "woman working office worried",
         "woman walking dog park", "hands petting dog",
         "woman hugging dog happy", "dogs playing in park",
         "happy dog running", "dog at home sofa"),
    Seen("empty boring living room", "couple looking around living room",
         "carpenter making wooden furniture", "hands sanding wood",
         "woman relaxing cozy living room", "friends talking cozy living room",
         "warm lamp interior", "furniture shop interior"),
    Seen("student tired studying books", "student stressed desk night",
         "teacher helping student desk", "hands writing notebook",
         "student happy laptop success", "students studying together table",
         "open book and notes", "student at library"),
    Seen("dirty kitchen dishes", "woman looking at messy room",
         "cleaner cleaning window", "hand wiping table cloth",
         "woman relaxing clean home", "cleaning team working office",
         "sparkling clean kitchen", "clean bright office"),
    Seen("tired man waking up alarm", "woman neck pain desk",
         "yoga class stretching studio", "hands on yoga mat",
         "woman smiling after workout", "people training together gym",
         "yoga mat and water bottle", "bright yoga studio"),
    Seen("woman looking in empty fridge", "tired couple kitchen evening",
         "chef cooking restaurant kitchen", "hands plating food",
         "woman enjoying food restaurant", "friends eating together restaurant",
         "delicious food on table", "cozy restaurant interior"),
    Seen("broken phone screen hand", "man frustrated with laptop",
         "technician repairing phone", "hands repairing electronics",
         "man happy using phone", "customer talking repair shop",
         "tools on workbench", "repair workshop"),
    Seen("man thinking in gift shop", "woman in a hurry shopping street",
         "florist arranging bouquet", "hands wrapping gift",
         "woman happy receiving flowers", "friends celebrating with gifts",
         "colorful flower bouquet", "flower shop"),
    Seen("woman looking at full wardrobe", "woman unsure choosing clothes mirror",
         "tailor working sewing machine", "hands choosing clothes rack",
         "woman happy new dress mirror", "friends shopping clothes together",
         "clothes on rack", "clothing store interior"),
    Seen("old wall with cracks", "couple looking at unfinished room",
         "painter painting wall roller", "hands painting wall brush",
         "couple happy new home", "builders working together house",
         "paint cans and brushes", "renovated bright room"),
    Seen("pile of papers desk", "man stressed paperwork evening",
         "accountant working laptop office", "hands calculator and papers",
         "woman relaxed laptop coffee", "business people shaking hands office",
         "organized desk laptop", "modern office interior"),
)  # fmt: skip

#: For a trade that the app does not know.
ANY = Seen("woman thinking at table", "man tired at desk",
           "small business owner working", "hands working with tools",
           "woman smiling at camera", "happy people talking together",
           "open sign on door", "small shop interior")  # fmt: skip
#: For an invitation or announcement.
EVENT = Seen("hand writing date in calendar", "woman reading message phone surprised",
             "people preparing party table", "hands lighting candles table",
             "friends laughing at party", "people toasting glasses celebration",
             "festive lights evening", "people arriving at party")  # fmt: skip

#: Which of them belongs to which part of an ad or invitation.
PARTS = {
    "hook": "problem",
    "familiar": "people",
    "cost": "worry",
    "otherwise": "place",
    "turn": "work",
    "whom-first": "people",
    "does": "hands",
    "learn": "hands",
    "result": "glad",
    "whom": "people",
    "proof": "glad",
    "offer": "thing",
    "visit": "place",
    "call": "glad",
}
#: The same again would be the same clip, so the next one that was not used yet.
_OTHERS = ("work", "glad", "people", "thing", "place", "hands", "problem", "worry")


def wishes_for(parts: list[str], seen: Seen) -> list[str]:
    """What every part shows, and nothing twice as long as there is something else."""
    used: set[str] = set()
    found = []
    for part in parts:
        fitting = [PARTS.get(part, "work"), *_OTHERS]
        name = next((name for name in fitting if name not in used), fitting[0])
        used.add(name)
        found.append(getattr(seen, name))
    return found


def nth(seen: Seen, number: int) -> str:
    """For scenes that no part is known of."""
    found: str = getattr(seen, _OTHERS[number % len(_OTHERS)])
    return found
