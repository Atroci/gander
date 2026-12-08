"""Scan public rental search pages, normalise them, and report new listings.

Read-only: GET requests only. Never logs in, never contacts anyone.
Idealista is read through this repo's gander package (search cards only).
"""
from __future__ import annotations

import csv
import datetime
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import traceback
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass

import requests
from bs4 import BeautifulSoup

from .catalog import label_from_coords
from .constants import SOURCE_NAMES
from .imovirtual_ids import imovirtual_slug_id, imovirtual_stable_id
from .queries import (
    allowed_room_counts,
    casasapo_typology_path,
    housinganywhere_kinds,
    idealista_search_url,
    imovirtual_rooms_query,
    olx_params,
    spotahome_paths,
)
from .textutil import fold

cfg = None
S = requests.Session()

MONTHS = {m: i for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1
)}


@dataclass
class RunOptions:
    sources: str = ""
    no_verify: bool = False
    show_all: bool = False
    as_json: bool = False
    dry: bool = False
    areas: str = ""


def configure(settings):
    global cfg
    cfg = settings
    os.makedirs(settings.state_dir, exist_ok=True)
    os.makedirs(settings.log_dir, exist_ok=True)
    os.makedirs(settings.output_dir, exist_ok=True)
    S.headers.update({
        "User-Agent": settings.user_agent,
        "Accept-Language": "pt-PT,pt;q=0.9,en;q=0.8",
    })


def active_areas():
    if cfg.area_filter is None:
        return list(cfg.areas)
    return [area for area in cfg.areas if area["slug"] in cfg.area_filter]


def active_bboxes():
    boxes = []
    for area in active_areas():
        box = area.get("bbox")
        if not box:
            continue
        boxed = tuple(box)
        if boxed not in boxes:
            boxes.append(boxed)
    return boxes


def parish_of(text):
    folded = fold(text)
    if not folded:
        return None
    for phrase, slug in cfg.phrases:
        if phrase in folded:
            return slug
    return None


def get(url, params=None, tries=3, backoff=2, **kw):
    last = None
    for i in range(tries):
        try:
            response = S.get(url, params=params, timeout=30, **kw)
            if response.status_code == 200 and "<title>Site Offline" in response.text[:600]:
                raise RuntimeError("site offline page")
            if response.status_code in (429, 503):
                raise RuntimeError(f"HTTP {response.status_code}")
            return response
        except Exception as exc:
            last = exc
            time.sleep(backoff * (i + 1))
    raise last


def norm(site, id_, url, title, price, m2, typ, area, avail="", addr="", desc="", extra=None):
    return dict(
        site=site, id=str(id_), url=url, title=(title or "").strip(), price=price, m2=m2,
        typology=typ, area=area, availability=avail or "", address=addr or "",
        desc=(desc or "")[:600], flags=[], extra=extra or {},
    )


def parse_avail(txt):
    """Return datetime.date or None."""
    if not txt:
        return None
    text = txt.strip()
    today = datetime.date.today()
    match = re.match(r"(\d{4})-(\d{2})-(\d{2})", text)
    if match:
        return datetime.date(int(match.group(1)), int(match.group(2)), int(match.group(3)))
    match = re.match(r"(\d{1,2})\s+([A-Za-z]{3})[a-z]*\s*(\d{2,4})?$", text)
    if match:
        month = MONTHS.get(match.group(2).lower())
        if not month:
            return None
        year = match.group(3)
        if year:
            year = int(year)
            year = year + 2000 if year < 100 else year
        else:
            year = today.year
            if datetime.date(year, month, int(match.group(1))) < today - datetime.timedelta(days=30):
                year += 1
        try:
            return datetime.date(year, month, int(match.group(1)))
        except ValueError:
            return None
    return None


def typ_from(txt):
    match = re.search(r"\bT\s?([0-9])\b", txt or "", re.I)
    return f"T{match.group(1)}" if match else None


def load_json(name, default):
    path = os.path.join(cfg.state_dir, name)
    try:
        with open(path, encoding="utf-8") as handle:
            return json.load(handle)
    except Exception:
        return default


def save_json(name, obj):
    path = os.path.join(cfg.state_dir, name)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as handle:
        json.dump(obj, handle, ensure_ascii=False, indent=1)
    os.replace(tmp, path)


def in_bbox(lat, lng):
    if lat is None or lng is None:
        return False
    return any(south <= lat <= north and west <= lng <= east for south, north, west, east in active_bboxes())


