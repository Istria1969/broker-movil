# Puntuación por factores para cada empresa de empresas.csv. Escribe factores.json.
# Lo ejecuta GitHub una vez al día tras el cierre (y al lanzarlo a mano), después de opiniones.py.
#
# Cinco factores con respaldo académico (ver README):
#   Momentum 12-1      Jegadeesh y Titman (1993), Carhart (1997)
#   Valoración         Fama y French (1992): rentabilidad por beneficio (1/PER) y por caja libre (FCF yield)
#   Calidad            Novy-Marx (2013), Asness, Frazzini y Pedersen (2019): ROE, margen bruto, poca deuda
#   Baja volatilidad   Ang et al. (2006), Baker, Bradley y Wurgler (2011), Frazzini y Pedersen (2014)
#   Analistas          Womack (1996), Chan, Jegadeesh y Lakonishok (1996): revisiones y precio objetivo
# Cada dato se convierte en un percentil (0 = peor, 100 = mejor) frente a las demás empresas
# (valoración y calidad frente a su propio sector, porque un banco y una tecnológica no se comparan igual).
# La nota final es la media ponderada de los cinco factores.
#
# También hace un backtest sencillo de la parte que se puede comprobar con datos gratuitos
# (momentum y baja volatilidad: solo necesitan precios) desde 2012.
import csv, json, math, datetime, sys
import numpy as np
import pandas as pd
import yfinance as yf

HOY = datetime.datetime.now(datetime.timezone.utc)
PESOS = {'mom': 0.25, 'val': 0.20, 'cal': 0.20, 'vol': 0.15, 'ana': 0.20}
MIN_SECTOR = 6          # con menos empresas en un sector se compara con todas


def num(v, d=4):
    try:
        v = float(v)
        return None if math.isnan(v) or math.isinf(v) else round(v, d)
    except Exception:
        return None


def pctl(serie, mayor_mejor=True):
    """Percentil 0-100 de cada valor dentro de la serie (los vacíos quedan vacíos)."""
    s = pd.Series(serie, dtype='float64')
    ok = s.dropna()
    out = pd.Series(np.nan, index=s.index)
    if len(ok) < 2: return out
    r = ok.rank(method='average', ascending=mayor_mejor)
    out[ok.index] = (r - 1) / (len(ok) - 1) * 100
    return out


def pctl_sector(df, col, mayor_mejor=True):
    out = pd.Series(np.nan, index=df.index)
    glob = pctl(df[col], mayor_mejor)
    for s, g in df.groupby('sector'):
        if g[col].notna().sum() >= MIN_SECTOR:
            out[g.index] = pctl(g[col], mayor_mejor)
        else:
            out[g.index] = glob[g.index]
    return out


def media(cols):
    """Media de los percentiles disponibles (si falta alguno se usan los demás)."""
    return pd.concat(cols, axis=1).mean(axis=1, skipna=True)


def precios_diarios(tks):
    d = yf.download(tks, period='14mo', interval='1d', auto_adjust=True, progress=False, threads=True)
    return d['Close'] if isinstance(d.columns, pd.MultiIndex) else d[['Close']].rename(columns={'Close': tks[0]})


def fundamentales(tk):
    try:
        i = yf.Ticker(tk).info or {}
    except Exception as e:
        print('  sin fundamentales', tk, e); return {}
    fcf, mc = i.get('freeCashflow'), i.get('marketCap')
    pe = i.get('forwardPE') or i.get('trailingPE')
    return {'pe': num(pe, 2), 'pet': num(i.get('trailingPE'), 2), 'pef': num(i.get('forwardPE'), 2),
            'fcfy': num(fcf / mc, 4) if fcf and mc else None,
            'roe': num(i.get('returnOnEquity'), 4), 'mb': num(i.get('grossMargins'), 4),
            'mn': num(i.get('profitMargins'), 4), 'de': num(i.get('debtToEquity'), 1),
            'rm': num(i.get('recommendationMean'), 2), 'na': i.get('numberOfAnalystOpinions'),
            'tg': num(i.get('targetMeanPrice'), 2), 'px': num(i.get('currentPrice') or i.get('regularMarketPrice'), 2),
            'ysec': i.get('sector')}


