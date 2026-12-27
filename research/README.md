# Research directory

Run from the repository root with Python 3.9 or newer.

- `python3 scripts/research_directory.py --crawl` checks the configured public GitHub repositories and arXiv citations. It builds the local directory and updates the snapshot.
- `python3 scripts/research_directory.py` rebuilds from the saved snapshot without network access.
- `python3 -m unittest tests.test_research_directory` checks the discovery and build paths.
- `python3 scripts/research_directory_gate.py --report /tmp/pubroot-directory-report.json` checks the generated directory offline.
- `python3 -m unittest tests.test_research_directory_gate` checks duplicate handling, metadata drift, retraction flags and the editorial minimum.

## Journal references

The journal importer reads ten bounded OpenAlex pages for Algebraic Combinatorics, Combinatorial Theory and Comptes Rendus. Mathématique. Run `python3 scripts/research_directory_journals.py --crawl` to refresh the local snapshot. The importer accepts English articles with published-version CC BY metadata, named authors, a DOI, a date and an eligible mathematics subject. It stores bibliographic data and abstract hashes. It does not store full abstracts.

Pubroot AI wrote the research briefs. Each brief is keyed by DOI in `journal-notes.json`, `editorial.json` or `editorial/*.json`. Duplicate briefs for one DOI stop the build. The lookup helper reads the source in memory and checks its saved digest. For example, `python3 scripts/research_directory_lookup.py 10.5070/c61055360` looks up the quadrant walks article. Never place a review cache inside the repository.

The gate checks the index against the source metadata and the independent source pins in `journal-provenance.json`. After refreshing sources, rerun the gate with `--pin` to check eligibility and retraction flags against the original sources. The pin also checks the source authors, date, journal, DOI, article type, published version, license and abstract digest. Check for changed source material before retaining any existing summary. Running the gate without `--pin` requires no network access.

The ordered DOI list in `first-1000.json` fixes the approved selection. The five brief collections contain exactly those 1,000 DOI keys. The original authors and dates refer to the external publications. Pubroot’s journal review process did not assess these articles. The directory lists proof checks separately, with their scope and receipts.

OpenAlex metadata is CC0. The original articles use CC BY terms. The journal policies for [Algebraic Combinatorics](https://alco.centre-mersenne.org/page/journal-policy_en/) and [Comptes Rendus](https://comptes-rendus.academie-sciences.fr/page/propriete-intellectuelle/) specify CC BY 4.0. Combinatorial Theory uses CC BY, and the directory leaves the version unspecified. Original papers are linked by DOI. The [author’s publication list](https://mathweb.ucsd.edu/~mol008/) supplies the full author name for DOI 10.5070/c65265409.

The crawler checks robots.txt and uses serial, anonymous requests. It follows no redirects and stops on errors, rate limits, incomplete listings or changes to the bytes of existing evidence. It fetches at most 48 responses of up to 4 MiB each. It reads public files as data without running external code.

## Discovery and updates

`sources.json` lists the approved repositories, discovery folders and entries. The crawler records additional Lean files and subject-matched manuscript titles under `candidates` in `snapshot.json`. Those candidates stay outside the public directory.

To include a candidate, inspect the original paper and proof at the recorded revision. Confirm authorship, scope and the exact declaration. Write a short original summary and add the entry to the corresponding source in `sources.json`. A `report` must identify a claim by the source and appear in the cited evidence. Run the crawler and inspect the resulting changes.

When evidence changes, compare the pinned and proposed revisions. Update the entry after checking the new material, remove its old record from the local snapshot and rerun the crawler. Unchanged evidence retains its discovery date. The snapshot contains paths and hashes, with no copies of external manuscripts or Lean code.

## What the directory shows

`source_reported` identifies an upstream claim. `not_checked` indicates that Pubroot has no recorded check of the source's claim. Primary `pubroot_checked` entries include the natural sums demonstration and named declarations replayed from pinned external sources. See [the external verification runbook](external-lean/README.md) for isolation, license and reproduction details. The build checks local proofs against their receipts and exact declarations and axiom lists. Running the build does not rerun Lean.

Use `related_checks` on an external entry to link a separate Pubroot proof. Each check names a reviewed file in `research/lean`, its receipt in `research/receipts`, the qualified declaration and the exact scope. The hypercube record links a five-vertex coloring for the two-dimensional cube. The original preprint keeps its own status. The build copies the proof and receipt into the public assets only after validating the source digest, declaration, Lean version and absence of axioms.

The generated Hugo data and public JSON share the same records. Each record has a matching Hugo page. The separate directory requires no paper submission and carries no Pubroot peer review score.

## Journal coverage

Run `python3 scripts/research_directory_gate.py` after building to verify source identities, title and author credit, release dates, licenses, retraction flags from the snapshot and summary coverage. Review the similar-title list separately. This is a local data quality check. It cannot establish proof correctness or peer review. Rerun against refreshed source metadata before release.

The public site, related reading links, JSON index and MCP package use only the selected briefs and the separately sourced non-journal records. Unselected records stay in the bibliographic snapshot for internal checks. Run `python3 scripts/research_directory.py --check` to confirm all generated files match the selection. Use `--internal-output` with a separate directory outside the repository to generate a private view of all available records. The reading links use matching phrases in the title and summary, limited to three per article. They represent topical suggestions only. Cite original exports the source metadata to BibTeX and RIS.

## Conference proceedings

Run `python3 scripts/research_directory_supplement.py --discover` to list candidate papers from [SoCG 2025](https://drops.dagstuhl.de/entities/volume/LIPIcs-volume-332). Discovery publishes nothing. The separate files under `research/supplement/` contain reviewed metadata, abstract digests and original AI briefs keyed to the publisher’s DOI. Only the selected published versions are eligible. The builder rejects duplicate titles or DOIs across the directory and Pubroot papers.

Before release, run `python3 scripts/research_directory_supplement.py --check` to compare the approved selection with Dagstuhl and OpenAlex, including license, version, withdrawal notices and retraction flags. Stop for editorial review on drift. Then rebuild the directory and run the offline gate. Conference records are independent of the journal selection. They have no Pubroot review or proof check.

## Finding proof evidence

Browse [checked declarations](https://pubroot.com/proofs/) or call `search_external_research` with `proof_scope="external_checked"`. Use `declaration="LeanProofs.ProofTheory.MembershipG3.consistency"` for an exact name. Use `axiom="none"` for declarations reporting no axioms or a case-sensitive name such as `Classical.choice` to match a transitive dependency. These filters apply to checked primary declarations. A related check cannot certify its parent record. Pass the returned slug to `get_research_evidence` for the statement, pinned source and replay receipt.
