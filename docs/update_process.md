# Update process

## First build

```bash
python scripts/update.py --full --cache data/cache
```

It reads about 28 listing pages and about 280 act pages, 5 seconds apart, so it takes about
25 minutes. `--cache` keeps the pages in `data/cache/` (not versioned), so that a second run,
for example after changing a parser, does not download them again.

Commit `data/`, `reports/` and `web/assets/data/catalog_data.js`.

## Later updates

```bash
python scripts/update.py
```

1. Reads page 1 of each list, then the next pages while they contain new acts.
2. Downloads the pages of the new acts and of the regulations they amend (their consolidated
   text changes).
3. Classifies and exports the whole catalogue. This step is deterministic and quick.

`data/history/runs.json` records only the runs that added acts, so a run with nothing new
changes nothing that matters to Git.

## Automatic update (GitHub Actions)

`.github/workflows/update.yml` runs on weekday mornings (06:47 UTC) and can be started by hand
from Actions -> Update from IVASS -> Run workflow (tick *full* for the first build).

- **Normal run:** it runs the tests, then `update.py`, and commits only when there are new acts.
- **Requests refused** (HTTP 429/503 after the retries, or 403): the run ends with a warning
  and changes nothing. In that case run `update.py` from a computer that reaches the site and
  push the result.
- **Inactivity:** GitHub disables scheduled workflows of public repositories after 60 days
  without activity. If nothing has been committed for 45 days, the workflow commits
  `data/history/last_check.txt`.

## Manual corrections

`data/overrides/overrides.json`, keyed by act:

```json
{
  "PROVV-IVASS-179": {"primary_topic": "ivass_procedures", "note": "checked on the PDF"},
  "PROVV-IVASS-120": {"amends": ["REG-IVASS-38", "REG-IVASS-40"], "note": "title does not list the regulations"}
}
```

`primary_topic` and `secondary_topics` win over the rules. `amends` replaces the regulations
found in the title.

## Publishing to a shared folder

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\publish_local.ps1 `
    -Destination "\\server\share\folder" -Tool ivass-normativa -Page "IVASS Normativa secondaria.html"
```

The script:

1. runs `git pull` (fast-forward only);
2. copies `web/` through a temporary folder;
3. writes the page at the top level, with its paths pointing to `Risorse/ivass-normativa/`.

If the commit has already been published, it does nothing.

Keep the command with the real destination in a launcher named `*.local.cmd`: these files are
excluded from Git.

## Checks that stop an update

- Full mode: fewer than 95% of the acts already in the catalogue read from the lists. This
  usually means the site has changed its structure.
- No act read at all.

In both cases nothing is written.
