"""Build all figures of the MorphoVolc 2.0 paper.

    python paper/figures/make_figures.py --data-dir <run outputs> [--only fig4_cases] [--out-dir ...]

Each figure module prints the checks it performs against the run metrics."""
import argparse, importlib, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common  # noqa: E402

FIGURES = ['fig1_workflow', 'fig2_definitions', 'fig3_detectors', 'fig4_cases', 'fig5_literature', 'fig6_sensitivity',
           'figS_sheets']   # figS_sheets: Figs. S1-S24 (first run ~25 min: edifice bases of large tiles, then cached)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--config'); ap.add_argument('--data-dir'); ap.add_argument('--out-dir')
    ap.add_argument('--only', nargs='*', choices=FIGURES)
    a = ap.parse_args()
    cfg = common.load_config(a.config, a.data_dir, a.out_dir)
    total = 0
    for name in a.only or FIGURES:
        mod = importlib.import_module(name)
        check, issues = mod.main(cfg)
        print(f'[{name}] data checks: {check}')
        print(f'[{name}] layout check: ' + ('0 conflicts' if not issues else f'{len(issues)} conflicts'))
        for i in issues:
            print('    - ' + i)
        total += len(issues)
    print(f'TOTAL layout conflicts: {total}')
    sys.exit(1 if total else 0)


if __name__ == '__main__':
    main()
