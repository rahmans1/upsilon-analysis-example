#!/usr/bin/env python3
"""Dilepton mass of exclusive Upsilon events, read with ROOT RDataFrame.

RDataFrame reads the RNTuple columns by name (``MCParticles.momentum.x`` ...)
and runs the per-event work as compiled C++, over all files at once and on
several threads. It is the fastest of the three readers here.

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

ROOT.gInterpreter.Declare(r'''
#include <cmath>
#include "ROOT/RVec.hxx"
// Mass of the highest-pT entry of each sign; -1 when a sign is missing.
template <class P, class S, class M>
double pair_mass(const P& px, const P& py, const P& pz, const S& sign, const M& mass) {
  int ip = -1, in = -1; double bp = -1, bn = -1;
  for (size_t i = 0; i < px.size(); ++i) {
    double pt = std::hypot((double)px[i], (double)py[i]);
    if (sign[i] > 0 && pt > bp) { bp = pt; ip = i; }
    if (sign[i] < 0 && pt > bn) { bn = pt; in = i; }
  }
  if (ip < 0 || in < 0) return -1;
  auto e = [&](int i) { double x = px[i], y = py[i], z = pz[i], m = mass[i]; return std::sqrt(x*x + y*y + z*z + m*m); };
  double E = e(ip) + e(in), x = (double)px[ip] + px[in], y = (double)py[ip] + py[in], z = (double)pz[ip] + pz[in];
  double m2 = E*E - x*x - y*y - z*z;
  return m2 > 0 ? std::sqrt(m2) : 0;
}
''')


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

    df = (ROOT.RDataFrame('events', urls)
          .Define('lep', 'MCParticles.generatorStatus == 1 && (abs(MCParticles.PDG) == 11 || abs(MCParticles.PDG) == 13)')
          .Define('m_true', 'pair_mass(MCParticles.momentum.x[lep], MCParticles.momentum.y[lep], MCParticles.momentum.z[lep],'
                            ' -MCParticles.PDG[lep], MCParticles.mass[lep])')     # e-/mu- have PDG > 0
          .Define('m_reco', 'pair_mass(ReconstructedChargedParticles.momentum.x, ReconstructedChargedParticles.momentum.y,'
                            ' ReconstructedChargedParticles.momentum.z, ReconstructedChargedParticles.charge,'
                            f' ROOT::RVec<double>(ReconstructedChargedParticles.charge.size(), {common.ELECTRON_MASS}))')
          .Define('ntrk', '(int)ReconstructedChargedParticles.charge.size()'))
    cols = df.AsNumpy(['m_true', 'm_reco', 'ntrk'])          # one event loop; three numbers per event
    tally = common.Tally().fill(cols['m_true'], cols['m_reco'], cols['ntrk'])
    common.write_result(a.out, 'rdataframe', tally, sel, a.selection, urls, started,
                        {'ROOT': ROOT.gROOT.GetVersion(), 'numpy': np.__version__})


if __name__ == '__main__':
    main()
