"""Built-in Lisbon parish catalog.

Paths were checked against public search pages (Imovirtual and Casa Sapo return
the parish; Idealista blocks plain HTTP clients, so those slugs come from public
search URLs). Telheiras is a neighbourhood of Lumiar, not its own parish, and is
covered by the Lumiar and Carnide searches. Campo Grande is a neighbourhood of
Alvalade. Moscavide e Portela is in Loures. Odivelas is the whole municipality.
Encosta do Sol is the Amadora parish that contains Alfornelos, not all of Amadora.
Almada is the union of Almada, Cova da Piedade, Pragal e Cacilhas.

`bbox` is (south, north, west, east) and follows the parish extent used to keep
coordinate-only sources inside the searched area. Several central parishes share
one box. `group` "adj" is kept and ranked below "core".
"""

_CORE = (38.718, 38.765, -9.160, -9.118)
_LUMIAR = (38.752, 38.785, -9.185, -9.145)
_SANTA_CLARA = (38.775, 38.805, -9.160, -9.130)
_BENFICA = (38.738, 38.762, -9.220, -9.165)
_OLIVAIS = (38.755, 38.785, -9.125, -9.090)
_ALMADA = (38.662, 38.695, -9.185, -9.135)
_AJUDA = (38.695, 38.718, -9.225, -9.180)
_CAMPOLIDE = (38.722, 38.746, -9.180, -9.150)
_ODIVELAS = (38.775, 38.830, -9.250, -9.160)
_SANTA_MARIA = (38.705, 38.721, -9.144, -9.122)
_MISERICORDIA = (38.704, 38.718, -9.155, -9.140)
_MARVILA = (38.733, 38.764, -9.131, -9.093)
_PARQUE = (38.753, 38.797, -9.106, -9.086)
_ENCOSTA = (38.756, 38.785, -9.227, -9.197)
_ALCANTARA = (38.696, 38.726, -9.195, -9.173)
_ESTRELA = (38.697, 38.717, -9.176, -9.152)
_CAMPO_OURIQUE = (38.712, 38.725, -9.176, -9.154)


def _area(slug, label, group, band, imo, sapo, ide, olx, bbox):
    return dict(slug=slug, label=label, group=group, band=band, imo=imo, sapo=sapo, ide=ide, olx=list(olx), bbox=bbox)