def src_imovirtual():
    out = []
    rooms = imovirtual_rooms_query(cfg.typologies)
    for area in active_areas():
        path = area.get("imo")
        if not path:
            continue
        page = 1
        while page <= 5:
            url = f"https://www.imovirtual.com/pt/resultados/arrendar/apartamento/{path}"
            response = get(url, {
                "priceMin": cfg.price_min,
                "priceMax": cfg.price_max,
                "areaMin": cfg.m2_min,
                "roomsNumber": rooms,
                "limit": 72,
                "page": page,
            })
            match = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', response.text, re.S)
            if not match:
                raise RuntimeError(f"imovirtual: no __NEXT_DATA__ ({response.status_code})")
            search = json.loads(match.group(1))["props"]["pageProps"]["data"]["searchAds"]
            for item in search["items"]:
                street = ((item.get("location") or {}).get("address") or {}).get("street") or {}
                addr = (street.get("name") or "") + (f" {street['number']}" if street.get("number") else "")
                title_l = item["title"].lower()
                rooms_in_title = re.search(r"\b(\d)\s*quartos?\b", item["title"], re.I)
                typology = (
                    typ_from(item["title"])
                    or (f"T{rooms_in_title.group(1)}" if rooms_in_title else None)
                    or ("T0" if "studio" in title_l or "estúdio" in title_l or "estudio" in title_l else
                        {"ONE": "T1", "TWO": "T2"}.get(item.get("roomsNumber"), item.get("roomsNumber")))
                )
                price = (item.get("totalPrice") or {}).get("value")
                out.append(norm(
                    "imovirtual",
                    imovirtual_stable_id(item.get("id"), item.get("slug")),
                    "https://www.imovirtual.com/pt/anuncio/" + item["slug"],
                    item["title"], price, item.get("areaInSquareMeters"), typology, area["label"], "", addr,
                    extra=dict(
                        created=item.get("dateCreated"),
                        advertiser=(item.get("advertOwner") or {}).get("name"),
                        private=item.get("isPrivateOwner"),
                        tags=[tag["value"] for tag in item.get("tags") or []],
                        core=area["group"] == "core",
                        band=area["band"],
                    ),
                ))
            if page >= search["pagination"].get("totalPages", 1):
                break
            page += 1
    # One card id used for two different ads (different URL slug ids) -> use the slug id.
    by_id = {}
    for row in out:
        sid = imovirtual_slug_id(row["url"])
        if sid:
            by_id.setdefault(row["id"], set()).add(sid)
    for row in out:
        if len(by_id.get(row["id"], ())) > 1:
            row["id"] = imovirtual_slug_id(row["url"])
    return out


def src_casasapo():
    out = []
    typology_path = casasapo_typology_path(cfg.typologies)
    time.sleep(1)
    for area in active_areas():
        path = area.get("sapo")
        if not path:
            continue
        seen_pages = set()
        for page in range(1, 5):
            url = f"https://casa.sapo.pt/alugar-apartamentos/{typology_path}/{path}/"
            time.sleep(2.5)  # polite pause; casa.sapo answers 429 when this is tighter
            response = get(url, {"gp": cfg.price_max, "gpr": cfg.price_min, "ar": cfg.m2_min, "pn": page}, tries=4, backoff=12)
            soup = BeautifulSoup(response.text, "html.parser")
            cards = soup.select("div.property")
            ids = [card.get("id") for card in cards]
            if not cards or set(ids) <= seen_pages:
                break
            seen_pages |= set(ids)
            for card in cards:
                link = card.select_one("a.property-info")
                if not link:
                    continue
                href = link["href"]
                uid = (card.get("id") or "").replace("property_", "")
                typ_el = card.select_one(".property-type")
                typ = typ_el.get_text(" ", strip=True) if typ_el else ""
                feat_el = card.select_one(".property-features-text")
                feat = feat_el.get_text(" ", strip=True) if feat_el else ""
                price_el = card.select_one(".property-price-value")
                price_txt = price_el.get_text(" ", strip=True) if price_el else ""
                price_m = re.search(r"([\d\.\s]+)\s*€", price_txt)
                digits = re.sub(r"\D", "", price_m.group(1)) if price_m else ""
                price = int(digits) if digits else None
                size_m = re.search(r"(\d+(?:[.,]\d+)?)\s*m", feat)
                loc_el = card.select_one(".property-location")
                loc = loc_el.get_text(" ", strip=True) if loc_el else ""
                desc_el = card.select_one(".property-description")
                desc = desc_el.get_text(" ", strip=True) if desc_el else ""
                out.append(norm(
                    "casasapo", uid, "https://casa.sapo.pt" + href, f"{typ} - {loc}", price,
                    float(size_m.group(1).replace(",", ".")) if size_m else None, typ_from(typ), area["label"], "", "", desc,
                    extra=dict(core=area["group"] == "core", band=area["band"]),
                ))
    return out


def src_olx():
    out = []
    for base in cfg.olx_searches:
        for page in range(1, 13):
            response = get(base, olx_params(cfg.price_min, cfg.price_max, cfg.typologies, page))
            match = re.search(r'window\.__PRERENDERED_STATE__\s*=\s*"(.*?)";\s*window', response.text, re.S)
            if not match:
                if page == 1:
                    raise RuntimeError(f"olx: no prerendered state ({response.status_code}) for {base}")
                break
            data = json.loads(json.loads('"' + match.group(1) + '"'))
            listing = (data.get("listing") or {}).get("listing")
            if not listing or not listing.get("ads"):
                break
            for ad in listing["ads"]:
                params = {item["key"]: item.get("normalizedValue") or item.get("value") for item in ad.get("params", [])}
                loc = ad.get("location") or {}
                slug = parish_of(loc.get("cityName") or loc.get("pathName") or "")
                if not slug or (cfg.area_filter is not None and slug not in cfg.area_filter):
                    continue
                area_raw = re.sub(r"[^\d.]", "", str(params.get("area_util") or params.get("area_bruta") or "")) or None
                price = ((ad.get("price") or {}).get("regularPrice") or {}).get("value")
                typology = (params.get("tipologia") or "").upper() or typ_from(ad["title"])
                meta = cfg.by_slug[slug]
                out.append(norm(
                    "olx", ad["id"], ad["url"], ad["title"], price,
                    float(area_raw) if area_raw else None, typology, meta["label"], "", "",
                    re.sub(r"<[^>]+>", " ", ad.get("description") or ""),
                    extra=dict(
                        created=ad.get("createdTime"), valid_to=ad.get("validToTime"),
                        business=ad.get("isBusiness"), furnished=params.get("mobilado"),
                        core=meta["group"] == "core", band=meta["band"],
                    ),
                ))
            if page >= int(listing.get("totalPages") or 1):
                break
    return out


