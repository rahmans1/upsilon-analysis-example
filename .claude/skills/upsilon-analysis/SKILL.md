---
name: upsilon-analysis
description: Example analysis workflow over RNTuple RECO files in a user test area on an XRootD door (default the exclusive Upsilon set, USER_TEST/upsilon-1M at JLab). It finds the files of a sample by words, analyses them in place (dilepton mass) with one of four readers (ROOT RDataFrame, uproot with awkward array, podio RNTupleReader, RDataFrame on podio via podio::CreateDataFrame), and reports the result as a plot and a markdown page. It can also put the Υ peaks on the DDVCS Bethe-Heitler e+e- background (USER_TEST/ddvcs-ee-bh-1M) and count signal and background per state. Use when someone asks to "analyse the upsilon files", "check the Upsilon peak in <sample>", the Υ signal over the Bethe-Heitler background, S/B or significance, which samples or files the area holds, how to read RNTuple files with uproot, podio or RDataFrame, or for a template of a find → analyse → report workflow on files outside Rucio. Needs eic-shell only; no Rucio, no credential.
---

# Find, analyse and report: the Υ example

The scripts are in `scripts/` at the top of this repository; the README has the details. Run them inside eic-shell. When running non-interactively, pipe the commands to the container on stdin.

| Step | Script | Takes | Writes |
|---|---|---|---|
| Find | `find_files.py` | words | `selection.json` |
| Analyse | `analyse_rdf.py`, `analyse_uproot.py`, `analyse_podio.py` or `analyse_podio_rdf.py` | `selection.json` | `result.<reader>.json` |
| Report | `report.py` | a result | `<sample>.<reader>.mass.png`, `<sample>.<reader>.report.md` |
| Compare | `compare_results.py` | several results | the readers side by side |
| Signal and background | `signal_background.py` | Υ results, DDVCS results | Υ on the Bethe-Heitler continuum: `<out>.png`, `.md`, `.json` |

## Find

The search works on words, not meaning, so turning what the user said into words that appear in sample names is your job:

| The user says | Words |
|---|---|
| Υ(1S), "upsilon 2S", "the 3S" | `upsilon1s`, `upsilon2s`, `upsilon3s` |
| high acceptance / high divergence setting | `hiacc`, `hidiv` |
| the nominal setting | `-hiacc -hidiv` |
| tau-pair decays / the dilepton ones | `ditau` / `-ditau` |

Words match anywhere in the name, ignoring case. A word starting with `-` excludes names containing it. A whole sample name (`exclusive-Upsilon1S`) selects only that sample. Run without `--select` first and read what matches. When the description leaves more than one sample, show the user the choices and ask; do not pick for them. Then use `--select selection.json`, with `--max-files N` for a quick look; the default is all files in the sample. The script lists any run that has no file.

`--from-list lists/upsilon-1M.files.txt.gz` selects from the file list kept in the repository, not from the door. Use it when the door is slow or down, or for a quick answer about what the area holds. The list shows the area as it was when the list was made (the date is in its header and in the selection's `source`), so state that date when you answer from it. With the list, runs that have no file are not reported. `--write-list` refreshes the list; do this only when the user asks.

## Background: DDVCS Bethe-Heitler e+e-

When the user asks about background, S/B, significance, or "the Υ peak on the continuum", use the DDVCS Bethe-Heitler set: `find_files.py --area ddvcs` (or `--from-list lists/ddvcs-ee-bh-1M.files.txt.gz`). Pick the background of the signal's beam setting, both helicities:

| Υ sample | Words for the background |
|---|---|
| `exclusive-UpsilonNS` | `9x130 hplus`, `9x130 hminus` |
| `exclusive-UpsilonNS-hiacc` | `hiacc hplus`, `hiacc hminus` |
| `exclusive-UpsilonNS-hidiv` | `hidiv hplus`, `hidiv hminus` |

Analyse signal and background with the same reader script (the background needs no change: the reconstructed pair is the leading track of each charge in both). Then run `signal_background.py --signal <Υ results> --background <both helicity results> --xsec cross_sections.json --lumi <fb^-1>`. It refuses mixed beam settings.

Cross sections are not in the files. `cross_sections.json` holds them by hand, in pb; while any of the samples given is `null`, the result is shapes only, with no S or B. Say so when reporting, and ask the user for the cross sections and luminosity rather than inventing them. Never fill the table with guessed numbers. With few background files, B has a large statistical error; the page gives the simulated background events in each window, so quote that number with B.

## Analyse: which reader

The user asked for a reader (RDataFrame, uproot/awkward, podio, RDataFrame on podio) → use that one. Otherwise use `analyse_rdf.py` (the ROOT way), or `analyse_uproot.py` when ROOT is not wanted; both read only the columns used. To show or check the readers against each other, run all four on the same selection, then run `compare_results.py`. It prints the readers side by side and exits non-zero if they differ.

| Reader | Suits |
|---|---|
| `analyse_rdf.py --threads N` | many files; whole samples |
| `analyse_uproot.py -j N` | no ROOT, a numpy/awkward workflow; fast, reads only the fields used |
| `analyse_podio.py -j N` | EDM objects and relations as in EICrecon, in Python; a few files |
| `analyse_podio_rdf.py` | EDM objects and relations in C++ under RDataFrame; one thread only (4 threads hung in testing) |

Timing over the door, 4 files of 1,000 events, whole run: uproot 10.1 s (4 processes), RDataFrame 17.3 s (8 threads, about 14 s of it start-up), podio 57 s (4 processes), RDataFrame on podio 81 s (1 thread). These vary from run to run with load on the door. When quoting a time, say which of the result's two times it is: `seconds_total` covers the whole run, and `seconds` is the time after start-up. The two podio readers read whole events (about 258 MB per file, against 26–29 MB for the column readers), so avoid them for whole samples. `profile_readers.py --reader R` profiles one reader on a selection, on one core: start-up, time and bytes per file. The README's "Where the time goes" has the breakdown.

## TTree and RNTuple files

A selection may mix the two storage formats, as samples will during the transition. Every reader handles a mixed list. The RDataFrame readers run one frame per format and merge the results. uproot and podio choose per file. Do not hand a mixed list to `podio.reading.get_reader` or to `podio::CreateDataFrame` yourself: both decide the format from the first file, and podio 1.9 crashed on a mixed list. The README's "TTree and RNTuple in one list" has the details.

## Report

`report.py result.<reader>.json`. Every number on the page comes from the result. When telling the user, give the headline numbers one line each: events read, reco-pair fraction, peak position and width, shift from the Υ mass, and the reader used. Give the paths of the page and the plot. Do not paste the page.

## Limits to state when they bear on the answer

- **Dilepton samples only.** The scripts run on the `Ditau` samples, but the mass of the two leading tracks there is not a Υ peak.
- **No PID, no event selection.** Every track gets the electron mass.
- **The core fit leaves out the radiative tail.** The fitted peak sits 15–18 MeV below the PDG mass.
- **Test files, not production.** They have no Rucio record. The listing is whatever the door shows at the time of the run.
