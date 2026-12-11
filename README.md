# upsilon-analysis-example

An example ePIC analysis workflow for RNTuple RECO files on an XRootD door. It has three steps: find the files, analyse them, and report the result. The analysis step is written four times, once for each way of reading the files: ROOT RDataFrame on the raw columns, uproot with awkward array, podio's `RNTupleReader` in a Python loop, and RDataFrame on top of podio's reader (`podio::CreateDataFrame`). All four versions do the same work and write the same result format, so their outputs can be compared number for number.

By default it reads a set of exclusive Υ(1S, 2S, 3S) samples (eSTARlight dilepton, and SLIGHT tau-pair decays). The set holds 18 samples of about 1,000 files each and is readable without a credential at

```
root://dtn2304.jlab.org:8443//jlab-osdf-ro/eic/EPIC/work/USER_TEST/upsilon-1M
```

The matching DDVCS Bethe-Heitler e+e- samples, the continuum under the dielectron peaks, can be read as background; see [The DDVCS Bethe-Heitler background](#the-ddvcs-bethe-heitler-background).

## Steps

```mermaid
flowchart LR
    door[("XRootD door<br/>USER_TEST/upsilon-1M<br/>18 samples, 17,999 files")]
    list[("lists/upsilon-1M.files.txt.gz<br/>file list with sizes")]
    find["find_files.py<br/>match words to sample names"]
    sel[/"selection.json<br/>one sample, a root:// URL per file"/]

    door -->|"xrdfs ls"| find
    list -->|"--from-list"| find
    find -.->|"--write-list"| list
    find -->|"--select"| sel

    subgraph analyse ["Analyse: pick one reader"]
        rdf["analyse_rdf.py<br/>ROOT RDataFrame"]
        upr["analyse_uproot.py<br/>uproot + awkward"]
        pod["analyse_podio.py<br/>podio RNTupleReader"]
        prd["analyse_podio_rdf.py<br/>RDataFrame on podio"]
    end

    sel --> rdf & upr & pod & prd
    door ==>|"root:// reads of the RNTuple files"| analyse

    res[/"result.{rdf,uproot,podio,podio_rdf}.json<br/>counts, fit, histograms, files read"/]
    rdf & upr & pod & prd --> res

    res --> rep["report.py"] --> out[/"*.mass.png and *.report.md"/]
    res --> cmp["compare_results.py"] --> verdict[/"side-by-side table:<br/>do the readers agree?"/]
```

| Step | Script | Takes | Writes |
|---|---|---|---|
| Find | `scripts/find_files.py` | words | `selection.json`: the sample and the `root://` address and size of each file |
| Analyse | `scripts/analyse_rdf.py`, `analyse_uproot.py`, `analyse_podio.py` or `analyse_podio_rdf.py` | `selection.json` | `result.<reader>.json`: counts, peak fit, histograms, the files read |
| Report | `scripts/report.py` | a result | `<sample>.<reader>.mass.png` and `<sample>.<reader>.report.md` |
| Compare | `scripts/compare_results.py` | several results | a side-by-side table, and whether they agree |
| Profile | `scripts/profile_readers.py` | a selection and one reader | start-up, time and bytes per file on one core |
| Signal and background | `scripts/signal_background.py` | Υ results and DDVCS Bethe-Heitler results | the Υ peaks on the e+e- continuum: plot, page, S and B per state |

`lists/upsilon-1M.files.txt.gz` lists every file in the area, 17,999 in all, with sizes. The header records the time it was made. `find_files.py --from-list` selects from it without contacting the door, which is instant and works when the door is down. The trade-off is that it shows the area as it was when the list was made. To refresh it, run `find_files.py --write-list lists/upsilon-1M.files.txt.gz`. To read it by eye, run `zcat lists/upsilon-1M.files.txt.gz | grep Upsilon2S-hiacc`.

`common.py` holds what the readers share: the binning, the peak fit and the result format. `rdf_common.py` holds what the two RDataFrame readers share.

The two RDataFrame readers follow RDataFrame practice:
- per-event quantities are `Define`d with `ROOT::VecOps` and `ROOT::Math::PxPyPzMVector`;
- selections are named `Filter`s;
- every `Count`, `Histo1D` and `Report` is booked lazily, so all files are read in one event loop;
- histograms are filled by RDataFrame and handed to numpy through ROOT's UHI interface (`h.values()`).

The `Report` cut-flow is stored in the result and shown in the report. The uproot and podio readers fill the same bins with numpy.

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
python3 ../scripts/analyse_podio_rdf.py --selection selection.json --out result.podio_rdf.json

python3 ../scripts/report.py result.rdf.json
python3 ../scripts/compare_results.py result.rdf.json result.uproot.json result.podio.json result.podio_rdf.json
```

Give `--base root://host:port//path` to `find_files.py` to use another area. The area must have the layout `<base>/<sample>/FILE/<run>/plain/RECO_RNTUPLE/<run>.<chunk>.eicrecon.edm4eic.root`.

## The analysis

```mermaid
flowchart TB
    ev(["one event"])
    ev --> mc["MCParticles"]
    ev --> trk["ReconstructedChargedParticles"]

    mc --> lep["final-state e or mu<br/>generatorStatus == 1"]
    lep --> lt["highest-pT lepton of each charge"]
    lt --> mt["m_true: truth pair mass<br/>-1 if no pair"]

    trk --> tt["highest-pT track of each charge,<br/>given the electron mass"]
    tt --> mr["m_reco: reconstructed pair mass<br/>-1 if no pair"]
    trk --> nt["n_charged: number of tracks"]

    subgraph RDF ["RDataFrame readers"]
        f["named Filters: truth lepton pair,<br/>reco track pair, reco mass in window"]
        h["Count, Histo1D, Report<br/>filled by RDataFrame, read out with UHI"]
        f --> h
    end
    subgraph NP ["uproot and podio readers"]
        t["Tally.fill<br/>counts and histograms with numpy"]
    end

    mt & mr & nt --> f
    mt & mr & nt --> t
    h --> tally["common.Tally<br/>same bins either way"]
    t --> tally
    tally --> fit["common.fit_peak<br/>Gaussian on the core of the m_reco peak"]
    fit --> res[/"result.json<br/>plus the cut-flow from the RDataFrame readers"/]
```

Per event:

- **Truth pair:** the highest-pT final-state electron or muon of each charge in `MCParticles`.
- **Reconstructed pair:** the highest-pT track of each charge in `ReconstructedChargedParticles`, given the electron mass.

The scripts fill both pair masses and count the events with a pair, and the events whose reconstructed mass lies in 8–11 GeV. They then fit a Gaussian to the core of the reconstructed peak. There is no particle identification and no event selection. The result is meaningful for the dilepton samples, not for the `Ditau` ones.

## The four readers

All four readers take the same selection, do the same work per event, and hand the same numbers to `common.py`. Only the way they get the data out of the files differs.

```mermaid
flowchart LR
    sel[/"selection.json"/]

    subgraph R ["RDataFrame: 29 MB per file<br/>4 files: 17.3 s on 8 threads"]
        direction TB
        r1["RDataFrame('events', urls)<br/>all files, N threads"]
        r2["columns by name<br/>MCParticles.momentum.x ...<br/>only the pages used are read"]
        r3["Define with ROOT::VecOps<br/>named Filters"]
        r4["lazy Count, Histo1D, Report<br/>one event loop, UHI values()"]
        r1 --> r2 --> r3 --> r4
    end

    subgraph U ["uproot + awkward: 26 MB per file<br/>4 files: 10.1 s in 4 processes"]
        direction TB
        u1["uproot.open(url)['events']<br/>one file per process, no ROOT"]
        u2["events['MCParticles.momentum'].array()<br/>one field at a time, zipped into records"]
        u3["masks and ak.argmax<br/>whole-array operations, no event loop"]
        u4["numpy arrays: m_true, m_reco, ntrk"]
        u1 --> u2 --> u3 --> u4
    end

    subgraph P ["podio: 259 MB per file<br/>4 files: 57 s in 4 processes"]
        direction TB
        p1["RNTupleReader(url).get('events', collections)<br/>one file per process<br/>the whole event is read; named ones are built"]
        p2["frame.get('MCParticles')<br/>typed EDM objects"]
        p3["Python loop over particles<br/>p.getPDG(), p.getMomentum()"]
        p4["lists: m_true, m_reco, ntrk"]
        p1 --> p2 --> p3 --> p4
    end

    subgraph H ["RDataFrame on podio: 257 MB per file<br/>plus 209 MB once at set-up<br/>4 files: 81 s on 1 thread"]
        direction TB
        h1["podio::CreateDataFrame(urls, collections)<br/>podio's reader: the whole event is read,<br/>plus about 209 MB once at set-up"]
        h2["columns are whole collections<br/>edm4hep::MCParticleCollection"]
        h3["C++ functions, compiled at run time<br/>p.getPDG(), p.getMomentum()"]
        h4["lazy Count, Histo1D, Report<br/>one event loop, UHI values()"]
        h1 --> h2 --> h3 --> h4
    end

    sel --> r1 & u1 & p1 & h1
    r4 & h4 -->|"filled histograms"| tally["common.Tally and fit_peak"]
    u4 & p4 -->|"per-event values, Tally.fill"| tally
    tally --> res[/"result.json<br/>same format, same numbers"/]
```

| | RDataFrame | uproot + awkward | podio | RDataFrame on podio |
|---|---|---|---|---|
| Needs ROOT | yes | no | yes | yes |
| File read by | ROOT's RNTuple data source | uproot (pure Python) | podio's reader | podio's reader, under RDataFrame |
| Data as | columns by name (`MCParticles.momentum.x`) | jagged arrays, one per field, zipped into records | frames of typed EDM objects (`p.getMomentum()`) | columns that are whole collections of EDM objects |
| Per-event code | `Define` with `ROOT::VecOps`, C++ (JIT) | whole-array operations, no event loop | Python loop | `Define` with C++ (JIT) using the EDM accessors |
| Histograms filled by | RDataFrame (`Histo1D`), read out through UHI | numpy | numpy | RDataFrame (`Histo1D`), read out through UHI |
| Parallel | threads (`--threads`) | processes, one file each (`-j`) | processes, one file each (`-j`) | one thread; 4 threads hung in testing |
| Relations (`particles_begin`, associations) | by hand, through index columns | by hand, through index columns | followed by the EDM accessors | followed by the EDM accessors |
| 4 files, 4,000 events, whole run | 17.3 s, 8 threads | 10.1 s, 4 processes | 57 s, 4 processes | 81 s, 1 thread |
| the same, after start-up | 13.2 s | 4.3 s | 55 s | 74 s |

These numbers are from the `examples/` run (`exclusive-Upsilon1S`, 4 files, read over the door). All four readers gave the same counts and histograms. Each result file records two times: `seconds_total` is the whole run from process start, and `seconds` is the time after imports and start-up (loading ROOT, compiling the C++ helpers). The diagrams quote the whole run. The times vary from run to run with load on the door: the podio reader has taken between 41 s and 82 s for these 4 files. The next section explains the times.

## Where the time goes

`scripts/profile_readers.py` runs one reader's own code on one core, with no parallel work. It does the start-up once, then reads the files one after another. For each phase it records the wall time, the CPU time and the bytes read (the process's `rchar`). The numbers below come from the 4 example files (`examples/profile.*.json`).

