#!/usr/bin/env python3
"""Write the report of one analysis result: a plot and a short markdown page.

    report.py result.json [--outdir DIR]

Takes the result of any of ``analyse_rdf.py``, ``analyse_uproot.py``,
``analyse_podio.py``. Writes ``<sample>.<reader>.mass.png`` and ``<sample>.<reader>.report.md`` into DIR (default: beside
the result). Every number in the report is taken from the result file, whichever reader wrote it; nothing
is read from storage.
"""
import argparse
import json
import math
import os

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np


def frac(k, n):
    """k/n as text with its binomial error."""
    if not n:
        return 'n/a'
    p = k / n
    return f'{100 * p:.1f} ± {100 * math.sqrt(p * (1 - p) / n):.1f} %'


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('result')
    ap.add_argument('--outdir')
    a = ap.parse_args()
    r = json.load(open(a.result))
    outdir = a.outdir or os.path.dirname(os.path.abspath(a.result))
    os.makedirs(outdir, exist_ok=True)
    stem = f'{r["sample"]}.{r["reader"]}'
    png = os.path.join(outdir, f'{stem}.mass.png')
    md = os.path.join(outdir, f'{stem}.report.md')

    fig, ax = plt.subplots(figsize=(7, 4.2))
    for key, label, style in (('m_true', 'truth lepton pair', dict(color='0.55', lw=1)),
                              ('m_reco', 'reconstructed track pair', dict(color='C0', lw=1.5))):
        h = r['hist'][key]
        edges = np.linspace(h['lo'], h['hi'], len(h['counts']) + 1)
        ax.stairs(h['counts'], edges, label=label, **style)
    fit = r['fit']
    if fit:
        x = np.linspace(*fit['range'], 100)
        ax.plot(x, fit['amplitude'] * np.exp(-0.5 * ((x - fit['mean']) / fit['sigma']) ** 2), 'C3--', lw=1,
                label=f'core fit: {fit["mean"]:.3f} GeV, σ {1000 * fit["sigma"]:.0f} MeV')
    if r['pdg_mass']:
        ax.axvline(r['pdg_mass'], color='0.3', ls=':', lw=0.8)
    ax.set_yscale('log')
    ax.set_xlabel('pair mass [GeV]')
    ax.set_ylabel('events / 25 MeV')
    ax.set_title(f'{r["sample"]}: {r["events"]} events, {r["files_read"]} files, read with {r["reader"]}', fontsize=10)
    ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(png, dpi=130)

    n = r['events']
    lines = [
        f'# {r["sample"]}: dilepton mass check', '',
        f'Read {r["files_read"]} of the sample\'s {r["files_in_sample"]} files '
        f'({n} events) in {r.get("seconds_total", r["seconds"])} s (whole run; {r["seconds"]} s after start-up) with the {r["reader"]} reader '
        f'({", ".join(f"{k} {v}" for k, v in r["versions"].items())}), on {r["made"]}.', '',
        '| Quantity | Value |', '|---|---|',
        f'| Events read | {n} |',
        f'| With a truth lepton pair | {r["events_with_truth_pair"]} ({frac(r["events_with_truth_pair"], n)}) |',
        f'| With a reconstructed opposite-charge pair | {r["events_with_reco_pair"]} ({frac(r["events_with_reco_pair"], n)}) |',
        f'| Reconstructed pair mass in {r["window"][0]:g}-{r["window"][1]:g} GeV | {r["events_in_window"]} ({frac(r["events_in_window"], n)}) |',
    ]
    if fit:
        lines.append(f'| Peak position (core fit) | {fit["mean"]:.4f} ± {fit["mean_err"]:.4f} GeV |')
        lines.append(f'| Peak width (core fit) | {1000 * fit["sigma"]:.1f} ± {1000 * fit["sigma_err"]:.1f} MeV |')
        if r['pdg_mass']:
            lines.append(f'| Shift from the Υ({r["state"]}) mass {r["pdg_mass"]} GeV | {1000 * (fit["mean"] - r["pdg_mass"]):+.1f} MeV |')
    else:
        lines.append('| Peak fit | not made (too few pairs or fit failed) |')
    if r.get('cutflow'):
        lines += ['', '| RDataFrame filter | Passed | Of |', '|---|---|---|']
        lines += [f'| {c["cut"]} | {c["pass"]} | {c["all"]} |' for c in r['cutflow']]
    lines += ['', f'![pair mass]({os.path.basename(png)})', '',
              'The reconstructed pair is the highest-pT track of each charge, given the electron mass; '
              'no particle identification or event selection is applied. The fit is a Gaussian on the core '
              f'of the peak ({fit["range"][0]:.2f}-{fit["range"][1]:.2f} GeV), so it leaves out the radiative tail.'
              if fit else 'No fit was made.',
              '', f'Area: `{r["base"]}`. The files read are listed in `{os.path.basename(a.result)}`.', '']
    open(md, 'w').write('\n'.join(lines))
    print(f'wrote {png}\nwrote {md}')


if __name__ == '__main__':
    main()
