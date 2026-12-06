"""Analiza pełnego importu 22 mln spraw na 3.0.4.74 (zadanie 267, 2026-12-05; THREADS=6, CONVERT_THREADS=8, CHUNKS=11, L2 Hibernate wyłączony).
Dane: groups.csv, batches.csv (parse.py z data/logs), mem-full.log, vers.csv, types-time.csv, db-types.csv (zapytania do bazy po
imporcie), oraz dane poprzednich importów z ../analiza-importu-2026-12-02 (3.0.4.65), ../analiza-importu-2026-12-01 (3.0.4.63)
i ../../257-.../analiza-importu (3.0.4.61).
Wynik: out/*.png, out/metrics.json."""
import csv, json, os, re, gzip, collections, datetime as dt
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.dates as md

BASE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(BASE, 'out')
os.makedirs(OUT, exist_ok=True)
T263 = os.path.join(BASE, '..', '..', '263-Bloakada-TypeCaseLogic.update')
D4 = os.path.join(T263, 'analiza-importu-2026-12-04')
D3 = os.path.join(T263, 'analiza-importu-2026-12-03')
D2 = os.path.join(T263, 'analiza-importu-2026-12-02')
D1 = os.path.join(T263, 'analiza-importu-2026-12-01')
D0 = os.path.join(BASE, '..', '..', '257-Test-porównawczy-dla-indeksu-Lucene-9', 'analiza-importu')
UTC = dt.timezone.utc
INK, INK2, GRID = '#222222', '#666666', '#dddddd'
C1, C2, C3, C4, C5 = '#1f77b4', '#ff7f0e', '#2ca02c', '#d62728', '#9467bd'
plt.rcParams.update({'font.size': 10, 'axes.edgecolor': INK2, 'axes.labelcolor': INK, 'xtick.color': INK2, 'ytick.color': INK2,
                     'axes.spines.top': False, 'axes.spines.right': False, 'axes.grid': True, 'grid.color': GRID})
PREFIX = 'import-22m-2026-12-06-'
START = dt.datetime(2026, 12, 5, 22, 54, 5, tzinfo=UTC)
M = {}

# ---- grupy
G = []
for r in csv.DictReader(open(os.path.join(BASE, 'groups.csv'), encoding='utf-8')):
    t0 = dt.datetime.fromisoformat(r['start_utc'])
    el = int(r['elapsed_s'])
    G.append(dict(layer=r['layer'], node=r['node'], t0=t0, t1=t0 + dt.timedelta(seconds=el), el=el, cases=int(r['cases']),
                  rejected=int(r['rejected']), failed=int(r['failed']), threads=int(r['threads'])))
T0 = min(g['t0'] for g in G)
T1 = max(g['t1'] for g in G)
M['first_group'] = T0.isoformat()
M['last_group'] = T1.isoformat()
M['load_window_h'] = (T1 - T0).total_seconds() / 3600
M['wall_from_start_h'] = (T1 - START).total_seconds() / 3600
M['cases'] = sum(g['cases'] for g in G)
M['rejected_in_done'] = sum(g['rejected'] for g in G)
M['groups'] = len(G)
M['work_s_groups'] = sum(g['el'] for g in G)
phase = {}
for l in ('L0', 'L1', 'L2', 'R'):
    x = [g for g in G if g['layer'] == l]
    a, b = min(g['t0'] for g in x), max(g['t1'] for g in x)
    n = sum(g['cases'] for g in x)
    phase[l] = dict(start=a, end=b, h=(b - a).total_seconds() / 3600, cases=n, rate=n / (b - a).total_seconds(), groups=len(x),
                    work=sum(g['el'] for g in x))
    phase[l]['group_rate'] = n / phase[l]['work']
M['phases'] = {k: dict(start=v['start'].isoformat(), end=v['end'].isoformat(), h=v['h'], cases=v['cases'], rate=v['rate'],
                       groups=v['groups'], work_s=v['work'], group_rate=v['group_rate']) for k, v in phase.items()}

# ---- tempo w oknach 15 min
rates = []
t = T0
while t < T1:
    e = t + dt.timedelta(minutes=15)
    c = 0.0
    for g in G:
        o = (min(e, g['t1']) - max(t, g['t0'])).total_seconds()
        if o > 0 and g['el'] > 0:
            c += g['cases'] * o / g['el']
    rates.append((t + dt.timedelta(minutes=7.5), c / 900))
    t = e