| Reader | Start-up, once | Each file, one core | Read per file | 4 files on one core | 4 files in parallel (above) |
|---|---|---|---|---|---|
| RDataFrame | 14 s | 1.6 s | 29 MB | 20 s | 17.3 s, 8 threads |
| uproot + awkward | 8 s | 3.1 s | 26 MB | 20 s | 10.1 s, 4 processes |
| podio | 5 s | 29 s for the first file, 15 s after | 259 MB | 79 s | 57 s, 4 processes |
| RDataFrame on podio | 15 s, of which 209 MB read | 15 s | 257 MB | 77 s | 81 s, 1 thread |

The run in parallel is the start-up plus the files shared among the workers. Each uproot or podio process pays its own first file.

A file is 262 MB compressed. `MCParticles` alone is 83 MB of it, since it holds every Geant4 secondary. The columns this analysis uses come to about 25 MB. The file is split into 3 clusters, the unit RNTuple reads and parallelises over.

- **Bytes decide the time per file.** The column readers fetch only the pages they use: RDataFrame reads columns by name, uproot reads one field at a time. The two podio readers fetch the whole event, even when given a collection list, because podio 1.9 builds the full RNTuple entry. RDataFrame on podio also reads about 209 MB once while it sets up.
- **For RDataFrame, start-up is most of a short run.** It spends 14 s before the first event: 6 s to load ROOT and compile the helpers, then 7.5 s to open the files and compile the `Define` strings. After that a file takes 1.6 s. Start-up is paid once per run, so on a whole sample it is negligible.
- **The first file costs podio more.** Its first file took 29 s and the later ones 15 s. The extra time is probably the one-time set-up of the Python bindings for each data-model class; this was not checked. In parallel, every worker process pays it once.
- **Python loops over particles are slow.** The podio reader calls from Python into C++ for every accessor of every particle. RDataFrame on podio runs the loop in C++, but that does not make it faster, since it reads the same whole events.
- **How a reader asks for data matters as much as which reader it is.** An earlier uproot version asked for `arrays(filter_name='MCParticles.*')`. It read and decoded both whole collections (83 MB, 159 MB unpacked), which took about 70 s per file, almost all of it CPU spent decoding in Python. Reading each field with `events['MCParticles.momentum'].array()` takes 3 s. Likewise, podio without a collection list builds every collection of the event. With the list it reads the same bytes but takes about a third less time.

