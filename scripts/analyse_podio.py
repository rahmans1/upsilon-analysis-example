#!/usr/bin/env python3
"""Dilepton mass of exclusive Upsilon events, read with podio's reader.

podio gives back the EDM itself: a frame per event, collections of typed
objects with their accessors (``getPDG()``, ``getMomentum()``), and the
relations between them. Code written this way reads like the C++ of an
EICrecon algorithm. The work is a Python loop over events and particles, so
it is slow (about 30 s per 1,000-event file over the door). Use it for a few
files, or when relations matter.

Name the collections in ``reader.get('events', COLLECTIONS)``: without them
podio builds every collection of the event (about 45 s per file). With podio
1.9 the whole event is still read from the file (about 256 MB), so naming the
collections saves object building, not bytes.

Per event, the same as ``analyse_rdf.py``:
  truth pair  the highest-pT final-state lepton (e or mu) of each charge in MCParticles
  reco pair   the highest-pT track of each charge in ReconstructedChargedParticles,
              given the electron mass

``podio.reading.get_reader`` picks the TTree or the RNTuple reader for each
file. It decides from the first file of a list, so a list that mixes the two
formats crashes it (podio 1.9). Here each file gets its own reader, so mixed
lists work.

    analyse_podio.py --selection selection.json --out result.podio.json [-j 8]
"""
import argparse
import math
import time
from concurrent.futures import ProcessPoolExecutor

import numpy as np

import common

COLLECTIONS = ['MCParticles', 'ReconstructedChargedParticles']


def pair_mass(entries):
    """entries: (sign, px, py, pz, mass). Mass of the leading-pT entry of each sign; -1 if one is missing."""
    best = {}
    for sign, px, py, pz, m in entries:
        if sign == 0:
            continue
        s = sign > 0
        pt = math.hypot(px, py)
        if s not in best or pt > best[s][0]:
            best[s] = (pt, px, py, pz, m)
    if len(best) < 2:
        return -1.0
    E = sum(math.sqrt(px * px + py * py + pz * pz + m * m) for _, px, py, pz, m in best.values())
    x, y, z = (sum(b[i] for b in best.values()) for i in (1, 2, 3))
    return math.sqrt(max(E * E - x * x - y * y - z * z, 0.0))


def one(url):
    from podio.reading import get_reader       # imported in the worker, after the fork
    m_true, m_reco, ntrk = [], [], []
    for frame in get_reader(url).get('events', COLLECTIONS):   # TTree or RNTuple, as the file is
        leptons = []
        for p in frame.get('MCParticles'):
            if p.getGeneratorStatus() == 1 and abs(p.getPDG()) in (11, 13):
                mom = p.getMomentum()
                leptons.append((-p.getPDG(), mom.x, mom.y, mom.z, p.getMass()))     # e-/mu- have PDG > 0
        tracks = []
        for t in frame.get('ReconstructedChargedParticles'):
            mom = t.getMomentum()
            tracks.append((t.getCharge(), mom.x, mom.y, mom.z, common.ELECTRON_MASS))
        m_true.append(pair_mass(leptons))
        m_reco.append(pair_mass(tracks))
        ntrk.append(len(tracks))
    return common.Tally().fill(m_true, m_reco, ntrk)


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
    import ROOT
    common.write_result(a.out, 'podio', tally, sel, a.selection, urls, started,
                        {'ROOT': ROOT.gROOT.GetVersion(), 'numpy': np.__version__})


if __name__ == '__main__':
    main()
