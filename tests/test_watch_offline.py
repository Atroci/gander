"""Offline tests for the rental watcher. No network and no browser."""
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from lisbon_watch.catalog import LISBON_AREAS  # noqa: E402
from lisbon_watch.config import load_settings  # noqa: E402
from lisbon_watch.constants import DEFAULT_ENABLED, SOURCE_NAMES  # noqa: E402
from lisbon_watch.engine import SOURCE_FUNCS, keep, norm, parish_of  # noqa: E402
from lisbon_watch.imovirtual_ids import imovirtual_stable_id  # noqa: E402
from lisbon_watch.queries import (  # noqa: E402
    casasapo_typology_path,
    idealista_search_url,
    imovirtual_rooms_query,
    olx_params,
)
import lisbon_watch.engine as engine  # noqa: E402


EXPECTED_BOXES = {
    (38.718, 38.765, -9.160, -9.118),
    (38.752, 38.785, -9.185, -9.145),
    (38.775, 38.805, -9.160, -9.130),
    (38.738, 38.762, -9.220, -9.165),
    (38.755, 38.785, -9.125, -9.090),
    (38.662, 38.695, -9.185, -9.135),
    (38.695, 38.718, -9.225, -9.180),
    (38.722, 38.746, -9.180, -9.150),
    (38.775, 38.830, -9.250, -9.160),
    (38.705, 38.721, -9.144, -9.122),
    (38.704, 38.718, -9.155, -9.140),
    (38.733, 38.764, -9.131, -9.093),
    (38.753, 38.797, -9.106, -9.086),
    (38.756, 38.785, -9.227, -9.197),
    (38.696, 38.726, -9.195, -9.173),
    (38.697, 38.717, -9.176, -9.152),
    (38.712, 38.725, -9.176, -9.154),
}


def test_promoted_slot_id_comes_from_the_url():
    promoted = "9000062" + "999"
    assert imovirtual_stable_id(promoted, "apartamento-t1-ID1abc") == "ID1abc"
    assert imovirtual_stable_id(None, "apartamento-t1-ID1abc") == "ID1abc"
    assert imovirtual_stable_id("", "https://www.imovirtual.com/pt/anuncio/apartamento-t1-ID1abc") == "ID1abc"
    assert imovirtual_stable_id("42", "apartamento-t1-ID1abc") == "42"
    assert imovirtual_stable_id("42", "") == "42"


def test_three_parishes_and_boxes():
    slugs = {area["slug"] for area in LISBON_AREAS}
    assert {"alcantara", "estrela", "campo-de-ourique"} <= slugs
    assert len(LISBON_AREAS) == 27
    assert {tuple(area["bbox"]) for area in LISBON_AREAS} == EXPECTED_BOXES
    by_slug = {area["slug"]: area for area in LISBON_AREAS}
    assert by_slug["alcantara"]["imo"] == "lisboa/lisboa/alcantara"
    assert by_slug["estrela"]["sapo"] == "lisboa/estrela"
    assert by_slug["campo-de-ourique"]["ide"] == "lisboa/campo-de-ourique"


def test_example_config_is_the_lisbon_search():
    settings = load_settings(ROOT / "watch.config.example.yaml")
    assert settings.price_min == 800
    assert settings.price_max == 1000
    assert settings.m2_min == 40
    assert settings.max_availability == "2027-01-31"
    assert settings.typologies == ["T1", "T2"]
    assert settings.area_filter is None
    assert settings.rejected == set()
    assert settings.default_sources == list(DEFAULT_ENABLED)
    assert "uniplaces" in settings.skip_platforms
    assert Path(settings.state_dir).name == "state"
    assert Path(settings.log_dir).name == "logs"
    assert Path(settings.output_dir).name == "reports"
    assert "alcantara" in settings.by_slug
    engine.cfg = settings
    assert parish_of("Lisboa, Alcântara") == "alcantara"
    assert parish_of("Estrela, Lapa") == "estrela"
    assert parish_of("Campo de Ourique") == "campo-de-ourique"
    assert parish_of("São Domingos de Benfica") == "sao-domingos-de-benfica"