def next_data(text):
    match = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', text, re.S)
    return json.loads(match.group(1)) if match else None


def src_uniplaces():
    out, cache = [], load_json("details_uniplaces.json", {})
    candidates = []
    rooms_ok = allowed_room_counts(cfg.typologies)
    slug = cfg.uniplaces_slug
    for page in range(1, 12):
        offers = None
        for attempt in range(4):
            response = get(
                f"https://www.uniplaces.com/accommodation/{slug}",
                {"budget-min": cfg.price_min * 100, "budget-max": cfg.price_max * 100, "page": page},
            )
            data = next_data(response.text)
            offers = (((data or {}).get("props") or {}).get("pageProps") or {}).get("offers")
            if offers:
                break
            time.sleep(3 * (attempt + 1))
        if not offers:
            if page == 1:
                raise RuntimeError("uniplaces: no SSR offers")
            break
        for offer in offers["data"]:
            attrs = offer["attributes"]
            prop = attrs["property"]
            accom = attrs["accommodation_offer"]
            if prop.get("rent_by") != "property" or prop.get("type") != "apartment":
                continue
            if prop.get("number_of_rooms") not in rooms_ok:
                continue
            lat, lng = (prop.get("coordinates") or [None, None])[:2]
            if not in_bbox(lat, lng):
                continue
            if (prop.get("neighbourhood") or {}).get("name", "").lower() in (
                "marvila", "parque das nações", "santa apolónia", "xabregas", "beato",
            ):
                continue
            price = accom["price"]["amount"] / 100
            if not (cfg.price_min <= price <= cfg.price_max):
                continue
            candidates.append((offer["id"], accom, prop, price, lat, lng))
        if page >= offers["meta"].get("total_page_number", 1):
            break
    for oid, accom, prop, price, lat, lng in candidates:
        det = cache.get(str(oid))
        if not det or not det.get("street"):
            try:
                response = get(f"https://www.uniplaces.com/accommodation/{slug}/{oid}")
                data = next_data(response.text)
                state = data["props"]["pageProps"]["initialState"]
                found = {"addr": None, "areas": []}

                def walk(node):
                    if isinstance(node, dict):
                        if "postal_code" in node and "street" in node and not found["addr"]:
                            found["addr"] = node
                        if node.get("type_code") in ("apartment", "studio", "house") and node.get("area"):
                            found["areas"].append(float(node["area"]))
                        for value in node.values():
                            walk(value)
                    elif isinstance(node, list):
                        for value in node:
                            walk(value)

                walk(state)
                addr = found["addr"] or {}
                det = dict(
                    m2=(found["areas"][0] if found["areas"] else None),
                    street=addr.get("street") or "",
                    number=str(addr.get("number") or ""),
                    postal=addr.get("postal_code") or "",
                )
                cache[str(oid)] = det
                time.sleep(0.4)
            except Exception as exc:
                det = dict(m2=None, street="", number="", postal="", err=str(exc)[:80])
        neighbourhood = prop.get("neighbourhood") or {}
        rooms = prop.get("number_of_rooms")
        title = accom["title"]
        if prop.get("type") == "studio" or rooms == 0 or re.search(r"studio|est[úu]dio", title, re.I):
            typology = "T0"
        else:
            typology = f"T{rooms}" if rooms else None
        street = (det.get("street", "") + " " + det.get("number", "")).strip()
        if det.get("postal"):
            street += f" ({det.get('postal')})"
        out.append(norm(
            "uniplaces", oid, f"https://www.uniplaces.com/accommodation/{slug}/{oid}", title, price,
            det.get("m2") or None, typology,
            f"{neighbourhood.get('name') or ''} {label_from_coords(lat, lng)}".strip(),
            (accom.get("available_from") or "")[:10], street,
            extra=dict(
                contract=accom.get("contract_type"), bills=accom.get("all_bills_included"),
                landlord_verified=prop.get("verified"), core=True,
            ),
        ))
    save_json("details_uniplaces.json", cache)
    return out


