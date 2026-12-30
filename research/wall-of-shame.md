# Maintaining the Wall of Shame

The [wall](https://pubroot.com/wall-of-shame/) covers specific fraud allegations and findings involving individual papers. The six filters cover peer-review fraud (compromised peer review, subverted editorial oversight and stolen review material), fabrication or falsification, manipulation of data, images or results, plagiarism, forged authorship or affiliations, and paper mill involvement. Never infer culpability or intent from a paper’s presence here.

## Eligibility

The importer matches an explicit list of [Retraction Watch reasons](https://retractionwatch.com/retraction-watch-database-user-guide/retraction-watch-database-user-guide-appendix-b-reasons/) in `scripts/wall_notices.py`. Retraction Watch may identify suspected paper mills from its own criteria. Present these classifications as reports. They are not necessarily the publisher’s wording or an official finding.

A retraction, journal warning, generic investigation, routine peer-review concern, unreliable result, duplication, ethics issue, failed replication, counterexample or AI match alone is insufficient. Additional context can only be shown on a paper that already qualifies. Hold records also coded as errors or with limited notices for individual review. Exclude reinstatements, lifted concerns, superseded actions and known clearances. The importer resolves histories by original DOI before filtering. It requires separate paper and notice DOIs, eligible paper types and known dates.

## Editorial cases

Review [reader suggestions and corrections](https://github.com/buildngrowsv/pubroot-website/issues?q=is%3Aissue+%22Research+integrity%22+in%3Atitle). Run `python3 scripts/wall_candidates.py` for possible leads from Retraction Watch. Its keyword matches are unreviewed and never appear automatically.

1. Read the public report, original paper, evidence, responses and subsequent actions. Identify the specific allegation or finding and its source. Check the paper and notice identifiers separately. When AI tools figure in the case—either in detection or in the conduct itself—describe the tool’s actual role.
2. Add or update the case in `_site_theme/data/wall.json`. Keep the slug stable. Set the category and status. Use `Reported` for an allegation. Reserve `Board finding` for a documented decision. Include any dispute, the scope of the finding and cleared parties. Keep private communications and unreviewed leads out of the theme.
3. Check editorial entries again on each refresh. Remove cases if the evidence is withdrawn or the allegation is cleared. Rebuild the feeds after changing case files so the counts and overlaps stay accurate.

## Writing the allegation first

The headline describes the conduct. Keep the title, journal and date in the citation. Explain which evidence raised the issue, what it meant for the study and how the authors responded. Attribute claims to the source and avoid inferring intent.

- For a paper-specific summary, add the normalized original DOI to `research/wall-details.json` with the notice DOI, headline, explanation and any response or additional evidence URL. Mark objections explicitly. Check the linked notice and reporting. The importer stops if the notice changes or the paper no longer qualifies.
- The remaining records use `scripts/wall_summaries.py` to explain the Retraction Watch classifications. Keep batch findings separate from individual allegations. The feed distinguishes `basis=case` from `basis=record`. The detailed filter also includes editorial case files.
- To refresh figure pointers, run `python3 scripts/wall_figures.py "$work/figures.json"` after generating the new feeds. Review the changes against `research/wall-figures.json`, update that file and rebuild. This optional step queries [Europe PMC](https://europepmc.org/RestfulWebService) by notice DOI. It extracts a figure number and, when available, a nearby method name from indexed abstracts. A cited figure can belong to a comparison article. The pointer never determines eligibility or identifies a figure as falsified.
- Only a single PubPeer discussion URL in a supported Retraction Watch note becomes a link. Comments are leads. They do not qualify a paper.

## Refreshing the archive

The [Retraction Watch Database via Crossref](https://www.crossref.org/documentation/retrieve-metadata/retraction-watch/) is imported as a snapshot. The December 29, 2026 revision is `c29e8d8790038536954bad885ab7a6227262c24c`. From the repository root run

```sh
work=$(mktemp -d)
git clone --depth 1 https://gitlab.com/crossref/retraction-watch-data.git "$work/rw"
python3 scripts/wall_notices.py "$work/rw"
python3 scripts/wall_notices.py "$work/rw" --check
python3 -m unittest tests.test_wall
hugo --source _site_theme --destination "$work/public" --minify --ignoreCache
```

Review additions, removals, objections and overlaps. Check the [index](https://pubroot.com/wall-of-shame/index.json), each offense filter, DOI search, pagination and source links. A case may appear under several offenses, but counts once across the site. Editorial cards appear first. Journal records show notice dates and can link to reporting on a group of papers. Commit both filtered feeds and metadata together. There is no automatic refresh.