def test_env_overrides_example(monkeypatch=None):
    previous = {key: os.environ.get(key) for key in ("PRICE_MIN", "PRICE_MAX", "M2_MIN", "MAX_AVAIL", "WATCH_STATE_DIR")}
    try:
        os.environ["PRICE_MIN"] = "900"
        os.environ["PRICE_MAX"] = "950"
        os.environ["M2_MIN"] = "45"
        os.environ["MAX_AVAIL"] = ""
        os.environ["WATCH_STATE_DIR"] = "custom-state"
        settings = load_settings(ROOT / "watch.config.example.yaml")
        assert settings.price_min == 900
        assert settings.price_max == 950
        assert settings.m2_min == 45
        assert settings.max_availability == ""
        assert Path(settings.state_dir).name == "custom-state"
    finally:
        for key, value in previous.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value


def test_source_urls_match_the_lisbon_example():
    typologies = ["T1", "T2"]
    assert imovirtual_rooms_query(typologies) == "[ONE,TWO]"
    assert casasapo_typology_path(typologies) == "t1,t2"
    url = idealista_search_url("lisboa/alcantara", 800, 1000, 40, typologies)
    assert url == (
        "https://www.idealista.pt/arrendar-casas/lisboa/alcantara/"
        "com-preco-max_1000,preco-min_800,tamanho-min_40,t1,t2/"
    )
    params = olx_params(800, 1000, typologies, 1)
    assert params["search[filter_enum_tipologia][0]"] == "t1"
    assert params["search[filter_enum_tipologia][1]"] == "t2"
    assert tuple(SOURCE_FUNCS) == SOURCE_NAMES


def test_keep_uses_config_not_hardcoded_rejects():
    settings = load_settings(ROOT / "watch.config.example.yaml")
    settings.rejected = {"imovirtual:42"}
    engine.cfg = settings
    good = norm("imovirtual", "7", "https://example.test/7", "T1 apartamento", 900, 50, "T1", "Alcântara")
    assert keep(good)
    rejected = norm("imovirtual", "42", "https://example.test/42", "T1 apartamento", 900, 50, "T1", "Alcântara")
    assert not keep(rejected)
    studio = norm("olx", "1", "https://example.test/1", "Estúdio mobilado", 900, 50, "T0", "Estrela")
    assert not keep(studio)
    single = norm("olx", "2", "https://example.test/2", "T1 apenas uma pessoa", 900, 50, "T1", "Estrela")
    assert not keep(single)
    cross = norm(
        "idealista", "3", "https://example.test/3", "T1", 900, 50, "T1", "Estrela",
        extra={"advertiser": "Uniplaces"},
    )
    assert not keep(cross)


def test_help_and_module_entry():
    env = os.environ.copy()
    env.pop("WATCH_AREAS", None)
    env.pop("WATCH_SOURCES", None)
    for args in (["watch.py", "--help"], ["-m", "lisbon_watch", "--help"]):
        proc = subprocess.run([sys.executable, *args], cwd=ROOT, capture_output=True, text=True, env=env)
        assert proc.returncode == 0, proc.stderr
        assert "watch.config.yaml" in proc.stdout
        assert proc.stderr == ""


def test_new_files_have_no_personal_data():
    files = [
        path for path in (ROOT / "lisbon_watch").rglob("*")
        if path.is_file() and "__pycache__" not in path.parts and path.suffix != ".pyc"
    ]
    files += [ROOT / "watch.py", ROOT / "run.sh", ROOT / "watch.config.example.yaml"]
    needles = [
        "Hu" + "go",
        "An" + "na",
        "hugomoreiradecarvalho",
        "/" + "workspace",
        "/home/" + "box",
    ]
    email = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
    phone = re.compile(r"(?<!\d)\d{9,}(?!\d)")
    for path in files:
        text = path.read_text(encoding="utf-8")
        for needle in needles:
            assert needle not in text, f"{needle} in {path.name}"
        assert email.search(text) is None, path.name
        assert phone.search(text) is None, path.name


def test_missing_config_does_not_print_an_absolute_path():
    from lisbon_watch.config import _missing_config_message

    message = _missing_config_message()
    assert "watch.config.yaml" in message
    assert "cp watch.config.example.yaml watch.config.yaml" in message
    missing = ROOT / "watch.config.yaml"
    if not missing.exists():
        try:
            load_settings(missing)
            raise AssertionError("expected a missing-config error")
        except SystemExit as exc:
            assert "watch.config.yaml" in str(exc)
            assert "/home/" not in str(exc)


if __name__ == "__main__":
    fns = [value for key, value in sorted(globals().items()) if key.startswith("test_")]
    for fn in fns:
        fn()
        print(f"ok  {fn.__name__}")
    print(f"\n{len(fns)} passed")