def src_spotahome():
    out, cache = [], load_json("details_spotahome.json", {})
    candidates = {}
    city = cfg.spotahome_slug
    for path in spotahome_paths(cfg.typologies):
        for page in range(1, 6):
            url = f"https://www.spotahome.com/s/{city}--portugal/for-rent:{path}"
            if page > 1:
                url += f"/page:{page}"
            response = get(url, {"budget": f"{cfg.price_min}-{cfg.price_max}"})
            soup = BeautifulSoup(response.text, "html.parser")
            items = soup.select("div.l-list__item[data-homecard-scroll]")
            if not items:
                break
            new = 0
            for item in items:
                pid = item["data-homecard-scroll"]
                if pid not in candidates:
                    new += 1
                    candidates[pid] = item.get_text(" | ", strip=True)
            if new == 0:
                break
    for pid, text in candidates.items():
        det = cache.get(pid)
        if not det or det.get("err"):
            try:
                response = get(f"https://www.spotahome.com/{city}/for-rent:apartments/{pid}")
                html = response.text
                street = re.search(r'"streetAddress":"([^"]*)"', html)
                postal = re.search(r'"postalCode":"([^"]*)"', html)
                lat = re.search(r'"latitude":(-?[\d.]+)', html)
                lng = re.search(r'"longitude":(-?[\d.]+)', html)
                floor = re.search(r'"floorSize":\{[^}]*"value":([\d.]+)', html)
                beds = re.search(r'"numberOfBedrooms":(\d+)', html)
                avail = re.search(r'availableFromDateIso8601\\*",\\*"([\d-]+)', html)
                det = dict(
                    street=street.group(1) if street else "",
                    postal=postal.group(1) if postal else "",
                    lat=float(lat.group(1)) if lat else None,
                    lng=float(lng.group(1)) if lng else None,
                    m2=float(floor.group(1)) if floor else None,
                    beds=int(beds.group(1)) if beds else None,
                    avail=avail.group(1) if avail else "",
                    status=response.status_code,
                )
                cache[pid] = det
                time.sleep(0.4)
            except Exception as exc:
                det = dict(err=str(exc)[:80], lat=None, lng=None, m2=None)
        if not in_bbox(det.get("lat"), det.get("lng")):
            continue
        price_m = re.search(r"(\d[\d\s]*)\s*€", text)
        price = int(re.sub(r"\D", "", price_m.group(1))) if price_m else None
        if price is None or not (cfg.price_min <= price <= cfg.price_max):
            continue
        beds = det.get("beds")
        typology = "T0" if "studio" in text.lower() or beds == 0 else (f"T{beds}" if beds else None)
        avail_m = re.search(r"From (\d{1,2} \w{3}(?: \d{2})?)", text)
        title_m = re.search(r"[A-Za-z0-9\- ]*(?:for rent|to rent) in [^|]*", text)
        title = title_m.group(0).strip() if title_m else text[:80]
        out.append(norm(
            "spotahome", pid, f"https://www.spotahome.com/{city}/for-rent:apartments/{pid}", title,
            price, det.get("m2"), typology, label_from_coords(det["lat"], det["lng"]),
            avail_m.group(1) if avail_m else (det.get("avail") or ""),
            f"{det.get('street', '')} ({det.get('postal', '')})",
            desc=text, extra=dict(core=True, bills="BILLS INCLUDED" in text.upper()),
        ))
    save_json("details_spotahome.json", cache)
    return out


def geocode(street):
    """Geocode a street via OpenStreetMap Nominatim (about 1 request/second, cached)."""
    cache = load_json("geocode.json", {})
    if street in cache:
        value = cache[street]
        return (value or [None, None])[0], (value or [None, None])[1]
    try:
        time.sleep(1.1)
        response = requests.get(
            "https://nominatim.openstreetmap.org/search",
            params={
                "q": f"{street}, {cfg.geocode_suffix}",
                "format": "json",
                "limit": 1,
                "countrycodes": cfg.nominatim_country,
            },
            headers={"User-Agent": cfg.nominatim_user_agent},
            timeout=20,
        )
        payload = response.json()
        value = [float(payload[0]["lat"]), float(payload[0]["lon"])] if payload else None
        cache[street] = value
        save_json("geocode.json", cache)
        return (value or [None, None])[0], (value or [None, None])[1]
    except Exception:
        return None, None


def src_housinganywhere():
    from playwright.sync_api import sync_playwright

    out = []
    city_name = cfg.housinganywhere_city
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="chrome", headless=True)
        try:
            context = browser.new_context(locale="en-GB", user_agent=cfg.user_agent)
            page = context.new_page()
            for kind in housinganywhere_kinds(cfg.typologies):
                url = (
                    f"https://housinganywhere.com/s/{city_name}--Portugal/{kind}"
                    f"?priceMin={cfg.price_min * 100}&priceMax={cfg.price_max * 100}"
                )
                page.goto(url, wait_until="domcontentloaded", timeout=60000)
                page.wait_for_timeout(7000)
                for _ in range(8):
                    page.mouse.wheel(0, 2500)
                    page.wait_for_timeout(600)
                cards = page.eval_on_selector_all(
                    'a[href*="/room/"]',
                    "els=>els.map(e=>({href:e.href,text:e.innerText}))",
                )
                seen = set()
                for card in cards:
                    href = card["href"].split("?")[0]
                    if href in seen:
                        continue
                    seen.add(href)
                    match = re.search(r"/room/(ut\d+)/pt/([^/]+)/(.+)$", href)
                    if not match:
                        continue
                    text = card["text"]
                    city = requests.utils.unquote(match.group(2))
                    if city.lower() != city_name.lower():
                        continue
                    size_m = re.search(r"(\d+)\s*m²", text)
                    price_m = re.search(r"€\s*([\d,]+)(?:\s*-\s*€\s*([\d,]+))?\s*/month", text)
                    price = int(price_m.group(1).replace(",", "")) if price_m else None
                    beds_m = re.search(r"(\d+)\s*bedroom", text)
                    avail_m = re.search(r"Available from ([^\n]+)", text)
                    title_m = re.search(r"((?:Apartment|Studio|Room)[^\n]*)", text)
                    street = requests.utils.unquote(match.group(3)).replace("-", " ")
                    if "studio" in text.lower():
                        typology = "T0"
                    elif beds_m:
                        typology = f"T{beds_m.group(1)}"
                    elif "one-bedroom" in kind:
                        typology = "T1"
                    elif "two-bedroom" in kind:
                        typology = "T2"
                    else:
                        typology = None
                    lat, lng = geocode(street)
                    if lat is None or not in_bbox(lat, lng):
                        continue
                    out.append(norm(
                        "housinganywhere", match.group(1), href,
                        title_m.group(1) if title_m else street, price,
                        float(size_m.group(1)) if size_m else None, typology,
                        label_from_coords(lat, lng),
                        avail_m.group(1) if avail_m else "", street,
                        desc=text.replace("\n", " | "),
                        extra=dict(core=None, price_range=price_m.group(0) if price_m else ""),
                    ))
        finally:
            browser.close()
    return out


