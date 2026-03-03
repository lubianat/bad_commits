# OME Bad Commit Scanner

Scans GitHub repositories in an org (default: `ome`) for commits whose SHA starts with a prefix (default: `bad`), then produces:

- Structured JSON output
- A whimsical static HTML page with clickable commit links

## Requirements

- `python3`
- GitHub CLI (`gh`) authenticated for repository listing access
- `git`
- `tqdm` (`pip install tqdm`)

## Usage

```bash
python scan_for_commits.py
```

Optional flags:

```bash
python scan_for_commits.py \
  --org ome \
  --prefix bad \
  --workdir ./_badscan \
  --json-output ./bad_commits_ome.json \
  --html-output ./bad_commits_ome.html
```

## Output

`bad_commits_ome.json` contains:

- `summary` with totals
- `repos[]` with per-repo match counts and commit details
- Commit entries include `sha`, `short_sha`, `subject`, and GitHub `url`

`bad_commits_ome.html` is a simple whimsical page listing matching commits by repo.
