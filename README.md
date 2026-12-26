<h1 align="center">LeanPolish</h1>
<h3 align="center">Verified Supervision for Lean Proof Compression</h3>

<p align="center">
  <a href="https://paulinebourigault.github.io/">Pauline Bourigault</a><br>
  Imperial College London<br>
  <b>ICLR 2027</b>
</p>

<p align="center">
  <a href="https://arxiv.org/abs/2609.38384"><img src="https://img.shields.io/badge/arXiv-2609.38384-b31b1b?style=for-the-badge&logo=arxiv&logoColor=white" alt="Paper on arXiv: 2609.38384"></a>
  <a href="https://huggingface.co/datasets/paulibo/lean-proof-compression"><img src="https://img.shields.io/badge/Hugging%20Face-Dataset-FFD21E?style=for-the-badge&logo=huggingface&logoColor=black" alt="Dataset on Hugging Face"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-Apache%202.0-4b5563?style=for-the-badge" alt="License: Apache 2.0"></a>
  <a href="leanpolish/lean-toolchain"><img src="https://img.shields.io/badge/Lean-v4.21.0-2f855a?style=for-the-badge" alt="Lean and Mathlib v4.21.0"></a>
  <a href="https://github.com/paulinebourigault/leanpolish/actions/workflows/smoke.yml"><img src="https://img.shields.io/github/actions/workflow/status/paulinebourigault/leanpolish/smoke.yml?branch=main&style=for-the-badge&label=CI&logo=githubactions&logoColor=white" alt="CI status: build and smoke test on the main branch"></a>
</p>

<p align="center">
  <img src="assets/overview.png" width="100%" alt="Two panels. (a) The LeanPolish pipeline: a compiling Lean file goes through five steps, tactic replacement, local fact generalization, unused-fact removal, unreachable-code cleanup, and a re-check in a fresh Lean process. Each accepted change is saved as an accepted edit and each failed attempt as a failed sibling, and the whole pass repeats until no file changes. (b) One recorded edit: the proof goal at the edit site, the original span of 20 lines of speculative tactics, the accepted replacement norm_cast, and the failed siblings rfl, ring, abel and norm_num.">
</p>

Language-model provers now write correct Lean proofs, but often far longer than they need to be.
**LeanPolish** shortens them with small edits, keeps an edit only if Lean accepts the new proof,
and records every decision it makes: the original text, the replacement, the proof state at that
point, and every alternative that failed there. The paper uses this record to ask what a model
actually learns from verified edits, and when that learning beats running the symbolic search.

**Beyond proof compression.** A verifier tells you that a training example is correct, not that
the task built from it measures what you intend. When the data comes from a search, the search also
decides what gets recorded. Three checks from the paper are worth applying to any supervision that a
search produces and a verifier filters, such as expert iteration or rejection sampling:

* **Log every candidate, not only the first success.** In first-success logs a ranker scores 100%,
  and so does a rule that ignores the goal and picks the last candidate tried. With complete
  candidate pools the shortcut disappears and a real signal remains: the trained ranker picks the
  best candidate on 70.1% of held-out states, and on 51.0% when the goal is hidden from it.
* **Evaluate beyond the teacher's choices.** Scoring a model only where the teacher found an edit
  inflates results: 40% of those sites are deletions that a marker in the prompt gives away.
* **Control for more search.** Iterated to a fixed point, the symbolic search beats every neural
  hybrid we tested on miniF2F, and a matched frozen editor in the same loop does as well as the
  trained one. Without these controls, gains from more search look like gains from training.

**In numbers.** 33,402 verified edits and 65,596 failed attempts, with complete candidate pools for
about 60,000 proof states. With one Lean check per state, the trained ranker recovers 81% of the
savings of trying every candidate (best frozen model: 64%). LeanPolish followed by AXLE shortens
proofs by 35.9% on miniF2F-99 and 28.5% on PutnamBench-19, without a GPU.