LISBON_AREAS = [
    _area("alvalade", "Alvalade", "core", "centre",
          "lisboa/lisboa/alvalade", "lisboa/alvalade", "lisboa/alvalade",
          ["alvalade", "campo grande"], _CORE),
    _area("areeiro", "Areeiro (Roma/Areeiro)", "core", "centre",
          "lisboa/lisboa/areeiro", "lisboa/areeiro", "lisboa/areeiro",
          ["areeiro"], _CORE),
    _area("arroios", "Arroios (Alameda/Anjos/Saldanha-Picoas)", "core", "centre",
          "lisboa/lisboa/arroios", "lisboa/arroios", "lisboa/arroios",
          ["arroios"], _CORE),
    _area("avenidas-novas", "Avenidas Novas (Saldanha/Entrecampos)", "core", "centre",
          "lisboa/lisboa/avenidas-novas", "lisboa/avenidas-novas", "lisboa/avenidas-novas",
          ["avenidas novas"], _CORE),
    _area("penha-de-franca", "Penha de França", "core", "centre",
          "lisboa/lisboa/penha-de-franca", "lisboa/penha-de-franca", "lisboa/penha-de-franca",
          ["penha de franca"], _CORE),
    _area("santo-antonio", "Santo António (Saldanha/Marquês)", "core", "centre",
          "lisboa/lisboa/santo-antonio", "lisboa/santo-antonio", "lisboa/santo-antonio",
          ["santo antonio"], _CORE),
    _area("sao-vicente", "São Vicente (Graça/Sapadores)", "adj", "centre",
          "lisboa/lisboa/sao-vicente", "lisboa/sao-vicente", "lisboa/sao-vicente",
          ["sao vicente"], _CORE),
    _area("beato", "Beato", "adj", "centre",
          "lisboa/lisboa/beato", "lisboa/beato", "lisboa/beato",
          ["beato"], _CORE),
    _area("lumiar", "Lumiar", "core", "outer",
          "lisboa/lisboa/lumiar", "lisboa/lumiar", "lisboa/lumiar",
          ["lumiar", "telheiras"], _LUMIAR),
    _area("santa-clara", "Santa Clara (Alta de Lisboa)", "core", "outer",
          "lisboa/lisboa/santa-clara", "lisboa/santa-clara", "lisboa/santa-clara",
          ["santa clara", "ameixoeira", "alta de lisboa"], _SANTA_CLARA),
    _area("carnide", "Carnide (Telheiras west)", "core", "outer",
          "lisboa/lisboa/carnide", "lisboa/carnide", "lisboa/carnide",
          ["carnide"], _LUMIAR),
    _area("benfica", "Benfica", "core", "outer",
          "lisboa/lisboa/benfica", "lisboa/benfica", "lisboa/benfica",
          ["benfica"], _BENFICA),
    _area("sao-domingos-de-benfica", "São Domingos de Benfica", "core", "outer",
          "lisboa/lisboa/sao-domingos-de-benfica", "lisboa/sao-domingos-de-benfica",
          "lisboa/sao-domingos-de-benfica",
          ["sao domingos de benfica"], _BENFICA),
    _area("olivais", "Olivais", "core", "outer",
          "lisboa/lisboa/olivais", "lisboa/olivais", "lisboa/olivais",
          ["olivais"], _OLIVAIS),
    _area("moscavide-e-portela", "Moscavide (Olivais fringe)", "core", "outer",
          "lisboa/loures/moscavide-e-portela", "loures/moscavide-e-portela",
          "loures/moscavide-e-portela",
          ["moscavide e portela", "moscavide"], _OLIVAIS),
    _area("ajuda", "Ajuda", "core", "outer",
          "lisboa/lisboa/ajuda", "lisboa/ajuda", "lisboa/ajuda",
          ["ajuda"], _AJUDA),
    _area("campolide", "Campolide", "core", "outer",
          "lisboa/lisboa/campolide", "lisboa/campolide", "lisboa/campolide",
          ["campolide"], _CAMPOLIDE),
    _area("odivelas", "Odivelas (concelho)", "core", "outer",
          "lisboa/odivelas", "odivelas", "odivelas",
          ["odivelas", "pontinha e famoes", "povoa de santo adriao e olival basto",
           "ramada e canecas", "olival basto"], _ODIVELAS),
    _area("santa-maria-maior", "Santa Maria Maior (Baixa/Rossio/Martim Moniz)", "core", "centre",
          "lisboa/lisboa/santa-maria-maior", "lisboa/santa-maria-maior", "lisboa/santa-maria-maior",
          ["santa maria maior"], _SANTA_MARIA),
    _area("misericordia", "Misericórdia (Cais do Sodré/Chiado/Bica)", "core", "centre",
          "lisboa/lisboa/misericordia", "lisboa/misericordia", "lisboa/misericordia",
          ["misericordia"], _MISERICORDIA),
    _area("marvila", "Marvila (Chelas/Bela Vista/Olaias)", "core", "outer",
          "lisboa/lisboa/marvila", "lisboa/marvila", "lisboa/marvila",
          ["marvila"], _MARVILA),
    _area("parque-das-nacoes", "Parque das Nações (Oriente/Cabo Ruivo)", "core", "outer",
          "lisboa/lisboa/parque-das-nacoes", "lisboa/parque-das-nacoes", "lisboa/parque-das-nacoes",
          ["parque das nacoes"], _PARQUE),
    _area("encosta-do-sol", "Encosta do Sol, Amadora (Alfornelos/Brandoa)", "core", "outer",
          "lisboa/amadora/encosta-do-sol", "amadora/encosta-do-sol", "amadora/encosta-do-sol",
          ["encosta do sol"], _ENCOSTA),
    _area("alcantara", "Alcântara", "core", "centre",
          "lisboa/lisboa/alcantara", "lisboa/alcantara", "lisboa/alcantara",
          ["alcantara"], _ALCANTARA),
    _area("estrela", "Estrela (Lapa/Santos/Madragoa/Prazeres)", "core", "centre",
          "lisboa/lisboa/estrela", "lisboa/estrela", "lisboa/estrela",
          ["estrela"], _ESTRELA),
    _area("campo-de-ourique", "Campo de Ourique", "core", "centre",
          "lisboa/lisboa/campo-de-ourique", "lisboa/campo-de-ourique", "lisboa/campo-de-ourique",
          ["campo de ourique"], _CAMPO_OURIQUE),
    _area("almada-cacilhas-pragal", "Almada (Cacilhas/Pragal)", "core", "almada",
          "setubal/almada/almada-cova-da-piedade-pragal-e-cacilhas",
          "almada/almada-cova-da-piedade-pragal-e-cacilhas",
          "almada/almada-cova-da-piedade-pragal-cacilhas",
          ["almada cova da piedade pragal e cacilhas", "cacilhas", "pragal", "cova da piedade"],
          _ALMADA),
]

