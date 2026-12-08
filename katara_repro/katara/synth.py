"""Synthetic world, incomplete KB, and dirty tables with ground truth.

The *world* holds every true fact. The *KB* given to KATARA is a copy in which
a fraction (cfg.kb_coverage) of relationship facts are missing, so the crowd is
needed, as in the paper. Tables are drawn from the world and then corrupted.
"""
import random
from dataclasses import dataclass, field

from .kb import KnowledgeBase
from .patterns import Pattern

SYL = ["ba", "ko", "ra", "mi", "tu", "len", "dor", "sa", "vi", "ne",
       "gor", "pa", "lu", "an", "ze", "thi", "ro", "qua", "fen", "mar"]
CONTINENTS = ["Africa", "Asia", "Europe", "North America", "South America", "Oceania"]

SUPERCLASS = {"Capital": "City", "City": "Place", "Country": "Place", "Player": "Person"}

# Which columns count as sensitive (the identity column is always column 0).
#   A: the attribute at the end of the row   (countries: language | players: nationality)
#   B: the attribute right after the identity (countries: capital  | players: club)
#   C: the last two columns                   (countries: continent+language | players: club_city+nationality)
SENSITIVE_SETUPS = {
    "A": {"countries": [3], "players": [3]},
    "B": {"countries": [1], "players": [1]},
    "C": {"countries": [2, 3], "players": [2, 3]},
}

TABLE_SPECS = {
    "countries": dict(
        columns=["country", "capital", "continent", "language"],
        types={0: "Country", 1: "Capital", 2: "Continent", 3: "Language"},
        edges={(0, 1): (0, 1, "hasCapital"), (0, 2): (0, 2, "locatedIn"),
               (0, 3): (0, 3, "officialLanguage")},
        identity_col=0,
    ),
    "players": dict(
        columns=["player", "club", "club_city", "nationality"],
        types={0: "Player", 1: "Club", 2: "City", 3: "Country"},
        edges={(0, 1): (0, 1, "playsFor"), (1, 2): (1, 2, "basedIn"),
               (0, 3): (0, 3, "nationality"), (2, 3): (2, 3, "locatedIn")},
        identity_col=0,
    ),
}


def _name(rng, used):
    while True:
        s = "".join(rng.choice(SYL) for _ in range(rng.randint(2, 3))).capitalize()
        if s not in used:
            used.add(s)
            return s


@dataclass
class World:
    kb: KnowledgeBase
    capital_of: dict = field(default_factory=dict)
    city_country: dict = field(default_factory=dict)
    clubs: list = field(default_factory=list)       # (club, city)
    players: list = field(default_factory=list)     # (player, club)
    country_info: dict = field(default_factory=dict)  # country -> (capital, continent, language)


def build_world(cfg):
    if cfg.world == "real":
        from .real_world import build_real_world
        return build_real_world(cfg)
    rng = random.Random(cfg.seed)
    used = set(CONTINENTS)
    kb = KnowledgeBase()
    kb.superclass = dict(SUPERCLASS)
    w = World(kb)
    for c in CONTINENTS:
        kb.add_type(c, "Continent")
    languages = [_name(rng, used) + "ish" for _ in range(14)]
    for l in languages:
        kb.add_type(l, "Language")

    cities = []
    for _ in range(cfg.n_countries):
        country = _name(rng, used)
        kb.add_type(country, "Country"); kb.add_type(country, "Place")
        continent = rng.choice(CONTINENTS)
        lang = rng.choice(languages)
        kb.add_fact(country, "locatedIn", continent)
        kb.add_fact(country, "officialLanguage", lang)
        capital = _name(rng, used)
        for t in ("Capital", "City", "Place"):
            kb.add_type(capital, t)
        kb.add_fact(country, "hasCapital", capital)
        kb.add_fact(capital, "locatedIn", country)
        w.capital_of[country] = capital
        w.city_country[capital] = country
        w.country_info[country] = (capital, continent, lang)
        cities.append(capital)
        for _ in range(cfg.cities_per_country - 1):
            city = _name(rng, used)
            kb.add_type(city, "City"); kb.add_type(city, "Place")
            kb.add_fact(city, "locatedIn", country)
            w.city_country[city] = country
            cities.append(city)

    for city in cities:
        if rng.random() < 0.6:
            club = _name(rng, used) + " FC"
            kb.add_type(club, "Club")
            kb.add_fact(club, "basedIn", city)
            w.clubs.append((club, city))

    for _ in range(cfg.n_players):
        player = _name(rng, used) + " " + _name(rng, used)
        club, city = rng.choice(w.clubs)
        country = w.city_country[city]
        kb.add_type(player, "Player"); kb.add_type(player, "Person")
        kb.add_fact(player, "playsFor", club)
        kb.add_fact(player, "nationality", country)
        w.players.append((player, club))
    return w


def make_kb(world, cfg):
    """Incomplete KB: all types kept, a fraction of relationship facts dropped."""
    rng = random.Random(cfg.seed + 1)
    kb = KnowledgeBase()
    kb.superclass = dict(SUPERCLASS)
    for e, ts in world.kb._types.items():
        for t in ts:
            kb.add_type(e, t)
    for (s, rel), objs in sorted(world.kb._spo.items()):
        for o in sorted(objs):
            if rng.random() < cfg.kb_coverage:
                kb.add_fact(s, rel, o)
    return kb


