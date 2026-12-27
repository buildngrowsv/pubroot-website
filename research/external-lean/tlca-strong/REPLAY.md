# Four theorems on strong reduction in SKI combinatory logic

The [TLCA 1 project contributors](https://github.com/mhenglein/TLCA-1-confluence-strong-reduction/blob/ebd62a6edb8da06f77fca7965009b573c023a4f1/CITATION.cff) formalized arguments by Pierluigi Minari and René David. The project distinguishes its reconstruction of David’s argument from the published article. Attribution follows the project’s citation file. The [MIT license](LICENSE) credits Marcus Henglein.

## What the four checks establish

When a term can be rewritten in two ways, can both results be rewritten further to reach the same term? The answer depends on the rules. Here a path may use any finite number of steps, including zero.

| Declaration and receipt | Scope | Axioms observed in Lean 4.37.1 |
| --- | --- | --- |
| [Strong.Minari.confluence](../receipts/tlca-strong-confluence.json) | For the project’s strong reduction on open, untyped SKI terms, every such pair of paths can meet. This formalization follows Minari’s argument. It does not assert termination. | propext, Classical.choice, Quot.sound |
| [Strong.David.Peak.not_confluent](../receipts/tlca-strong-auxiliary-counterexample.json) | The project gives a fork whose endpoints cannot meet using the auxiliary rules with eta enabled and reduction allowed in either side of an application. This concerns the specific relation `Aux true`. | None |
| [Strong.David.repaired_transfer](../receipts/tlca-strong-repaired-transfer.json) | Whenever a finite sequence of forward or backward auxiliary steps connects two terms, a common target exists. Both original terms reach it by strong reduction, and the marked versions of both terms reach it by auxiliary reduction. | propext, Classical.choice, Quot.sound |
| [Strong.agreement](../receipts/tlca-strong-agreement.json) | Minari’s analytic derivability and the project’s reconstruction of David’s joining criterion on marked terms certify exactly the same pairs of original terms. | propext, Classical.choice, Quot.sound |

These results concern the [definitions in the pinned project](https://github.com/mhenglein/TLCA-1-confluence-strong-reduction/blob/ebd62a6edb8da06f77fca7965009b573c023a4f1/Strong/Core.lean). None resolves the beta-only question. The checks establish no priority or journal acceptance.

## Reproduction

The [upstream revision](https://github.com/mhenglein/TLCA-1-confluence-strong-reduction/tree/ebd62a6edb8da06f77fca7965009b573c023a4f1) specifies Lean 4.33.1. Its README reports only `propext` and `Quot.sound` for the confluence proofs. The 4.37.1 replay of Minari’s theorem also reports `Classical.choice`. We did not rerun 4.33.1 or determine the cause of this difference.

The [archive](source.zip) contains the union of the four import trees, 19 unchanged project modules and the license. The [manifest](manifest.json) pins each module. Lean’s bundled Init comes from build `6be762c4573d467cf3159beda61a8e74cc269a36`. There are no project package dependencies outside this set. The replay produced ten deprecation warnings for older names in four files. The receipts retain those diagnostics. The sources were left intact.

Run from the repository root on macOS with the official Lean binary. The verifier compiles the archive in a private sandbox without network or child processes and compares each theorem’s kind, statement and transitive assumptions.

```sh
python3 -B scripts/external_lean_tlca.py --lean /absolute/path/to/bin/lean
python3 -B scripts/research_directory.py --check
python3 -B -m unittest tests.test_external_lean_tlca tests.test_proof_discovery
```

For local MCP discovery, call `search_external_research` with `proof_scope="external_checked"` and the exact `declaration` from the table. Pass the resulting slug to `get_research_evidence`. The counterexample also matches `axiom="none"`.

## Local acceptance against 3b07433

The local batch adds four named theorems to 23 earlier external declarations. All 1,037 earlier research records matched their baseline values. The rebuilt directory has 1,041 entries, including the original 1,000 journal briefs. The separate 254-paper journal index and selection file were unchanged. The revision date on each new entry refers to the software snapshot.

- A separate sandbox compilation imported `Strong.Comparison` and used the four declarations to prove explicitly restated Lean propositions. All four applications typechecked. The four axiom reports agreed with the receipts.
- The offline gate, all sitemap paths and all 71 proof assets passed local checks. The generated index SHA-256 was `e4eba3da60c7508d673b61908c156eb25ccac9f8dd1e364991b0fe8e7522f4b2`.
- A local browser test checked all four cards, detail pages, structured author metadata and declaration searches at 320, 390 and 1440 pixels.
- With local fixtures, Python and Worker MCP tests confirmed all four exact-name searches, axiom filters and receipts. Changing the receipt’s declaration type caused both clients to reject it.

These checks used a local build. They provide no evidence of deployment or live availability.
