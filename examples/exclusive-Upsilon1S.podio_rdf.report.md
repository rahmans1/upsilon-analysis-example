# exclusive-Upsilon1S: dilepton mass check

Read 4 of the sample's 1000 files (4000 events) in 80.8 s (whole run; 74.3 s after start-up) with the podio_rdf reader (ROOT 6.40.04, podio 1.9.0, numpy 2.2.6), on 2026-12-08T19:07:18+00:00.

| Quantity | Value |
|---|---|
| Events read | 4000 |
| With a truth lepton pair | 4000 (100.0 ± 0.0 %) |
| With a reconstructed opposite-charge pair | 3702 (92.5 ± 0.4 %) |
| Reconstructed pair mass in 8-11 GeV | 3360 (84.0 ± 0.6 %) |
| Peak position (core fit) | 9.4454 ± 0.0014 GeV |
| Peak width (core fit) | 72.8 ± 1.2 MeV |
| Shift from the Υ(1S) mass 9.4603 GeV | -14.9 MeV |

| RDataFrame filter | Passed | Of |
|---|---|---|
| truth lepton pair | 4000 | 4000 |
| reco track pair | 3702 | 4000 |
| reco mass in window | 3360 | 3702 |

![pair mass](exclusive-Upsilon1S.podio_rdf.mass.png)

The reconstructed pair is the highest-pT track of each charge, given the electron mass; no particle identification or event selection is applied. The fit is a Gaussian on the core of the peak (9.21-9.66 GeV), so it leaves out the radiative tail.

Area: `root://dtn2304.jlab.org:8443//jlab-osdf-ro/eic/EPIC/work/USER_TEST/upsilon-1M`. The files read are listed in `result.podio_rdf.json`.
