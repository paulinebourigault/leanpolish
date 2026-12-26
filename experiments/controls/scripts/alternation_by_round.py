#!/usr/bin/env python3
"""Alternation at a stated budget (paper Table 20 and the comparisons in App. F.3).

For each chain of the matched alternating control (frozen or trained editor, three sampling seeds),
reports the whole-corpus token reduction after every round, with the cumulative REPL checks, file
compilations, LeanPolish log rows and GPU-seconds spent so far. A round is one editor pass followed
by one LeanPolish pass. Costs exclude the release LeanPolish run that produced the inputs, as in
Table 18. Differences between the editors at a similar budget come with a 95% paired file bootstrap
(100,000 resamples) on per-file token counts averaged over the seeds.

Inputs: the unpacked replication tarball (saved output files after every step, REPL screens,
compose reports, LeanPolish round logs) and `results/alternation_gpu_jobs.jsonl` (start and end
time of every editor generation job, one H100 80GB). No GPU and no Lean are needed.

Usage: REPLICATION_DATA=<unpacked experiments/replication.tar.gz> python3 alternation_by_round.py
"""
import argparse, collections, json, os, sys
from pathlib import Path
import numpy as np

ROOT = Path(os.environ.get('LEANPOLISH_ROOT', Path(__file__).resolve().parents[3]))
sys.path.insert(0, str(ROOT / 'leanpolish'))
from lean_counter import count_lean_tokens  # noqa: E402

SEEDS = (42, 1, 2)
# Steps of each chain: rK = editor pass of round K (r0 is the first hybrid round), rKlp = the LeanPolish pass after it.
SCHEDULE = {'putnam_verified': ['r0', 'r1lp', 'r1', 'r2lp', 'r2', 'r3lp'],
            'putnam2025': ['r0', 'r1lp', 'r1', 'r2lp']}
LABEL = {'putnam_verified': 'PutnamBench-19', 'putnam2025': 'AxiomProver-12'}
# Comparisons reported in App. F.3: (corpus, frozen step, trained step, label).
COMPARISONS = [
    ('putnam_verified', 'r2lp', 'r3lp', 'PutnamBench-19, about 2,000 REPL checks: trained round 3 minus frozen round 2'),
    ('putnam_verified', 'r1lp', 'r2lp', 'PutnamBench-19, about 130 GPU-s: trained round 2 minus frozen round 1'),
    ('putnam_verified', 'r1lp', 'r1lp', 'PutnamBench-19, round 1: trained minus frozen'),
    ('putnam_verified', 'r2lp', 'r2lp', 'PutnamBench-19, round 2: trained minus frozen'),
    ('putnam2025', 'r1lp', 'r2lp', 'AxiomProver-12: trained round 2 minus frozen round 1'),
    ('putnam2025', 'r1lp', 'r1lp', 'AxiomProver-12, round 1: trained minus frozen'),
]


def jsonl(path):
    with open(path) as f:
        return [json.loads(l) for l in f if l.strip()]


