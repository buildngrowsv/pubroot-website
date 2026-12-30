# Maintaining the Wall of Shame

The [wall](https://pubroot.com/wall-of-shame/) lists papers and specific findings. A paper can be retracted for an honest error. A journal concern or an AI match alone establishes no misconduct. Avoid attributing intent or classifying an individual based on these records.

## Editorial cases

Review [reader suggestions and corrections](https://github.com/buildngrowsv/pubroot-website/issues?q=is%3Aissue+%22Research+integrity%22+in%3Atitle). Run `python3 scripts/wall_candidates.py` for additional leads from Retraction Watch’s recent RSS items and annotated Blacklight records. This command prints unreviewed links. Its keyword matches can be irrelevant and annotations can clear a concern. It makes no edits.

1. Read the public story, original version, source evidence and any response or subsequent action. Verify the article and notice identifiers separately. Record who identified the issue and what role the AI played.
2. Add a record to `_site_theme/data/wall.json` in display order or update the existing one. Keep the slug stable. Give the claim, result, limitations and current status. Reserve the falsification category for a documented formal finding. For a disputed case include the response. For a preprint identify the exact version and check revisions.
3. Refresh the feeds after adding a DOI to keep the unique count and flag exclusions current. Hugo builds the case pages, collection and [JSON index](https://pubroot.com/wall-of-shame/index.json) from the same data. Never place leads or private communications in the theme.

## Refreshing public sources

The public data comes from the [Retraction Watch Database via Crossref](https://www.crossref.org/documentation/retrieve-metadata/retraction-watch/) and [Blacklight Science’s December 2026 report](https://blacklight.science/posts/papers-report-rng-data/). The initial Crossref revision is `c29e8d8790038536954bad885ab7a6227262c24c`. The metadata in `_site_theme/data/wall_notices.json` records the snapshot date, input hashes, feed links, topic labels and overlaps with the case files.

Use a fresh directory outside the repository. For example, from the repository root run

```sh
work=$(mktemp -d)
git clone --depth 1 https://gitlab.com/crossref/retraction-watch-data.git "$work/rw"
report=https://blacklight.science/posts/papers-report-rng-data
curl -fsSL "$report/" -o "$work/black.html"
curl -fsSL "$report/data/seeded_in_paper.csv" -o "$work/black.csv"
python3 scripts/wall_notices.py "$work/rw" "$work"
python3 scripts/wall_notices.py "$work/rw" "$work" --check
python3 -m unittest tests.test_wall
hugo --source _site_theme --destination ../public --minify --ignoreCache
```

Review the diff, including additions, removals, source objections and overlaps. Check the counts and use the browser to exercise each collection, DOI search, topic filtering, pagination and notice links. Commit the feeds and metadata together. This is a snapshot refresh. The live site does not query or republish external sources automatically.

The importer resolves histories by normalized original DOI before filtering, rejects reinstatements, lifted concerns and superseded events, and requires distinct original and notice DOIs. It covers selected paper types and mapped reasons. It omits unknown dates, replacements, temporary removals and cases without enough information. Dates are notice dates. The short issue summaries group the source's reason codes. The reporting link, when present, can cover a set of papers.

The AI flags are a separate index of reported numerical matches, with links to individual analyses. The importer omits papers with annotations, missing calculations, existing case files or records in the Retraction Watch snapshot. Figure and table references identify places discussed in the analysis. They are not independent findings. Check the [public index](https://pubroot.com/wall-of-shame/index.json) for the feed URLs. A subsequent publisher decision takes priority over an older screening result.
