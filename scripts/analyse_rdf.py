#!/usr/bin/env python3
"""Dilepton mass of exclusive Upsilon events, read with ROOT RDataFrame.

RDataFrame reads the RNTuple columns by name (``MCParticles.momentum.x`` ...)
over all files at once and on several threads. The code follows RDataFrame
practice (see ``rdf_common.py``): ``Define`` with ``ROOT::VecOps``, named
``Filter``s, lazily booked ``Count``/``Histo1D``/``Report``, one event loop.
It is the fastest of the readers here.

Per event:
  truth pair  the highest-pT final-state lepton (e or mu) of each charge in MCParticles
  reco pair   the highest-pT track of each charge in ReconstructedChargedParticles,
              given the electron mass

    analyse_rdf.py --selection selection.json --out result.rdf.json [--threads 8]
"""
import argparse
import time

import numpy as np
import ROOT

import common
import rdf_common


def frame(urls):
    """The data frame over the files, with m_true, m_reco and ntrk defined. Nothing is read yet."""
    mc, trk = 'MCParticles', 'ReconstructedChargedParticles'
    return (ROOT.RDataFrame('events', urls)
          .Define('lep', f'{mc}.generatorStatus == 1 && (abs({mc}.PDG) == 11 || abs({mc}.PDG) == 13)')
          .Define('m_true', f'upsilon::pair_mass({mc}.momentum.x[lep], {mc}.momentum.y[lep], {mc}.momentum.z[lep],'
                            f' -{mc}.PDG[lep], {mc}.mass[lep])')                 # e-/mu- have PDG > 0
          .Define('m_reco', f'upsilon::pair_mass({trk}.momentum.x, {trk}.momentum.y, {trk}.momentum.z, {trk}.charge,'
                            f' ROOT::RVecD({trk}.charge.size(), {common.ELECTRON_MASS}))')
          .Define('ntrk', f'(int){trk}.charge.size()'))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--selection', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--threads', type=int, default=8)
    a = ap.parse_args()
    sel, urls = common.load_selection(a.selection)
    started = time.time()
    if a.threads > 1:
        ROOT.EnableImplicitMT(a.threads)

    groups = rdf_common.group_by_format(urls)    # one frame per storage format
    print('formats:', {k: len(v) for k, v in groups.items()})
    tally, cutflow = rdf_common.run({k: frame(v) for k, v in groups.items()}, concurrent=True)
    common.write_result(a.out, 'rdataframe', tally, sel, a.selection, urls, started,
                        {'ROOT': ROOT.gROOT.GetVersion(), 'numpy': np.__version__}, {'cutflow': cutflow, 'formats': {k: len(v) for k, v in groups.items()}})


if __name__ == '__main__':
    main()
