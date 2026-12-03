# Descarga los precios de Yahoo Finance y escribe datos.json (lo ejecuta GitHub cada 15 minutos).
import csv, json, time, urllib.request, urllib.parse, datetime
from zoneinfo import ZoneInfo
NY = ZoneInfo('America/New_York')
H = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'}
def chart(sym, rng):
    u = 'https://query1.finance.yahoo.com/v8/finance/chart/' + urllib.parse.quote(sym) + '?range=' + rng + '&interval=1d'
    for _ in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers=H), timeout=20) as r:
                return json.load(r)['chart']['result'][0]
        except Exception:
            time.sleep(1.5)
    return None
def ny(ts): return datetime.datetime.fromtimestamp(ts, NY)
out, fallos = [], []
with open('empresas.csv', encoding='utf-8-sig') as f:
    lista = list(csv.DictReader(f))
for e in lista:
    r = chart(e['ticker'], '3mo')
    if not r or not r.get('timestamp'): fallos.append(e['ticker']); continue
    ts = r['timestamp']; cl = r['indicators']['quote'][0]['close']
    c = []; last_t = 0
    for t, v in zip(ts, cl):
        if v is not None: c.append(round(float(v), 4)); last_t = t
    if len(c) < 15: fallos.append(e['ticker']); continue
    c.reverse()
    o = {'t': e['ticker'], 'n': e['name'], 's': e['sector'], 'p': e['country'], 'd': ny(last_t).strftime('%Y-%m-%d'), 'c': c[:30]}
    m = r.get('meta', {})
    if m.get('regularMarketPrice') and m.get('regularMarketTime'):
        o['lp'] = round(float(m['regularMarketPrice']), 4)
        o['lt'] = ny(m['regularMarketTime']).strftime('%Y-%m-%d %H:%M')
    out.append(o)
    time.sleep(0.2)
fx = None
r = chart('EURUSD=X', '5d')
if r and r.get('meta', {}).get('regularMarketPrice'): fx = round(float(r['meta']['regularMarketPrice']), 4)
if out:
    if fx is None:
        try: fx = json.load(open('datos.json', encoding='utf-8')).get('fx')
        except Exception: fx = 1.15
    data = {'generado': datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'), 'fx': fx, 'fallos': fallos, 'empresas': out}
    with open('datos.json', 'w', encoding='utf-8') as f: json.dump(data, f, ensure_ascii=False, separators=(',', ':'))
print(len(out), 'empresas,', len(fallos), 'fallos', ' '.join(fallos))
