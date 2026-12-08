#!/usr/bin/env python3
"""Find the RNTuple RECO files of one sample in a user test area on an XRootD door.

The area is laid out as

    <base>/<sample>/FILE/<run>/plain/RECO_RNTUPLE/<run>.<chunk>.eicrecon.edm4eic.root

A sample is one directory right under the base. The search is over sample
names: the ones that hold every word given are kept. A word is matched
anywhere in the name, whatever its case; a word that starts with ``-``
leaves out the names that hold it; a word equal to a whole sample name
selects that sample alone.

    find_files.py                              # every sample in the area
    find_files.py upsilon2s hiacc -ditau       # narrow by words
    find_files.py exclusive-Upsilon1S --select selection.json --max-files 10

``--select FILE`` writes the one sample left, with the root:// address and
size of each file, as the selection that the ``analyse_*.py`` scripts take. It refuses
while more than one sample matches.

It only lists the door with ``xrdfs``; it reads no file and needs no
credential on a read-only door. ``--selftest`` runs the matching alone.
"""
import argparse
import datetime as dt
import json
import re
import subprocess
import sys

DEFAULT_BASE = 'root://dtn2304.jlab.org:8443//jlab-osdf-ro/eic/EPIC/work/USER_TEST/upsilon-1M'
FILE_SUFFIX = '.root'
BASE_RE = re.compile(r'^(root://[^/]+)/(/.*?)/*$')


def split_base(base):
    m = BASE_RE.match(base)
    if not m:
        sys.exit(f'--base must look like root://host:port//path, got {base}')
    return m.group(1), m.group(2)


def ls(door, path):
    """Entries of one directory as (is_dir, size, full path)."""
    r = subprocess.run(['xrdfs', door, 'ls', '-l', path], capture_output=True, text=True, timeout=300)
    if r.returncode != 0:
        raise RuntimeError(f'xrdfs ls {path}: {r.stderr.strip() or r.stdout.strip()}')
    out = []
    for line in r.stdout.splitlines():
        f = line.split()
        if len(f) < 7:
            continue
        out.append((f[0].startswith('d'), int(f[3]), f[-1]))
    return sorted(out, key=lambda e: e[2])


def match(names, words):
    """Names that hold every word; a word that is a whole name wins alone."""
    lower = {n.lower(): n for n in names}
    for w in words:
        if w.lower() in lower:
            return [lower[w.lower()]]
    keep = [w.lower() for w in words if not w.startswith('-')]
    drop = [w[1:].lower() for w in words if w.startswith('-') and len(w) > 1]
    return [n for n in names
            if all(w in n.lower() for w in keep) and not any(w in n.lower() for w in drop)]


def selftest():
    names = ['exclusive-Upsilon1S', 'exclusive-Upsilon1S-Ditau', 'exclusive-Upsilon1S-hiacc',
             'exclusive-Upsilon2S-hiacc', 'exclusive-Upsilon2S-hiacc-Ditau']
    assert match(names, []) == names
    assert match(names, ['upsilon1s']) == names[:3]
    assert match(names, ['upsilon1s', '-ditau', '-hiacc']) == ['exclusive-Upsilon1S']
    assert match(names, ['exclusive-upsilon1s']) == ['exclusive-Upsilon1S']
    assert match(names, ['hiacc', 'ditau']) == ['exclusive-Upsilon2S-hiacc-Ditau']
    assert match(names, ['jpsi']) == []
    assert split_base(DEFAULT_BASE + '/') == ('root://dtn2304.jlab.org:8443',
                                               '/jlab-osdf-ro/eic/EPIC/work/USER_TEST/upsilon-1M')
    print('selftest passed')


def sample_files(door, root, sample):
    """Every RNTuple RECO file of a sample, and the runs that have none."""
    files, empty = [], []
    for is_dir, _, run in ls(door, f'{root}/{sample}/FILE'):
        if not is_dir:
            continue
        try:
            got = [(size, path) for d, size, path in ls(door, f'{run}/plain/RECO_RNTUPLE')
                   if not d and path.endswith(FILE_SUFFIX)]
        except RuntimeError:
            got = []
        if not got:
            empty.append(run.rsplit('/', 1)[-1])
        files += [{'url': f'{door}/{path}', 'size': size, 'run': run.rsplit('/', 1)[-1]} for size, path in got]
    return files, empty


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('words', nargs='*')
    ap.add_argument('--base', default=DEFAULT_BASE, help='root://host:port//path of the area')
    ap.add_argument('--select', metavar='FILE', help='write the one sample left as the selection')
    ap.add_argument('--max-files', type=int, default=0, help='keep only the first N files (0 = all)')
    ap.add_argument('--selftest', action='store_true')
    a, extra = ap.parse_known_args()
    a.words += extra                      # words that start with '-' arrive here
    if a.selftest:
        return selftest()

    door, root = split_base(a.base)
    samples = [p.rsplit('/', 1)[-1] for d, _, p in ls(door, root) if d]
    hits = match(samples, a.words)
    print(f'{len(hits)} of {len(samples)} samples match {" ".join(a.words) or "(no words)"}')
    if len(hits) != 1:
        for n in hits:
            print(' ', n)
        if a.select:
            sys.exit(f'--select needs exactly one sample, {len(hits)} match; add a word or give the whole name')
        return

    sample = hits[0]
    files, empty = sample_files(door, root, sample)
    total = len(files)
    runs = sorted({f['run'] for f in files})
    print(f'{sample}: {total} files in {len(runs)} runs, {sum(f["size"] for f in files) / 1e9:.1f} GB')
    if empty:
        print(f'  runs with no RNTuple file: {", ".join(empty)}')
    if not files:
        sys.exit('no file to select')
    if a.max_files and a.max_files < total:
        files = files[:a.max_files]
        print(f'  keeping the first {len(files)}')
    print(' ', files[0]['url'])
    if a.select:
        with open(a.select, 'w') as f:
            json.dump({'base': a.base, 'sample': sample, 'words': a.words,
                       'made': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'),
                       'files_in_sample': total, 'files': files}, f, indent=1)
        print(f'wrote {a.select}: {len(files)} files')


if __name__ == '__main__':
    main()
