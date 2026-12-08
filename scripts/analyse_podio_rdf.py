#!/usr/bin/env python3
"""Dilepton mass of exclusive Upsilon events: RDataFrame on top of podio's reader.

``podio::CreateDataFrame`` puts podio's own reader under RDataFrame
(``podio/DataSource.h``). The columns are not flat numbers but whole
collections, ``edm4hep::MCParticleCollection`` and so on, so the code in
``Define`` works with the EDM objects as EICrecon does (``p.getMomentum()``,
relations included), while RDataFrame runs the event loop. The per-event code
is C++ compiled at run time. Only the collections named are read. Booking
and the event loop follow the same RDataFrame practice as ``analyse_rdf.py``
(``rdf_common.py``).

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
import rdf_common

COLLECTIONS = ['MCParticles', 'ReconstructedChargedParticles']

for lib in ('libpodioDataSourceDict', 'libedm4hepDict', 'libedm4eicDict'):
    if ROOT.gSystem.Load(lib) < 0:
        raise SystemExit(f'cannot load {lib}: run inside eic-shell')

ROOT.gInterpreter.Declare(r'''
#include "podio/DataSource.h"
#include "edm4hep/MCParticleCollection.h"
#include "edm4eic/ReconstructedParticleCollection.h"
namespace upsilon {
// Collect px, py, pz, sign and mass of the objects with a non-zero sign, then reuse
// upsilon::pair_mass (rdf_common.py). The objects are read with the EDM's own accessors.
template <class C, class S, class M>
double collection_pair_mass(const C& coll, S sign, M mass) {
  RVecD px, py, pz, q, m;
  for (const auto& o : coll) {
    const double s = sign(o);
    if (s == 0) continue;
    const auto p = o.getMomentum();
    px.push_back(p.x); py.push_back(p.y); pz.push_back(p.z); q.push_back(s); m.push_back(mass(o));
  }
  return pair_mass(px, py, pz, q, m);
}
inline double truth_pair_mass(const edm4hep::MCParticleCollection& mc) {
  return collection_pair_mass(mc,
    [](const edm4hep::MCParticle& p) -> double {           // e-/mu- have PDG > 0
      const int a = std::abs(p.getPDG());
      return (p.getGeneratorStatus() == 1 && (a == 11 || a == 13)) ? -p.getPDG() : 0; },
    [](const edm4hep::MCParticle& p) -> double { return p.getMass(); });
}
inline double reco_pair_mass(const edm4eic::ReconstructedParticleCollection& tracks, double electron_mass) {
  return collection_pair_mass(tracks,
    [](const edm4eic::ReconstructedParticle& t) -> double { return t.getCharge(); },
    [electron_mass](const edm4eic::ReconstructedParticle&) -> double { return electron_mass; });
}
}
''')


def strings(xs):
    v = ROOT.std.vector['std::string']()
    for x in xs:
        v.push_back(x)
    return v


def frame(urls):
    """The data frame over the files, with m_true, m_reco and ntrk defined. Nothing is read yet."""
    return (ROOT.podio.CreateDataFrame(strings(urls), strings(COLLECTIONS))
          .Define('m_true', 'upsilon::truth_pair_mass(MCParticles)')
          .Define('m_reco', f'upsilon::reco_pair_mass(ReconstructedChargedParticles, {common.ELECTRON_MASS})')
          .Define('ntrk', '(int)ReconstructedChargedParticles.size()'))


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

    groups = rdf_common.group_by_format(urls)    # one frame per storage format
    print('formats:', {k: len(v) for k, v in groups.items()})
    tally, cutflow = rdf_common.run({k: frame(v) for k, v in groups.items()}, concurrent=False)
    import podio
    common.write_result(a.out, 'podio_rdf', tally, sel, a.selection, urls, started,
                        {'ROOT': ROOT.gROOT.GetVersion(), 'podio': podio.__version__, 'numpy': np.__version__},
                        {'cutflow': cutflow, 'formats': {k: len(v) for k, v in groups.items()}})


if __name__ == '__main__':
    main()
