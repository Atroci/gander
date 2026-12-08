"""Text folding shared by parish matching and config indexing."""
import re


def fold(text):
    t = (text or "").lower()
    # Keep parish matching accent-insensitive (OLX city names include them).
    t = t.replace("õ", "o").replace("ê", "e")
    t = (
        t.replace("ç", "c")
        .replace("ã", "a")
        .replace("é", "e")
        .replace("í", "i")
        .replace("ó", "o")
        .replace("â", "a")
        .replace("ú", "u")
    )
    t = re.sub(r"[^a-z ]", " ", t)
    return re.sub(r"\s+", " ", t).strip()