For a whole sample (1,000 files) on one core, these rates come to about 27 min and 29 GB for RDataFrame, and about 50 min and 26 GB for uproot. Either podio reader would take about 4 h and read about 258 GB. These are estimates from the rates above, not measured runs; the door's speed and load set the real numbers.

## TTree and RNTuple in one list

During the transition, a sample may hold files of both storage formats. Each reader handles that, and does it its own way:

| Reader | How it handles the two formats |
|---|---|
| RDataFrame (both versions) | One data frame reads one format: a mixed list fails, in either order. `rdf_common.group_by_format` splits the files, and `rdf_common.run` runs one frame per format and merges the counts, histograms and cut-flow. The plain RDataFrame version runs both frames together with `ROOT.RDF.RunGraphs`. A name ending in `.rnt.root` marks an RNTuple; any other file is opened once to see which it is (16 at a time). The column names of podio files are the same in both formats, so the same `Define`s serve both. |
| uproot | Each file is read according to its own format. An RNTuple has a field `MCParticles.momentum`; a TTree has only the leaves `MCParticles.momentum.x`, `.y` and `.z`. |
| podio | `podio.reading.get_reader` picks the TTree or the RNTuple reader for a file, at a cost of about 1 s per file over the door. It decides from the first file of a list: with podio 1.9 a mixed list crashed it (segmentation fault). Each file therefore gets its own reader. |