def backtest(tks):
    """Cada fin de mes compra el 20 % de empresas con mejor nota de precio (momentum 12-1 y baja
    volatilidad, mismas proporciones que en la nota) y la mantiene un mes. Compara con comprar todas
    por igual y con el S&P 500 (SPY). Descuenta 0,1 % por cada compra o venta."""
    d = yf.download(tks + ['SPY'], start='2010-01-01', interval='1mo', auto_adjust=True, progress=False, threads=True)['Close']
    d = d[d.index < pd.Timestamp(HOY.date()).replace(day=1)]          # solo meses cerrados
    d = d.dropna(how='all')
    spy = d.pop('SPY')
    ret = d.pct_change(fill_method=None)
    mom = d.shift(1) / d.shift(12) - 1
    vol = ret.rolling(12, min_periods=10).std()
    wm, wv = PESOS['mom'], PESOS['vol']
    fechas, est, ew, sp, solo_mom, peor = [], [1.0], [1.0], [1.0], [1.0], [1.0]
    prev = set(); prev_m = set(); n_hold = []
    for k in range(13, len(d) - 1):
        f = d.index[k]
        m, v = mom.iloc[k], vol.iloc[k]
        ok = m.notna() & v.notna() & d.iloc[k + 1].notna() & d.iloc[k].notna()
        if ok.sum() < 30: continue
        if not fechas: fechas.append(f.strftime('%Y-%m'))
        nota = (pctl(m[ok]) * wm + pctl(v[ok], False) * wv) / (wm + wv)
        top = set(nota.sort_values(ascending=False).index[:max(5, int(ok.sum() * 0.2))])
        bot = list(nota.sort_values().index[:len(top)])
        topm = set(pctl(m[ok]).sort_values(ascending=False).index[:len(top)])
        r1 = ret.iloc[k + 1]
        coste = lambda nuevo, viejo: 0.001 * 2 * (len(nuevo - viejo) / len(nuevo)) if viejo else 0.001
        est.append(est[-1] * (1 + r1[list(top)].mean() - coste(top, prev)))
        solo_mom.append(solo_mom[-1] * (1 + r1[list(topm)].mean() - coste(topm, prev_m)))
        peor.append(peor[-1] * (1 + r1[bot].mean()))
        ew.append(ew[-1] * (1 + r1[ok].mean()))
        sp.append(sp[-1] * (spy.iloc[k + 1] / spy.iloc[k]))
        fechas.append(d.index[k + 1].strftime('%Y-%m'))
        prev, prev_m = top, topm; n_hold.append(len(top))
    if len(fechas) < 25: return None

    def stats(c):
        c = np.array(c); r = c[1:] / c[:-1] - 1; anos = len(r) / 12
        dd = (c / np.maximum.accumulate(c) - 1).min()
        return {'cagr': round(c[-1] ** (1 / anos) - 1, 4), 'vol': round(r.std() * math.sqrt(12), 4),
                'sharpe': round(r.mean() / r.std() * math.sqrt(12), 2) if r.std() else None,
                'dd': round(dd, 4), 'total': round(c[-1] - 1, 4)}
    e, w, s = np.array(est), np.array(ew), np.array(sp)
    re_, rw = e[1:] / e[:-1] - 1, w[1:] / w[:-1] - 1
    anual = {}
    for i, f in enumerate(fechas):
        anual.setdefault(f[:4], []).append(i)
    por_ano = []
    for a, idx in anual.items():
        i0 = max(idx[0] - 1, 0); i1 = idx[-1]
        if i1 == i0: continue
        por_ano.append({'a': a, 'e': round(e[i1] / e[i0] - 1, 4), 'w': round(w[i1] / w[i0] - 1, 4), 's': round(s[i1] / s[i0] - 1, 4)})
    return {'desde': fechas[0], 'hasta': fechas[-1], 'meses': len(fechas) - 1, 'n': int(np.mean(n_hold)),
            'universo': len(tks), 'est': stats(est), 'mom': stats(solo_mom), 'peor': stats(peor), 'ew': stats(ew), 'spy': stats(sp),
            'gana_ew': round(float((re_ > rw).mean()), 3), 'anos': por_ano,
            'serie': {'f': fechas, 'e': [round(x, 4) for x in est], 'w': [round(x, 4) for x in ew], 's': [round(x, 4) for x in sp]}}