v = sorted(r for _, r in rates)
M['win15'] = dict(median=v[len(v) // 2], p10=v[len(v) // 10], p90=v[len(v) * 9 // 10], max=v[-1])
CONV_END = None
for line in open(os.path.join(BASE, 'data', 'logs', 'pipeline.log'), encoding='utf-8', errors='replace'):
    m = re.match(r'^(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d) konwersja c(\d+) zakończona', line)
    if m:
        CONV_END = dt.datetime.strptime(m.group(1), '%Y-%m-%d %H:%M:%S').replace(tzinfo=UTC)
M['conversion_end'] = CONV_END.isoformat() if CONV_END else None

fig, ax = plt.subplots(figsize=(10, 4.4))
cols = {'L0': C1, 'L1': C2, 'L2': C3, 'R': C4}
for l, p in phase.items():
    ax.axvspan(p['start'], p['end'], color=cols[l], alpha=0.08)
    ax.text(p['start'] + (p['end'] - p['start']) / 2, 1560, l, ha='center', color=cols[l], fontweight='bold')
ax.plot([t for t, _ in rates], [r for _, r in rates], color=INK, lw=1.6)
if CONV_END:
    ax.axvline(CONV_END, color=INK2, ls='--', lw=1)
    ax.text(CONV_END, 40, ' koniec konwersji', color=INK2, fontsize=9)
ax.set_ylim(0, 1650)
ax.set_ylabel('spraw/s (okna 15 min)')
ax.xaxis.set_major_formatter(md.DateFormatter('%H:%M', tz=UTC))
ax.set_title('Tempo ładowania w czasie (UTC, 5–6.12.2026, 3.0.4.74, 6 wątków)', loc='left', color=INK)
fig.tight_layout()
fig.savefig(os.path.join(OUT, PREFIX + 'tempo-w-czasie.png'), dpi=130)
plt.close(fig)

# ---- fazy: sześć importów
m2 = json.load(open(os.path.join(D2, 'out', 'metrics.json'), encoding='utf-8'))
p2 = {l: m2['phases'][l]['h'] for l in ('L0', 'L1', 'L2', 'R')}
m3 = json.load(open(os.path.join(D3, 'out', 'metrics.json'), encoding='utf-8'))
m4 = json.load(open(os.path.join(D4, 'out', 'metrics.json'), encoding='utf-8'))
p4 = {l: m4['phases'][l]['h'] for l in ('L0', 'L1', 'L2', 'R')}
p3 = {l: m3['phases'][l]['h'] for l in ('L0', 'L1', 'L2', 'R')}
runs = [('28–29.11 (3.0.4.61)\n3 wątki, 44 fragmenty', dict(L0=3.26, L1=1.12, L2=0.14, R=5.53)),
        ('1–2.12 (3.0.4.63)\n3 wątki, 44 fragmenty', dict(L0=3.32, L1=1.10, L2=0.19, R=5.84)),
        ('2–3.12 (3.0.4.65)\n6 wątków, 11 fragmentów', p2),
        ('3–4.12 (3.0.4.68)\n6 wątków, 11 fragmentów', p3),
        ('4.12 (3.0.4.70)\n6 wątków, 11 fragmentów', p4),
        ('5–6.12 (3.0.4.74)\n6 wątków, 11 fragmentów, L2 off', {l: phase[l]['h'] for l in phase})]
fig, ax = plt.subplots(figsize=(9, 4.8))
y = list(range(len(runs)))[::-1]
left = [0] * len(runs)
labels = {'L0': ('L0 (liście; w dwóch pierwszych importach razem z konwersją)', C1), 'L1': ('L1', C2), 'L2': ('L2', C3),
          'R': ('R (korzenie)', C4)}
for key in ('L0', 'L1', 'L2', 'R'):
    vals = [r[1][key] for r in runs]
    ax.barh(y, vals, left=left, color=labels[key][1], label=labels[key][0])
    for yy, vv, ll in zip(y, vals, left):
        if vv > 0.3:
            ax.text(ll + vv / 2, yy, '%.1f' % vv, ha='center', va='center', color='white', fontsize=9)
    left = [a + b for a, b in zip(left, vals)]
for yy, tot in zip(y, left):
    ax.text(tot + 0.1, yy, '%.1f h' % tot, va='center', color=INK, fontsize=10)
ax.set_yticks(y)
ax.set_yticklabels([r[0] for r in runs], fontsize=9)
ax.set_xlabel('godziny (czas ładowania od pierwszej grupy; bez zatorów w pierwszym imporcie)')
ax.set_xlim(0, 12.5)
ax.legend(frameon=False, fontsize=8, loc='upper center', bbox_to_anchor=(0.45, -0.2), ncol=2)
ax.set_title('Czas faz ładowania w sześciu importach', loc='left', color=INK)
fig.tight_layout()
fig.savefig(os.path.join(OUT, PREFIX + 'fazy.png'), dpi=130)
plt.close(fig)


# ---- koszt wg warstwy (z próbkowanych partii, ta sama metoda)
def cost(path, gz=False):
    op = gzip.open if gz else open
    a = collections.defaultdict(lambda: [0, 0.0])
    for b in csv.DictReader(op(path, 'rt', encoding='utf-8')):
        n = int(b['cases'])
        ms = int(b['parse_ms']) + int(b['save_ms'])
        if ms > 30000:
            continue
        a[b['layer']][0] += n
        a[b['layer']][1] += ms
    return {l: ms / n for l, (n, ms) in a.items()}


c0 = cost(os.path.join(D0, 'batches.csv.gz'), True)
c1 = cost(os.path.join(D1, 'batches.csv'))
c2 = cost(os.path.join(D2, 'batches.csv'))
c3 = cost(os.path.join(D3, 'batches.csv'))
c4 = cost(os.path.join(D4, 'batches.csv'))
c5 = cost(os.path.join(BASE, 'batches.csv'))
M['cost_ms'] = dict(import1=c0, import2=c1, import3=c2, import4=c3, import5=c4, import6=c5)
cnt = {l: phase[l]['cases'] for l in phase}
M['work_s'] = {k: sum(cnt[l] * c[l] for l in cnt) / 1000 for k, c in
               (('import1', c0), ('import2', c1), ('import3', c2), ('import4', c3), ('import5', c4), ('import6', c5))}
fig, ax = plt.subplots(figsize=(9, 3.8))
ls = ['L0', 'L1', 'L2', 'R']
x = range(4)
for c, lab, col, off in [(c0, '28–29.11, 3 wątki', C1, -0.32), (c1, '1–2.12, 3 wątki', C2, -0.16), (c2, '2–3.12 (.65), 6 wątków', C3, 0.0),
                         (c3, '3–4.12 (.68), 6 wątków', C5, 0.16), (c4, '4.12 (.70), 6 wątków', '#8c564b', 0.32),
                         (c5, '5–6.12 (.74), 6 wątków, L2 off', C4, 0.48)]:
    ax.bar([i + off for i in x], [c[l] for l in ls], 0.13, color=col, label=lab)
    for i, l in enumerate(ls):
        ax.text(i + off, c[l] + 1, '%.1f' % c[l], ha='center', fontsize=6, color=INK2)
ax.set_xticks(list(x))
ax.set_xticklabels(ls)
ax.set_ylabel('ms pracy wątku na sprawę')
ax.legend(frameon=False, fontsize=8)
ax.set_title('Koszt załadowania sprawy wg warstwy', loc='left', color=INK)
fig.tight_layout()
fig.savefig(os.path.join(OUT, PREFIX + 'koszt-wg-warstwy.png'), dpi=130)
plt.close(fig)

# ---- pamięć węzłów (tylko ten import)
mem = collections.defaultdict(list)
for line in open(os.path.join(BASE, 'mem-full.log'), encoding='utf-8'):
    m = re.match(r'^(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d) (node\d) mem=(\d+) restarty=(\d+)', line)
    if m:
        t = dt.datetime.strptime(m.group(1), '%Y-%m-%d %H:%M:%S').replace(tzinfo=UTC)
        if START <= t <= T1 + dt.timedelta(hours=1):
            mem[m.group(2)].append((t, int(m.group(3)) / 1e9, int(m.group(4))))
fig, ax = plt.subplots(figsize=(10, 3.6))
for n, c in zip(('node1', 'node2', 'node3'), (C1, C2, C3)):
    ax.plot([t for t, _, _ in mem[n]], [v for _, v, _ in mem[n]], color=c, lw=1.3, label=n)
ax.axhline(6.442, color=C4, ls='--', lw=1)
ax.text(mem['node1'][0][0], 6.5, 'limit 6 GiB', color=C4, fontsize=9)
ax.set_ylim(0, 7.2)
ax.set_ylabel('GB (memory.current kontenera)')
ax.legend(frameon=False, ncol=3, loc='lower right')
ax.xaxis.set_major_formatter(md.DateFormatter('%H:%M', tz=UTC))
ax.set_title('Pamięć węzłów Mercury w czasie importu (UTC)', loc='left', color=INK)
fig.tight_layout()
fig.savefig(os.path.join(OUT, PREFIX + 'pamiec-wezlow.png'), dpi=130)
plt.close(fig)
M['mem_max_gb'] = {n: max(v for _, v, _ in mem[n]) for n in mem}
M['mem_last_gb'] = {n: mem[n][-1][1] for n in mem}
M['mem_restarts'] = {n: max(r for _, _, r in mem[n]) for n in mem}
M['mem_max_at'] = {n: max(mem[n], key=lambda p: p[1])[0].isoformat() for n in mem}


# ---- wersje typów
def count_versions(path):
    c = collections.Counter()
    for line in open(path, encoding='utf-8'):
        p = line.rstrip('\n').split('|')
        if len(p) >= 2:
            c[p[0]] += 1
    return c


vo = count_versions(os.path.join(D0, 'vers.csv'))
v2 = count_versions(os.path.join(D1, 'vers.csv'))
v3 = count_versions(os.path.join(D2, 'vers.csv'))
v4 = count_versions(os.path.join(D3, 'vers.csv'))
v5 = count_versions(os.path.join(D4, 'vers.csv'))
vn = count_versions(os.path.join(BASE, 'vers.csv'))
FSM = 'FSMServiceOrderExtendedDetails'
M['versions'] = dict(import1=sum(vo.values()), import2=sum(v2.values()), import3=sum(v3.values()), import4=sum(v4.values()), import5=sum(v5.values()), import6=sum(vn.values()),
                     types6=len(vn), types_with_1_import6=sum(1 for c in vn.values() if c == 1), max6=max(vn.values()),
                     fsm_ext=dict(import1=vo[FSM], import2=v2[FSM], import3=v3[FSM], import4=v4[FSM], import5=v5[FSM], import6=vn[FSM]),
                     dist6=dict(sorted(collections.Counter(vn.values()).items())),
                     top6=[(k, c) for k, c in vn.most_common(6)],
                     diff_vs_import5={k: (v5.get(k, 0), vn.get(k, 0)) for k in sorted(set(v5) | set(vn)) if v5.get(k, 0) != vn.get(k, 0)})
top = sorted(set(vo) | set(v2) | set(v3) | set(v4) | set(v5) | set(vn), key=lambda k: -max(vo.get(k, 0), v2.get(k, 0), v3.get(k, 0), v4.get(k, 0), v5.get(k, 0), vn.get(k, 0)))[:14]
fig, ax = plt.subplots(figsize=(8.5, 6.8))
yy = list(range(len(top)))[::-1]
for off, c, lab, col in ((0.40, vo, 'import 28–29.11 (%d wersji)' % sum(vo.values()), C1),
                         (0.24, v2, 'import 1–2.12 (%d)' % sum(v2.values()), C2),
                         (0.08, v3, 'import 2–3.12, .65 (%d)' % sum(v3.values()), C3),
                         (-0.08, v4, 'import 3–4.12, .68 (%d)' % sum(v4.values()), C5),
                         (-0.24, v5, 'import 4.12, .70 (%d)' % sum(v5.values()), '#8c564b'),
                         (-0.40, vn, 'import 5–6.12, .74 (%d)' % sum(vn.values()), C4)):
    ax.barh([i + off for i in yy], [c.get(k, 0) for k in top], 0.14, color=col, label=lab)
ax.set_yticks(yy)
ax.set_yticklabels(top, fontsize=8)
ax.set_xlabel('liczba wersji typu po imporcie')
ax.legend(frameon=False, loc='lower right', fontsize=8)
ax.set_title('Wersje typów: 14 typów o największej liczbie wersji', loc='left', color=INK)
fig.tight_layout()
fig.savefig(os.path.join(OUT, PREFIX + 'wersje-typow.png'), dpi=130)
plt.close(fig)

ev = []
for line in open(os.path.join(BASE, 'types-time.csv'), encoding='utf-8'):
    p = line.rstrip('\n').split('|')
    if len(p) == 3:
        t = dt.datetime.strptime(p[2], '%Y-%m-%d %H:%M:%S').replace(tzinfo=UTC)
        if t >= START:
            ev.append((t, p[0]))
ev.sort()
fsm = [(t, i + 1) for i, (t, n) in enumerate([e for e in ev if e[1] == FSM])]
tot = [(t, i + 1) for i, (t, n) in enumerate(ev)]
M['versions']['created_in_import6'] = len(ev)
fig, ax = plt.subplots(figsize=(10, 3.6))
ax.step([t for t, _ in tot], [c for _, c in tot], where='post', color=INK, label='wszystkie typy (wersje utworzone w imporcie)')
if fsm:
    ax.step([t for t, _ in fsm], [c for _, c in fsm], where='post', color=C4, label=FSM)
ax.xaxis.set_major_formatter(md.DateFormatter('%H:%M', tz=UTC))
ax.set_ylabel('liczba wersji (narastająco)')
ax.legend(frameon=False, loc='upper left')
ax.set_title('Narastanie wersji typów w czasie importu (UTC)', loc='left', color=INK)
fig.tight_layout()
fig.savefig(os.path.join(OUT, PREFIX + 'wersje-w-czasie.png'), dpi=130)
plt.close(fig)

json.dump(M, open(os.path.join(OUT, 'metrics.json'), 'w'), indent=1, ensure_ascii=False, default=str)
print(json.dumps(M, indent=1, ensure_ascii=False, default=str))
