"""Load watch.config.yaml. Environment variables override the file."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

import yaml

from .catalog import LISBON_AREAS
from .constants import (
    DEFAULT_CHROME_PORT,
    DEFAULT_ENABLED,
    DEFAULT_GEOCODE_SUFFIX,
    DEFAULT_HOUSINGANYWHERE_CITY,
    DEFAULT_IDEALISTA_DELAY_MAX,
    DEFAULT_IDEALISTA_DELAY_MIN,
    DEFAULT_IDEALISTA_MAX_PAGES,
    DEFAULT_IDEALISTA_RETRY_SLEEP,
    DEFAULT_M2_MIN,
    DEFAULT_MAX_AVAILABILITY,
    DEFAULT_NOMINATIM_COUNTRY,
    DEFAULT_NOMINATIM_UA,
    DEFAULT_OLX_SEARCHES,
    DEFAULT_PRICE_MAX,
    DEFAULT_PRICE_MIN,
    DEFAULT_SKIP_PLATFORMS,
    DEFAULT_SPOTAHOME_SLUG,
    DEFAULT_TYPOLOGIES,
    DEFAULT_UA,
    DEFAULT_UNIPLACES_SLUG,
    SOURCE_NAMES,
)
from .textutil import fold


def repo_root() -> Path:
    return Path(__file__).resolve().parent.parent


def resolve_config_path(explicit: str = "") -> Path:
    """--config, then WATCH_CONFIG, then watch.config.yaml next to the repo root."""
    root = repo_root()
    chosen = (explicit or "").strip() or os.environ.get("WATCH_CONFIG", "").strip()
    if chosen:
        path = Path(chosen)
        return path if path.is_absolute() else root / path
    return root / "watch.config.yaml"


def _missing_config_message(explicit: str = "") -> str:
    shown = (explicit or "").strip() or os.environ.get("WATCH_CONFIG", "").strip() or "watch.config.yaml"
    return (
        f"Config file {shown} was not found.\n"
        "From the repository root, copy the example and edit it:\n"
        "  cp watch.config.example.yaml watch.config.yaml"
    )


def _env_int(name: str, default: int) -> int:
    raw = os.environ.get(name)
    if raw is None or raw == "":
        return default
    return int(raw)


def _env_str(name: str, default: str) -> str:
    raw = os.environ.get(name)
    if raw is None:
        return default
    return raw


def _abs_dir(root: Path, value: str) -> str:
    path = Path(value)
    if not path.is_absolute():
        path = root / path
    return str(path)


def _build_phrases(areas: list[dict]) -> list[tuple[str, str]]:
    phrases = []
    seen = set()
    for area in areas:
        names = [area["slug"].replace("-", " ")] + list(area.get("olx") or [])
        for name in names:
            folded = fold(name)
            key = (folded, area["slug"])
            if folded and key not in seen:
                seen.add(key)
                phrases.append(key)
    phrases.sort(key=lambda item: -len(item[0]))
    return phrases


def _normalize_extra(raw: dict, base: dict | None) -> dict:
    if not isinstance(raw, dict) or not str(raw.get("slug") or "").strip():
        raise SystemExit("Each areas.extra entry needs a slug.")
    area = dict(base or {})
    if base and base.get("olx") is not None:
        area["olx"] = list(base["olx"])
    area.update(raw)
    area["slug"] = str(area["slug"]).strip()
    area.setdefault("label", area["slug"])
    area.setdefault("group", "core")
    area.setdefault("band", "centre")
    olx = area.get("olx") or []
    area["olx"] = [olx] if isinstance(olx, str) else list(olx)
    if area.get("bbox"):
        box = area["bbox"]
        if len(box) != 4:
            raise SystemExit(f"Area {area['slug']} bbox must be south, north, west, east.")
        area["bbox"] = tuple(float(x) for x in box)
    elif base and base.get("bbox"):
        area["bbox"] = tuple(base["bbox"])
    return area


def merge_areas(extra: list | None) -> list[dict]:
    areas = []
    for area in LISBON_AREAS:
        copied = dict(area)
        copied["olx"] = list(area["olx"])
        copied["bbox"] = tuple(area["bbox"])
        areas.append(copied)
    index = {area["slug"]: i for i, area in enumerate(areas)}
    for raw in extra or []:
        slug = str((raw or {}).get("slug") or "").strip()
        base = areas[index[slug]] if slug in index else None
        area = _normalize_extra(raw, base)
        if area["slug"] in index:
            areas[index[area["slug"]]] = area
        else:
            index[area["slug"]] = len(areas)
            areas.append(area)
    return areas


@dataclass
class Settings:
    price_min: int
    price_max: int
    m2_min: int
    max_availability: str
    typologies: list
    drop_single_occupancy: bool
    areas: list
    area_filter: set | None
    by_slug: dict
    labels: dict
    phrases: list
    default_sources: list
    skip_platforms: tuple
    rejected: set
    state_dir: str
    log_dir: str
    output_dir: str
    repo_root: str
    chrome_port: int
    display: str
    chrome_profile: str
    idealista_max_pages: int
    idealista_delay_min: float
    idealista_delay_max: float
    idealista_retry_sleep: float
    user_agent: str
    nominatim_user_agent: str
    olx_searches: list
    housinganywhere_city: str
    spotahome_slug: str
    uniplaces_slug: str
    geocode_suffix: str
    nominatim_country: str
    config_path: str = ""
    extra: dict = field(default_factory=dict)


def load_settings(path: str | Path, display_name: str = "") -> Settings:
    path = Path(path)
    if not path.is_file():
        raise SystemExit(_missing_config_message(display_name or path.name))
    try:
        raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except yaml.YAMLError as exc:
        raise SystemExit(f"Could not parse config: {exc}") from exc
    if not isinstance(raw, dict):
        raise SystemExit("Config must be a YAML mapping.")

    root = repo_root()
    criteria = raw.get("criteria") or {}
    areas_cfg = raw.get("areas") or {}
    sources = raw.get("sources") or {}
    paths = raw.get("paths") or {}
    idealista = raw.get("idealista") or {}
    http = raw.get("http") or {}
    sites = raw.get("sites") or {}

    areas = merge_areas(areas_cfg.get("extra") or [])
    by_slug = {area["slug"]: area for area in areas}
    include = [str(s).strip() for s in (areas_cfg.get("include") or []) if str(s).strip()]
    if include:
        unknown = [slug for slug in include if slug not in by_slug]
        if unknown:
            raise SystemExit("Unknown area slug(s) in areas.include: " + ", ".join(unknown))
        area_filter = set(include)
    else:
        area_filter = None

    if "enabled" in sources and sources.get("enabled"):
        enabled = [str(s).strip() for s in sources["enabled"] if str(s).strip()]
    else:
        enabled = list(DEFAULT_ENABLED)
    bad_sources = [name for name in enabled if name not in SOURCE_NAMES]
    if bad_sources:
        raise SystemExit("Unknown source(s) in sources.enabled: " + ", ".join(bad_sources))

    if "skip_platforms" in sources:
        skip = tuple(str(s).strip().lower() for s in (sources.get("skip_platforms") or []) if str(s).strip())
    else:
        skip = DEFAULT_SKIP_PLATFORMS

    if "max_availability" in criteria:
        max_av = str(criteria.get("max_availability") or "")
    else:
        max_av = DEFAULT_MAX_AVAILABILITY
    max_av = _env_str("MAX_AVAIL", max_av)

    typologies = [str(t).upper() for t in (criteria.get("typologies") or DEFAULT_TYPOLOGIES)]
    price_min = _env_int("PRICE_MIN", int(criteria.get("price_min", DEFAULT_PRICE_MIN)))
    price_max = _env_int("PRICE_MAX", int(criteria.get("price_max", DEFAULT_PRICE_MAX)))
    m2_min = _env_int("M2_MIN", int(criteria.get("m2_min", DEFAULT_M2_MIN)))
    if price_min > price_max:
        raise SystemExit("criteria.price_min is higher than criteria.price_max.")

    state_dir = _abs_dir(root, _env_str("WATCH_STATE_DIR", str(paths.get("state_dir") or "state")))
    log_dir = _abs_dir(root, _env_str("WATCH_LOG_DIR", str(paths.get("log_dir") or "logs")))
    output_dir = _abs_dir(root, _env_str("WATCH_OUTPUT_DIR", str(paths.get("output_dir") or "reports")))

    if os.environ.get("WATCH_DISPLAY"):
        display = os.environ["WATCH_DISPLAY"]
    else:
        display = str(idealista.get("display") or "").strip()
    chrome_profile = os.environ.get("GANDER_CHROME_PROFILE") or str(idealista.get("chrome_profile") or "").strip()

    olx_searches = sites.get("olx_searches") or list(DEFAULT_OLX_SEARCHES)
    if isinstance(olx_searches, str):
        olx_searches = [olx_searches]

    rejected = {str(item).strip() for item in (raw.get("rejected_ids") or []) if str(item).strip()}

    return Settings(
        price_min=price_min,
        price_max=price_max,
        m2_min=m2_min,
        max_availability=max_av.strip(),
        typologies=typologies,
        drop_single_occupancy=bool(criteria.get("drop_single_occupancy", True)),
        areas=areas,
        area_filter=area_filter,
        by_slug=by_slug,
        labels={area["slug"]: area["label"] for area in areas},
        phrases=_build_phrases(areas),
        default_sources=enabled,
        skip_platforms=skip,
        rejected=rejected,
        state_dir=state_dir,
        log_dir=log_dir,
        output_dir=output_dir,
        repo_root=str(root),
        chrome_port=_env_int("WATCH_CHROME_PORT", int(idealista.get("chrome_debug_port") or DEFAULT_CHROME_PORT)),
        display=display,
        chrome_profile=chrome_profile,
        idealista_max_pages=int(idealista.get("max_pages") or DEFAULT_IDEALISTA_MAX_PAGES),
        idealista_delay_min=float(idealista.get("delay_min") or DEFAULT_IDEALISTA_DELAY_MIN),
        idealista_delay_max=float(idealista.get("delay_max") or DEFAULT_IDEALISTA_DELAY_MAX),
        idealista_retry_sleep=float(idealista.get("blocked_retry_seconds") or DEFAULT_IDEALISTA_RETRY_SLEEP),
        user_agent=str(http.get("user_agent") or DEFAULT_UA),
        nominatim_user_agent=str(http.get("nominatim_user_agent") or DEFAULT_NOMINATIM_UA),
        olx_searches=list(olx_searches),
        housinganywhere_city=str(sites.get("housinganywhere_city") or DEFAULT_HOUSINGANYWHERE_CITY),
        spotahome_slug=str(sites.get("spotahome_slug") or DEFAULT_SPOTAHOME_SLUG),
        uniplaces_slug=str(sites.get("uniplaces_slug") or DEFAULT_UNIPLACES_SLUG),
        geocode_suffix=str(sites.get("geocode_suffix") or DEFAULT_GEOCODE_SUFFIX),
        nominatim_country=str(sites.get("nominatim_country") or DEFAULT_NOMINATIM_COUNTRY),
        config_path=str(path),
    )
