"""Source names and Lisbon example fallbacks.

The committed example is watch.config.example.yaml. These fallbacks match that
file so a config that omits a key still behaves like the example.
"""

SOURCE_NAMES = (
    "imovirtual",
    "casasapo",
    "olx",
    "uniplaces",
    "spotahome",
    "housinganywhere",
    "idealista",
)

# Off by default: mid-term platforms. They stay callable with --sources.
DEFAULT_SKIP_PLATFORMS = ("uniplaces", "spotahome")

DEFAULT_ENABLED = tuple(name for name in SOURCE_NAMES if name not in DEFAULT_SKIP_PLATFORMS)

DEFAULT_PRICE_MIN = 800
DEFAULT_PRICE_MAX = 1000
DEFAULT_M2_MIN = 40
DEFAULT_MAX_AVAILABILITY = "2027-01-31"
DEFAULT_TYPOLOGIES = ("T1", "T2")

DEFAULT_UA = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/130.0 Safari/537.36"
)
DEFAULT_NOMINATIM_UA = "lisbon-rental-watch/1.0 (local rental search)"

DEFAULT_OLX_SEARCHES = (
    "https://www.olx.pt/imoveis/apartamento-casa-a-venda/apartamentos-arrenda/lisboa/",
    "https://www.olx.pt/imoveis/apartamento-casa-a-venda/apartamentos-arrenda/almada-almada/",
)
DEFAULT_HOUSINGANYWHERE_CITY = "Lisbon"
DEFAULT_SPOTAHOME_SLUG = "lisbon"
DEFAULT_UNIPLACES_SLUG = "lisbon"
DEFAULT_GEOCODE_SUFFIX = "Lisboa, Portugal"
DEFAULT_NOMINATIM_COUNTRY = "pt"

DEFAULT_CHROME_PORT = 9222
DEFAULT_IDEALISTA_MAX_PAGES = 4
DEFAULT_IDEALISTA_DELAY_MIN = 10
DEFAULT_IDEALISTA_DELAY_MAX = 20
DEFAULT_IDEALISTA_RETRY_SLEEP = 60
