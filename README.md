# upsilon-analysis-example

An example ePIC analysis workflow for RNTuple RECO files on an XRootD door. It has three steps: find the files, analyse them, and report the result. The analysis step is written four times, once for each way of reading the files: ROOT RDataFrame on the raw columns, uproot with awkward array, podio's `RNTupleReader` in a Python loop, and RDataFrame on top of podio's reader (`podio::CreateDataFrame`). All four versions do the same work and write the same result format, so their outputs can be compared number for number.

By default it reads a set of exclusive Υ(1S, 2S, 3S) samples (eSTARlight dilepton, and SLIGHT tau-pair decays). The set holds 18 samples of about 1,000 files each and is readable without a credential at

```
root://dtn2304.jlab.org:8443//jlab-osdf-ro/eic/EPIC/work/USER_TEST/upsilon-1M
```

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

    subgraph R ["RDataFrame: 28 MB per file<br/>4 files: 16.7 s on 8 threads"]
        direction TB
        r1["RDataFrame('events', urls)<br/>all files, N threads"]
        r2["columns by name<br/>MCParticles.momentum.x ...<br/>only the pages used are read"]
        r3["Define with ROOT::VecOps<br/>named Filters"]
        r4["lazy Count, Histo1D, Report<br/>one event loop, UHI values()"]
        r1 --> r2 --> r3 --> r4
    end

    subgraph U ["uproot + awkward: 25 MB per file<br/>4 files: 8.2 s in 4 processes"]
        direction TB
        u1["uproot.open(url)['events']<br/>one file per process, no ROOT"]
        u2["events['MCParticles.momentum'].array()<br/>one field at a time, zipped into records"]
        u3["masks and ak.argmax<br/>whole-array operations, no event loop"]
        u4["numpy arrays: m_true, m_reco, ntrk"]
        u1 --> u2 --> u3 --> u4
    end

    subgraph P ["podio: 256 MB per file<br/>4 files: 41 s in 4 processes"]
        direction TB
        p1["RNTupleReader(url).get('events', collections)<br/>one file per process<br/>the whole event is read; named ones are built"]
        p2["frame.get('MCParticles')<br/>typed EDM objects"]
        p3["Python loop over particles<br/>p.getPDG(), p.getMomentum()"]
        p4["lists: m_true, m_reco, ntrk"]
        p1 --> p2 --> p3 --> p4
    end

    subgraph H ["RDataFrame on podio: 456 MB per file<br/>4 files: 74 s on 1 thread"]
        direction TB
        h1["podio::CreateDataFrame(urls, collections)<br/>podio's reader: the whole event is read,<br/>plus about 200 MB at setup"]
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
| 4 files, 4,000 events, whole run | 16.7 s, 8 threads | 8.2 s, 4 processes | 41 s, 4 processes | 74 s, 1 thread |
| the same, after start-up | 12.6 s | 3.4 s | 40 s | 67 s |

These numbers are from the `examples/` run (`exclusive-Upsilon1S`, 4 files, read over the door). All four readers gave the same counts and histograms. Each result file records two times: `seconds_total` is the whole run from process start, and `seconds` is the time after imports and start-up (loading ROOT, compiling the C++ helpers). The diagrams quote the whole run. The times vary from run to run with load on the door: the podio reader took 41 s here and 57 s in an earlier run. The next section explains the times.

## Where the time goes

Each reader was profiled on one file (1,000 events) on one core, with no parallel work. The times are for the whole run, start-up included, so they are not the 4-file times above split four ways. The bytes read are the process's `rchar` while reading.

| Reader | Bytes read | Startup | Read, decode, compute | Total |
|---|---|---|---|---|
| uproot + awkward | 25 MB | 5 s (import) | 2.6 s | 7.6 s |
| RDataFrame | 28 MB | 10 s (import, JIT of the C++, file metadata) | 5–8 s | 15–20 s |
| podio | 256 MB | 7 s | 28 s | 35 s |
| RDataFrame on podio | 456 MB | 15 s, of which 200 MB read | 28 s | 43 s |

A file is 262 MB compressed. `MCParticles` alone is 83 MB of it, since it holds every Geant4 secondary. The columns this analysis uses come to about 25 MB. The file is split into 3 clusters, the unit RNTuple reads and parallelises over.

- **Bytes decide most of it.** The two column-level readers, uproot (one field at a time) and RDataFrame (columns by name), fetch only the pages they use. The two podio readers fetch the whole event, even when given a collection list: podio 1.9 builds the full RNTuple entry. RDataFrame on podio also reads about 200 MB while it sets up, so it reads more than the file holds.
- **Startup matters for short runs.** RDataFrame spends about 10 s before the first event. This time loads ROOT, compiles the `Define` strings and helpers, and reads metadata. It is paid once per run, which is why 4 files took 16.7 s on 8 threads: one file per thread, plus the startup. More threads do not help on one file, because it holds only 3 clusters.
- **How a reader asks for data matters as much as which reader it is.** uproot with `arrays(filter_name='MCParticles.*')` read and decoded both whole collections (83 MB, 159 MB unpacked). That took about 70 s per file, almost all of it CPU decoding in Python. Reading each needed field with `events['MCParticles.momentum'].array()` took 2.6 s. Likewise, podio without a collection list builds every collection of the event (43 s per file). With the list it takes 28 s, though it reads the same bytes.
- **Python loops over particles are slow.** The podio reader makes a call from Python into C++ for each accessor of each particle. RDataFrame on podio runs the same loop in C++, but loses that advantage by reading more.

For a whole sample (1,000 files), the column-level readers fetch about 25 GB from the door, the podio reader about 256 GB, and RDataFrame on podio about 456 GB.

`examples/` holds the selection, the four results, their reports and plots, and nothing else.

## As a Claude Code skill

`.claude/skills/upsilon-analysis/SKILL.md` describes the workflow for Claude Code. In a session started in this repository, a request such as "check the Υ(2S) peak in the high-acceptance sample" runs find → analyse → report.
