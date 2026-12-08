# Lisbon rental watcher

Daily multi-site rental scan. It reads public search pages on Imovirtual, Casa Sapo, and OLX, and reads Idealista search cards through this repository's [gander](../README.md) package. It normalises the ads, drops studios and anything outside your criteria, and prints listings that are new since the last run.

The first run has an empty `seen.json`, so it prints every current match. Later runs print only new ids. `--all` prints the full current set.

It does not log in, send messages, or contact anyone. Contact details that appear in a public ad stay in your local output; do not commit that output.

This checkout is the copy the server should run. Update it with `git pull`. Search criteria, rejected ids, and directories stay in `watch.config.yaml` and the environment, which are not in git.

## Setup

From a fresh clone, at the repository root:

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
cp watch.config.example.yaml watch.config.yaml
python watch.py --help
./run.sh
```

`python -m lisbon_watch --help` is the same entry point. `./run.sh` is what a schedule should call: it uses `.venv/bin/python` when that exists, and appends stdout and stderr to `logs/run-YYYYMMDD.log` (or `paths.log_dir`).

After the first setup, a later update is:

```bash
git pull
. .venv/bin/activate
pip install -r requirements.txt   # when requirements.txt changed
./run.sh
```

`watch.config.yaml` is left untouched by `git pull`. New built-in parishes are included automatically when `areas.include` is empty.

Edit `watch.config.yaml` for budget, size, date cutoff, typologies, which parishes to scan, which sources to enable, and where state, logs, and reports go. The committed example is a Lisbon T1–T2 search (800–1000 EUR, at least 40 m², availability through 2027-01-31). It is an example, not a requirement.

## Commands

```bash
./run.sh
./run.sh --all
./run.sh --dry --sources imovirtual,olx --areas alcantara,estrela,campo-de-ourique
python watch.py --json --no-verify
```

`--dry` still lets a source refresh its cache files under the state directory (geocode and per-site detail caches). It does not rewrite `seen.json`, `latest.json`, or the report file.

`--sources` selects a subset. `uniplaces` and `spotahome` are implemented and off by default (`sources.skip_platforms` also drops their cross-posts on the other sites). Passing them in `--sources` fetches them; they are still filtered out while their names remain in `skip_platforms`.

## What you need installed for a full run

`python watch.py --help` only needs the Python dependencies.

- **Imovirtual, Casa Sapo, OLX:** HTTP only.
- **Idealista:** a real Chrome or Chromium on `PATH` (`./launch_chrome.sh` starts one). gander attaches to it over the DevTools port and reads search cards only. Set `DISPLAY` (or `WATCH_DISPLAY` / `idealista.display`) when the machine has no desktop on the default display. Leave that Chrome logged out.
- **HousingAnywhere:** the Playwright package from `requirements.txt`, and Google Chrome (`channel="chrome"`). It is client-rendered. Street names are geocoded with OpenStreetMap Nominatim and cached.

## Config keys and environment variables

Precedence is command-line flag, then environment variable, then `watch.config.yaml`, then the built-in Lisbon fallback.

| Config key | Environment / flag | Meaning |
|---|---|---|
| *(path to the file)* | `--config`, `WATCH_CONFIG` | YAML file. Default `watch.config.yaml` in the repository root. |
| `criteria.price_min` | `PRICE_MIN` | Minimum rent, EUR / month. |
| `criteria.price_max` | `PRICE_MAX` | Maximum rent, EUR / month. |
| `criteria.m2_min` | `M2_MIN` | Minimum size. Ads with no size are kept and ranked lower. |
| `criteria.max_availability` | `MAX_AVAIL` | Drop ads whose availability date is after `YYYY-MM-DD`. Empty disables the check. |
| `criteria.typologies` | | `T1`, `T2`, … Site search URLs follow this list. `T0` / studio is always dropped afterwards. |
| `criteria.drop_single_occupancy` | | Drop ads that say they are for one person only. |
| `areas.include` | `--areas`, `WATCH_AREAS` | Parish slugs to scan. Empty means the whole built-in catalog. The flag and the variable replace the file list. |
| `areas.extra` | | Extra parishes, or overrides of built-in ones (same fields as `lisbon_watch/catalog.py`). |
| `sources.enabled` | `--sources`, `WATCH_SOURCES` | Sources for a normal run. |
| `sources.skip_platforms` | | Platform names to drop, including cross-posts. |
| `rejected_ids` | | `site:id` keys that must never be reported again. |
| `paths.state_dir` | `WATCH_STATE_DIR` | `seen.json`, `latest.json`, caches. Default `state/`. |
| `paths.log_dir` | `WATCH_LOG_DIR` | Where `./run.sh` appends the log. Default `logs/`. |
| `paths.output_dir` | `WATCH_OUTPUT_DIR` | `run-*.json` reports. Default `reports/`. |
| `idealista.chrome_debug_port` | `WATCH_CHROME_PORT` | Chrome DevTools port. Default `9222`. |
| `idealista.display` | `WATCH_DISPLAY` | If set, used as `DISPLAY` when starting Chrome. If both are empty, the process `DISPLAY` is unchanged. |
| `idealista.chrome_profile` | `GANDER_CHROME_PROFILE` | Chrome profile directory. The environment variable wins. Empty uses `launch_chrome.sh`. |
| `idealista.max_pages` | | Idealista result pages per parish. |
| `idealista.delay_min`, `idealista.delay_max` | | Random pause between Idealista page loads, in seconds. |
| `idealista.blocked_retry_seconds` | | Pause before one retry of parishes that hit an anti-bot challenge. |
| `http.user_agent` | | Browser user agent for the HTTP sources. |
| `http.nominatim_user_agent` | | User agent for Nominatim. Put any contact address only in the gitignored config. |
| `sites.olx_searches` | | OLX search URLs. Empty uses the built-in Lisboa district and Almada union URLs. |
| `sites.housinganywhere_city` | | HousingAnywhere city token. Example: `Lisbon`. |
| `sites.spotahome_slug` | | Spotahome city slug. Example: `lisbon`. |
| `sites.uniplaces_slug` | | Uniplaces city slug. Example: `lisbon`. |
| `sites.geocode_suffix` | | Appended to street names for Nominatim. Example: `Lisboa, Portugal`. |
| `sites.nominatim_country` | | Nominatim `countrycodes`. Example: `pt`. |

Relative `paths.*` values are resolved from the repository root (the directory that contains `watch.py`), not from the shell's current directory. Absolute paths are used as given. Do not commit machine-specific paths.

A scheduled run can keep the file as the example and override the search with the environment:

```bash
export PRICE_MIN=800 PRICE_MAX=1000 M2_MIN=40 MAX_AVAIL=2027-01-31
export WATCH_STATE_DIR=state WATCH_LOG_DIR=logs WATCH_OUTPUT_DIR=reports
export DISPLAY="${DISPLAY}"    # the display Chrome should use on this machine
./run.sh
```

## State files

All of these are gitignored when you keep the default directory names:

- `state/seen.json` — ids already reported
- `state/latest.json` — last full set of matches
- `state/geocode.json`, `state/details_*.json` — caches
- `reports/run-*.json` — one file per non-dry run
- `logs/run-YYYYMMDD.log` — `./run.sh` transcript

If you point the path keys somewhere else, ignore those directories too.

## Polite-scraping limits

This is for personal, low-volume apartment hunting.

- HTTP GET of public search pages only. No login, no contact forms, no messages.
- Idealista goes through gander's CDP backend with `--no-details`: search cards only, no clicks and no contact reveal. The default pause is 10–20 seconds per page, one search per parish, up to 4 pages. A parish that gets an anti-bot challenge is reported as a warning and retried once after a pause (default 60 seconds). Do not lower `delay_min` / `delay_max` to hammer the site.
- Casa Sapo waits 2.5 seconds between result pages and backs off on HTTP 429.
- Nominatim is used only to place HousingAnywhere streets. Uncached lookups wait about 1.1 seconds and are stored in `geocode.json`.
- A full run is long because of those pauses, especially Idealista. That is intentional.
- Do not redistribute the listings. Anything you follow up on, follow up on by hand, once.

## Idealista and gander

gander is the package in this repository (`gander/`), not a separate clone. The watcher starts `./launch_chrome.sh` when nothing is listening on the debug port, then runs:

```bash
python -m gander --config <temp config> --no-details
```

with the repository root as the working directory, so the in-repo package is imported. One virtualenv (`pip install -r requirements.txt`) is enough. gander's own code is unchanged.

The temporary gander config and CSV are created under the state directory and removed at the end of each Idealista pass. They are not committed.

## Parishes

The built-in catalog is `lisbon_watch/catalog.py`. It includes Alcântara (`alcantara`), Estrela (`estrela`), and Campo de Ourique (`campo-de-ourique`), plus the older Lisbon, Odivelas, Amadora (Encosta do Sol / Alfornelos only), Loures (Moscavide e Portela), and Almada (Cacilhas / Pragal) searches.

São Vicente and Beato are marked adjacent and sorted below the core parishes. Telheiras is covered by Lumiar and Carnide. Campo Grande is covered by Alvalade. Odivelas is the whole municipality.

Imovirtual promoted slots reuse one placeholder id. When that id is missing or matches the placeholder shape, the watcher uses the id at the end of the ad URL instead.
