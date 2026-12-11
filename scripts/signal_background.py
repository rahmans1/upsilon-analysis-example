#!/usr/bin/env python3
"""Put the Upsilon signal on top of the DDVCS Bethe-Heitler background.

    signal_background.py --signal result.1S.json [result.2S.json result.3S.json]
                         --background result.bh_hplus.json [result.bh_hminus.json]
                         [--xsec ../cross_sections.json --lumi 10] [--out sb]

Every result is the output of one ``analyse_*.py`` run. The signal and the
background must have been analysed with the same code, so the reconstructed
pair is the same thing in both: the highest-pT track of each charge, given the
electron mass. Run the same reader on an Upsilon selection and on a DDVCS one
(``find_files.py --area ddvcs``).

The background samples must belong to the beam setting of the signal:

    Upsilon sample             DDVCS sample
    exclusive-UpsilonNS        ab_9x130_ddvcs_ee_bhonly_{hplus,hminus}
    exclusive-UpsilonNS-hiacc  ab_9x275_ddvcs_ee_bhonly_{hplus,hminus}_hiacc
    exclusive-UpsilonNS-hidiv  ab_9x275_ddvcs_ee_bhonly_{hplus,hminus}_hidiv

The script refuses a mismatch. Background results of the two helicities are
averaged, as for an unpolarised electron beam. Signal results of different
Upsilon states are added.

Normalisation. Each event of a result stands for sigma * L / N events, with
sigma the sample's cross section from ``--xsec`` (in pb), L the integrated
luminosity from ``--lumi`` (in fb^-1) and N the events the result read. The
generator files of these samples hold no usable cross section, so the table
``cross_sections.json`` is filled by hand; an entry left ``null`` is unknown.
While any cross section of the samples given is unknown, the script draws the
shapes only, each scaled to unit area, and counts nothing.

With every cross section known, it stacks the expected reconstructed pair mass
and, for each Upsilon state, counts the expected signal S and background B in
a window of +-2 sigma (the state's own core fit) around its mass, with
S/sqrt(B). It also gives the number of simulated background events in each
window, which says how well the background is known from the files read.

Writes ``<out>.png``, ``<out>.md`` and ``<out>.json``.
"""
import argparse
import json
import math
import os
import re
import sys

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np

PDG_MASS = {'1S': 9.4603, '2S': 10.0233, '3S': 10.3552}
STATE_RE = re.compile(r'Upsilon([123]S)')


def upsilon_setting(sample):
    """The beam setting of an Upsilon sample: '9x130', '9x275_hiacc' or '9x275_hidiv'."""
    for s in ('hiacc', 'hidiv'):
        if f'-{s}' in sample:
            return f'9x275_{s}'
    return '9x130'


def ddvcs_setting(sample):
    """The beam setting and the helicity of a DDVCS sample."""
    m = re.search(r'_(9x\d+)_ddvcs_.*_(hplus|hminus)(?:_(hiacc|hidiv))?$', sample)
    if not m:
        sys.exit(f'{sample} is not a DDVCS e+e- sample name')
    beams, helicity, opt = m.groups()
    return (f'{beams}_{opt}' if opt else beams), helicity


