import argparse
import html
import json
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path
from tqdm import tqdm

def run(cmd, cwd=None):
    p = subprocess.run(
        cmd, cwd=cwd, text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE
    )
    if p.returncode != 0:
        raise RuntimeError(f"{' '.join(cmd)}\n{p.stderr.strip()}")
    return p.stdout


def render_html_page(data):
    repos = [repo for repo in data["repos"] if repo["match_count"] > 0]
    sections = []
    for repo in repos:
        items = []
        for commit in repo["matches"]:
            items.append(
                (
                    '<li><a href="{url}" target="_blank" rel="noopener noreferrer">'
                    "<code>{sha}</code> {subject}</a></li>"
                ).format(
                    url=html.escape(commit["url"], quote=True),
                    sha=html.escape(commit["short_sha"]),
                    subject=html.escape(commit["subject"]),
                )
            )
        sections.append(
            """
            <section class="repo-card">
              <h2>{repo_name}</h2>
              <ul>{items}</ul>
            </section>
            """.format(repo_name=html.escape(repo["name"]), items="\n".join(items))
        )

    if not sections:
        sections_markup = (
            '<p class="empty">No matching commits found this run. '
            "Try a different prefix.</p>"
        )
    else:
        sections_markup = "\n".join(sections)

    generated_at = html.escape(data["generated_at"])
    org = html.escape(data["org"])
    prefix = html.escape(data["prefix"])
    total = data["summary"]["total_matches"]
    repos_with_matches = data["summary"]["repos_with_matches"]
    repos_scanned = data["summary"]["repos_scanned"]

    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>OME Bad Commits</title>
  <style>
    :root {{
      --paper: #f9f2df;
      --ink: #213547;
      --coral: #f25f5c;
      --sea: #247ba0;
      --mint: #70c1b3;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      min-height: 100vh;
      background:
        radial-gradient(circle at 15% 20%, rgba(242,95,92,0.20), transparent 35%),
        radial-gradient(circle at 80% 10%, rgba(112,193,179,0.28), transparent 35%),
        linear-gradient(145deg, #fff7e4, var(--paper));
      color: var(--ink);
      font-family: "Trebuchet MS", "Avenir Next", "Gill Sans", sans-serif;
      line-height: 1.45;
    }}
    main {{
      width: min(900px, 92vw);
      margin: 2rem auto 4rem;
      padding: 1.4rem;
      border: 3px solid var(--ink);
      border-radius: 22px;
      background: rgba(255, 255, 255, 0.74);
      box-shadow: 10px 10px 0 #2135471a;
    }}
    h1 {{
      margin: 0;
      font-family: "Georgia", "Palatino Linotype", serif;
      font-size: clamp(1.7rem, 4.2vw, 2.6rem);
      transform: rotate(-1deg);
      color: #132f3f;
    }}
    .subtitle {{
      margin: .4rem 0 1.3rem;
      color: #274b63;
    }}
    .stats {{
      display: flex;
      gap: .7rem;
      flex-wrap: wrap;
      margin-bottom: 1.4rem;
    }}
    .chip {{
      border: 2px solid #183243;
      border-radius: 999px;
      padding: .22rem .72rem;
      background: #fff8eb;
      font-size: .95rem;
    }}
    .repo-card {{
      border: 2px dashed #1f3d52;
      border-radius: 14px;
      padding: .9rem 1rem;
      margin-bottom: .9rem;
      background: #fffeff;
    }}
    .repo-card h2 {{
      margin: 0 0 .6rem;
      font-size: 1.12rem;
    }}
    ul {{
      list-style: none;
      margin: 0;
      padding: 0;
      display: grid;
      gap: .5rem;
    }}
    a {{
      color: #143c53;
      text-decoration-thickness: 2px;
    }}
    a:hover {{
      color: #8a2b2b;
      text-decoration-style: wavy;
    }}
    code {{
      background: #ecf3f8;
      border: 1px solid #d1e3ee;
      border-radius: 6px;
      padding: .08rem .34rem;
      margin-right: .42rem;
      font-family: "Courier New", "Lucida Console", monospace;
      font-size: .92em;
    }}
    .empty {{
      border: 2px dashed #3d5668;
      border-radius: 12px;
      padding: .8rem;
      background: #fff;
    }}
    footer {{
      margin-top: 1.5rem;
      color: #345066;
      font-size: .92rem;
    }}
  </style>
</head>
<body>
  <main>
    <h1>The OME Cabinet of Questionable Commits</h1>
    <p class="subtitle">Filtered by commit SHA prefix <code>{prefix}</code>. Click any commit to open it on GitHub.</p>
    <div class="stats">
      <span class="chip">{total} commit(s)</span>
      <span class="chip">{repos_with_matches} repo(s) with matches</span>
      <span class="chip">{repos_scanned} repo(s) scanned</span>
      <span class="chip">org: {org}</span>
    </div>
    {sections_markup}
    <footer>Generated at {generated_at}</footer>
  </main>
</body>
</html>
"""


def parse_args():
    parser = argparse.ArgumentParser(
        description="Scan GitHub org repos and list commits by SHA prefix."
    )
    parser.add_argument("--org", default="ome", help="GitHub organization/user")
    parser.add_argument(
        "--prefix", default="bad", help="Match commits whose SHA starts with this"
    )
    parser.add_argument(
        "--workdir", default="./_badscan", help="Where mirrored repos are stored"
    )
    parser.add_argument(
        "--json-output",
        default="./bad_commits_ome.json",
        help="Structured output file path",
    )
    parser.add_argument(
        "--html-output",
        default="./bad_commits_ome.html",
        help="Generated report page path",
    )
    return parser.parse_args()


def main():
    args = parse_args()
    workdir = Path(args.workdir)
    json_output = Path(args.json_output)
    html_output = Path(args.html_output)
    prefix_lower = args.prefix.lower()

    workdir.mkdir(exist_ok=True)

    repos_out = run(
        [
            "gh",
            "repo",
            "list",
            args.org,
            "--limit",
            "1000",
            "--visibility",
            "public",
            "--json",
            "nameWithOwner",
            "-q",
            ".[].nameWithOwner",
        ]
    )
    repos = [r.strip() for r in repos_out.splitlines() if r.strip()]

    total = 0
    repos_with_matches = 0
    repo_results = []

    for repo in tqdm(repos, desc="Repos", unit="repo"):
        tqdm.write(f"\n== {repo} ==")
        repo_dir = workdir / (repo.replace("/", "__") + ".git")

        t0 = time.time()
        if not repo_dir.exists():
            try:
                run(
                    [
                        "git",
                        "clone",
                        "--mirror",
                        "--verbose",
                        "--progress",
                        f"https://github.com/{repo}.git",
                        str(repo_dir),
                    ]
                )
            except Exception as e:
                tqdm.write(f"  clone failed: {e}")
                continue
        else:
            try:
                run(["git", "remote", "update"], cwd=str(repo_dir))
            except Exception as e:
                tqdm.write(f"  update failed: {e}")
                continue

        try:
            out = run(["git", "log", "--all", "--format=%H%x09%s"], cwd=str(repo_dir))
        except Exception as e:
            tqdm.write(f"  log failed: {e}")
            continue

        matches = []
        for line in out.splitlines():
            if "\t" not in line:
                continue
            sha, subject = line.split("\t", 1)
            if not sha.lower().startswith(prefix_lower):
                continue
            matches.append(
                {
                    "sha": sha,
                    "short_sha": sha[:12],
                    "subject": subject,
                    "url": f"https://github.com/{repo}/commit/{sha}",
                }
            )

        dt = time.time() - t0

        if not matches:
            tqdm.write(f"  (no matches) [{dt:.1f}s]")
            repo_results.append(
                {
                    "name": repo,
                    "scan_seconds": round(dt, 2),
                    "match_count": 0,
                    "matches": [],
                }
            )
            continue

        total += len(matches)
        repos_with_matches += 1
        repo_results.append(
            {
                "name": repo,
                "scan_seconds": round(dt, 2),
                "match_count": len(matches),
                "matches": matches,
            }
        )
        tqdm.write(f"  matches: {len(matches)} [{dt:.1f}s]")
        for match in matches[:50]:
            tqdm.write(f"   {match['short_sha']} {match['subject']}")
        if len(matches) > 50:
            tqdm.write(f"   ... +{len(matches)-50} more")

    data = {
        "org": args.org,
        "prefix": args.prefix,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "summary": {
            "repos_scanned": len(repos),
            "repos_with_matches": repos_with_matches,
            "total_matches": total,
        },
        "repos": repo_results,
    }

    json_output.parent.mkdir(parents=True, exist_ok=True)
    html_output.parent.mkdir(parents=True, exist_ok=True)
    json_output.write_text(json.dumps(data, indent=2), encoding="utf-8")
    html_output.write_text(render_html_page(data), encoding="utf-8")

    print(f"\nTotal matches across org: {total}")
    print(f"Structured data written to: {json_output}")
    print(f"Whimsical report page written to: {html_output}")


if __name__ == "__main__":
    main()
