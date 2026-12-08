"""Stable Imovirtual listing ids.

Promoted-slot cards reuse one placeholder id for whichever ad is featured, so
that id is not stable across runs. When the card id is missing or matches the
placeholder pattern, take the id from the end of the ad URL slug (...-IDxxxx).
"""
import re

# Placeholder ids look like 9000062 followed by three digits. The value changes
# over time; match the shape rather than one day's number.
_IMO_PROMOTED_ID = re.compile(r"^9000062\d{3}$")


def imovirtual_slug_id(slug):
    m = re.search(r"-(ID[0-9A-Za-z]+)$", slug or "")
    return m.group(1) if m else None


def imovirtual_stable_id(card_id, slug):
    sid = imovirtual_slug_id(slug)
    cid = "" if card_id is None else str(card_id).strip()
    if sid and (not cid or _IMO_PROMOTED_ID.match(cid)):
        return sid
    return cid or sid or ""