def _chrome_up(port):
    try:
        urllib.request.urlopen(f"http://127.0.0.1:{port}/json/version", timeout=3).read()
        return True
    except Exception:
        return False


def _launch_env():
    env = os.environ.copy()
    if cfg.display:
        env["DISPLAY"] = cfg.display
    if cfg.chrome_profile:
        env["GANDER_CHROME_PROFILE"] = cfg.chrome_profile
    env["START_URL"] = "about:blank"
    root = cfg.repo_root
    env["PYTHONPATH"] = root + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
    return env


def _ensure_chrome():
    port = cfg.chrome_port
    if _chrome_up(port):
        return
    launch = os.path.join(cfg.repo_root, "launch_chrome.sh")
    if not os.path.isfile(launch):
        raise RuntimeError("launch_chrome.sh is not in the repository root, so Chrome cannot be started for Idealista.")
    subprocess.Popen(
        ["bash", launch, str(port)],
        env=_launch_env(),
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )
    for _ in range(20):
        time.sleep(1)
        if _chrome_up(port):
            return
    raise RuntimeError(
        f"could not start Chrome on debug port {port}. "
        "Set WATCH_DISPLAY or idealista.display, or start Chrome yourself with ./launch_chrome.sh and leave it open."
    )


def _run_gander(slugs):
    tmp = tempfile.mkdtemp(prefix="gander-", dir=cfg.state_dir)
    lines = ["searches:"]
    for slug in slugs:
        path = cfg.by_slug[slug]["ide"]
        url = idealista_search_url(path, cfg.price_min, cfg.price_max, cfg.m2_min, cfg.typologies)
        lines.append(
            f"  - name: {json.dumps(slug)}\n    site: idealista\n    url: {json.dumps(url)}"
        )
    lines.append(
        "filters:\n"
        "  exclude_shared: true\n"
        "  max_entry_multiple: 99\n"
        "drop_failing: false\n"
        f"max_pages: {int(cfg.idealista_max_pages)}\n"
        "fetch_details: false\n"
        f"delay_min: {cfg.idealista_delay_min}\n"
        f"delay_max: {cfg.idealista_delay_max}\n"
        'backend: "cdp"\n'
        f"chrome_debug_port: {int(cfg.chrome_port)}\n"
        f"out_csv: {json.dumps(os.path.join(tmp, 'listings.csv'))}\n"
        f"seen_db: {json.dumps(os.path.join(tmp, 'seen.json'))}\n"
    )
    config_path = os.path.join(tmp, "config.yaml")
    with open(config_path, "w", encoding="utf-8") as handle:
        handle.write("\n".join(lines))
    if not os.path.isdir(os.path.join(cfg.repo_root, "gander")):
        shutil.rmtree(tmp, ignore_errors=True)
        raise RuntimeError("The gander package is not in this repository checkout.")
    proc = subprocess.run(
        [sys.executable, "-u", "-m", "gander", "--config", config_path, "--no-details"],
        cwd=cfg.repo_root,
        env=_launch_env(),
        capture_output=True,
        text=True,
        timeout=2400,
    )
    rows = []
    try:
        with open(os.path.join(tmp, "listings.csv"), encoding="utf-8") as handle:
            rows = list(csv.DictReader(handle))
    except Exception:
        pass
    shutil.rmtree(tmp, ignore_errors=True)
    blocked = set()
    current = None
    for line in (proc.stdout or "").splitlines():
        match = re.search(r"=== Search \[idealista\]: ([^\s=]+) ===", line)
        if match:
            current = match.group(1)
        if "Blocked" in line and current and line.strip().startswith("!"):
            blocked.add(current)
    if proc.returncode not in (0, 130) and not rows:
        err_lines = (proc.stderr or proc.stdout or "").strip().splitlines()
        tail = " | ".join(err_lines[-5:])[:500]
        raise RuntimeError(f"gander exited {proc.returncode}: {tail}")
    return rows, blocked


def src_idealista():
    """Idealista via this repo's gander package.

    Attaches over CDP to a real Chrome and reads search cards only
    (--no-details: no clicks, no contact reveal).
    """
    _ensure_chrome()
    slugs = [area["slug"] for area in active_areas() if area.get("ide")]
    rows, blocked = _run_gander(slugs)
    if blocked:
        time.sleep(cfg.idealista_retry_sleep)
        more, blocked = _run_gander(sorted(blocked))
        rows += more
    out = []
    for row in rows:
        if row.get("pass_filter") == "no":
            continue
        slug = row.get("source_search")
        price_digits = re.sub(r"\D", "", (row.get("price") or "").split("€")[0])
        size_m = re.search(r"(\d+)\s*m", row.get("size_m2") or "")
        title = row.get("title") or ""
        addr = re.sub(r"^.*? (?:na|no|nos|nas|em|ao|à) ", "", title)
        meta = cfg.by_slug.get(slug) or {}
        out.append(norm(
            "idealista", row["listing_id"], row["url"], title,
            int(price_digits) if price_digits else None,
            float(size_m.group(1)) if size_m else None,
            (row.get("rooms") or "").upper() or typ_from(title),
            cfg.labels.get(slug, slug), "", addr, row.get("description") or "",
            extra=dict(
                floor=row.get("floor"),
                core=meta.get("group") == "core",
                band=meta.get("band", "centre"),
                advertiser=row.get("advertiser"),
                gross_area=True,
            ),
        ))
    if blocked:
        out.append(norm(
            "idealista", "_blocked", "",
            "BLOCKED PARISHES: " + ",".join(sorted(blocked)),
            None, None, None, "", extra=dict(_error=True),
        ))
    return out