def counts(r, key='m_reco'):
    h = r['hist'][key]
    c = np.asarray(h['counts'], float)
    return c, np.linspace(h['lo'], h['hi'], len(c) + 1)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--signal', nargs='+', required=True, help='results of Upsilon selections')
    ap.add_argument('--background', nargs='+', required=True, help='results of DDVCS selections')
    ap.add_argument('--xsec', help='cross-section table (pb), as cross_sections.json')
    ap.add_argument('--lumi', type=float, help='integrated luminosity in fb^-1; needed with --xsec')
    ap.add_argument('--out', default='signal_background')
    a = ap.parse_args()
    sig = [json.load(open(p)) for p in a.signal]
    bkg = [json.load(open(p)) for p in a.background]

    # one beam setting, one reader, distinct states and helicities
    setting = {upsilon_setting(r['sample']) for r in sig}
    if len(setting) != 1:
        sys.exit(f'the signal results mix beam settings: {sorted(setting)}')
    setting = setting.pop()
    states = []
    for r in sig:
        m = STATE_RE.search(r['sample'])
        if not m or 'Ditau' in r['sample']:
            sys.exit(f'{r["sample"]}: give dielectron Upsilon samples as signal')
        states.append(m.group(1))
    if len(set(states)) != len(states):
        sys.exit(f'one Upsilon state given twice: {states}')
    hel = []
    for r in bkg:
        s, h = ddvcs_setting(r['sample'])
        if s != setting:
            sys.exit(f'{r["sample"]} is {s}, the signal is {setting}: see the table in --help')
        hel.append(h)
    if len(set(hel)) != len(hel):
        sys.exit(f'one helicity given twice: {hel}')
    readers = {r['reader'] for r in sig + bkg}
    if len(readers) != 1:
        print(f'note: the results come from different readers {sorted(readers)}; '
              'they compute the same numbers, so this is allowed')
    edges = counts(sig[0])[1]
    for r in sig + bkg:
        if not np.array_equal(counts(r)[1], edges):
            sys.exit(f'{r["sample"]}: the mass binning differs')

    # weights per simulated event: sigma * L / N, or None when a cross section is unknown
    xsec = json.load(open(a.xsec))['samples'] if a.xsec else {}
    missing = [r['sample'] for r in sig + bkg if xsec.get(r['sample']) is None]
    absolute = not missing
    if absolute and a.lumi is None:
        sys.exit('--lumi is needed to turn cross sections into events')
    def weight(r, share=1.0):
        return xsec[r['sample']] * 1e3 * a.lumi / r['events'] * share if absolute else None

    centres = (edges[:-1] + edges[1:]) / 2
    bins_mev = 1000 * (edges[1] - edges[0])
    b_raw = sum(counts(r)[0] for r in bkg)
    comp = []                                 # (label, expected counts or shape, raw counts)
    if absolute:
        b = sum(counts(r)[0] * weight(r, 1 / len(bkg)) for r in bkg)
        b_var = sum(counts(r)[0] * weight(r, 1 / len(bkg)) ** 2 for r in bkg)
    for st, r in sorted(zip(states, sig)):
        c = counts(r)[0]
        comp.append((st, r, c * weight(r) if absolute else c / max(c.sum(), 1), c))

    fig, ax = plt.subplots(figsize=(8, 4.8))
    title = f'{setting.replace("_", " ")}: Υ({"+".join(st for st, *_ in comp)}) on DDVCS Bethe-Heitler e+e-'
    if absolute:
        parts = [b] + [c for _, _, c, _ in comp]
        ax.hist([centres] * len(parts), bins=edges, weights=parts, stacked=True, histtype='stepfilled',
                color=['0.75'] + [f'C{i}' for i in range(len(comp))],
                label=[f'Bethe-Heitler ({"+".join(hel)} averaged)'] + [f'Υ({st})' for st, *_ in comp])
        ax.stairs(sum(parts), edges, color='k', lw=0.8, label='sum')
        ax.set_ylabel(f'expected events / {bins_mev:.0f} MeV, {a.lumi:g} fb$^{{-1}}$')
        ax.set_title(title, fontsize=10)
    else:
        bs = b_raw / max(b_raw.sum(), 1)
        ax.stairs(bs, edges, fill=True, color='0.75', label='Bethe-Heitler')
        for i, (st, r, c, _) in enumerate(comp):
            ax.stairs(c, edges, color=f'C{i}', lw=1.5, label=f'Υ({st})')
        ax.set_ylabel(f'fraction / {bins_mev:.0f} MeV')
        ax.set_title(title + '\nshapes only, each scaled to unit area: cross sections not known', fontsize=10)
    ax.set_xlabel('reconstructed pair mass (leading track of each charge) [GeV]')
    ax.set_xlim(7.5, 12)
    ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(f'{a.out}.png', dpi=130)

    rows = []
    for st, r, c, raw in comp:
        fit = r.get('fit')
        sigma = fit['sigma'] if fit else 0.15
        lo, hi = PDG_MASS[st] - 2 * sigma, PDG_MASS[st] + 2 * sigma
        w = (centres > lo) & (centres < hi)
        row = {'state': st, 'window': [round(lo, 3), round(hi, 3)], 'sigma_used': round(sigma, 4),
               'signal_sim': int(raw[w].sum()), 'background_sim': int(b_raw[w].sum())}
        if absolute:
            S, B = float(c[w].sum()), float(b[w].sum())
            row.update(S=S, B=B, B_err=math.sqrt(float(b_var[w].sum())),
                       S_over_sqrtB=S / math.sqrt(B) if B > 0 else None, S_over_B=S / B if B > 0 else None)
        rows.append(row)

    out = {'setting': setting, 'signal': [r['sample'] for r in sig], 'background': [r['sample'] for r in bkg],
           'readers': sorted(readers), 'events': {r['sample']: r['events'] for r in sig + bkg},
           'lumi_fb': a.lumi if absolute else None,
           'xsec_pb': {r['sample']: xsec.get(r['sample']) for r in sig + bkg}, 'missing_xsec': missing,
           'windows': rows}
    json.dump(out, open(f'{a.out}.json', 'w'), indent=1)

    md = [f'# {title}', '',
          f'Signal: {", ".join(f"`{r["sample"]}` ({r["events"]} events)" for r in sig)}.  ',
          f'Background: {", ".join(f"`{r["sample"]}` ({r["events"]} events)" for r in bkg)}.  ',
          f'Reader: {", ".join(sorted(readers))}. Reconstructed pair: the highest-pT track of each charge, '
          'given the electron mass, in signal and background alike.', '']
    if absolute:
        md += [f'Normalised to {a.lumi:g} fb⁻¹ with the cross sections of `{a.xsec}`; '
               'the two helicities of the background are averaged.', '',
               '| State | Window [GeV] | S | B | S/√B | S/B | Simulated background events in window |',
               '|---|---|---|---|---|---|---|']
        md += [f'| Υ({x["state"]}) | {x["window"][0]:.2f}-{x["window"][1]:.2f} | {x["S"]:.3g} | '
               f'{x["B"]:.3g} ± {x["B_err"]:.2g} | '
               + (f'{x["S_over_sqrtB"]:.3g}' if x['S_over_sqrtB'] is not None else 'n/a') + ' | '
               + (f'{x["S_over_B"]:.3g}' if x['S_over_B'] is not None else 'n/a')
               + f' | {x["background_sim"]} |' for x in rows]
        md += ['', 'The window is ±2σ of the state\'s own core fit around its mass. The error on B is the '
               'statistical error of the simulated background; when few simulated events fall in a window, '
               'read more background files.']
    else:
        md += ['**Shapes only.** No cross section is known for ' + ', '.join(f'`{m}`' for m in missing)
               + '. Fill them in the cross-section table (pb) and give `--lumi` to get expected events and S/√B.',
               '', '| State | Window [GeV] | Simulated signal events in window | Simulated background events in window |',
               '|---|---|---|---|']
        md += [f'| Υ({x["state"]}) | {x["window"][0]:.2f}-{x["window"][1]:.2f} | {x["signal_sim"]} | '
               f'{x["background_sim"]} |' for x in rows]
    md += ['', f'![signal and background]({os.path.basename(a.out)}.png)', '']
    open(f'{a.out}.md', 'w').write('\n'.join(md))
    print(f'{"expected events" if absolute else "shapes only, cross sections unknown for " + ", ".join(missing)}')
    for x in rows:
        print('  Υ({state}) {window}: '.format(**x) + (f'S {x["S"]:.3g}, B {x["B"]:.3g}, S/sqrtB '
              f'{x["S_over_sqrtB"]:.3g}' if absolute and x['S_over_sqrtB'] is not None else
              f'{x["signal_sim"]} signal and {x["background_sim"]} background events simulated'))
    print(f'wrote {a.out}.png, {a.out}.md, {a.out}.json')


if __name__ == '__main__':
    main()
