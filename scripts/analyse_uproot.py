#!/usr/bin/env python3
"""Dilepton mass of exclusive Upsilon events, read with uproot and awkward array.

uproot reads the RNTuple in pure Python (no ROOT) into awkward arrays: one
jagged array per collection, one entry per event, one record per particle. The
per-event work is written as whole-array operations, with no loop over events.

Each needed field is read on its own, ``events['MCParticles.momentum'].array()``,
and the fields of a collection are zipped back into records. This reads only
the columns used (about 25 MB of a 262 MB file). With uproot 5.7,
``events.arrays([...exact names...])`` returns records with no fields from an
RNTuple, and ``arrays(filter_name='MCParticles.*')`` reads and decodes the whole
collection, which took about 70 s per file.

Each file is read according to its own format, TTree or RNTuple, so a list
that mixes the two works.

Per event, the same as ``analyse_rdf.py``:
  truth pair  the highest-pT final-state lepton (e or mu) of each charge in MCParticles
  reco pair   the highest-pT track of each charge in ReconstructedChargedParticles,
              given the electron mass

    analyse_uproot.py --selection selection.json --out result.uproot.json [-j 8]
"""
import argparse
import time
from concurrent.futures import ProcessPoolExecutor

import awkward as ak
import numpy as np
import uproot

import common

FIELDS = {'MCParticles': ['PDG', 'generatorStatus', 'mass', 'momentum'],
          'ReconstructedChargedParticles': ['charge', 'momentum']}


def leading(p, mask):
    """px, py, pz, mass of the highest-pT entry where mask holds, and whether there is one."""
    pt = np.hypot(p.momentum.x, p.momentum.y)
    k = ak.argmax(ak.where(mask, pt, -1.0), axis=1, keepdims=True)
    found = ak.fill_none(ak.firsts(mask[k]), False)
    pick = lambda x: ak.to_numpy(ak.fill_none(ak.firsts(x[k]), 0.0)).astype(float)
    return [pick(x) for x in (p.momentum.x, p.momentum.y, p.momentum.z, p.mass)], ak.to_numpy(found)


def pair_mass(p, sign):
    """Mass of the leading positive and leading negative entry; -1 when one is missing."""
    (x1, y1, z1, m1), ok1 = leading(p, sign > 0)
    (x2, y2, z2, m2), ok2 = leading(p, sign < 0)
    E = np.sqrt(x1**2 + y1**2 + z1**2 + m1**2) + np.sqrt(x2**2 + y2**2 + z2**2 + m2**2)
    m = np.sqrt(np.clip(E**2 - (x1 + x2)**2 - (y1 + y2)**2 - (z1 + z2)**2, 0, None))
    return np.where(ok1 & ok2, m, -1.0)


def read(events, collection):
    """The needed fields of one collection, each read on its own, zipped into records.

    The two storage formats name the fields differently: an RNTuple has a field
    ``MCParticles.momentum`` (a record of x, y, z); a TTree has only the leaves
    ``MCParticles.momentum.x`` and so on.
    """
    def field(name):
        if 'RNTuple' in events.classname:
            return events[name].array()
        if name in events:
            return events[name].array()
        return ak.zip({c: events[f'{name}.{c}'].array() for c in 'xyz'})
    return ak.zip({f: field(f'{collection}.{f}') for f in FIELDS[collection]}, depth_limit=2)


def one(url):
    events = uproot.open(url)['events']
    mc, trk = read(events, 'MCParticles'), read(events, 'ReconstructedChargedParticles')
    lep = mc[(mc.generatorStatus == 1) & ((abs(mc.PDG) == 11) | (abs(mc.PDG) == 13))]
    m_true = pair_mass(lep, -lep.PDG)                        # e-/mu- have PDG > 0
    trk = ak.with_field(trk, ak.full_like(trk.charge, common.ELECTRON_MASS, dtype=np.float64), 'mass')
    m_reco = pair_mass(trk, trk.charge)
    return common.Tally().fill(m_true, m_reco, ak.to_numpy(ak.num(trk)))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--selection', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('-j', '--jobs', type=int, default=8, help='files read at once')
    a = ap.parse_args()
    sel, urls = common.load_selection(a.selection)
    started = time.time()
    tally = common.Tally()
    with ProcessPoolExecutor(a.jobs) as pool:
        for t in pool.map(one, urls):
            tally.add(t)
    common.write_result(a.out, 'uproot', tally, sel, a.selection, urls, started,
                        {'uproot': uproot.__version__, 'awkward': ak.__version__, 'numpy': np.__version__})


if __name__ == '__main__':
    main()
