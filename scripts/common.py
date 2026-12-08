"""What the three readers share: the binning, the peak fit and the result file.

Each ``analyse_*.py`` reads the files its own way and hands this module the
same per-event numbers; so the three can be compared number for number.
"""
import datetime as dt
import json
import os
import time

import numpy as np

WINDOW = (8.0, 11.0)                   # GeV, counted as "in the peak region"
MASS_EDGES = np.linspace(6.0, 12.0, 241)   # 25 MeV
NTRK_EDGES = np.arange(-0.5, 10.0, 1.0)
ELECTRON_MASS = 0.000511
PDG_MASS = {'1S': 9.4603, '2S': 10.0233, '3S': 10.3552}


def process_seconds():
    """Wall time since this process started, imports and start-up included (Linux /proc)."""
    try:
        start_ticks = int(open('/proc/self/stat').read().rsplit(')', 1)[1].split()[19])
        boot = next(int(l.split()[1]) for l in open('/proc/stat') if l.startswith('btime'))
        return time.time() - (boot + start_ticks / os.sysconf('SC_CLK_TCK'))
    except (OSError, ValueError, IndexError, StopIteration):
        return None


def load_selection(path):
    sel = json.load(open(path))
    return sel, [f['url'] for f in sel['files']]


class Tally:
    """Counts and histograms, filled from per-event arrays.

    ``m_true`` and ``m_reco`` are the pair masses, -1 where the event has no pair;
    ``ntrk`` the number of reconstructed charged particles.
    """
    def __init__(self):
        self.events = self.true_pairs = self.reco_pairs = self.in_window = 0
        self.h = {'m_true': np.zeros(len(MASS_EDGES) - 1), 'm_reco': np.zeros(len(MASS_EDGES) - 1),
                  'n_charged': np.zeros(len(NTRK_EDGES) - 1)}

    def fill(self, m_true, m_reco, ntrk):
        m_true, m_reco, ntrk = (np.asarray(x, dtype=float) for x in (m_true, m_reco, ntrk))
        self.events += len(m_reco)
        self.true_pairs += int((m_true >= 0).sum())
        self.reco_pairs += int((m_reco >= 0).sum())
        self.in_window += int(((m_reco > WINDOW[0]) & (m_reco < WINDOW[1])).sum())
        self.h['m_true'] += np.histogram(m_true[m_true >= 0], MASS_EDGES)[0]
        self.h['m_reco'] += np.histogram(m_reco[m_reco >= 0], MASS_EDGES)[0]
        self.h['n_charged'] += np.histogram(ntrk, NTRK_EDGES)[0]
        return self

    def add(self, other):
        for k in ('events', 'true_pairs', 'reco_pairs', 'in_window'):
            setattr(self, k, getattr(self, k) + getattr(other, k))
        for k in self.h:
            self.h[k] += other.h[k]
        return self


def fit_peak(counts):
    """Gaussian on the core of the peak: 0.25 GeV below to 0.20 GeV above the fullest bin."""
    from scipy.optimize import curve_fit
    counts = np.asarray(counts, float)
    if counts.sum() <= 50:
        return None
    centres = (MASS_EDGES[:-1] + MASS_EDGES[1:]) / 2
    peak = centres[counts.argmax()]
    lo, hi = peak - 0.25, peak + 0.20
    use = (centres >= lo) & (centres <= hi) & (counts > 0)
    gauss = lambda x, a, m, s: a * np.exp(-0.5 * ((x - m) / s) ** 2)
    try:
        p, cov = curve_fit(gauss, centres[use], counts[use], p0=[counts.max(), peak, 0.08],
                           sigma=np.sqrt(counts[use]), absolute_sigma=True)
    except RuntimeError:
        return None
    err = np.sqrt(np.diag(cov))
    return {'amplitude': float(p[0]), 'mean': float(p[1]), 'mean_err': float(err[1]),
            'sigma': float(abs(p[2])), 'sigma_err': float(err[2]), 'range': [float(lo), float(hi)]}


def write_result(path, reader, tally, sel, selection_path, urls, started, versions, extra=None):
    state = next((s for s in PDG_MASS if f'Upsilon{s}' in sel['sample']), None)
    hist = lambda k, e: {'lo': float(e[0]), 'hi': float(e[-1]), 'counts': tally.h[k].tolist()}
    out = {
        'reader': reader, 'versions': versions,
        'sample': sel['sample'], 'selection': selection_path, 'base': sel['base'],
        'files_read': len(urls), 'files_in_sample': sel['files_in_sample'], 'files': urls,
        'made': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'),
        'seconds': round(time.time() - started, 1),               # after imports and start-up
        'seconds_total': round(process_seconds() or -1, 1),        # whole run, from process start
        'state': state, 'pdg_mass': PDG_MASS.get(state), 'window': WINDOW,
        'events': tally.events, 'events_with_truth_pair': tally.true_pairs,
        'events_with_reco_pair': tally.reco_pairs, 'events_in_window': tally.in_window,
        'fit': fit_peak(tally.h['m_reco']),
        'hist': {'m_true': hist('m_true', MASS_EDGES), 'm_reco': hist('m_reco', MASS_EDGES),
                 'n_charged': hist('n_charged', NTRK_EDGES)},
    }
    out.update(extra or {})
    json.dump(out, open(path, 'w'), indent=1)
    print(f'[{reader}] {out["events"]} events from {len(urls)} files in {out["seconds_total"]} s '
          f'({out["seconds"]} s after start-up); '
          f'{out["events_with_reco_pair"]} with a reco pair, {out["events_in_window"]} in {WINDOW} GeV')
    print(f'wrote {path}')
    return out