SOURCE_FUNCS = {
    "imovirtual": src_imovirtual,
    "casasapo": src_casasapo,
    "olx": src_olx,
    "uniplaces": src_uniplaces,
    "spotahome": src_spotahome,
    "housinganywhere": src_housinganywhere,
    "idealista": src_idealista,
}

assert tuple(SOURCE_FUNCS) == SOURCE_NAMES

SCAM_WORDS = re.compile(
    r"(western union|transfer[eê]ncia antes|sinal (antes|para reservar)|pagamento (antes|adiantado)|"
    r"n[aã]o posso (mostrar|visitar)|estou (no estrangeiro|fora do pa[ií]s)|chaves (por|via) (correio|ctt)|"
    r"send (the )?deposit|deposit before|before (the )?viewing|whatsapp only|apenas whatsapp|"
    r"reserve(m)? (com|atrav[eé]s)|paypal|bitcoin|crypto|gift card|enviar (o )?dinheiro|"
    r"airbnb.*(link|reserva)|fora (da|do) (plataforma|site))",
    re.I,
)

_BAND_FLOOR = {"centre": 11.5, "outer": 10.0, "almada": 9.0}
_BAND_AVG = {"centre": "~17-21", "outer": "~14-18", "almada": "~12-16"}

SINGLE_OCC = re.compile(
    r"(apenas (uma|1) pessoa|s[oó] (uma|1) pessoa|somente (uma|1) pessoa|"
    r"m[aá]ximo (de )?(uma|1) pessoa|ocupa[cç][aã]o individual|single occupancy|"
    r"only one person|one person only|n[aã]o aceit\w* casais|not (for )?couples|"
    r"apenas solteir|s[oó] solteir|arrenda-se a (uma|1) pessoa|"
    r"para (uma s[oó]|1 s[oó]|uma [uú]nica) pessoa)",
    re.I,
)


def _band_of(listing):
    band = (listing.get("extra") or {}).get("band")
    if band:
        return band
    slug = parish_of(" ".join(filter(None, [listing.get("area"), listing.get("address"), listing.get("title")])))
    return (cfg.by_slug.get(slug) or {}).get("band", "centre")


def flag(listing):
    notes = []
    size, price = listing.get("m2"), listing.get("price")
    band = _band_of(listing)
    floor = _BAND_FLOOR.get(band, 11.5)
    if price and size and price / size < floor and listing["site"] not in ("uniplaces",):
        notes.append(f"price/m² {price / size:.1f} is far below area avg ({_BAND_AVG.get(band, '~17-21')} €/m²)")
    if listing["site"] == "imovirtual" and not listing.get("address"):
        notes.append("no street address in ad")
    if SCAM_WORDS.search((listing.get("desc") or "") + " " + (listing.get("title") or "")):
        notes.append("scam-phrase in text (deposit/payment/off-platform)")
    if listing["site"] == "olx" and not listing["extra"].get("business") and price and size and price / size < 14:
        notes.append("private OLX ad priced well under market")
    desc = (listing.get("desc") or "").lower()
    if re.search(r"(sublet|subarrend|temporar|tempor[aá]rio|apenas dezembro|per[ií]odo de dezembro|short.?term|minimum stay|m[ií]nimo de? \d+ m)", desc):
        notes.append("temporary/sublet wording - check lease length")
    if re.search(r"(2 cau|3 cau|tr[eê]s rendas|3 rendas|duas cau|fiador|guarantor)", desc):
        notes.append("extra upfront costs/guarantor mentioned")
    if re.search(r"28\s*%|\+\s*iva|acresce.*imposto", desc):
        notes.append("ad adds a % tax on top of rent - clarify")
    return notes


def is_studio(listing):
    """True for T0 / studio / estúdio / 0 bedrooms, including when only the title says so."""
    typology = (listing.get("typology") or "").strip()
    typology_n = typology.lower().replace("ú", "u")
    typology_c = re.sub(r"[\s\-]", "", typology_n)
    if typology_c in {"t0", "studio", "estudio", "0"}:
        return True
    if re.search(r"\b0\s*(bedrooms?|quartos?)\b", typology, re.I) or re.search(r"\bstudio\b|\best[uú]dio\b", typology, re.I):
        return True
    title = listing.get("title") or ""
    if re.search(r"\bT\s*0\b", title, re.I) or re.search(r"\bstudio\b|\best[uú]dio\b", title, re.I):
        return True
    return False


def is_skipped_platform(listing):
    """Drop configured platforms, including cross-posts on other sites.

    Idealista cross-posts often leave the advertiser blank and use the Uniplaces
    booking boilerplate instead. That boilerplate is only applied when uniplaces
    is in sources.skip_platforms.
    """
    platforms = tuple(p.lower() for p in cfg.skip_platforms)
    site = (listing.get("site") or "").lower()
    if site in platforms:
        return True
    advertiser = str((listing.get("extra") or {}).get("advertiser") or "").lower()
    blob = " ".join([
        advertiser,
        str(listing.get("title") or ""),
        str(listing.get("desc") or ""),
        str(listing.get("url") or ""),
    ]).lower()
    if any(platform in blob for platform in platforms):
        return True
    if (
        "uniplaces" in platforms
        and "reservas e pedidos de informa" in blob
        and "termos e condi" in blob
        and "alojamento" in blob
    ):
        return True
    return False


