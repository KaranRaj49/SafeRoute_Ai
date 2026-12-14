"""Curated Karachi landmark, hospital, intersection, and corridor gazetteer."""

from dataclasses import dataclass

from app.services.geocoding.base import GeocodeCandidate


@dataclass(frozen=True)
class GazetteerEntry:
    label: str
    lat: float
    lng: float
    aliases: tuple[str, ...]


KARACHI_GAZETTEER: tuple[GazetteerEntry, ...] = (
    GazetteerEntry(
        "Jinnah Postgraduate Medical Centre (JPMC), Rafiqui Shaheed Road",
        24.8524,
        67.0439,
        ("jpmc", "jinnah hospital", "jinnah postgraduate medical centre", "rafiqui shaheed road"),
    ),
    GazetteerEntry(
        "Aga Khan University Hospital (AKUH), Stadium Road",
        24.8920,
        67.0747,
        ("akuh", "aga khan hospital", "aga khan university hospital", "stadium road"),
    ),
    GazetteerEntry(
        "Dr. Ruth K. M. Pfau Civil Hospital, Mission Road",
        24.8576,
        67.0094,
        ("civil hospital", "civil hospital karachi", "ruth pfau civil hospital"),
    ),
    GazetteerEntry(
        "Empress Market, Saddar",
        24.8622,
        67.0282,
        ("empress market", "saddar", "saddar empress market"),
    ),
    GazetteerEntry(
        "Nursery Flyover, Shahrah-e-Faisal",
        24.8648,
        67.0604,
        ("nursery", "nursery flyover", "nursery stop", "shahrah-e-faisal nursery"),
    ),
    GazetteerEntry(
        "FTC Building, Shahrah-e-Faisal",
        24.8615,
        67.0507,
        ("ftc", "ftc building", "ftc flyover"),
    ),
    GazetteerEntry(
        "Teen Talwar, Clifton",
        24.8323,
        67.0337,
        ("teen talwar", "3 talwar", "clifton teen talwar"),
    ),
    GazetteerEntry(
        "Do Talwar, Clifton",
        24.8287,
        67.0315,
        ("do talwar", "2 talwar", "clifton do talwar"),
    ),
    GazetteerEntry(
        "Korangi Causeway, Korangi Road",
        24.8245,
        67.0955,
        ("korangi causeway", "korangi crossing", "jam sadiq bridge"),
    ),
    GazetteerEntry(
        "Nagan Chowrangi, North Karachi",
        24.9675,
        67.0659,
        ("nagan chowrangi", "nagan", "north karachi nagan"),
    ),
    GazetteerEntry(
        "Gulshan Chowrangi, Gulshan-e-Iqbal",
        24.9180,
        67.0971,
        ("gulshan chowrangi", "gulshan-e-iqbal", "gulshan"),
    ),
    GazetteerEntry(
        "Sohrab Goth, Super Highway",
        24.9437,
        67.0861,
        ("sohrab goth", "super highway", "m9 karachi"),
    ),
    GazetteerEntry(
        "I.I. Chundrigar Road, Financial District",
        24.8492,
        67.0014,
        ("ii chundrigar", "i.i. chundrigar road", "chundrigar road", "merewether tower"),
    ),
    GazetteerEntry(
        "Mauripur Road, Lyari Expressway Junction",
        24.8555,
        66.9685,
        ("mauripur", "mauripur road", "lyari expressway", "maripur"),
    ),
    GazetteerEntry(
        "University Road, NED / KU Gate",
        24.9339,
        67.1116,
        ("university road", "ned university", "karachi university", "maskan chowrangi"),
    ),
    GazetteerEntry(
        "Jinnah International Airport, Shahrah-e-Faisal",
        24.9065,
        67.1608,
        ("karachi airport", "jinnah international airport", "star gate", "airport"),
    ),
    GazetteerEntry(
        "Sea View, Clifton Block 4",
        24.7937,
        67.0332,
        ("sea view", "seaview", "clifton beach", "clifton block 4"),
    ),
    GazetteerEntry(
        "Karsaz Flyover, Shahrah-e-Faisal",
        24.8768,
        67.0815,
        ("karsaz", "karsaz flyover", "karsaz road"),
    ),
    GazetteerEntry(
        "Baloch Colony Flyover, Shahrah-e-Faisal",
        24.8673,
        67.0688,
        ("baloch colony", "baloch colony flyover"),
    ),
    GazetteerEntry(
        "Gulistan-e-Jauhar, Jauhar Mor",
        24.9132,
        67.1258,
        ("jauhar mor", "gulistan-e-jauhar", "jauhar chowrangi"),
    ),
)


def search_karachi_gazetteer(query: str) -> list[GeocodeCandidate]:
    """Match normalized query text against curated Karachi landmarks and corridors."""
    norm = " ".join(query.lower().replace(",", " ").split())
    if not norm:
        return []

    matches: list[GeocodeCandidate] = []
    query_tokens = set(norm.split())

    for entry in KARACHI_GAZETTEER:
        best_conf = 0.0
        for alias in entry.aliases:
            if alias == norm or alias in norm:
                best_conf = max(best_conf, 0.94 if alias == norm else 0.88)
            else:
                alias_tokens = set(alias.split())
                overlap = len(query_tokens & alias_tokens)
                if overlap > 0 and overlap / max(len(alias_tokens), 1) >= 0.6:
                    best_conf = max(best_conf, 0.72)

        if best_conf > 0.0:
            matches.append(
                GeocodeCandidate(
                    label=entry.label,
                    lat=entry.lat,
                    lng=entry.lng,
                    confidence=best_conf,
                    source="karachi_gazetteer",
                )
            )

    return sorted(matches, key=lambda c: c.confidence, reverse=True)[:5]

