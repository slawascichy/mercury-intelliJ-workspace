"""Test eta.py na odtworzonym stanie poda z importu 257 (po zakończeniu konwersji, gdy cała kolejka jest znana).
Dla momentu T: logi ładowarek zakończone przed T, pipeline.log do T, a grupy po T jako części w kolejce (manifesty z liczbą spraw)."""
import csv, collections, datetime as dt, json, os, shutil, subprocess, sys, zipfile

BASE = os.path.dirname(os.path.abspath(__file__))
ETA = r'D:\workspace\git\mercury-cmd\mercury-lu2hgdb\cluster\eta.py'
UTC = dt.timezone.utc
M = json.load(open(os.path.join(BASE, 'out', 'metrics.json'), encoding='utf-8'))


def parse(s):
    d, hm = s.split(' ')
    day, mon = d.split('.')
    h, m = hm.split(':')
    return dt.datetime(2026, int(mon), int(day), int(h), int(m), tzinfo=UTC).timestamp()


W = [(parse(a), parse(b)) for a, b, _ in M['stalls']]
groups = list(csv.DictReader(open(os.path.join(BASE, 'groups.csv'), encoding='utf-8')))
for g in groups:
    g['s'] = dt.datetime.fromisoformat(g['start_utc']).timestamp()
    g['el'] = int(g['elapsed_s'])
    g['cases'] = int(g['cases'])
T1 = max(g['s'] + g['el'] for g in groups)
mix = collections.defaultdict(lambda: collections.Counter())
for r in csv.DictReader(open(os.path.join(BASE, 'batches.csv'), encoding='utf-8')):
    mix[r['gid']][r['type']] += 1


def active(a, b):
    return (b - a) - sum(max(0, min(b, y) - max(a, x)) for x, y in W)


def build(T, root):
    if os.path.exists(root):
        shutil.rmtree(root)
    logs = os.path.join(root, 'logs')
    queue = os.path.join(root, 'zip', 'queue')
    os.makedirs(logs)
    os.makedirs(queue)
    src = os.path.join(BASE, 'data', 'logs')
    for g in groups:
        end = g['s'] + g['el']
        fn = 'load-%s.log' % g['gid']
        if end <= T:
            shutil.copy2(os.path.join(src, fn), os.path.join(logs, fn))
        else:
            # grupa jeszcze nieskończona: jej części są w kolejce (z kopią w manifeście liczby spraw)
            m = mix.get(g['gid'])
            if not m:
                continue
            tot = sum(m.values())
            for typ, k in m.items():
                d = os.path.join(queue, g['layer'], typ)
                os.makedirs(d, exist_ok=True)
                with zipfile.ZipFile(os.path.join(d, 'part-%s.zip' % g['gid']), 'w') as z:
                    z.writestr('manifest.txt', '# test\ntype=%s\ncount=%d\n' % (typ, int(round(g['cases'] * k / tot))))
    # pipeline.log do T
    pl = os.path.join(logs, 'pipeline.log')
    with open(os.path.join(src, 'pipeline.log'), encoding='utf-8', errors='replace') as f, open(pl, 'w', encoding='utf-8') as o:
        for line in f:
            try:
                t = dt.datetime.strptime(line[:19], '%Y-%m-%d %H:%M:%S').replace(tzinfo=UTC).timestamp()
            except ValueError:
                continue
            if t <= T:
                o.write(line)


def run(T, label):
    root = os.path.join(BASE, 'etatest')
    build(T, root)
    env = dict(os.environ, TZ='UTC')
    out = subprocess.run([sys.executable, ETA, '--work', root, '--nodes', '3', '--now', str(T), '--json'], capture_output=True, text=True, env=env)
    if out.returncode:
        print(out.stderr)
        return
    r = json.loads(out.stdout)
    true = active(T, T1) / 3600
    done = sum(g['cases'] for g in groups if g['s'] + g['el'] <= T)
    tot = sum(g['cases'] for g in groups)
    # tempo z 15 min (dotychczasowa metoda)
    c15 = 0.0
    for g in groups:
        a, b = g['s'], g['s'] + max(g['el'], 1)
        if b > T - 900 and a < T and int(g['batch_max_ms']) < 60000:
            c15 += g['cases'] * max(0, min(b, T) - max(a, T - 900)) / (b - a)
    old = (tot - done) / max(c15 / 900.0, 1e-9) / 3600
    print('%-26s rzeczywiste %5.2f h | dotychczasowe %6.2f h | eta.py %5.2f h (zakres %s..%s) | spraw %d (%d wg logu)' % (
        label, true, old, r['eta_s'] / 3600, '%.2f' % (r['eta_fast_s'] / 3600) if r.get('eta_fast_s') else '-',
        '%.2f' % (r['eta_slow_s'] / 3600) if r.get('eta_slow_s') else '-', r['remaining_cases'], tot - done))


for label, T in (('28.11 18:30 (L1 w toku)', parse('28.11 18:30')), ('29.11 09:40 (po zatorze)', parse('29.11 09:40')),
                 ('29.11 11:00', parse('29.11 11:00')), ('29.11 13:00', parse('29.11 13:00')), ('29.11 14:30', parse('29.11 14:30')),
                 ('29.11 16:20', parse('29.11 16:20'))):
    run(T, label)