# Approximate centroids, used only to label coordinate-only listings.
CENTROIDS = {
    "Areeiro/Roma": (38.7425, -9.1335),
    "Alvalade/Campo Grande": (38.7545, -9.1470),
    "Arroios/Alameda": (38.7335, -9.1355),
    "Anjos/Intendente (Arroios)": (38.7265, -9.1360),
    "Saldanha/Avenidas Novas": (38.7355, -9.1465),
    "Entrecampos/Av. Novas": (38.7480, -9.1520),
    "Penha de França": (38.7250, -9.1270),
    "Graça/S.Vicente (adj.)": (38.7200, -9.1285),
    "Santo António/Marquês (Av. Liberdade)": (38.7260, -9.1500),
    "Picoas/Campo Pequeno": (38.7390, -9.1455),
    "Lumiar": (38.7730, -9.1590),
    "Telheiras": (38.7600, -9.1660),
    "Carnide": (38.7610, -9.1830),
    "Santa Clara/Alta de Lisboa": (38.7900, -9.1480),
    "Ameixoeira": (38.7850, -9.1530),
    "Benfica": (38.7510, -9.2020),
    "São Domingos de Benfica": (38.7480, -9.1830),
    "Olivais": (38.7700, -9.1180),
    "Moscavide": (38.7790, -9.1020),
    "Ajuda": (38.7060, -9.2010),
    "Campolide": (38.7330, -9.1660),
    "Odivelas": (38.7925, -9.1835),
    "Pontinha/Famões (Odivelas)": (38.7930, -9.2110),
    "Póvoa de Santo Adrião (Odivelas)": (38.8000, -9.1720),
    "Ramada/Caneças (Odivelas)": (38.8100, -9.2150),
    "Cacilhas/Almada": (38.6860, -9.1470),
    "Pragal": (38.6740, -9.1750),
    "Cova da Piedade": (38.6700, -9.1550),
    "Baixa (Santa Maria Maior)": (38.7101, -9.1370),
    "Cais do Sodré (Misericórdia)": (38.7062, -9.1468),
    "Marvila/Chelas": (38.7548, -9.1139),
    "Parque das Nações/Oriente": (38.7680, -9.0999),
    "Alfornelos (Encosta do Sol, Amadora)": (38.7616, -9.2054),
    "Alcântara": (38.7039, -9.1824),
    "Estrela/Lapa": (38.7108, -9.1597),
    "Campo de Ourique": (38.7153, -9.1679),
}


def label_from_coords(lat, lng):
    best = min(CENTROIDS.items(), key=lambda kv: (kv[1][0] - lat) ** 2 + ((kv[1][1] - lng) * 0.78) ** 2)
    return f"~{best[0]} (by coordinates)"