This was checked on two files of the example, with TTree copies made by `podio-ttree-to-rntuple --reverse` in the release that produced them (26.12.0). All four readers ran on RNTuple only, TTree only, and both mixed orders, and all 16 results were identical.

## The DDVCS Bethe-Heitler background

The Υ dielectron peaks sit on the continuum of Bethe-Heitler e+e- pairs, e p → e' p' e+ e-. A matching set of those is on the same door, generated in the pair-mass range 8-14 GeV:

```
root://dtn2304.jlab.org:8443//jlab-osdf-ro/eic/EPIC/work/USER_TEST/ddvcs-ee-bh-1M
```

It has 6 samples of 1,000 files (1,000 events each), one for each beam setting of the Υ set and each electron helicity. `find_files.py --area ddvcs` searches it, and `lists/ddvcs-ee-bh-1M.files.txt.gz` lists it. Its layout is flat (`<base>/FILE/<sample>/plain/RECO_RNTUPLE/...`); `find_files.py` reads both layouts.

| Υ samples | Background samples (both helicities) |
|---|---|
| `exclusive-UpsilonNS` | `ab_9x130_ddvcs_ee_bhonly_hplus`, `ab_9x130_ddvcs_ee_bhonly_hminus` |
| `exclusive-UpsilonNS-hiacc` | `ab_9x275_ddvcs_ee_bhonly_hplus_hiacc`, `..._hminus_hiacc` |
| `exclusive-UpsilonNS-hidiv` | `ab_9x275_ddvcs_ee_bhonly_hplus_hidiv`, `..._hminus_hidiv` |

