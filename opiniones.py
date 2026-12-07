# Opinión de expertos y redes para cada empresa de empresas.csv. Escribe opiniones.json.
# Lo ejecuta GitHub una vez al día tras el cierre (y al lanzarlo a mano).
#  - Analistas profesionales (Yahoo Finance, vía yfinance): recomendación media, precio objetivo,
#    reparto compra/mantener/venta y subidas o bajadas de recomendación de los últimos 30 días.
#  - Redes: menciones en Reddit (ApeWisdom) y tono de los mensajes de StockTwits (alcista/bajista).
# Todo gratis y sin claves. Si una fuente falla se conservan los datos anteriores de esa empresa.
import csv, json, time, math, datetime, urllib.request
import yfinance as yf

UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36',
      'Accept': 'application/json'}
HOY = datetime.datetime.now(datetime.timezone.utc)


def get_json(url, tries=3):
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=20) as r:
                return json.load(r)
        except Exception as e:
            err = e
            time.sleep(2 + 3 * i)
    print('  fallo', url, err)
    return None


def num(v, d=4):
    try:
        v = float(v)
        return None if math.isnan(v) or math.isinf(v) else round(v, d)
    except Exception:
        return None


def analistas(tk):
    t = yf.Ticker(tk)
    info = t.info or {}
    a = {'m': num(info.get('recommendationMean'), 2), 'k': info.get('recommendationKey'),
         'n': info.get('numberOfAnalystOpinions'), 'tg': num(info.get('targetMeanPrice'), 2),
         'th': num(info.get('targetHighPrice'), 2), 'tl': num(info.get('targetLowPrice'), 2),
         'px': num(info.get('currentPrice') or info.get('regularMarketPrice'), 2)}
    # Reparto de recomendaciones: este mes y hace un mes
    try:
        rt = t.recommendations
        if rt is not None and len(rt):
            rows = {r['period']: r for r in rt.to_dict('records')}
            f = lambda r: [int(r.get(c) or 0) for c in ('strongBuy', 'buy', 'hold', 'sell', 'strongSell')]
            if '0m' in rows: a['dist'] = f(rows['0m'])
            if '-1m' in rows: a['dist1'] = f(rows['-1m'])
    except Exception as e:
        print('  sin reparto', tk, e)
    # Subidas y bajadas de recomendación y de precio objetivo en los últimos 30 días
    try:
        ud = t.upgrades_downgrades
        if ud is not None and len(ud):
            lim = HOY - datetime.timedelta(days=30)
            up = dn = ru = rd = 0
            ult = []
            for fecha, r in ud.iterrows():
                f = fecha.to_pydatetime()
                if f.tzinfo is None: f = f.replace(tzinfo=datetime.timezone.utc)
                if f < lim: continue
                act = str(r.get('Action', '')).lower()
                pta = str(r.get('priceTargetAction', '')).lower()
                if act == 'up': up += 1
                elif act == 'down': dn += 1
                if pta.startswith('rais'): ru += 1
                elif pta.startswith('lower'): rd += 1
                if len(ult) < 4:
                    ult.append({'f': f.strftime('%Y-%m-%d'), 'firm': str(r.get('Firm', '')), 'a': act,
                                'to': str(r.get('ToGrade', '')), 'pt': num(r.get('currentPriceTarget'), 2)})
            a['rev'] = {'up': up, 'down': dn, 'pt_up': ru, 'pt_down': rd, 'ult': ult}
    except Exception as e:
        print('  sin revisiones', tk, e)
    return a if a.get('m') or a.get('tg') else None


def reddit():
    """Menciones en Reddit (wallstreetbets, stocks, investing...) según ApeWisdom."""
    out = {}
    for p in range(1, 6):
        j = get_json('https://apewisdom.io/api/v1.0/filter/all-stocks/page/%d' % p)
        if not j or not j.get('results'): break
        for r in j['results']:
            out[str(r.get('ticker', '')).upper().replace('.', '-')] = {
                'rank': r.get('rank'), 'men': int(r.get('mentions') or 0),
                'men24': int(r.get('mentions_24h_ago') or 0), 'up': int(r.get('upvotes') or 0)}
        if p >= int(j.get('pages') or 1): break
        time.sleep(1)
    return out


def stocktwits(tk):
    """Últimos 30 mensajes de StockTwits: cuántos se declaran alcistas o bajistas."""
    j = get_json('https://api.stocktwits.com/api/2/streams/symbol/%s.json' % tk.replace('-', '.'), tries=2)
    if not j or not j.get('messages'): return None
    bull = bear = 0
    for m in j['messages']:
        s = ((m.get('entities') or {}).get('sentiment') or {}).get('basic')
        if s == 'Bullish': bull += 1
        elif s == 'Bearish': bear += 1
    sym = j.get('symbol') or {}
    return {'bull': bull, 'bear': bear, 'msgs': len(j['messages']), 'seg': sym.get('watchlist_count')}


def main():
    with open('empresas.csv', encoding='utf-8-sig') as f:
        lista = [e['ticker'] for e in csv.DictReader(f)]
    try:
        prev = json.load(open('opiniones.json', encoding='utf-8')).get('e', {})
    except Exception:
        prev = {}
    red = reddit()
    print('Reddit:', len(red), 'valores con menciones')
    out, fa, fs = {}, [], 0
    for tk in lista:
        o = dict(prev.get(tk, {}))
        try:
            a = analistas(tk)
        except Exception as e:
            print('  analistas', tk, e); a = None
        if a: o['a'] = a; o['af'] = HOY.strftime('%Y-%m-%d')
        else: fa.append(tk)
        if tk in red: o['r'] = red[tk]
        elif red: o.pop('r', None)          # ya no está entre los más comentados
        st = stocktwits(tk)
        if st: o['st'] = st; o['sf'] = HOY.strftime('%Y-%m-%d')
        else: fs += 1
        if o: out[tk] = o
        time.sleep(0.6)
    if out:
        data = {'generado': HOY.strftime('%Y-%m-%dT%H:%M:%SZ'), 'e': out}
        with open('opiniones.json', 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, separators=(',', ':'))
    print(len(out), 'empresas ·', len(lista) - len(fa), 'con analistas ·', len(lista) - fs, 'con StockTwits ·',
          'sin analistas:', ' '.join(fa))


if __name__ == '__main__':
    main()
