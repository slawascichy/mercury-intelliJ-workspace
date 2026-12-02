"""Analiza ponownego importu 22 mln spraw (zadanie 263, 2026-12-01/02). Dane: groups.csv, batches.csv (z parse.py), vers.csv (stan
typów po imporcie), types-time.csv (nazwa|wersja|from_date), ../../257-.../analiza-importu/vers.csv (stan sprzed poprawek).
Wynik: out/*.png, out/metrics.json."""
import csv, json, os, collections, gzip, datetime as dt
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.dates as md

BASE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(BASE, 'out')
os.makedirs(OUT, exist_ok=True)
OLDDIR = os.path.join(BASE, '..', '..', '257-Test-porównawczy-dla-indeksu-Lucene-9', 'analiza-importu')
INK, INK2, GRID = '#222222', '#666666', '#dddddd'
C1, C2, C3, C4 = '#1f77b4', '#ff7f0e', '#2ca02c', '#d62728'
UTC = dt.timezone.utc
plt.rcParams.update({'font.size': 10, 'axes.edgecolor': INK2, 'axes.labelcolor': INK, 'xtick.color': INK2, 'ytick.color': INK2,
                     'axes.spines.top': False, 'axes.spines.right': False, 'axes.grid': True, 'grid.color': GRID})

G = []
for r in csv.DictReader(open(os.path.join(BASE, 'groups.csv'), encoding='utf-8')):
    t0 = dt.datetime.fromisoformat(r['start_utc'])
    el = int(r['elapsed_s'])
    G.append(dict(layer=r['layer'], node=r['node'], t0=t0, t1=t0 + dt.timedelta(seconds=el), el=el, cases=int(r['cases'])))
T0 = min(g['t0'] for g in G)
T1 = max(g['t1'] for g in G)
M = dict(start=T0.isoformat(), end=T1.isoformat(), wall_h=(T1 - T0).total_seconds() / 3600, cases=sum(g['cases'] for g in G))
M['avg_rate'] = M['cases'] / (T1 - T0).total_seconds()

# ---- 1. tempo w oknach 15 min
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
phase = {}
for l in ('L0', 'L1', 'L2', 'R'):
    x = [g for g in G if g['layer'] == l]
    a, b = min(g['t0'] for g in x), max(g['t1'] for g in x)
    n = sum(g['cases'] for g in x)
    phase[l] = dict(start=a, end=b, h=(b - a).total_seconds() / 3600, cases=n, rate=n / (b - a).total_seconds())
M['phases'] = {k: dict(start=v['start'].isoformat(), end=v['end'].isoformat(), h=v['h'], cases=v['cases'], rate=v['rate'])
               for k, v in phase.items()}
