"""Analiza importu 257 (22 mln spraw): tempo w czasie, koszt sprawy a jej struktura, test szacowania czasu do końca.
Wejście: groups.csv, batches.csv (parse.py), db-sizes.csv, db-types.csv, db-refs.csv. Wyjście: out/*.png, out/metrics.json."""
import csv, json, os, re, collections, datetime as dt
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.dates as mdates

BASE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(BASE, 'out')
os.makedirs(OUT, exist_ok=True)
UTC = dt.timezone.utc

# ---- kolory (paleta referencyjna skilla dataviz: miejsca 1-3 i 8), neutralne tło
BLUE, ORANGE, AQUA, RED = '#257de0', '#f47230', '#00b894', '#ec4647'
INK, INK2, GRID, BAND = '#191919', '#666666', '#e6e6e6', '#ececec'
plt.rcParams.update({'font.size': 10, 'axes.edgecolor': '#b0b0b0', 'axes.labelcolor': INK2, 'xtick.color': INK2, 'ytick.color': INK2,
                     'axes.spines.top': False, 'axes.spines.right': False, 'axes.grid': True, 'grid.color': GRID, 'grid.linewidth': 0.8,
                     'axes.axisbelow': True, 'figure.facecolor': 'white', 'axes.facecolor': 'white', 'text.color': INK,
                     'savefig.dpi': 150, 'legend.frameon': False})

# ---------------------------------------------------------------- dane
G = []
for r in csv.DictReader(open(os.path.join(BASE, 'groups.csv'), encoding='utf-8')):
    s = dt.datetime.fromisoformat(r['start_utc']).timestamp()
    G.append(dict(gid=r['gid'], node=r['node'], layer=r['layer'], s=s, el=int(r['elapsed_s']), cases=int(r['cases']),
                  batches=int(r['batches']), bavg=int(r['batch_avg_ms']), bmax=int(r['batch_max_ms']), threads=int(r['threads'])))
G.sort(key=lambda g: g['s'])
T0 = min(g['s'] for g in G)
T1 = max(g['s'] + g['el'] for g in G)

# przestoje wywołane blokadą (obserwacja 230): partia, która stała dłużej niż minutę, wskazuje długość przestoju
# okno = [koniec grupy - czas najdłuższej partii, koniec grupy]; trzy grupy L1 stały od startu do końca
STALL_GROUPS = [g for g in G if g['bmax'] > 60000]
W = []
for g in STALL_GROUPS:
    end = g['s'] + g['el']
    W.append((max(g['s'], end - g['bmax'] / 1000.0), end))
W.sort()
merged = []
for a, b in W:
    if merged and a <= merged[-1][1] + 60:
        merged[-1] = (merged[-1][0], max(merged[-1][1], b))
    else:
        merged.append((a, b))
W = merged
STALL_ID = {id(g) for g in STALL_GROUPS}


def overlap(a, b, wins):
    return sum(max(0.0, min(b, y) - max(a, x)) for x, y in wins)


def active(a, b):
    return (b - a) - overlap(a, b, W)


def tstr(t):
    return dt.datetime.fromtimestamp(t, UTC).strftime('%d.%m %H:%M')


stall_total = sum(b - a for a, b in W)
wall = T1 - T0
total_cases = sum(g['cases'] for g in G)
M = dict(start=tstr(T0), end=tstr(T1), wall_h=wall / 3600, stall_h=stall_total / 3600, active_h=(wall - stall_total) / 3600,
         cases=total_cases, avg_rate_active=total_cases / (wall - stall_total), avg_rate_wall=total_cases / wall,
         stalls=[(tstr(a), tstr(b), (b - a) / 60) for a, b in W], groups=len(G))

