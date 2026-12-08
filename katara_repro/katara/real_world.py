"""A small world of REAL entities (countries, capitals, continents, languages) so that an LLM
used as a worker can ground the questions in what it actually knows. Facts were chosen to be
uncontroversial (one clear official or de-facto language per country); verify before citing.
The synthetic names used elsewhere cannot be grounded by any LLM, so they only test the headers.
"""
REAL_COUNTRIES = [
    ("France", "Paris", "Europe", "French"), ("Germany", "Berlin", "Europe", "German"),
    ("Italy", "Rome", "Europe", "Italian"), ("Spain", "Madrid", "Europe", "Spanish"),
    ("Portugal", "Lisbon", "Europe", "Portuguese"), ("Poland", "Warsaw", "Europe", "Polish"),
    ("Greece", "Athens", "Europe", "Greek"), ("Hungary", "Budapest", "Europe", "Hungarian"),
    ("Sweden", "Stockholm", "Europe", "Swedish"), ("Norway", "Oslo", "Europe", "Norwegian"),
    ("Denmark", "Copenhagen", "Europe", "Danish"), ("Romania", "Bucharest", "Europe", "Romanian"),
    ("Bulgaria", "Sofia", "Europe", "Bulgarian"), ("Czechia", "Prague", "Europe", "Czech"),
    ("Japan", "Tokyo", "Asia", "Japanese"), ("South Korea", "Seoul", "Asia", "Korean"),
    ("Thailand", "Bangkok", "Asia", "Thai"), ("Vietnam", "Hanoi", "Asia", "Vietnamese"),
    ("Mongolia", "Ulaanbaatar", "Asia", "Mongolian"), ("Iran", "Tehran", "Asia", "Persian"),
    ("Egypt", "Cairo", "Africa", "Arabic"), ("Libya", "Tripoli", "Africa", "Arabic"),
    ("Tunisia", "Tunis", "Africa", "Arabic"), ("Ethiopia", "Addis Ababa", "Africa", "Amharic"),
    ("Angola", "Luanda", "Africa", "Portuguese"), ("Mozambique", "Maputo", "Africa", "Portuguese"),
    ("Brazil", "Brasilia", "South America", "Portuguese"), ("Argentina", "Buenos Aires", "South America", "Spanish"),
    ("Chile", "Santiago", "South America", "Spanish"), ("Colombia", "Bogota", "South America", "Spanish"),
    ("Uruguay", "Montevideo", "South America", "Spanish"), ("Mexico", "Mexico City", "North America", "Spanish"),
    ("Cuba", "Havana", "North America", "Spanish"), ("Australia", "Canberra", "Oceania", "English"),
]
OTHER_CITIES = [
    ("Marseille", "France"), ("Munich", "Germany"), ("Milan", "Italy"), ("Barcelona", "Spain"),
    ("Porto", "Portugal"), ("Krakow", "Poland"), ("Gothenburg", "Sweden"), ("Bergen", "Norway"),
    ("Osaka", "Japan"), ("Busan", "South Korea"), ("Alexandria", "Egypt"), ("Sao Paulo", "Brazil"),
    ("Cordoba", "Argentina"), ("Sydney", "Australia"),
]


def build_real_world(cfg):
    from .kb import KnowledgeBase
    from .synth import SUPERCLASS, World
    kb = KnowledgeBase()
    kb.superclass = dict(SUPERCLASS)
    w = World(kb)
    for country, capital, continent, lang in REAL_COUNTRIES:
        for t in ("Country", "Place"):
            kb.add_type(country, t)
        kb.add_type(continent, "Continent")
        kb.add_type(lang, "Language")
        for t in ("Capital", "City", "Place"):
            kb.add_type(capital, t)
        kb.add_fact(country, "locatedIn", continent)
        kb.add_fact(country, "officialLanguage", lang)
        kb.add_fact(country, "hasCapital", capital)
        kb.add_fact(capital, "locatedIn", country)
        w.capital_of[country] = capital
        w.city_country[capital] = country
        w.country_info[country] = (capital, continent, lang)
    for city, country in OTHER_CITIES:
        for t in ("City", "Place"):
            kb.add_type(city, t)
        kb.add_fact(city, "locatedIn", country)
        w.city_country[city] = country
    return w