The background is analysed with the same readers and the same code as the signal, so the reconstructed pair means the same in both: the highest-pT track of each charge. `signal_background.py` then takes the Υ results and the background results of one beam setting. It refuses a mismatch, averages the two helicities, and adds the Υ states.

```bash
cd examples/signal-background
for n in 1 2 3; do python3 ../../scripts/find_files.py exclusive-Upsilon${n}S --select sel.${n}S.json --max-files 4; done
for h in hplus hminus; do python3 ../../scripts/find_files.py --area ddvcs 9x130 $h --select sel.bh_$h.json --max-files 4; done
for x in 1S 2S 3S bh_hplus bh_hminus; do python3 ../../scripts/analyse_rdf.py --selection sel.$x.json --out result.$x.json; done
python3 ../../scripts/signal_background.py --signal result.1S.json result.2S.json result.3S.json \
    --background result.bh_hplus.json result.bh_hminus.json --xsec ../../cross_sections.json --lumi 10 --out sb.9x130
```

**Normalisation needs cross sections that the files do not hold.** Each simulated event stands for σ·L/N events, with σ the sample's cross section, L the integrated luminosity (`--lumi`, fb⁻¹) and N the events read. The eSTARlight files carry no `GenCrossSection`. In the DDVCS files the `GenCrossSection` slot holds a value that changes from event to event (median 1, up to about 9), which is not the sample cross section, and it does not reach the RECO files (`EventHeader.weight` is 1). The cross sections therefore go in `cross_sections.json` by hand, in pb, with their source; all entries are `null` (unknown) for now. While any cross section of the samples given is unknown, the script draws the shapes only, each scaled to unit area, and counts the simulated events in each window. With all of them known, it stacks the expected events and gives, per Υ state, the signal S and background B within ±2σ of the state's own core fit, S/√B and S/B. It also gives the simulated background events in each window, which says how well B is known from the files read.

`examples/signal-background/` holds the shapes-only run at 9x130, 4 files per sample (`sb.9x130.png`, `.md`, `.json`). Within ±2σ of each peak, 250-300 of the 8,000 simulated background events fall, against about 2,500 of the 4,000 signal events per state. These are per simulated event, not per cross section.

![Υ peaks and Bethe-Heitler background, shapes](examples/signal-background/sb.9x130.png)

## As a Claude Code skill

`.claude/skills/upsilon-analysis/SKILL.md` describes the workflow for Claude Code. In a session started in this repository, a request such as "check the Υ(2S) peak in the high-acceptance sample" runs find → analyse → report.
