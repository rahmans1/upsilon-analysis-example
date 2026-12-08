"""What the two RDataFrame readers share: the per-event helpers and the booked results.

Follows RDataFrame practice: per-event quantities are ``Define``d with ROOT's
own vector tools (``ROOT::VecOps``, ``ROOT::Math::PxPyPzMVector``); the
selections are named ``Filter``s; every result (``Count``, ``Histo1D``,
``Report``) is booked lazily first and the event loop runs once, when the
first result is read. The histograms come back to numpy through ROOT's
UHI interface (``h.values()``).
"""
import ROOT

import common

ROOT.gInterpreter.Declare(r'''
#include "ROOT/RVec.hxx"
#include "Math/Vector4D.h"
namespace upsilon {
using ROOT::RVecD;
// Mass of the highest-pT entry of each sign (the first one on a tie); -1 when a sign is missing.
inline double pair_mass(const RVecD& px, const RVecD& py, const RVecD& pz, const RVecD& sign, const RVecD& mass) {
  if (px.empty()) return -1;
  const RVecD pt = sqrt(px * px + py * py);
  const auto ip = ROOT::VecOps::ArgMax(ROOT::VecOps::Where(sign > 0, pt, -1.));
  const auto in = ROOT::VecOps::ArgMax(ROOT::VecOps::Where(sign < 0, pt, -1.));
  if (!(sign[ip] > 0) || !(sign[in] < 0)) return -1;
  const ROOT::Math::PxPyPzMVector a(px[ip], py[ip], pz[ip], mass[ip]), b(px[in], py[in], pz[in], mass[in]);
  return std::max((a + b).M(), 0.);
}
// The same for columns of any number type (float momenta, int PDG codes ...), computed in double.
template <class X, class Y, class Z, class S, class M>
double pair_mass(const X& px, const Y& py, const Z& pz, const S& sign, const M& mass) {
  auto d = [](const auto& v) { return RVecD(v.begin(), v.end()); };
  return pair_mass(d(px), d(py), d(pz), d(sign), d(mass));
}
}
''')


def book(df):
    """Book everything on a frame that has m_true, m_reco and ntrk defined. Nothing runs yet."""
    edges = common.MASS_EDGES
    mass_model = ('', '', len(edges) - 1, float(edges[0]), float(edges[-1]))
    n = common.NTRK_EDGES
    truth = df.Filter('m_true >= 0', 'truth lepton pair')
    reco = df.Filter('m_reco >= 0', 'reco track pair')
    window = reco.Filter(f'm_reco > {common.WINDOW[0]} && m_reco < {common.WINDOW[1]}', 'reco mass in window')
    return {
        'events': df.Count(), 'true_pairs': truth.Count(), 'reco_pairs': reco.Count(), 'in_window': window.Count(),
        'm_true': truth.Histo1D(('m_true', *mass_model[1:]), 'm_true'),
        'm_reco': reco.Histo1D(('m_reco', *mass_model[1:]), 'm_reco'),
        'n_charged': df.Histo1D(('n_charged', '', len(n) - 1, float(n[0]), float(n[-1])), 'ntrk'),
        'reports': [truth.Report(), window.Report()],     # a Report lists the filters above its node
    }


def tally(booked):
    """Run the event loop (once) and hand the results over as a common.Tally."""
    t = common.Tally()
    for k in ('events', 'true_pairs', 'reco_pairs', 'in_window'):
        setattr(t, k, int(booked[k].GetValue()))
    for k in ('m_true', 'm_reco', 'n_charged'):
        t.h[k] = booked[k].GetValue().values().astype(float)       # UHI
    cutflow = [{'cut': c.GetName(), 'pass': int(c.GetPass()), 'all': int(c.GetAll())}
               for r in booked['reports'] for c in r.GetValue()]
    return t, cutflow