def is_single_occupancy(listing):
    return bool(SINGLE_OCC.search((listing.get("title") or "") + " " + (listing.get("desc") or "")))


def keep(listing):
    if f"{listing['site']}:{listing['id']}" in cfg.rejected:
        return False
    if is_skipped_platform(listing):
        return False
    if cfg.max_availability:
        available = parse_avail(listing.get("availability"))
        if available and available > datetime.date.fromisoformat(cfg.max_availability):
            return False
    if listing["price"] is None or not (cfg.price_min <= listing["price"] <= cfg.price_max):
        return False
    if listing["m2"] is not None and listing["m2"] < cfg.m2_min:
        return False
    if is_studio(listing):
        return False
    allowed = {typ.upper() for typ in cfg.typologies}
    if listing["typology"] and str(listing["typology"]).upper() not in allowed:
        return False
    if cfg.drop_single_occupancy and is_single_occupancy(listing):
        return False
    return True


def verify(listing):
    """HEAD/GET the listing URL. Returns (ok, note)."""
    if listing["site"] == "idealista":
        return True, "live in search results (plain HTTP is blocked by the site's anti-bot)"
    try:
        response = S.get(listing["url"], timeout=25, allow_redirects=True)
        if response.status_code in (404, 410):
            return False, f"HTTP {response.status_code}"
        text = response.text[:200000].lower()
        if listing["site"] == "imovirtual" and (
            "este anúncio já não está disponível" in text or "anúncio expirou" in text or "anuncio expirou" in text
        ):
            return False, "expired"
        if listing["site"] == "olx" and (
            "anúncio não está mais" in text or "este anúncio já não" in text or "ad is no longer" in text
        ):
            return False, "removed"
        if listing["site"] == "casasapo" and ("site offline" in text[:600]):
            return True, "unverified (site offline page)"
        if response.status_code >= 400:
            return True, f"unverified (HTTP {response.status_code})"
        return True, "ok"
    except Exception as exc:
        return True, f"unverified ({str(exc)[:40]})"


def selected_sources(options: RunOptions):
    raw = (options.sources or "").strip()
    if raw:
        names = [part.strip() for part in raw.split(",") if part.strip()]
    else:
        names = list(cfg.default_sources)
    unknown = [name for name in names if name not in SOURCE_FUNCS]
    if unknown:
        raise SystemExit("Unknown source(s): " + ", ".join(unknown))
    if not names:
        raise SystemExit("No sources selected.")
    return names


def apply_area_override(options: RunOptions):
    raw = (options.areas or "").strip()
    if not raw:
        return
    chosen = {part.strip() for part in raw.split(",") if part.strip()}
    unknown = chosen - set(cfg.by_slug)
    if unknown:
        raise SystemExit("unknown area slug(s): " + ", ".join(sorted(unknown)))
    cfg.area_filter = chosen