This repository contains the pipeline, an independent fresh-process verifier, the token counters,
and the scripts and final metrics for every experiment in the paper. Large artifacts
(generations, candidate pools, verdicts, file copies) and the LoRA adapters are on
[Hugging Face](https://huggingface.co/datasets/paulibo/lean-proof-compression).

<p align="center">
  <a href="#installation">Installation</a> ·
  <a href="#quickstart">Quickstart</a> ·
  <a href="#reproducing-the-paper">Reproducing the paper</a> ·
  <a href="#data-and-models">Data and models</a> ·
  <a href="#citation">Citation</a>
</p>

## Contents

```
README.md, LICENSE
assets/overview.png
leanpolish/                      Lake project and pipeline (run pipeline commands from here)
  LeanPolish.lean                optimizer: enumerate -> kernel-check -> emit edits (+ --complete-menu)
  leanpolish.py                  batch driver: workers, timeouts, fresh-process re-check, reports
  verify_pair.py                 independent verifier: splice edit, re-elaborate in a fresh process
  lean_counter.py                primary token counter (Python port of countLeanTokens)
  retokenize_appendixL.py        comment-counting Lean-aware tokenizer (count_appL)
  LinterBaseline.lean, run_linter_baseline.py      linter.unusedTactic baseline
  run_worker_pool.py, run_goedel.py, run_mathlib.py, download_goedel.py, aggregate_reports.py
  audit_training_pairs.py        audit of released training pairs (flags, clean subset)
  run_regression_smoke.py, regression_baseline*.json, fixtures/smoke/     smoke test
  lakefile.lean, lean-toolchain, lake-manifest.json, _mathlib_bootstrap.lean
  docs/                          datasheet, Croissant metadata, shard manifest
saved_records/                   saved model outputs and verifier verdicts that the scripts read to
                                 recompute the learning tables offline: sites/, sft_dpo/, ranker/,
                                 corpus_variation/
experiments/
  sft/            fine-tuning at teacher-selected sites (SFT / DPO), Table 2
  fewshot/        few-shot prompting baseline
  complete_menu/  complete-menu pools and the symbolic fixed point (fixpoint.py)
  ranker/         ranker trained on complete pools, Table 3
  hybrid/         verified symbolic + neural hybrid, Table 4
  controls/       frozen hybrid, LLM rewrite, composition and alternation controls
  frontier/       frontier-prover corpora (Seed-Prover 1.5, AxiomProver, Aristotle)
  wholeproof/     LLM whole-proof rewriter trained on the release
  self_training/  self-training on verified outputs
  axle/           comparison with AXLE's simplify_theorems on the same inputs
  metrics/        unified whole-corpus metric, file lists, recomputation scripts
```

Each `experiments/<name>/` folder has its own `README.md` (how to run, outputs, key
numbers) and a `results/` folder with the final metrics.

## Installation

Lean: install [elan](https://github.com/leanprover/elan); the toolchain is pinned to
Lean `v4.21.0` (`leanpolish/lean-toolchain`) and Mathlib `v4.21.0` (`leanpolish/lakefile.lean`).

```bash
cd leanpolish
lake exe cache get && lake build LeanPolish      # optional: lake build LinterBaseline
```

Python 3.10+. The pipeline, verifier and token counters use only the standard library.
Analysis scripts need `numpy` (`matplotlib` for figures, `scikit-learn` for the ranker
metrics, `datasets` to download Goedel-Workbook). Generation and training need one GPU and
`torch`, `transformers`, `peft`, `trl`, `vllm`.

The hybrid, controls, frontier and self-training experiments also check proposals in the
Lean REPL: build [leanprover-community/repl](https://github.com/leanprover-community/repl) at tag
`v4.21.0` (same toolchain) and set `REPL_BIN` to the binary. The AXLE comparison needs the
`axle` client package and network access (`experiments/axle/README.md`).

Smoke test (12 fixtures):

```bash
cd leanpolish
python3 run_regression_smoke.py --workers 4 --timeout 900 --tolerance-pct 5 \
    --baseline regression_baseline_ci.json
# expected: === summary: 12 pass, 0 fail, 0 error, 0 skip ===
```

On GitHub, CI builds LeanPolish and runs 11 of the 12 fixtures on every push. The largest fixture
(AxiomProver B1, 66 KB) does not finish within 45 minutes on a hosted runner, so it is run locally
(it can also exceed the 900 s timeout above on a slow machine).

## Quickstart

All commands below run from `leanpolish/`.

```bash
# 1. Compress a folder of proofs: writes *_shortened.lean, a per-file report,
#    and the accepted and failed edits (after a fresh-process re-check).
python3 leanpolish.py --batch DIR --workers 6 --threads 4 --timeout 1800

# 2. Fixed point: re-run step 1 on the shortened outputs until no file changes.
python3 ../experiments/complete_menu/fixpoint.py --help

# 3. Complete candidate pools: every site lists all 15 menu candidates with an outcome.
python3 leanpolish.py --batch DIR --workers 6 --threads 4 --timeout 1800 --complete-menu

# 4. Verify any edit independently (splice into the source, compile in a fresh process).
python3 verify_pair.py ROWS.jsonl --project-root .
```

Without `--complete-menu`, `LeanPolish.lean` and `leanpolish.py` behave exactly as the
first-success pipeline used to build the released shards.

Path mapping for the entry points named in the paper (usage appendix):

| Paper | This repository |
|---|---|
| `lake build LeanPolish`, `leanpolish.py`, `verify_pair.py` | `leanpolish/` |
| `build_sft_data.py`, `train_sft_lora.py` | `experiments/sft/` |
| `experiments/complete_menu/fixpoint.py`, `experiments/hybrid/scripts/pipeline.sh` | same paths |

Scripts locate the repository root automatically; override with `LEANPOLISH_ROOT`.
Machine-specific locations are CLI arguments or environment variables
(`LEAN_PROJECT`, `DATA_DIR`, `OUT_DIR`, ...) documented in each script header.

## Reproducing the paper

Paths are relative to the repository root; `E = experiments`. Each folder README gives the
exact commands. Scripts marked (offline) run on CPU without Lean or a GPU, from files shipped
here or from an unpacked dataset tarball named in the folder README.

| Paper | Script(s) | Output |
|---|---|---|
| Table 1 (released records) | `E/metrics/compute_metrics.py`, `make_tables.py`, `corpus/aggregate_headline.py` | `E/metrics/results/{metrics.json,tables.md,headline.json}` |
| Table 2 (teacher-selected sites) (offline) | `E/metrics/recompute_numbers.py`, `learning_table_port.py`, `reference_row.py`; pipeline in `E/sft/` | `E/sft/results/tab_sft.json`, `E/metrics/results/recompute_numbers*.json` |
| Table 2, 4-shot rows | `E/fewshot/gen_fewshot.py` -> `verify_fewshot.py` -> `compute_fewshot_metrics.py` | `E/fewshot/results/fewshot_metrics.json` |
| Table 3 (ordering leakage, ranker) | `E/ranker/run.sh` (`run_pools.py` ... `eval_metrics.py`, `bootstrap_ci.py`) | `E/ranker/results/{metrics_heldout_official.json,tables_heldout_official.md,bootstrap_ci.json}` |
| Complete-pool statistics (§3) | `leanpolish.py --complete-menu`; `E/complete_menu/analyze_complete_menu.py`, `final_metrics.py` | `E/complete_menu/results/{final_metrics.json,final_tables.md}` |
| Table 4, symbolic fixed point | `E/complete_menu/fixpoint.py`, `fp_compile.py`, `fp_metrics.py` | `E/complete_menu/results/{fixedpoint_metrics.json,fixedpoint_table.md}` |
| Table 4, hybrid and editor-alone rows | `E/hybrid/scripts/pipeline.sh`, `analyze.py`, `unified_hybrid.py` | `E/hybrid/results/{metrics.json,unified_hybrid.json,final_table.md}` |
| Table 4, controls (frozen hybrid, LLM rewrite, composition, alternation, clean rerun) | `E/controls/scripts/*.sh`, `analyze_controls.py`, `make_tables.py` | `E/controls/results/{metrics.json,tables.md,minif2f_99.md}` |
| §5 whole-proof rewriter | `E/wholeproof/scripts/run.sh`, `analyze.py`, `make_table.py` | `E/wholeproof/results/{metrics.json,table.md}` |
| Whole-proof replication: seeds, further problems, second base model, sample budgets (offline) | `E/wholeproof/scripts/replication.py` | `E/wholeproof/results/replication.json` |
| Ranker in a search with a budget of Lean checks (offline) | `E/ranker/budgeted_search.py` | `E/ranker/results/budgeted_search.json` |
| Table 17, matched alternating control (offline) | `E/controls/scripts/alternation_control.py` | `E/controls/results/alternation_control.json` |
| Table 20, alternation at a stated budget (offline) | `E/controls/scripts/alternation_by_round.py` | `E/controls/results/alternation_by_round.json` |
| Tables 18-19 (cost per run); release-run timing (App. I) | counts collected from the run logs (REPL screens, compose reports, LeanPolish round logs, generation jobs; `replication/timing/` in the dataset tarball) | `E/controls/results/{costs.json,release_timing.json}` |
| Comparison with AXLE (table offline) | `E/axle/run_axle.py`, `rebuild_verify.py`, `compare.py`, `audit.py` | `E/axle/results/{table.json,audit.json}` |
| §5 self-training | `E/self_training/scripts/run_self_training.sh`, `scripts/eval_metrics.py` | `E/self_training/results/metrics_main.json` |
| Seed robustness (§4) | `E/hybrid/scripts/seeds_eval.py`, `make_seeds_md.py` | `E/hybrid/results/{seeds/,seeds.md}` |
| Frontier-prover appendix | `E/frontier/scripts/pipeline.sh`, `aggregate.py`, `make_tables.py`; `E/metrics/frontier_port.py` | `E/frontier/results/{metrics.json,tables.md}` |
| Table 5 (linter baseline) | `leanpolish/run_linter_baseline.py`, `E/metrics/corpus/linter_aggregate.py` | `E/metrics/results/linter_baseline.{json,md}` |
| Table 7 (local fact generalization) | `E/metrics/corpus/g3_sample.py` | `E/metrics/results/g3_sample.json` |
| Table 9 (phase ablation) | `leanpolish.py --skip-phase1 / --skip-l2 / --skip-dead-code / --skip-cleanup / --no-quality-gate / --no-g3` | per-file reports (`aggregate_reports.py`) |
| Leakage audit | `E/metrics/corpus/dedup_leakage.py`, `E/ranker/leakage_check.py` | `E/metrics/results/dedup_leakage.json`, `E/ranker/results/leakage_goal_overlap.json` |
| Corpus statistics | `E/metrics/corpus/corpus_stats.py` | `E/metrics/results/corpus_stats.{json,md}` |

Paper numbers use the comment-skipping Lean-aware counter (`leanpolish/lean_counter.py`,
a port of `countLeanTokens` in `LeanPolish.lean`); `retokenize_appendixL.py` is the
comment-counting variant reported alongside it. A generated candidate counts as a success
only with a `pass` verdict from the fresh-process verifier and a strictly shorter result.

## Data and models

* Dataset: <https://huggingface.co/datasets/paulibo/lean-proof-compression>
  (accepted edits, failed siblings, complete pools; `shards/MANIFEST.json` gives hashes).
  One config per proof source (`mathlib`, `goedel`, `minif2f`, `putnam_bench`, `putnam_verified`,
  `putnam2025_per_file`, `putnam2025_pool`), each with a `training` split (accepted edits) and a
  `rejected` split (failed attempts):

  ```python
  from datasets import load_dataset
  edits = load_dataset("paulibo/lean-proof-compression", "goedel", split="training")
  print(edits[0]["original"], "->", edits[0]["replacement"])
  ```
* `experiments/` on the dataset page holds one tarball per experiment with the bulk
  artifacts not included here: `beyond_teacher`, `hybrid_controls`, `frontier_hybrid`,
  `complete_menu_pools`, `complete_menu_runs`, `complete_menu_fixedpoint`,
  `complete_pools_ranker`, `fewshot`, `self_improve`, `wholeproof`, `replication`.
* `adapters/` on the dataset page holds the LoRA adapters of the editors (`deepseek`, `qwen`), the
  rankers (`ranker`, `ranker_no_goal`) and the whole-proof rewriter (`wholeproof_deepseek`).

## License

Code in this repository is released under the Apache License 2.0 (`LICENSE`).
Input proofs keep their upstream licenses (Mathlib: Apache-2.0; see
`leanpolish/docs/datasheet.md` and the dataset card for each source).
Seed-Prover 1.5 proofs and their derivatives are Apache-2.0; the upstream license is
reproduced in `experiments/frontier/licenses/`, and `experiments/frontier/PROVENANCE.md`
states which released files are modified.
Aristotle (IMO 2025) proof files, their auxiliary `HarmonicLean` modules, and whole-file
derivatives are not redistributed, because the upstream repository carries no license;
`experiments/frontier/PROVENANCE.md` gives the upstream commit and hashes to rebuild them.

## Citation

```bibtex
@inproceedings{bourigault2027leanpolish,
  title     = {LeanPolish: Verified Supervision for Lean Proof Compression},
  author    = {Bourigault, Pauline},
  booktitle = {International Conference on Learning Representations (ICLR)},
  year      = {2027},
  url       = {https://arxiv.org/abs/2609.38384}
}
```
