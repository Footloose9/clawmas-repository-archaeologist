#!/usr/bin/env python3
"""Render a self-contained, source-verified competition evidence exhibit.

Only accepts an already committed evidence bundle. Does not alter the Git repo,
bundle, or any existing output. The HTML makes no network requests.
"""
import argparse
from collections import Counter
from html import escape
import json
import sys
from pathlib import Path

import repo_scope
from recoverable_run import committed_bundle_path, verify_bundle
from report_output import write_report


def _h(value):
    return escape(str(value), quote=True)


def render(repo, bundle):
    receipt = verify_bundle(repo, bundle)
    stage = committed_bundle_path(bundle)
    report = json.loads((stage / "report.json").read_bytes())
    rows = sorted(report["branches"], key=lambda b: b["branch"])
    decisions = Counter(row["recovery_review_gate"] for row in rows)
    classes = Counter(row["lineage"]["classification"] for row in rows)
    changed = sum(len(row["observed_file_changes"]) for row in rows)
    controls_ok = all(row["auto_merge_authorized"] is False and
                      row["auto_delete_authorized"] is False for row in rows)
    if not controls_ok:
        raise ValueError("Report contains unauthorized merge or deletion")
    cards = [
        ("BRANCHES", len(rows)),
        ("OBSERVED FILE CHANGES", changed),
        ("REVIEW GATES", sum(n for k, n in decisions.items() if k.startswith("MANUAL_REVIEW"))),
        ("AUTOMATIC MUTATIONS", 0),
    ]
    stat_html = "".join(
        f'<div class="stat"><span>{_h(k)}</span><strong>{_h(v)}</strong></div>'
        for k, v in cards
    )
    ledger_rows = []
    for item in rows:
        changes = item["observed_file_changes"]
        files = "".join(
            '<li><code>' + _h(change["path"]) + '</code><span>' +
            _h(change["status"]) + '</span><small>SHA-256: ' +
            _h(change["sha256"] or "non-blob") + '</small></li>'
            for change in changes
        )
        if not files:
            files = "<li>No changed file objects relative to baseline.</li>"
        relocation = item.get("exact_content_relocation_candidates", [])
        relocation_text = (f"; {len(relocation)} exact-content relocation candidates "
                           "(rename intent not proven)") if relocation else ""
        ledger_rows.append(
            '<details class="case"><summary><span class="case-title">' +
            _h(item["branch"]) + '</span><span class="class">' +
            _h(item["lineage"]["classification"]) + '</span><span class="count">' +
            _h(len(changes)) + ' changes</span></summary><div class="detail">' +
            '<p><b>Decision:</b> ' + _h(item["recovery_review_gate"]) + _h(relocation_text) + '</p>' +
            '<p class="digest">Tip: ' + _h(item["head"]) +
            ' | Unique commits: ' + _h(item["lineage"]["tip_commit_not_reachable_count"]) +
            '</p><ul class="files">' + files + '</ul></div></details>'
        )
    decisions_html = "".join(
        '<div class="decision"><span>' + _h(k) + '</span><b>' + _h(v) + '</b></div>'
        for k, v in sorted(decisions.items())
    )
    ancestry_html = "".join(
        '<div class="decision"><span>' + _h(k) + '</span><b>' + _h(v) + '</b></div>'
        for k, v in sorted(classes.items())
    )
    digest = receipt["sha256"]
    return ("""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="referrer" content="no-referrer">
<title>Repository Archaeologist | Verified Evidence Exhibit</title>
<style>
:root{color-scheme:dark;--ink:#eaf1f8;--muted:#9baec0;--line:#243849;--panel:#102332}
*{box-sizing:border-box}body{margin:0;background:#06121c;color:var(--ink);font:15px/1.55 system-ui,Segoe UI,sans-serif}
main{max-width:1100px;margin:auto;padding:42px 24px 80px}
.eyebrow{letter-spacing:.23em;font-size:12px;color:#66dbc8;font-weight:700}
h1{font-size:clamp(34px,5vw,64px);line-height:1.1;letter-spacing:-.05em;margin:14px 0 12px}
.lede{color:var(--muted);font-size:18px;max-width:850px}
.stats{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:14px;margin:34px 0}
.stat,.panel,.case{background:var(--panel);border:1px solid var(--line);border-radius:12px}
.stat{padding:20px}.stat span{display:block;font-size:11px;color:#8db3c5;letter-spacing:.11em}
.stat strong{display:block;font-size:38px;font-variant-numeric:tabular-nums;margin-top:4px}
.grid{display:grid;grid-template-columns:1fr 1fr;gap:15px}@media(max-width:700px){.grid{grid-template-columns:1fr}}
.panel{padding:22px}h2{font-size:20px;margin:0 0 18px}
.decision{display:flex;justify-content:space-between;gap:12px;border-bottom:1px solid var(--line);padding:10px 0}
.decision span{overflow-wrap:anywhere}.decision b{color:#66dbc8}
section{margin-top:42px}.case{margin:11px 0;overflow:hidden}summary{cursor:pointer;display:flex;align-items:center;gap:16px;padding:16px 18px}
.case-title{font-weight:700;flex:1;overflow-wrap:anywhere}.class{color:#a8c1d2;font-size:13px}.count{color:#66dbc8;font-variant-numeric:tabular-nums}
.detail{padding:0 18px 18px}.digest,small{color:var(--muted);font-size:12px;overflow-wrap:anywhere}
.files{padding:0;list-style:none}.files li{border-top:1px solid var(--line);padding:12px 0}
.files code{overflow-wrap:anywhere}.files span{display:block;color:#66dbc8}.files small{display:block}
.proof{border-left:3px solid #66dbc8;padding-left:20px}.proof code{overflow-wrap:anywhere}
footer{color:var(--muted);margin-top:52px;border-top:1px solid var(--line);padding-top:18px}
</style></head><body><main>
<div class="eyebrow">OFFLINE VERIFIABLE EXHIBIT</div>
<h1>Recover the history.<br>Preserve the evidence.</h1>
<p class="lede">Repository Archaeologist distinguishes committed branch history from file-content similarity. It recommends review; it does not automatically merge, erase, or rewrite source.</p>
<div class="stats">""" + stat_html + """</div>
<div class="grid">
<div class="panel"><h2>Recovery decisions</h2>""" + decisions_html + """</div>
<div class="panel"><h2>Commit ancestry</h2>""" + ancestry_html + """</div></div>
<section><h2>Inspect every branch</h2><p class="lede">Expand a branch to see its exact observed file changes, content hashes and conservative recovery decision.</p>""" +
"".join(ledger_rows) + """</section>
<section class="proof"><h2>Cryptographic evidence checkpoint</h2>
<p>Published evidence is verified against the live Git checkout, the recorded engine identities, reference snapshot, and the committed report/receipt hashes before this exhibit is generated.</p>
<p><b>Report SHA-256:</b> <code>""" + _h(digest) + """</code></p>
<p><b>Receipt status:</b> pre-execution context matched. Autonomous execution and protected authority are <b>not attested</b>.</p>
<p><b>Evidence baseline:</b> <code>""" + _h(report["baseline_branch"]) + """</code>
 at <code>""" + _h(report["baseline_head"]) + """</code>.</p></section>
<footer>Self-contained HTML. No network dependencies. No automated repository mutation. Identical content does not prove interchangeable history or rename intent.</footer>
</main></body></html>
""")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", required=True)
    parser.add_argument("--bundle", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    try:
        repo = repo_scope.repository_root(args.repo)
        html = render(repo, args.bundle)
        destination = Path(args.out).absolute()
        if not destination.parent.is_dir():
            raise ValueError("Output parent directory does not exist")
        write_report(repo, destination, html)
    except (ValueError, OSError) as exc:
        print(f"render_evidence_brief: {exc}", file=sys.stderr)
        raise SystemExit(2)
    print(json.dumps({"output": str(destination), "bytes": destination.stat().st_size}))


if __name__ == "__main__":
    main()