v = sorted(r for _, r in rates)
M['win15'] = dict(median=v[len(v) // 2], p10=v[len(v) // 10], p90=v[len(v) * 9 // 10], max=v[-1])
CONV_END = dt.datetime(2026, 12, 1, 22, 16, 28, tzinfo=UTC)

fig, ax = plt.subplots(figsize=(10, 4.2))
cols = {'L0': C1, 'L1': C2, 'L2': C3, 'R': C4}
for l, p in phase.items():
    ax.axvspan(p['start'], p['end'], color=cols[l], alpha=0.08)
    ax.text(p['start'] + (p['end'] - p['start']) / 2, 960, l, ha='center', color=cols[l], fontweight='bold')
ax.plot([t for t, _ in rates], [r for _, r in rates], color=INK, lw=1.6)
ax.axvline(CONV_END, color=INK2, ls='--', lw=1)
ax.text(CONV_END, 20, ' koniec konwersji', color=INK2, fontsize=9)
ax.set_ylim(0, 1000)
ax.set_ylabel('spraw/s (okna 15 min)')
ax.xaxis.set_major_formatter(md.DateFormatter('%H:%M', tz=UTC))
ax.set_title('Tempo ładowania w czasie (UTC, 1–2.12.2026)', loc='left', color=INK)
fig.tight_layout()
fig.savefig(os.path.join(OUT, 'import-22m-2026-12-01-tempo-w-czasie.png'), dpi=130)
plt.close(fig)


# ---- 2. koszt wg warstwy: nowy vs stary import (ta sama metoda)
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


oldc = cost(os.path.join(OLDDIR, 'batches.csv.gz'), True)
newc = cost(os.path.join(BASE, 'batches.csv'))
M['cost_ms'] = dict(old=oldc, new=newc)
cnt = {l: phase[l]['cases'] for l in phase}
M['work_s'] = dict(old=sum(cnt[l] * oldc[l] for l in cnt) / 1000, new=sum(cnt[l] * newc[l] for l in cnt) / 1000)
fig, ax = plt.subplots(figsize=(7, 3.6))
ls = ['L0', 'L1', 'L2', 'R']
x = range(4)
ax.bar([i - 0.2 for i in x], [oldc[l] for l in ls], 0.4, color=C1, label='import 28–29.11 (przed poprawkami)')
ax.bar([i + 0.2 for i in x], [newc[l] for l in ls], 0.4, color=C2, label='import 1–2.12 (3.0.4.63)')
for i, l in enumerate(ls):
    ax.text(i - 0.2, oldc[l] + 1, '%.1f' % oldc[l], ha='center', fontsize=8, color=INK2)
    ax.text(i + 0.2, newc[l] + 1, '%.1f' % newc[l], ha='center', fontsize=8, color=INK2)
ax.set_xticks(list(x))
ax.set_xticklabels(ls)
ax.set_ylabel('ms pracy wątku na sprawę')
ax.legend(frameon=False)
ax.set_title('Koszt załadowania sprawy wg warstwy', loc='left', color=INK)
fig.tight_layout()
fig.savefig(os.path.join(OUT, 'import-22m-2026-12-01-koszt-wg-warstwy.png'), dpi=130)
plt.close(fig)


# ---- 3. wersje typów: stan przed i po
def count_versions(path):
    c = collections.Counter()
    for line in open(path, encoding='utf-8'):
        p = line.rstrip('\n').split('|')
        if len(p) >= 2:
            c[p[0]] += 1
    return c


vo, vn = count_versions(os.path.join(OLDDIR, 'vers.csv')), count_versions(os.path.join(BASE, 'vers.csv'))
M['versions'] = dict(old_total=sum(vo.values()), new_total=sum(vn.values()), old_types=len(vo), new_types=len(vn),
                     new_without_fsm_ext=sum(vn.values()) - vn['FSMServiceOrderExtendedDetails'],
                     old_max=max(vo.values()), old_types_with_1=sum(1 for c in vo.values() if c == 1),
                     new_types_with_1=sum(1 for c in vn.values() if c == 1))
top = sorted(set(vo) | set(vn), key=lambda k: -max(vo.get(k, 0), vn.get(k, 0)))[:15]
fig, ax = plt.subplots(figsize=(8, 5.2))
y = list(range(len(top)))[::-1]
ax.barh([i + 0.2 for i in y], [vo.get(k, 0) for k in top], 0.4, color=C1, label='przed poprawkami (%d wersji)' % sum(vo.values()))
ax.barh([i - 0.2 for i in y], [vn.get(k, 0) for k in top], 0.4, color=C2, label='po poprawkach (%d wersji)' % sum(vn.values()))
ax.set_yticks(y)
ax.set_yticklabels(top, fontsize=8)
ax.set_xlabel('liczba wersji typu po imporcie')
ax.legend(frameon=False, loc='lower right')
ax.set_title('Wersje typów: 15 typów o największej liczbie wersji', loc='left', color=INK)
fig.tight_layout()
fig.savefig(os.path.join(OUT, 'import-22m-2026-12-01-wersje-typow.png'), dpi=130)
plt.close(fig)

# ---- 4. narastanie wersji w czasie
ev = []
for line in open(os.path.join(BASE, 'types-time.csv'), encoding='utf-8'):
    n, ver, d = line.rstrip('\n').split('|')
    t = dt.datetime.strptime(d, '%Y-%m-%d %H:%M:%S').replace(tzinfo=UTC)
    if t >= dt.datetime(2026, 12, 1, 18, 30, tzinfo=UTC):
        ev.append((t, n))
ev.sort()
tot = [(t, i + 1) for i, (t, n) in enumerate(ev)]
fsm = []
k = 0
for t, n in ev:
    if n == 'FSMServiceOrderExtendedDetails':
        k += 1
        fsm.append((t, k))
fig, ax = plt.subplots(figsize=(10, 3.8))
ax.step([t for t, _ in tot], [c for _, c in tot], where='post', color=INK, label='wszystkie typy (wersje utworzone w imporcie)')
ax.step([t for t, _ in fsm], [c for _, c in fsm], where='post', color=C4, label='FSMServiceOrderExtendedDetails')
ax.xaxis.set_major_formatter(md.DateFormatter('%H:%M', tz=UTC))
ax.set_ylabel('liczba wersji (narastająco)')
ax.legend(frameon=False, loc='upper left')
ax.set_title('Narastanie wersji typów w czasie importu (UTC)', loc='left', color=INK)
fig.tight_layout()
fig.savefig(os.path.join(OUT, 'import-22m-2026-12-01-wersje-w-czasie.png'), dpi=130)
plt.close(fig)
M['versions']['created_in_import'] = len(ev)
M['versions']['fsm_ext'] = k
if fsm:
    M['versions']['fsm_ext_first'] = fsm[0][0].isoformat()
    M['versions']['fsm_ext_last'] = fsm[-1][0].isoformat()
    M['versions']['fsm_ext_after_2315'] = sum(1 for t, _ in fsm if t >= dt.datetime(2026, 12, 1, 23, 15, tzinfo=UTC))
json.dump(M, open(os.path.join(OUT, 'metrics.json'), 'w'), indent=1, ensure_ascii=False, default=str)
print(json.dumps(M, indent=1, ensure_ascii=False, default=str))
