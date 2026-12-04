"""Parsuje logi importu 257 (katalog data/logs) do tabel CSV: groups.csv (jedna grupa ładowania = jeden log) i batches.csv
(wiersze 'batch K (Typ, N cases)' - co 10. partia każdej grupy)."""
import csv, os, re, sys, datetime as dt

BASE = os.path.dirname(os.path.abspath(__file__))
LOGS = os.path.join(BASE, 'data', 'logs')
GID = re.compile(r'^load-work-(node\d)-(\d+)__(\w+)\.log$')
DONE = re.compile(r'^Done: cases (\d+) in (\d+) batches, failed batches (\d+), rejected (\d+), elapsed (\d+) s, (\d+) cases/s, '
                  r'batch ms min/avg/max (\d+)/(\d+)/(\d+)')
BATCH = re.compile(r'^batch (\d+) \((\w+), (\d+) cases\): parse (\d+) ms, save (\d+) ms; cases so far (\d+)')
PARTS = re.compile(r'^Parts: (\d+), batch size (\d+), threads (\d+)')

groups, batches = [], []
for fn in sorted(os.listdir(LOGS)):
    m = GID.match(fn)
    if not m:
        continue
    node, epoch_ms, layer = m.group(1), int(m.group(2)), m.group(3)
    start = dt.datetime.fromtimestamp(epoch_ms / 1000, dt.timezone.utc)
    parts = bsize = threads = None
    done = None
    gb = []
    with open(os.path.join(LOGS, fn), encoding='utf-8', errors='replace') as f:
        for line in f:
            line = line.rstrip('\n')
            p = PARTS.match(line)
            if p:
                parts, bsize, threads = map(int, p.groups())
            b = BATCH.match(line)
            if b:
                gb.append((int(b.group(1)), b.group(2), int(b.group(3)), int(b.group(4)), int(b.group(5)), int(b.group(6))))
            d = DONE.match(line)
            if d:
                done = tuple(map(int, d.groups()))
    gid = fn[len('load-'):-len('.log')]
    if done is None:
        groups.append([gid, node, layer, start.isoformat(), parts, bsize, threads, '', '', '', '', '', '', '', ''])
        continue
    cases, nb, failed, rej, el, rate, bmin, bavg, bmax = done
    groups.append([gid, node, layer, start.isoformat(), parts, bsize, threads, cases, nb, failed, rej, el, rate, bavg, bmax])
    for (k, typ, n, parse, save, sofar) in gb:
        batches.append([gid, node, layer, typ, k, n, parse, save, sofar])

with open(os.path.join(BASE, 'groups.csv'), 'w', newline='', encoding='utf-8') as f:
    w = csv.writer(f)
    w.writerow(['gid', 'node', 'layer', 'start_utc', 'parts', 'batch_size', 'threads', 'cases', 'batches', 'failed', 'rejected',
                'elapsed_s', 'rate', 'batch_avg_ms', 'batch_max_ms'])
    w.writerows(groups)
with open(os.path.join(BASE, 'batches.csv'), 'w', newline='', encoding='utf-8') as f:
    w = csv.writer(f)
    w.writerow(['gid', 'node', 'layer', 'type', 'batch', 'cases', 'parse_ms', 'save_ms', 'cases_so_far'])
    w.writerows(batches)
print('grupy', len(groups), 'bez Done', sum(1 for g in groups if g[7] == ''), 'partie', len(batches))
