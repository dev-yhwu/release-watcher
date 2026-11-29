# release-watcher

Watch public GitHub repos for new releases, from the command line. Give it
one or more repos and it prints a short changelog-style summary for anything
released since the last check — tag, date, release notes and assets. No
account, no token, no dependencies: Python 3 standard library only.

## How it works

It calls the public GitHub API (`/repos/{owner}/{repo}/releases/latest`)
and compares the tag with the last-seen tag in a small local state file at
`~/.cache/release-watcher/state.json`. On the first run there is no state
file, so it records the current tags without reporting them as new — you
only hear about releases that come after you start watching.

## Usage

```sh
# Check two repos for new releases
python3 release-watcher.py dev-yhwu/tunvio Arct-Development/KatMusic

# Same, from a config file (one owner/repo per line, # comments allowed)
python3 release-watcher.py --config repos.txt

# Show what is being tracked and the last-seen tag for each repo
python3 release-watcher.py --list

# Forget everything and start over (next check records current tags silently)
python3 release-watcher.py --reset
```

Use `--state FILE` to keep the state file somewhere else, e.g. next to a
cron job's working directory.

## Example output

```
dev-yhwu/tunvio — v1.0.0
  Released: 2026-11-29 10:15 UTC
  Name:     Tunvio v1.0.0 preview
  Notes:
    First preview build of Tunvio, our open-source music player.
    ...
  Assets:
    tunvio-v1.0.0.apk (124.3 MB)
  https://github.com/dev-yhwu/tunvio/releases/tag/v1.0.0
```

A second run with nothing new just prints:

```
No new releases.
```

## Running it on a schedule

```sh
# crontab: check every morning at 9, append results to a log
0 9 * * * python3 /path/to/release-watcher.py --config ~/repos.txt >> ~/release-watch.log 2>&1
```

## License

MIT — see [LICENSE](LICENSE).