def main():
    ap = argparse.ArgumentParser()
    here = Path(__file__).resolve().parents[1]
    ap.add_argument('--data', type=Path, default=os.environ.get('REPLICATION_DATA'))
    ap.add_argument('--jobs', type=Path, default=here / 'results' / 'alternation_gpu_jobs.jsonl')
    ap.add_argument('--out', type=Path, default=here / 'results' / 'alternation_by_round.json')
    a = ap.parse_args()
    if not a.data:
        sys.exit('set REPLICATION_DATA or pass --data (unpacked experiments/replication.tar.gz)')
    data = Path(a.data) / 'replication' if (Path(a.data) / 'replication').is_dir() else Path(a.data)
    alt = data / 'alternation'
    gpu_s = {r['job']: r['end'] - r['start'] for r in jsonl(a.jobs)}
    pb19 = [Path(l.strip()).stem for l in open(ROOT / 'experiments/metrics/file_lists/putnam_verified.txt') if l.strip()]

    out, per_file, orig_tokens = {}, {}, {}
    for corpus, schedule in SCHEDULE.items():
        names = pb19 if corpus == 'putnam_verified' else sorted(p.stem for p in (data / 'inputs' / corpus).glob('*.lean'))
        orig = {n: count_lean_tokens((data / 'inputs' / corpus / f'{n}.lean').read_text()) for n in names}
        total = sum(orig.values())
        orig_tokens[corpus] = np.array([orig[n] for n in names], float)
        for editor in ('frozen', 'trained'):
            steps = collections.defaultdict(list)
            for seed in SEEDS:
                chain = f'alt_{editor}_s{seed}_{corpus}'
                cost = collections.Counter()
                prev = orig
                for step in schedule:
                    k = int(step[1])
                    if step.endswith('lp'):
                        for x in jsonl(alt / 'leanpolish_rounds' / f'lp_{chain}_r{k}.jsonl'):
                            if Path(x['name']).stem in names:
                                cost['lp_log_rows'] += x.get('lp_candidate_checks', 0)
                                cost['file_compiles'] += 1
                    else:
                        cost['repl_checks'] += len(jsonl(alt / 'screen' / f'{chain}_r{k}.jsonl'))
                        cost['file_compiles'] += sum(x.get('compiles', 0) for x in jsonl(alt / 'compose' / f'{chain}_r{k}.jsonl'))
                        cost['gpu_s'] += gpu_s[f'{chain}_gen_r{k}']
                    folder = alt / 'files' / corpus / f'alt_{editor}_s{seed}_{step}'
                    # A file missing from a step's folder is unchanged by that step.
                    cur = {n: count_lean_tokens((folder / f'{n}.lean').read_text()) if (folder / f'{n}.lean').exists() else prev[n]
                           for n in names}
                    prev = cur
                    steps[step].append((100 * (total - sum(cur.values())) / total, dict(cost)))
                    per_file.setdefault((corpus, editor, step), []).append([cur[n] for n in names])
            rows = {}
            for step, v in steps.items():
                if not step.endswith('lp'):
                    continue
                rows[f'after round {int(step[1])}'] = {
                    'reduction_pct': round(float(np.mean([t[0] for t in v])), 2),
                    'reduction_pct_per_seed': [round(t[0], 2) for t in v],
                    **{c: round(float(np.mean([t[1].get(c, 0) for t in v])), 1)
                       for c in ('repl_checks', 'gpu_s', 'file_compiles', 'lp_log_rows')}}
            out.setdefault(LABEL[corpus], {})[f'{editor} editor'] = rows

    rng = np.random.default_rng(0)
    diffs = {}
    for corpus, f_step, t_step, label in COMPARISONS:
        ov = orig_tokens[corpus]
        x = np.mean(per_file[(corpus, 'frozen', f_step)], axis=0)
        y = np.mean(per_file[(corpus, 'trained', t_step)], axis=0)
        idx = np.random.default_rng(0).integers(0, len(ov), (100_000, len(ov)))
        boot = 100 * (x[idx].sum(1) - y[idx].sum(1)) / ov[idx].sum(1)
        diffs[label] = {'difference_pp': round(float(100 * (x.sum() - y.sum()) / ov.sum()), 2),
                        'ci95': [round(float(z), 2) for z in np.percentile(boot, [2.5, 97.5])]}
    out['trained_minus_frozen'] = diffs
    out['note'] = ('Mean of three sampling seeds. A round is one editor pass followed by one LeanPolish pass; '
                   'costs are cumulative and exclude the release LeanPolish run that produced the inputs. '
                   'Differences: 95% paired file bootstrap, 100,000 resamples.')
    a.out.write_text(json.dumps(out, indent=1) + '\n')
    for corpus, eds in out.items():
        if corpus in ('trained_minus_frozen', 'note'):
            continue
        for ed, rows in eds.items():
            print(corpus, ed, ' | '.join(f"{k}: {r['reduction_pct']:.2f} ({r['repl_checks']:,.0f}; {r['gpu_s']:,.0f})" for k, r in rows.items()))
    for k, v in diffs.items():
        print(f"{k}: {v['difference_pp']:+.2f} [{v['ci95'][0]:+.2f}, {v['ci95'][1]:+.2f}]")
    print('wrote', a.out)


if __name__ == '__main__':
    main()
