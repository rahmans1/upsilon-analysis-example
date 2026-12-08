# exclusive-Upsilon1S: dilepton mass check

Read 4 of the sample's 1000 files (4000 events) in 10.1 s (whole run; 4.3 s after start-up) with the uproot reader (uproot 5.7.1, awkward 2.9.0, numpy 2.2.6), on 2026-12-08T19:04:29+00:00.

| Quantity | Value |
|---|---|
| Events read | 4000 |
| With a truth lepton pair | 4000 (100.0 ± 0.0 %) |
| With a reconstructed opposite-charge pair | 3702 (92.5 ± 0.4 %) |
| Reconstructed pair mass in 8-11 GeV | 3360 (84.0 ± 0.6 %) |
| Peak position (core fit) | 9.4454 ± 0.0014 GeV |
| Peak width (core fit) | 72.8 ± 1.2 MeV |
| Shift from the Υ(1S) mass 9.4603 GeV | -14.9 MeV |

![pair mass](exclusive-Upsilon1S.uproot.mass.png)

The reconstructed pair is the highest-pT track of each charge, given the electron mass; no particle identification or event selection is applied. The fit is a Gaussian on the core of the peak (9.21-9.66 GeV), so it leaves out the radiative tail.

Area: `root://dtn2304.jlab.org:8443//jlab-osdf-ro/eic/EPIC/work/USER_TEST/upsilon-1M`. The files read are listed in `result.uproot.json`.
