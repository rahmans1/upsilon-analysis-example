# upsilon-analysis-example

An example ePIC analysis workflow for RNTuple RECO files on an XRootD door. It has three steps: find the files, analyse them, and report the result. The analysis step is written three times, once for each way of reading the files: ROOT RDataFrame, uproot with awkward array, and podio's `RNTupleReader`. All three versions do the same work and write the same result format, so their outputs can be compared number for number.

By default it reads a set of exclusive Υ(1S, 2S, 3S) samples (eSTARlight dilepton, and SLIGHT tau-pair decays). The set holds 18 samples of about 1,000 files each and is readable without a credential at

```
root://dtn2304.jlab.org:8443//jlab-osdf-ro/eic/EPIC/work/USER_TEST/upsilon-1M
```

## Steps

| Step | Script | Takes | Writes |
|---|---|---|---|
| Find | `scripts/find_files.py` | words | `selection.json`: the sample and the `root://` address and size of each file |
| Analyse | `scripts/analyse_rdf.py`, `analyse_uproot.py` or `analyse_podio.py` | `selection.json` | `result.<reader>.json`: counts, peak fit, histograms, the files read |
| Report | `scripts/report.py` | a result | `<sample>.<reader>.mass.png` and `<sample>.<reader>.report.md` |
| Compare | `scripts/compare_results.py` | several results | a side-by-side table, and whether they agree |

`lists/upsilon-1M.files.txt.gz` lists every file in the area, 17,999 in all, with sizes. The header records the time it was made. `find_files.py --from-list` selects from it without contacting the door, which is instant and works when the door is down. The trade-off is that it shows the area as it was when the list was made. To refresh it, run `find_files.py --write-list lists/upsilon-1M.files.txt.gz`. To read it by eye, run `zcat lists/upsilon-1M.files.txt.gz | grep Upsilon2S-hiacc`.

`common.py` holds what the readers share: the binning, the peak fit and the result format.

## Running

Run everything inside [eic-shell](https://github.com/eic/eic-shell), which provides `xrdfs`, ROOT with RNTuple, podio, uproot and matplotlib.

```bash
cd examples
python3 ../scripts/find_files.py                                   # list the samples
python3 ../scripts/find_files.py upsilon1s -ditau                  # narrow by words; -word excludes
python3 ../scripts/find_files.py exclusive-Upsilon1S --select selection.json --max-files 4
python3 ../scripts/find_files.py --from-list ../lists/upsilon-1M.files.txt.gz exclusive-Upsilon1S --select selection.json --max-files 4   # same, from the list

python3 ../scripts/analyse_rdf.py    --selection selection.json --out result.rdf.json
python3 ../scripts/analyse_uproot.py --selection selection.json --out result.uproot.json -j 4
python3 ../scripts/analyse_podio.py  --selection selection.json --out result.podio.json  -j 4

python3 ../scripts/report.py result.rdf.json
python3 ../scripts/compare_results.py result.rdf.json result.uproot.json result.podio.json
```

Give `--base root://host:port//path` to `find_files.py` to use another area. The area must have the layout `<base>/<sample>/FILE/<run>/plain/RECO_RNTUPLE/<run>.<chunk>.eicrecon.edm4eic.root`.

## The analysis

Per event:

- **Truth pair:** the highest-pT final-state electron or muon of each charge in `MCParticles`.
- **Reconstructed pair:** the highest-pT track of each charge in `ReconstructedChargedParticles`, given the electron mass.

The scripts fill both pair masses and count the events with a pair, and the events whose reconstructed mass lies in 8–11 GeV. They then fit a Gaussian to the core of the reconstructed peak. There is no particle identification and no event selection. The result is meaningful for the dilepton samples, not for the `Ditau` ones.

## The three readers

| | RDataFrame | uproot + awkward | podio |
|---|---|---|---|
| Needs ROOT | yes | no | yes |
| Data as | columns by name (`MCParticles.momentum.x`) | jagged arrays of records, one per collection | frames of typed EDM objects (`p.getMomentum()`) |
| Per-event code | C++ (JIT), multithreaded | whole-array operations, no event loop | Python loop |
| Relations (`particles_begin`, associations) | by hand, through index columns | by hand, through index columns | followed by the EDM accessors |
| 4 files, 4,000 events | 8.6 s | 94 s | 64 s |

These numbers are from the `examples/` run (`exclusive-Upsilon1S`, 4 files, read over the door). All three readers gave the same counts and histograms. RDataFrame reads only the columns it uses. In the uproot version, `MCParticles.*` reads every field of the two collections. With uproot 5.7, a list of exact field names (`MCParticles.PDG`) returns empty records from an RNTuple, so a pattern is needed.

`examples/` holds the selection, the three results, their reports and plots, and nothing else.

## As a Claude Code skill

`.claude/skills/upsilon-analysis/SKILL.md` describes the workflow for Claude Code. In a session started in this repository, a request such as "check the Υ(2S) peak in the high-acceptance sample" runs find → analyse → report.