@dataclass
class Table:
    name: str
    columns: list
    rows: list              # dirty rows
    clean_rows: list
    errors: dict            # (row, col) -> "swap" | "typo"
    truth_pattern: Pattern
    identity_col: int = 0
    sensitive_cols: list = field(default_factory=list)


def truth_pattern(spec):
    d = {("t", c): t for c, t in spec["types"].items()}
    d.update({("e", a, b): val for (a, b), val in spec["edges"].items()})
    return Pattern.from_dict(d)


def _clean_rows(world, name, n, rng):
    if name == "countries":
        countries = sorted(world.country_info)
        rng.shuffle(countries)
        return [[c, *world.country_info[c]] for c in countries[:n]]
    players = list(world.players)
    rng.shuffle(players)
    out = []
    club_city = dict(world.clubs)
    for p, club in players[:n]:
        city = club_city[club]
        out.append([p, club, city, world.city_country[city]])
    return out


FIRST = ["Avery", "Noah", "Sofia", "Liam", "Maya", "Ethan", "Priya", "Lucas", "Amara", "Oliver", "Chloe", "Mateo", "Hana", "Jonas", "Isla", "Omar", "Nora", "Felix", "Zara", "Diego"]
LAST = ["Collins", "Patel", "Martins", "Okafor", "Novak", "Silva", "Tanaka", "Haddad", "Lindqvist", "Moreau", "Kowalski", "Reyes", "Brandt", "Nguyen", "Fischer", "Costa", "Ibrahim", "Larsen", "Duarte", "Singh"]
DIAGNOSES = ["Diabetes", "Asthma", "Hypertension", "Migraine", "Anxiety", "Arthritis", "Eczema", "Anemia"]
PATIENT_COLUMNS = ["patient", "city", "country", "diagnosis"]


def make_patients_table(world, cfg, seed_offset=0):
    """FAKE patient records (generated names and diagnoses) with real cities and countries.
    The diagnosis is sensitive and is irrelevant to checking city and country, which is the
    realistic case: the data owner can hide it from workers without hurting the cleaning."""
    if cfg.world != "real":
        raise ValueError("the patients table needs world='real' (real cities and countries)")
    rng = random.Random(cfg.seed + 100 + seed_offset)
    cities = sorted(world.city_country)
    names, clean = set(), []
    while len(clean) < cfg.n_rows:
        name = f"{rng.choice(FIRST)} {rng.choice(LAST)}"
        if name in names:
            continue
        names.add(name)
        city = rng.choice(cities)
        clean.append([name, city, world.city_country[city], rng.choice(DIAGNOSES)])
    rows, errors = [r[:] for r in clean], {}
    countries = world.kb.entities_of_type("Country")
    for r in rng.sample(range(len(rows)), int(round(cfg.error_rate * len(rows)))):
        c = rng.choice([1, 2])                 # errors only in the columns a KB can check
        orig = rows[r][c]
        if rng.random() < 0.5:                 # swap: a real but wrong city / country
            pool = [x for x in (cities if c == 1 else countries)
                    if x != orig and (world.city_country[x] if c == 1 else x) != rows[r][2]]
            rows[r][c] = rng.choice(pool)
            errors[(r, c)] = "swap"
        else:                                  # typo
            k = rng.randrange(1, max(len(orig) - 1, 2))
            rows[r][c] = orig[:k] + orig[k + 1:] if len(orig) > 3 else orig + "x"
            errors[(r, c)] = "typo"
    tp = Pattern.from_dict({("t", 1): "City", ("t", 2): "Country", ("e", 1, 2): (1, 2, "locatedIn")})
    return Table("patients", list(PATIENT_COLUMNS), rows, clean, errors, tp, 0, [3])


def make_table(world, name, cfg, seed_offset=0):
    table = _make_table(world, name, cfg, seed_offset)
    if cfg.sensitive_cols is not None:
        table.sensitive_cols = [c for c in cfg.sensitive_cols if c != table.identity_col]
    return table


def _make_table(world, name, cfg, seed_offset=0):
    if name == "patients":
        return make_patients_table(world, cfg, seed_offset)
    if cfg.world == "real" and name != "countries":
        raise ValueError("the real world only has the countries and patients tables")
    rng = random.Random(cfg.seed + 100 + seed_offset)
    spec = TABLE_SPECS[name]
    clean = _clean_rows(world, name, cfg.n_rows, rng)
    rows = [r[:] for r in clean]
    errors = {}
    n_err = int(round(cfg.error_rate * len(rows)))
    for r in rng.sample(range(len(rows)), n_err):
        c = rng.randrange(len(spec["columns"]))
        original = rows[r][c]
        if rng.random() < 0.5:                       # swap with another entity of the column's type
            pool = world.kb.entities_of_type(spec["types"][c])
            new = original
            for _ in range(30):
                cand = rng.choice(pool)
                if cand == original:
                    continue
                trial = rows[r][:]
                trial[c] = cand
                bad = any(
                    not world.kb.has_fact(trial[i], rel, trial[j])
                    for (i, j, rel) in spec["edges"].values() if c in (i, j))
                new = cand
                if bad:
                    break
            rows[r][c] = new
            errors[(r, c)] = "swap"
        else:                                        # typo: string not present in the KB
            s = original
            k = rng.randrange(1, max(len(s) - 1, 2))
            rows[r][c] = s[:k] + s[k + 1:] if len(s) > 3 else s + "x"
            errors[(r, c)] = "typo"
    return Table(name, spec["columns"], rows, clean, errors, truth_pattern(spec),
                 spec["identity_col"], list(SENSITIVE_SETUPS[cfg.sensitive_setup][name]))
