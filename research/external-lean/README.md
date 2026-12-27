# Upstream Lean replays

Each receipt covers one named declaration in an unchanged upstream file. The core batch uses the Lean 4.37.1 release matching the source revision. The book Ramsey project specifies Lean 4.35.0 upstream. The replay checks its unchanged source with Lean 4.37.1.

Use the official Lean 4.37.1 distribution on macOS, with its bundled Init libraries. Point the scripts at the binary directly.

```sh
python3 -B scripts/external_lean.py --lean /absolute/path/to/bin/lean
python3 -B scripts/external_lean_book.py --lean /absolute/path/to/bin/lean
python3 -B scripts/external_lean_star_battle.py --lean /absolute/path/to/bin/lean
python3 -B scripts/external_lean_logic.py --lean /absolute/path/to/bin/lean
python3 -B scripts/external_lean_tlca.py --lean /absolute/path/to/bin/lean
python3 -B -m unittest tests.test_external_lean tests.test_external_lean_logic tests.test_external_lean_tlca tests.test_proof_discovery
```

Each script accepts only reviewed, pinned source bytes. It checks the toolchain version and build commit, compiles the original modules in a fresh private directory, and imports the resulting modules in a separate process to check each declaration’s stated type and all transitive axioms. The macOS sandbox denies networking and subprocess creation during compilation. A changed source, missing declaration, unexpected assumption, timeout or unexpected diagnostic fails the run.

The default commands compare the current results to the stored evidence, allowing the check timestamp and platform string to vary. Use `--write` only to regenerate the evidence for a fresh successful run. A catalogue build validates receipts without running Lean.

## Sources

- [TLCA 1 project contributors](https://github.com/mhenglein/TLCA-1-confluence-strong-reduction/tree/ebd62a6edb8da06f77fca7965009b573c023a4f1) distribute their formalization under the [MIT license](tlca-strong/LICENSE). The [batch report](tlca-strong/REPLAY.md) distinguishes confluence of strong reduction from a counterexample for a different auxiliary relation. The [19-module manifest](tlca-strong/manifest.json) covers the combined dependencies of four theorems. The upstream pin is Lean 4.33.1. The replay uses 4.37.1 on unchanged sources and records the observed deprecation warnings.

- James Beck’s [intuitionistic sequent calculus](https://github.com/unpingable/lean/tree/0306ca4d96254ed9a30edaf4b07b77775a0a55d0/LeanProofs/ProofTheory/MembershipG3) uses Apache 2.0. The two modules in `g3-logic/` target Lean 4.29.0 upstream. The Lean 4.37.1 replay checks cut admissibility, consistency, the disjunction property for closed proofs and derivability equivalence between the membership and textbook calculi. The replay also checks two theorems on proof size under changes of context and permutation, plus four proof-producing definitions for identity, explosion, disjunction inversion and contraction. These definitions construct derivations and are labeled as proof transformers. Each receipt states the type and transitive axioms observed under Lean 4.37.1. The upstream toolchain may report different dependencies.

- Naoya Yamashita’s [Pekopuzzle project](https://github.com/conao3/lean-pekopuzzle/tree/6b774b3ba466d78ded674434e1223b6b1933f918) is licensed under Apache 2.0. The five-module source archive and manifest are in `star-battle/`. The replay uses Lean 4.37.1 against the unchanged project sources targeting 4.35.0. It checks deduction soundness, uniqueness when the solver returns a candidate, contradiction and a four-by-four counterexample. The uniqueness theorem applies only when the solver returns a solution. The `--write` option for this replay writes the separate batch in `star-battle/verified.json` and updates its source and receipt files.

- Lean 4 core commit [6be762c](https://github.com/leanprover/lean4/tree/6be762c4573d467cf3159beda61a8e74cc269a36), distributed under Apache 2.0. The original authors and copyright notices are in each file.
- Deep Bhattacharjee’s [book Ramsey project](https://github.com/anaxia-research/Breakthrough-problems-2/tree/463b65c26bb5c91ba341e7ff4ae1711001d0a556) is MIT licensed. The reviewed source archive contains 41 modules and the upstream license. Each key in its manifest is a path under the upstream `lean/` directory. The checked statements specify both the smallest order and the existence of a graph at the preceding order that avoids both books. The project credits Chung, Du and Wesley for the earlier 267 result. The replay checks the theorems' mathematical content and reports no priority determination.

The three allowed standard axioms are `propext`, `Classical.choice` and `Quot.sound`. Each receipt lists the actual assumptions. A receipt establishes the checked declaration and dependency scope. It carries no editorial review or endorsement.
