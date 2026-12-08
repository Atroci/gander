"""Search-URL pieces derived from configured typologies.

Defaults T1+T2 reproduce the original site filters: Idealista t1,t2;
Imovirtual roomsNumber=[ONE,TWO]; Casa Sapo /t1,t2/; OLX tipologia t1+t2.
Studios are not requested.
"""

_ROOM_ORDER = ("T0", "T1", "T2", "T3", "T4", "T5")
_IMO_ROOMS = {
    "T0": "STUDIO",
    "T1": "ONE",
    "T2": "TWO",
    "T3": "THREE",
    "T4": "FOUR",
    "T5": "FIVE",
}


def _wanted(typologies):
    return {str(t).upper() for t in typologies}


def imovirtual_rooms_query(typologies):
    wanted = _wanted(typologies)
    vals = [_IMO_ROOMS[k] for k in _ROOM_ORDER if k in wanted]
    return "[" + ",".join(vals) + "]"


def casasapo_typology_path(typologies):
    wanted = _wanted(typologies)
    return ",".join(k.lower() for k in _ROOM_ORDER if k in wanted)


def idealista_search_url(ide_path, price_min, price_max, m2_min, typologies):
    rooms = ",".join(str(t).lower() for t in typologies)
    return (
        f"https://www.idealista.pt/arrendar-casas/{ide_path}/"
        f"com-preco-max_{price_max},preco-min_{price_min},tamanho-min_{m2_min},{rooms}/"
    )


def olx_params(price_min, price_max, typologies, page):
    params = {
        "search[filter_float_price:from]": price_min,
        "search[filter_float_price:to]": price_max,
        "page": page,
    }
    for i, typ in enumerate(typologies):
        params[f"search[filter_enum_tipologia][{i}]"] = str(typ).lower()
    return params


def spotahome_paths(typologies):
    paths = []
    for typ in typologies:
        code = str(typ).upper()
        if code == "T1":
            paths.append("apartments/bedrooms:1")
        elif code == "T2":
            paths.append("apartments/bedrooms:2")
    return paths


def housinganywhere_kinds(typologies):
    kinds = []
    for typ in typologies:
        code = str(typ).upper()
        if code == "T1":
            kinds.append("one-bedroom-apartments")
        elif code == "T2":
            kinds.append("two-bedroom-apartments")
    return kinds


def allowed_room_counts(typologies):
    """Room counts kept from a source payload. None means the site omitted the count."""
    allowed = {None}
    for typ in typologies:
        code = str(typ).upper()
        if code.startswith("T") and code[1:].isdigit():
            allowed.add(int(code[1:]))
    return allowed
