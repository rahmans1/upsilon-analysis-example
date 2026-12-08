#!/usr/bin/env python3
"""Dilepton mass of exclusive Upsilon events: RDataFrame on top of podio's reader.

``podio::CreateDataFrame`` puts podio's own reader under RDataFrame
(``podio/DataSource.h``). The columns are not flat numbers but whole
collections, ``edm4hep::MCParticleCollection`` and so on, so the code in
``Define`` works with the EDM objects as EICrecon does (``p.getMomentum()``,
relations included), while RDataFrame runs the event loop. The per-event code
is C++ compiled at run time. Only the collections named are read.

Compared with plain RDataFrame (``analyse_rdf.py``), which reads the flat
columns, this builds every object of the collections it reads, so it is
slower. It is the reader to use when relations or EDM helpers are needed.

Run it on one thread (the default). With ``--threads 4`` it hung in testing
(podio 1.9, ROOT 6.40, files read over root://); the cause was not looked into.

Per event, the same as ``analyse_rdf.py``:
  truth pair  the highest-pT final-state lepton (e or mu) of each charge in MCParticles
  reco pair   the highest-pT track of each charge in ReconstructedChargedParticles,
              given the electron mass

    analyse_podio_rdf.py --selection selection.json --out result.podio_rdf.json [--threads 1]
"""
import argparse
import time

import numpy as np
import ROOT

import common

COLLECTIONS = ['MCParticles', 'ReconstructedChargedParticles']

for lib in ('libpodioDataSourceDict', 'libedm4hepDict', 'libedm4eicDict'):
    if ROOT.gSystem.Load(lib) < 0:
        raise SystemExit(f'cannot load {lib}: run inside eic-shell')

ROOT.gInterpreter.Declare(r'''
#include <cmath>
#include "podio/DataSource.h"
#include "edm4hep/MCParticleCollection.h"
#include "edm4eic/ReconstructedParticleCollection.h"

// Mass of the highest-pT entry of each sign; -1 when a sign is missing.
// sign(o) and mass(o) say how to read one object; everything else is the EDM's own accessors.
template <class C, class S, class M>
double pair_mass(const C& coll, S sign, M mass) {
  int ip = -1, in = -1; double bp = -1, bn = -1;
  for (size_t i = 0; i < coll.size(); ++i) {
    const auto o = coll[i];
    const double s = sign(o);
    if (s == 0) continue;
    const double pt = std::hypot((double)o.getMomentum().x, (double)o.getMomentum().y);
    if (s > 0 && pt > bp) { bp = pt; ip = i; }
    if (s < 0 && pt > bn) { bn = pt; in = i; }
  }
  if (ip < 0 || in < 0) return -1;
  double E = 0, x = 0, y = 0, z = 0;
  for (int i : {ip, in}) {
    const auto o = coll[i];
    const double px = o.getMomentum().x, py = o.getMomentum().y, pz = o.getMomentum().z, m = mass(o);
    E += std::sqrt(px*px + py*py + pz*pz + m*m); x += px; y += py; z += pz;
  }
  const double m2 = E*E - x*x - y*y - z*z;
  return m2 > 0 ? std::sqrt(m2) : 0;
}

double truth_pair_mass(const edm4hep::MCParticleCollection& mc) {
  return pair_mass(mc,
    [](const edm4hep::MCParticle& p) -> double {          // e-/mu- have PDG > 0
      const int a = std::abs(p.getPDG());
      return (p.getGeneratorStatus() == 1 && (a == 11 || a == 13)) ? -p.getPDG() : 0; },
    [](const edm4hep::MCParticle& p) -> double { return p.getMass(); });
}

double reco_pair_mass(const edm4eic::ReconstructedParticleCollection& tracks, double electron_mass) {
  return pair_mass(tracks,
    [](const edm4eic::ReconstructedParticle& t) -> double { return t.getCharge(); },
    [electron_mass](const edm4eic::ReconstructedParticle&) -> double { return electron_mass; });
}
''')


def strings(xs):
    v = ROOT.std.vector['std::string']()
    for x in xs:
        v.push_back(x)
    return v


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--selection', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--threads', type=int, default=1, help='more than 1 hung in testing')
    a = ap.parse_args()
    sel, urls = common.load_selection(a.selection)
    started = time.time()
    if a.threads > 1:
        ROOT.EnableImplicitMT(a.threads)

    df = (ROOT.podio.CreateDataFrame(strings(urls), strings(COLLECTIONS))
          .Define('m_true', 'truth_pair_mass(MCParticles)')
          .Define('m_reco', f'reco_pair_mass(ReconstructedChargedParticles, {common.ELECTRON_MASS})')
          .Define('ntrk', '(int)ReconstructedChargedParticles.size()'))
    cols = df.AsNumpy(['m_true', 'm_reco', 'ntrk'])
    tally = common.Tally().fill(cols['m_true'], cols['m_reco'], cols['ntrk'])
    import podio
    common.write_result(a.out, 'podio_rdf', tally, sel, a.selection, urls, started,
                        {'ROOT': ROOT.gROOT.GetVersion(), 'podio': podio.__version__, 'numpy': np.__version__})


if __name__ == '__main__':
    main()