def main():
    with open('empresas.csv', encoding='utf-8-sig') as f:
        emp = list(csv.DictReader(f))
    tks = [e['ticker'] for e in emp]
    try: opi = json.load(open('opiniones.json', encoding='utf-8')).get('e', {})
    except Exception: opi = {}
    try: prev = json.load(open('factores.json', encoding='utf-8'))
    except Exception: prev = {}

    # 1. Precios: momentum 12-1 y volatilidad de 1 año
    cl = precios_diarios(tks)
    filas = []
    for e in emp:
        tk = e['ticker']
        r = {'t': tk, 'sector': e['sector']}
        if tk in cl:
            c = cl[tk].dropna()
            if len(c) >= 230:
                r['mom'] = num(c.iloc[-22] / c.iloc[-min(253, len(c))] - 1)      # de hace 12 meses a hace 1 mes
                r['m1'] = num(c.iloc[-1] / c.iloc[-22] - 1)                       # último mes (no puntúa)
                lr = np.log(c / c.shift(1)).dropna().iloc[-252:]
                r['vol'] = num(lr.std() * math.sqrt(252))
        filas.append(r)

    # 2. Fundamentales (Yahoo Finance)
    fallos = []
    for r in filas:
        f = fundamentales(r['t'])
        if not f: fallos.append(r['t']); old = prev.get('e', {}).get(r['t'], {}).get('raw', {}); f = old
        r.update({k: v for k, v in f.items() if k in ('pe', 'pet', 'pef', 'fcfy', 'roe', 'mb', 'mn', 'de', 'ysec')})
        # Analistas: revisiones del último mes de opiniones.json; si no, lo básico de Yahoo
        a = (opi.get(r['t']) or {}).get('a') or {}
        rm, na, tg, px = a.get('m') or f.get('rm'), a.get('n') or f.get('na'), a.get('tg') or f.get('tg'), a.get('px') or f.get('px')
        if rm and (na or 0) >= 3:
            r['rm'] = rm; r['na'] = na
            if tg and px: r['up'] = num(tg / px - 1)
            rv = a.get('rev')
            if rv is not None:
                r['rev'] = (rv.get('up', 0) - rv.get('down', 0)) + (rv.get('pt_up', 0) - rv.get('pt_down', 0)) / 2
                r['revn'] = num(r['rev'] / max(na, 1) * 10, 3)        # por cada 10 analistas

    df = pd.DataFrame(filas).set_index('t')
    for c in ('mom', 'vol', 'pe', 'fcfy', 'roe', 'mb', 'de', 'rm', 'up', 'revn'):
        if c not in df: df[c] = np.nan
    fin = df['sector'].eq('Financiero') | df.get('ysec', pd.Series(index=df.index)).isin(['Financial Services', 'Real Estate'])

    # Valoración: rentabilidad por beneficio (1/PER, negativa si hay pérdidas) y FCF yield. Bancos y
    # aseguradoras sin FCF (su caja libre no significa lo mismo).
    df['ey'] = 1 / df['pe']
    df.loc[df['pe'] <= 0, 'ey'] = -0.05
    df.loc[fin, 'fcfy'] = np.nan
    # Calidad: ROE (topado: con fondos propios casi nulos se dispara), margen bruto y deuda/fondos propios
    df['roe_c'] = df['roe'].clip(-0.5, 0.6)
    df.loc[fin, ['mb', 'de']] = np.nan
    df['de_c'] = df['de'].where(df['de'] >= 0, 400)       # fondos propios negativos = mucha deuda relativa

    P = pd.DataFrame(index=df.index)
    P['mom'] = pctl(df['mom'])
    P['vol'] = pctl(df['vol'], mayor_mejor=False)
    P['val'] = media([pctl_sector(df, 'ey'), pctl_sector(df, 'fcfy')])
    P['cal'] = media([pctl_sector(df, 'roe_c'), pctl_sector(df, 'mb'), pctl_sector(df, 'de_c', mayor_mejor=False)])
    P['ana'] = (media([pctl(df['revn'])]).fillna(50) * 0.5 + pctl(df['up']).fillna(50) * 0.25
                + pctl(df['rm'], mayor_mejor=False).fillna(50) * 0.25).where(df['rm'].notna())
    # Nota final: factores sin datos cuentan como neutros (50); si faltan dos o más no hay nota.
    faltan = P.isna().sum(axis=1)
    nota = sum(P[k].fillna(50) * w for k, w in PESOS.items())
    nota[faltan >= 2] = np.nan
    rk = pctl(nota)

    out = {}
    for tk in df.index:
        if pd.isna(nota[tk]): continue
        r = df.loc[tk]
        raw = {k: num(r.get(k), 4) for k in ('mom', 'm1', 'vol', 'pe', 'pet', 'pef', 'fcfy', 'roe', 'mb', 'mn', 'de', 'rm', 'na', 'up', 'rev')}
        out[tk] = {'nota': round(float(nota[tk]), 1), 'rk': round(float(rk[tk]), 1),
                   'f': {k: (None if pd.isna(P.loc[tk, k]) else round(float(P.loc[tk, k]))) for k in PESOS},
                   'raw': {k: v for k, v in raw.items() if v is not None}}
    print(len(out), 'empresas con nota ·', len(fallos), 'sin fundamentales:', ' '.join(fallos))

    bt = None
    try:
        bt = backtest(tks)
        if bt: print('Backtest', bt['desde'], '-', bt['hasta'], 'estrategia', bt['est'], 'todas', bt['ew'], 'SPY', bt['spy'])
    except Exception as e:
        print('Backtest fallido:', e)
    if not bt: bt = prev.get('bt')
    if out:
        data = {'generado': HOY.strftime('%Y-%m-%dT%H:%M:%SZ'), 'pesos': PESOS, 'e': out, 'bt': bt}
        with open('factores.json', 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, separators=(',', ':'))
    elif not prev:
        sys.exit('Sin datos')


if __name__ == '__main__':
    main()