def execute(settings, options: RunOptions):
    configure(settings)
    apply_area_override(options)
    now = datetime.datetime.now().astimezone().isoformat(timespec="seconds")
    seen = load_json("seen.json", {})
    first_run = not seen
    results, errors, counts = [], [], {}
    names = selected_sources(options)

    def run_source(name):
        started = time.time()
        try:
            return name, SOURCE_FUNCS[name](), None, time.time() - started
        except Exception as exc:
            return name, [], f"{type(exc).__name__}: {exc}", time.time() - started

    with ThreadPoolExecutor(max_workers=3) as pool:
        for name, rows, err, elapsed in pool.map(run_source, names):
            raw = len(rows)
            for row in [row for row in rows if row["extra"].get("_error")]:
                errors.append(f"WARN source={name}: {row['title']} (anti-bot challenge; other parishes OK)")
            rows = [row for row in rows if not row["extra"].get("_error") and keep(row)]
            unique = {}
            for row in rows:
                unique[(row["site"], row["id"])] = row
            rows = list(unique.values())
            counts[name] = dict(raw=raw, matched=len(rows), secs=round(elapsed, 1), error=err)
            if err:
                errors.append(f"ERROR source={name}: {err}")
            results += rows

    if not options.no_verify:
        def verify_sapo(listing):
            time.sleep(2.2)
            for _ in range(3):
                response = S.get(listing["url"], timeout=25)
                if response.status_code in (404, 410):
                    return False, f"HTTP {response.status_code}"
                if response.status_code == 200 and "site offline" not in response.text[:600].lower():
                    return True, "ok"
                time.sleep(8)
            return True, "unverified (casa.sapo rate-limited; was live in search results this run)"

        def verify_one(listing):
            if listing["site"] == "casasapo":
                return verify_sapo(listing)
            return verify(listing)

        sapo = [listing for listing in results if listing["site"] == "casasapo"]
        other = [listing for listing in results if listing["site"] != "casasapo"]
        with ThreadPoolExecutor(max_workers=7) as pool:
            sapo_job = pool.submit(lambda: [verify_one(listing) for listing in sapo])
            other_verdicts = list(pool.map(verify_one, other))
            sapo_verdicts = sapo_job.result()
        verdicts = {id(listing): verdict for listing, verdict in zip(other, other_verdicts)}
        verdicts.update({id(listing): verdict for listing, verdict in zip(sapo, sapo_verdicts)})
        ordered = [verdicts[id(listing)] for listing in results]
        kept = []
        for listing, (ok, note) in zip(results, ordered):
            listing["verify"] = note
            if ok:
                kept.append(listing)
            else:
                counts[listing["site"]]["dropped_dead"] = counts[listing["site"]].get("dropped_dead", 0) + 1
        results = kept

    order = {"idealista": -1, "imovirtual": 0, "casasapo": 1, "olx": 2, "uniplaces": 3, "spotahome": 4, "housinganywhere": 5}
    results.sort(key=lambda listing: order.get(listing["site"], 9))
    seen_keys, unique_rows = {}, []
    for listing in results:
        key = (re.sub(r"[^a-z0-9]", "", listing["title"].lower())[:60], listing["price"], int(listing["m2"] or 0))
        if key in seen_keys:
            if listing["url"] != seen_keys[key]["url"]:
                seen_keys[key]["extra"].setdefault("also_on", []).append(listing["url"])
            continue
        seen_keys[key] = listing
        unique_rows.append(listing)
    results = unique_rows
    for listing in results:
        listing["flags"] = flag(listing)
        listing["key"] = f"{listing['site']}:{listing['id']}"

    new = []
    for listing in results:
        key = listing["key"]
        if key not in seen:
            seen[key] = dict(
                first_seen=now, last_seen=now, url=listing["url"], title=listing["title"],
                price=listing["price"], site=listing["site"],
            )
            new.append(listing)
        else:
            seen[key]["last_seen"] = now
            seen[key]["price_now"] = listing["price"]

    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    shown = results if (options.show_all or first_run) else new

    def tier(listing):
        if listing["m2"] is None:
            return 2
        allowed = {typ.upper() for typ in cfg.typologies}
        if listing["typology"] and str(listing["typology"]).upper() in allowed:
            return 0
        return 1

    def sort_key(listing):
        bad = any(("far below" in note or "no street" in note or "scam" in note) for note in listing["flags"])
        core = 0 if listing["extra"].get("core") in (True, None) else 1
        return (tier(listing), bad, core, listing["price"] or 0)

    shown = sorted(shown, key=sort_key)
    if not options.dry:
        save_json("seen.json", seen)
        previous = load_json("latest.json", {"listings": [], "counts": {}})
        ran = set(names)
        enabled = set(cfg.default_sources)
        if ran != enabled:
            keep_sites = enabled - ran
            merged = [row for row in previous.get("listings", []) if row["site"] in keep_sites] + results
            previous_counts = {key: value for key, value in (previous.get("counts") or {}).items() if key in keep_sites}
            previous_counts.update(counts)
            save_json("latest.json", dict(run_at=now, counts=previous_counts, listings=merged))
        else:
            save_json("latest.json", dict(run_at=now, counts=counts, listings=results))
        report_path = os.path.join(cfg.output_dir, f"run-{stamp}.json")
        with open(report_path, "w", encoding="utf-8") as handle:
            json.dump(dict(run_at=now, counts=counts, new=new, all=results), handle, ensure_ascii=False, indent=1)

    if options.as_json:
        print(json.dumps(
            dict(run_at=now, first_run=first_run, counts=counts, errors=errors, new=shown),
            ensure_ascii=False, indent=1,
        ))
        return 0

    typologies = ",".join(cfg.typologies)
    print(
        f"# Lisbon rental watch {now}  filters: rent, {typologies} (studios/T0 excluded), "
        f"EUR {cfg.price_min}-{cfg.price_max}, >= {cfg.m2_min} m2"
    )
    if first_run:
        mode = "FIRST RUN - all current matches"
    elif options.show_all:
        mode = "ALL current matches"
    else:
        mode = "NEW since last run"
    print(f"# mode: {mode}  | total live matches: {len(results)} | new: {len(new)}")
    for name in names:
        count = counts[name]
        line = (
            f"# source {name}: raw={count['raw']} matched={count['matched']} "
            f"dead_dropped={count.get('dropped_dead', 0)} {count['secs']}s"
        )
        if count["error"]:
            line += f"  ERROR: {count['error']}"
        print(line)
    for err in errors:
        print(err)
    print()
    tier_titles = {
        0: "=== TIER A: %s, m² known >= %d ===" % ("/".join(cfg.typologies), cfg.m2_min),
        1: "=== TIER B: typology not stated, m² known >= %d ===" % cfg.m2_min,
        2: "=== TIER C: m² NOT stated (check before contacting) ===",
    }
    last_tier = None
    for index, listing in enumerate(shown, 1):
        this_tier = tier(listing)
        if this_tier != last_tier:
            print(tier_titles[this_tier])
            last_tier = this_tier
        notes = ("  ⚠ " + "; ".join(listing["flags"])) if listing["flags"] else ""
        also = ""
        if listing["extra"].get("also_on"):
            also = "\n   also on: " + ", ".join(listing["extra"]["also_on"])
        print(
            f"{index}. [{listing['site']}] {listing['title'][:90]}\n"
            f"   {listing['url']}\n"
            f"   €{listing['price']} | {listing['m2'] or '?'} m² | {listing['typology'] or '?'} | "
            f"{listing['area']} | {listing['address'] or 'no address'} | "
            f"avail: {listing['availability'] or 'n/s'} | url:{listing.get('verify')}{notes}{also}"
        )
    if not shown:
        print("(no new listings)")
    return 0


def format_fatal():
    return "FATAL: " + traceback.format_exc()