# ---------------------------------------------------------------- 1. tempo w czasie
BIN = 900
n = int((T1 - T0) // BIN) + 1
tot = np.zeros(n)
bynode = {nd: np.zeros(n) for nd in ('node1', 'node2', 'node3')}
for g in G:
    if id(g) in STALL_ID and g['bmax'] > 600000 and g['cases'] < 100:
        continue  # grupy, które stały od startu i załadowały kilkadziesiąt spraw po odblokowaniu
    end = g['s'] + max(g['el'], 1)
    st = g['s']
    if id(g) in STALL_ID:
        st = max(g['s'], end - max(g['el'] - g['bmax'] / 1000.0, 1))  # ładowanie po przestoju
    for i in range(int((st - T0) // BIN), int((end - T0) // BIN) + 1):
        lo, hi = max(st, T0 + i * BIN), min(end, T0 + (i + 1) * BIN)
        if hi > lo and i < n:
            v = g['cases'] * (hi - lo) / max(end - st, 1)
            tot[i] += v
            bynode[g['node']][i] += v
rate = tot / BIN
times = [dt.datetime.fromtimestamp(T0 + (i + 0.5) * BIN, UTC) for i in range(n)]
cum = np.cumsum(tot)

fig, (a1, a2) = plt.subplots(2, 1, figsize=(10, 6.2), sharex=True, gridspec_kw={'height_ratios': [3, 2]})
for a, b in W:
    for ax in (a1, a2):
        ax.axvspan(dt.datetime.fromtimestamp(a, UTC), dt.datetime.fromtimestamp(b, UTC), color=BAND, zorder=0)
a1.step(times, rate, where='mid', color=BLUE, lw=1.6)
a1.set_ylabel('spraw/s (3 węzły razem)')
a1.set_ylim(0, 1100)
a1.set_title('Tempo ładowania w czasie (okna 15 min, czas UTC)', loc='left', color=INK)
big = max(W, key=lambda w: w[1] - w[0])
a1.text(dt.datetime.fromtimestamp((big[0] + big[1]) / 2, UTC), 520, 'zator (blokada, %.1f h)' % ((big[1] - big[0]) / 3600), ha='center', color=INK2)
a2.plot(times, cum / 1e6, color=BLUE, lw=1.6)
a2.set_ylabel('załadowane, mln spraw')
a2.set_ylim(0, 23)
a2.xaxis.set_major_formatter(mdates.DateFormatter('%d.%m\n%H:%M'))
a2.xaxis.set_major_locator(mdates.HourLocator(interval=3))
fig.text(0.01, 0.005, 'Szare pasy: przestoje wywołane blokadą w bazie (pominięte w statystykach).', color=INK2, fontsize=8.5)
fig.tight_layout(rect=(0, 0.02, 1, 1))
fig.savefig(os.path.join(OUT, 'import-22m-tempo-w-czasie.png'))
plt.close(fig)
act = [i for i in range(n) if active(T0 + i * BIN, T0 + (i + 1) * BIN) > 0.9 * BIN]
M['rate_active_p10'] = float(np.percentile(rate[act], 10))
M['rate_active_median'] = float(np.median(rate[act]))
M['rate_active_p90'] = float(np.percentile(rate[act], 90))
M['rate_active_max'] = float(rate[act].max())

# tempo w kolejnych godzinach działania (bez przestojów), zestawienie do tabeli
hours = collections.OrderedDict()
for i in act:
    h = dt.datetime.fromtimestamp(T0 + i * BIN, UTC).strftime('%d.%m %H:00')
    hours.setdefault(h, []).append(rate[i])
M['hourly'] = [(h, float(np.mean(v)), len(v)) for h, v in hours.items()]

# ---------------------------------------------------------------- batches, typy, rozmiary
Bt = list(csv.DictReader(open(os.path.join(BASE, 'batches.csv'), encoding='utf-8')))
for r in Bt:
    for k in ['batch', 'cases', 'parse_ms', 'save_ms', 'cases_so_far']:
        r[k] = int(r[k])
Bt = [r for r in Bt if r['cases'] == 40 and r['save_ms'] < 30000]
SIZE, REF, CNT = {}, {}, {}
for line in open(os.path.join(BASE, 'db-sizes.csv'), encoding='utf-8'):
    p = line.strip().split(',')
    if len(p) == 6:
        SIZE[p[0]] = dict(text=int(p[3]), nonnull=float(p[4]), stored=int(p[2]))
for line in open(os.path.join(BASE, 'db-refs.csv'), encoding='utf-8'):
    p = line.strip().split(',')
    if len(p) == 4 and p[1].isdigit():
        REF[p[0]] = float(p[3])
for line in open(os.path.join(BASE, 'db-types.csv'), encoding='utf-8'):
    p = line.strip().split(',')
    if len(p) == 3 and p[2].isdigit():
        CNT[p[0]] = CNT.get(p[0], 0) + int(p[2])

cost = collections.defaultdict(list)  # (warstwa, typ) -> ms na sprawę
for r in Bt:
    cost[(r['layer'], r['type'])].append((r['save_ms'] + r['parse_ms']) / 40.0)
lay = collections.defaultdict(list)
for r in Bt:
    lay[r['layer']].append((r['save_ms'] + r['parse_ms']) / 40.0)
M['layer_ms'] = {l: dict(median=float(np.median(v)), p10=float(np.percentile(v, 10)), p90=float(np.percentile(v, 90)), n=len(v)) for l, v in lay.items()}
gl = collections.defaultdict(lambda: dict(groups=0, cases=0, rates=[]))
for g in G:
    if id(g) in STALL_ID or g['el'] < 20:
        continue
    d = gl[g['layer']]
    d['groups'] += 1
    d['cases'] += g['cases']
    d['rates'].append(g['cases'] / g['el'])
M['layer_groups'] = {l: dict(groups=d['groups'], cases=d['cases'], median_rate=float(np.median(d['rates']))) for l, d in gl.items()}
M['layer_cases_all'] = {l: sum(g['cases'] for g in G if g['layer'] == l) for l in ('L0', 'L1', 'L2', 'R')}

# ---------------------------------------------------------------- 2a. tempo grup wg warstwy
fig, ax = plt.subplots(figsize=(8, 4.2))
order = ['L0', 'R', 'L1', 'L2']
rng = np.random.default_rng(7)
for i, l in enumerate(order):
    v = [g['cases'] / g['el'] for g in G if g['layer'] == l and id(g) not in STALL_ID and g['el'] >= 20]
    ax.scatter(i + rng.uniform(-0.18, 0.18, len(v)), v, s=9, color=BLUE, alpha=0.35, linewidths=0)
    ax.hlines(np.median(v), i - 0.3, i + 0.3, color=ORANGE, lw=2.5)
    ax.text(i + 0.33, np.median(v), '%.0f' % np.median(v), va='center', color=INK, fontsize=9)
ax.set_xticks(range(4))
ax.set_xticklabels(['L0\n(bez podsother)'.replace('podsother', 'podspraw'), 'R\n(korzenie)', 'L1\n(rodzice L0)', 'L2\n(rodzice L1)'])
ax.set_ylabel('spraw/s na węzeł (jedna grupa = jeden punkt)')
ax.set_title('Tempo grup ładowania wg warstwy (pomarańczowo: mediana)', loc='left')
ax.set_ylim(0, 420)
fig.tight_layout()
fig.savefig(os.path.join(OUT, 'import-22m-tempo-wg-warstwy.png'))
plt.close(fig)

# ---------------------------------------------------------------- 2b. koszt sprawy a liczba referencji
pts = []
for (l, t), v in cost.items():
    if len(v) >= 10:
        ref = 0.0 if l == 'L0' else REF.get(t, 0.0)
        pts.append(dict(layer=l, type=t, n=len(v), ms=float(np.median(v)), ref=ref, text=SIZE.get(t, {}).get('text'), nonnull=SIZE.get(t, {}).get('nonnull')))
x = np.array([p['ref'] for p in pts])
y = np.array([p['ms'] for p in pts])
w = np.array([p['n'] for p in pts], float)
A = np.vstack([np.ones_like(x), x]).T
coef = np.linalg.lstsq(A * np.sqrt(w)[:, None], y * np.sqrt(w), rcond=None)[0]
pred = A @ coef
r2 = 1 - ((y - pred) ** 2 * w).sum() / (((y - np.average(y, weights=w)) ** 2) * w).sum()
keep = np.array([p['type'] != 'FSMServiceOrder' for p in pts])
coef2 = np.linalg.lstsq((A * np.sqrt(w)[:, None])[keep], (y * np.sqrt(w))[keep], rcond=None)[0]
pred2 = A[keep] @ coef2
r2b = 1 - ((y[keep] - pred2) ** 2 * w[keep]).sum() / (((y[keep] - np.average(y[keep], weights=w[keep])) ** 2) * w[keep]).sum()
M['fit_ref'] = dict(a=float(coef[0]), b=float(coef[1]), r2=float(r2), points=len(pts), a_without=float(coef2[0]), b_without=float(coef2[1]), r2_without=float(r2b))
M['batches_total'] = sum(g['batches'] for g in G)

fig, ax = plt.subplots(figsize=(8.6, 5))
cmap = {'R': BLUE, 'L0': AQUA, 'L1': ORANGE, 'L2': RED}
for l in ['R', 'L0', 'L1', 'L2']:
    sub = [p for p in pts if p['layer'] == l]
    ax.scatter([p['ref'] for p in sub], [p['ms'] for p in sub], s=[20 + 100 * (p['n'] / max(q['n'] for q in pts)) ** 0.5 for p in sub], color=cmap[l],
               alpha=0.85, edgecolors='white', linewidths=1.2, label=l, zorder=3)
xs = np.linspace(0, 8, 50)
ax.plot(xs, coef[0] + coef[1] * xs, color=INK2, lw=1.2, ls='--', zorder=2)
ax.text(5.3, coef[0] + coef[1] * 5.3 - 9, 'ms/sprawę = %.1f + %.1f × referencje\n(R² = %.2f)' % (coef[0], coef[1], r2), color=INK2, fontsize=9)
for p in pts:
    if p['n'] >= 250 and (p['ms'] > 20 or p['ref'] > 5):
        ax.annotate(p['type'], (p['ref'], p['ms']), textcoords='offset points', xytext=(6, 4), fontsize=8, color=INK)
ax.set_xlabel('średnia liczba podspraw (referencji) na sprawę danego typu')
ax.set_ylabel('czas ładowania jednej sprawy, ms (mediana)')
ax.set_title('Koszt załadowania sprawy zależy od jej podspraw', loc='left')
ax.legend(title='warstwa', loc='upper left')
ax.set_xlim(-0.2, 8)
ax.set_ylim(0, 100)
fig.tight_layout()
fig.savefig(os.path.join(OUT, 'import-22m-koszt-a-referencje.png'))
plt.close(fig)

# ---------------------------------------------------------------- 2c. koszt sprawy a rozmiar jej wiersza (typy bez podspraw)
flat = [p for p in pts if p['ref'] == 0 and p['text'] and p['n'] >= 30]
fx = np.array([p['text'] for p in flat], float)
fy = np.array([p['ms'] for p in flat])
fw = np.array([p['n'] for p in flat], float)
slope, icpt = np.polyfit(fx, fy, 1, w=np.sqrt(fw))
rr = float(np.corrcoef(fx, fy)[0, 1])
M['fit_size'] = dict(slope_per_100b=float(slope * 100), intercept=float(icpt), pearson=rr, points=len(flat), xmin=float(fx.min()), xmax=float(fx.max()),
                     ymin=float(fy.min()), ymax=float(fy.max()))
fig, ax = plt.subplots(figsize=(8, 4.6))
ax.scatter(fx, fy, s=[20 + 90 * (v / fw.max()) ** 0.5 for v in fw], color=BLUE, alpha=0.85, edgecolors='white', linewidths=1.2, zorder=3)
xs = np.linspace(fx.min(), fx.max(), 20)
ax.plot(xs, icpt + slope * xs, color=INK2, lw=1.2, ls='--')
ax.set_xlabel('średni rozmiar wiersza sprawy w bazie, bajty (tekstowa postać wiersza igo_da_cases)')
ax.set_ylabel('czas ładowania jednej sprawy, ms (mediana)')
ax.set_title('Rozmiar samej sprawy (bez podspraw) prawie nie zmienia czasu', loc='left')
ax.set_ylim(0, 20)
ax.text(fx.min(), 18.2, 'nachylenie: %+.2f ms na 100 B, %d typów' % (slope * 100, len(flat)), color=INK2, fontsize=9)
fig.tight_layout()
fig.savefig(os.path.join(OUT, 'import-22m-koszt-a-rozmiar.png'))
plt.close(fig)

# ---------------------------------------------------------------- 2d. stabilność w czasie (dominujący typ liściowy)
gstart = {g['gid']: g['s'] for g in G}
series = collections.defaultdict(list)
for r in Bt:
    if r['layer'] == 'R' and r['type'] in ('FsmGpsPosition', 'CrsService'):
        series[r['type']].append((gstart[r['gid']], (r['save_ms'] + r['parse_ms']) / 40.0))
fig, ax = plt.subplots(figsize=(10, 4))
for a, b in W:
    ax.axvspan(dt.datetime.fromtimestamp(a, UTC), dt.datetime.fromtimestamp(b, UTC), color=BAND, zorder=0)
for typ, col in (('FsmGpsPosition', BLUE), ('CrsService', ORANGE)):
    v = sorted(series[typ])
    t = np.array([a for a, _ in v])
    y = np.array([b for _, b in v])
    bins = np.arange(T0, T1 + 1800, 1800)
    idx = np.digitize(t, bins)
    xs_, ys_ = [], []
    for k in np.unique(idx):
        sel = y[idx == k]
        if len(sel) >= 20:
            xs_.append(dt.datetime.fromtimestamp((bins[k - 1] + 900), UTC))
            ys_.append(np.median(sel))
    ax.plot(xs_, ys_, color=col, lw=1.6, label=typ)
ax.set_ylim(0, 16)
ax.set_ylabel('ms na sprawę (mediana, 30 min)')
ax.set_title('Czas ładowania typowej sprawy (warstwa R) nie rósł wraz z rozmiarem bazy', loc='left')
ax.xaxis.set_major_formatter(mdates.DateFormatter('%d.%m\n%H:%M'))
ax.xaxis.set_major_locator(mdates.HourLocator(interval=3))
ax.legend(loc='upper left', ncol=2)
fig.tight_layout()
fig.savefig(os.path.join(OUT, 'import-22m-koszt-w-czasie.png'))
plt.close(fig)
allv = [v for k, vs in series.items() for _, v in vs]
first = [v for t_, v in sorted(series['FsmGpsPosition'])][:300]
last = [v for t_, v in sorted(series['FsmGpsPosition'])][-300:]
M['drift'] = dict(first_median=float(np.median(first)), last_median=float(np.median(last)))

# ---------------------------------------------------------------- 3. model kosztu i test szacowania czasu do końca
# model: koszt grupy = sprawy * suma(udział typu w próbce partii grupy * koszt(warstwa, typ)); koszt(warstwa,typ) uczony tylko na grupach zakończonych przed chwilą t
bg = collections.defaultdict(list)
for r in Bt:
    bg[r['gid']].append(r)
gend = {g['gid']: g['s'] + g['el'] for g in G}


def build_cost(t):
    c, lc = collections.defaultdict(list), collections.defaultdict(list)
    for gid, rows in bg.items():
        if gend[gid] <= t:
            for r in rows:
                v = (r['save_ms'] + r['parse_ms']) / 40.0
                c[(r['layer'], r['type'])].append(v)
                lc[r['layer']].append(v)
    cm = {k: float(np.mean(v)) for k, v in c.items() if len(v) >= 5}
    lm = {k: float(np.mean(v)) for k, v in lc.items() if len(v) >= 5}
    allm = float(np.mean([x for v in lc.values() for x in v])) if lc else 10.0
    return cm, lm, allm


def group_cost(g, cm, lm, allm):
    rows = bg.get(g['gid'])
    if not rows:
        return g['cases'] * lm.get(g['layer'], allm)
    tot_ = 0.0
    for r in rows:
        tot_ += cm.get((r['layer'], r['type']), lm.get(r['layer'], allm))
    return g['cases'] * tot_ / len(rows)


def real_cost_ms(g):
    return g['batches'] * g['bavg']  # czas pracy wątków; dla grup z przestojem pomniejszony o przestój
for g in G:
    stall_s = (g['bmax'] - g['bavg']) / 1000.0 if id(g) in STALL_ID else 0
    g['work_ms'] = max(g['batches'] * g['bavg'] - stall_s * 1000.0, 0)

# rzeczywisty czas aktywny do końca
def true_remaining(t):
    return active(t, T1)

CONV = []
for line in open(os.path.join(BASE, 'data', 'logs', 'pipeline.log'), encoding='utf-8', errors='replace'):
    m = re.match(r'^(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d) konwersja c(\d+) zakończona', line)
    if m:
        CONV.append(dt.datetime.strptime(m.group(1), '%Y-%m-%d %H:%M:%S').replace(tzinfo=UTC).timestamp())
CONV.sort()
N_CHUNKS = len(CONV)
CAP = 9 * 1000.0  # 3 węzły x 3 wątki ladowarki, ms pracy na sekundę


def conv_remaining(t):
    done = [c for c in CONV if c <= t]
    left = N_CHUNKS - len(done)
    if left <= 0:
        return 0.0
    iv = [b - a for a, b in zip(done[:-1], done[1:])][-5:]
    per = float(np.median(iv)) if iv else 300.0
    return left * per


test_times = [T0 + 3600 * 1.5 + i * 900 for i in range(int((T1 - T0 - 3600 * 2) // 900))]
out = []
cache_model = {}
for t in test_times:
    if overlap(t - 300, t, W) > 0:
        continue
    loaded = sum(g['cases'] for g in G if g['s'] + g['el'] <= t)
    # tempo z ostatnich 15 min (jak dotąd w lu2hgdb-full.sh status)
    prev = t - 900
    c_prev = 0.0
    for g in G:
        a, b = g['s'], g['s'] + max(g['el'], 1)
        if b <= prev or a >= t:
            continue
        if id(g) in STALL_ID and g['cases'] < 100:
            continue
        c_prev += g['cases'] * overlap(prev, t, [(a, b)]) / (b - a) if id(g) not in STALL_ID else 0
    rate_old = max(c_prev / 900.0, 1e-9)
    remaining_cases = total_cases - loaded
    eta_old = remaining_cases / rate_old
    # model kosztu + tempo wyrażone w jednostkach kosztu z ostatnich 2 godzin (tylko 5-minutowe okna z postępem)
    key = int(t // 3600)
    if key not in cache_model:
        cache_model[key] = build_cost(t)
    cm, lm, allm = cache_model[key]
    rem_cost = 0.0
    for g in G:
        a, b = g['s'], g['s'] + max(g['el'], 1)
        if b <= t:
            continue
        pc = group_cost(g, cm, lm, allm)
        frac = 1.0 if a >= t else 1 - overlap(a, t, [(a, b)]) / (b - a)
        rem_cost += pc * frac
    # tempo kosztu: koszt zrealizowany w oknach 5 min z ostatnich 2 h
    bins_r = []
    for k in range(24):
        a5, b5 = t - 7200 + k * 300, t - 7200 + (k + 1) * 300
        if a5 < T0:
            continue
        done = 0.0
        for g in G:
            a, b = g['s'], g['s'] + max(g['el'], 1)
            if b <= a5 or a >= b5 or id(g) in STALL_ID:
                continue
            done += group_cost(g, cm, lm, allm) * overlap(a5, b5, [(a, b)]) / (b - a)
        bins_r.append(done / 300.0)
    good = [v for v in bins_r if v > 0.1 * (np.median(bins_r) if bins_r else 0)]
    rate_cost = float(np.mean(good)) if good else 1e-9
    eta_new = rem_cost / max(rate_cost, 1e-9)
    tc = conv_remaining(t)
    rmax = max(0.9 * CAP, max(bins_r) if bins_r else 0)
    left = rem_cost - rate_cost * tc
    eta_cap = tc + max(left, 0) / rmax if tc > 0 else rem_cost / rmax
    if left <= 0 and tc > 0:
        eta_cap = rem_cost / max(rate_cost, 1e-9)
    out.append((t, true_remaining(t), eta_old, eta_new, eta_cap))

tt = np.array([o[0] for o in out])
tr = np.array([o[1] for o in out]) / 3600
eo = np.array([o[2] for o in out]) / 3600
en = np.array([o[3] for o in out]) / 3600
ec = np.array([o[4] for o in out]) / 3600
M['eta'] = dict(points=len(out),
                mae_old_h=float(np.mean(np.abs(eo - tr))), mae_new_h=float(np.mean(np.abs(en - tr))),
                mape_old=float(np.mean(np.abs(eo - tr) / np.maximum(tr, 0.25))), mape_new=float(np.mean(np.abs(en - tr) / np.maximum(tr, 0.25))),
                first_true=float(tr[0]), first_old=float(eo[0]), first_new=float(en[0]), start_t=tstr(tt[0]))
M['eta'].update(mae_cap_h=float(np.mean(np.abs(ec - tr))), mape_cap=float(np.mean(np.abs(ec - tr) / np.maximum(tr, 0.25))), first_cap=float(ec[0]))
M['eta']['by_period'] = {}
for name, sel in (('przed przestojem', [i for i, t in enumerate(tt) if t < W[0][0]]), ('po przestoju', [i for i, t in enumerate(tt) if t > W[0][1]])):
    if sel:
        M['eta']['by_period'][name] = dict(n=len(sel), old=float(np.mean(np.abs(eo[sel] - tr[sel]))), cost=float(np.mean(np.abs(en[sel] - tr[sel]))), cap=float(np.mean(np.abs(ec[sel] - tr[sel]))))
mid = [i for i in range(len(out)) if 0.25 < tr[i]]
M['eta']['mape_old_core'] = float(np.mean([abs(eo[i] - tr[i]) / tr[i] for i in mid]))
M['eta']['mape_new_core'] = float(np.mean([abs(en[i] - tr[i]) / tr[i] for i in mid]))

fig, ax = plt.subplots(figsize=(10, 4.6))
def gapped(vals):
    xs_, ys_ = [], []
    for i, t in enumerate(tt):
        if i and t - tt[i - 1] > 1800:
            xs_.append(dt.datetime.fromtimestamp(t - 1, UTC)); ys_.append(np.nan)
        xs_.append(dt.datetime.fromtimestamp(t, UTC)); ys_.append(vals[i])
    return xs_, ys_

for a, b in W:
    ax.axvspan(dt.datetime.fromtimestamp(a, UTC), dt.datetime.fromtimestamp(b, UTC), color=BAND, zorder=0)
ax.plot(*gapped(tr), color=INK, lw=2, label='rzeczywisty pozostały czas pracy')
ax.plot(*gapped(eo), color=ORANGE, lw=1.4, label='szacunek dotychczasowy (spraw pozostałych / tempo z 15 min)')
ax.plot(*gapped(en), color=AQUA, lw=1.2, label='model kosztu, tempo z ostatnich 2 h')
ax.plot(*gapped(ec), color=BLUE, lw=1.8, label='model kosztu i przepustowości (z końcem konwersji)')
ax.set_ylim(0, 35)
ax.set_ylabel('godziny do końca (bez przestojów)')
ax.set_title('Szacowany czas do końca ładowania: dotychczasowy a z modelu kosztu', loc='left')
ax.xaxis.set_major_formatter(mdates.DateFormatter('%d.%m\n%H:%M'))
ax.xaxis.set_major_locator(mdates.HourLocator(interval=3))
ax.legend(loc='upper right', fontsize=8.5)
fig.tight_layout()
fig.savefig(os.path.join(OUT, 'import-22m-szacowanie-czasu.png'))
plt.close(fig)

# parametry modelu do skryptu
params = {}
for (l, t), v in cost.items():
    if len(v) >= 5:
        params['%s|%s' % (l, t)] = round(float(np.mean(v)), 2)
M['model_params_count'] = len(params)
json.dump(dict(per_type=params, per_layer={l: round(float(np.mean(v)), 2) for l, v in lay.items()}), open(os.path.join(OUT, 'model-params.json'), 'w'), indent=1)
M['types_top'] = sorted([dict(layer=p['layer'], type=p['type'], n=p['n'], ms=round(p['ms'], 1), ref=p['ref'], text=p['text']) for p in pts], key=lambda p: -p['n'])[:14]
json.dump(M, open(os.path.join(OUT, 'metrics.json'), 'w'), indent=1, ensure_ascii=False)
print(json.dumps({k: v for k, v in M.items() if k not in ('hourly', 'types_top')}, indent=1, ensure_ascii=False))
