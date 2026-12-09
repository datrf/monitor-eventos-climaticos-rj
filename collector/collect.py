# Coletor automático do painel "Monitoramento Hidrológico · RJ".
# Roda a cada 15 minutos no GitHub Actions. Lê as fontes públicas, recalcula
# alertas de quartel, GRD e impacto e grava site/data.json.
# Se uma fonte falhar, mantém o último dado bom e registra a falha no painel.
import json, os, re, sys, math, time, datetime as dt, unicodedata, xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor, as_completed, TimeoutError as FuturesTimeout
import signal
from zoneinfo import ZoneInfo
import requests

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, 'site', 'data.json')
STATIC = os.path.join(HERE, 'static')
TZ = ZoneInfo('America/Sao_Paulo')
NOW = dt.datetime.now(TZ).replace(tzinfo=None, second=0, microsecond=0)
LIVE_URL = os.environ.get('LIVE_URL', '')  # endereço público do data.json (último dado bom)
UA = {'User-Agent': 'Mozilla/5.0 (painel-hidrologico-rj; monitoramento publico de chuvas)'}

S = requests.Session(); S.headers.update(UA)
STATUS = {}  # fonte -> 'ok HHhMM' ou 'falhou: motivo'

def log(*a): print(*a, flush=True)
DBG = os.path.join(ROOT, 'debug'); os.makedirs(DBG, exist_ok=True)
def dump(name, text):
    try: open(os.path.join(DBG, name), 'w', encoding='utf-8').write(text)
    except Exception: pass
    if False and os.environ.get('DEBUG_DUMP'):
        t = re.sub(r'\s+', ' ', text)
        for i in range(0, min(len(t), 30000), 2000): print(f'DUMP {name} {i}:', t[i:i+2000], flush=True)
def hhmm(t): return t.strftime('%Hh%M')
def get(url, **kw):
    last = None
    for k in range(3):
        try:
            r = S.get(url, timeout=kw.pop('timeout', 40) if k == 0 else 40, **kw)
            r.raise_for_status(); return r
        except Exception as e:
            last = e; time.sleep(3)
    raise last
def nrm(s): return unicodedata.normalize('NFD', s or '').encode('ascii', 'ignore').decode().upper().strip()
def slug(s): return re.sub(r'[^a-z]+', '-', nrm(s).lower()).strip('-')
def num(x):
    try: return float(x)
    except Exception: return None

SRC_MAX = 240   # cada fonte tem no máximo 4 min; se travar, mantém o dado anterior e segue
def source(name):
    def deco(fn):
        def run(d):
            def _tmo(*_): raise TimeoutError(f'fonte passou de {SRC_MAX}s sem responder')
            old = signal.signal(signal.SIGALRM, _tmo); signal.alarm(SRC_MAX)
            try:
                msg = fn(d); STATUS[name] = 'ok' + (f' ({msg})' if msg else ''); log('OK  ', name, msg or '')
            except Exception as e:
                STATUS[name] = 'falhou: ' + str(e)[:120]; log('FAIL', name, repr(e)[:300])
            finally:
                signal.alarm(0); signal.signal(signal.SIGALRM, old)
        return run
    return deco

# ------------------------------------------------------------------ base
def load_base():
    if LIVE_URL:
        try:
            d = get(LIVE_URL + ('&' if '?' in LIVE_URL else '?') + 't=' + str(int(time.time()))).json()
            if 'plu' in d and 'mun' in d: log('base: data.json publicado'); return d
        except Exception as e: log('base publicada indisponível:', e)
    log('base: seed'); return json.load(open(os.path.join(STATIC, 'seed.json')))

# ------------------------------------------------------------------ CEMADEN
@source('pluviômetros CEMADEN')
def cemaden(d):
    j = get('https://resources.cemaden.gov.br/graficos/interativo/getJson2.php?uf=RJ').json()
    raw = {}
    for x in j:
        h = x.get('datahoraUltimovalor')
        if not h: continue
        t = dt.datetime.strptime(h, '%d/%m/%y %H:%M') - dt.timedelta(hours=3)
        raw[int(x['idestacao'])] = ([x.get(k) for k in ('acc1hr','acc3hr','acc6hr','acc12hr','acc24hr','acc48hr','acc72hr','acc96hr')], t)
    n = 0; newest = None
    for r in d['plu']['st']:
        if r[6] == 'R': continue
        if r[0] in raw:
            v, t = raw[r[0]]; age = max(0, int((NOW - t).total_seconds() // 60))
            r[7:15] = [(float(x) if x not in (None, '-', '') else (0.0 if age <= 60 else None)) for x in v]
            r[15] = t.strftime('%d/%m %H:%M'); r[16] = age
            if age <= 60: n += 1; newest = max(newest or t, t)
        else:
            r[7:15] = [None] * 8; r[16] = 9999
    if n < 20: raise RuntimeError(f'só {n} estações com dado recente')
    d['plu']['ts'] = NOW.strftime('%d/%m/%Y %H:%M')
    return f'{n} estações, {hhmm(newest)}'

# ------------------------------------------------------------------ Alerta Rio
@source('Alerta Rio')
def alertario(d):
    r = get('https://websempre.rio.rj.gov.br/json/chuvas')
    if 'Request Rejected' in r.text: raise RuntimeError('o site do Alerta Rio recusa acesso a partir do servidor do GitHub (fora do Brasil)')
    j = r.json()
    rows = []
    for i, o in enumerate(j['objects']):
        dd = o.get('data') or {}
        t = dt.datetime.fromisoformat(o['read_at']).astimezone(TZ).replace(tzinfo=None)
        age = max(0, int((NOW - t).total_seconds() // 60))
        f = lambda k: (round(dd[k], 1) if dd.get(k) is not None else None)
        a6 = f('h04') if f('h04') is not None else f('h03')
        rows.append([f'AR{i+1}', o['name'], 'Rio de Janeiro', 'RJ', o['location'][0], o['location'][1], 'R',
                     f('h01'), f('h03'), a6, None, f('h24'), None, None, f('h96'), t.strftime('%d/%m %H:%M'), age])
    if len(rows) < 10: raise RuntimeError('poucas estações')
    d['plu']['st'] = [r for r in d['plu']['st'] if r[6] != 'R'] + rows
    d['plu']['ar_ts'] = t.strftime('%d/%m/%Y %H:%M')
    return f'{len(rows)} estações, {hhmm(t)}'

def idade_alerta_rio(d):
    # Quando o Alerta Rio falha, as estações dele ficam com o dado antigo: recalcula a idade pela hora da leitura,
    # para que o painel e os relatórios não tratem leitura velha como recente.
    for r in d['plu']['st']:
        if r[6] not in ('R', 'N') or not r[15]: continue
        try:
            t = dt.datetime.strptime(f'{r[15]}/{NOW.year}', '%d/%m %H:%M/%Y')
            if t > NOW + dt.timedelta(days=1): t = t.replace(year=NOW.year - 1)
            r[16] = max(0, int((NOW - t).total_seconds() // 60))
        except Exception: pass
    try:
        t = dt.datetime.strptime(d['sirenes'].get('nit_ts', ''), '%d/%m/%Y %H:%M')
        if (NOW - t).total_seconds() > 3600:
            for x in d['sirenes']['s']:
                if x[4] == 'Niterói' and x[5] == 'standby': x[5] = 'atrasada'
    except Exception: pass

# ------------------------------------------------------------------ ANA
ANA_DEADLINE = 0
def ana_one(code):
    ini = (NOW - dt.timedelta(days=1)).strftime('%d/%m/%Y'); fim = NOW.strftime('%d/%m/%Y')
    url = f'https://telemetriaws1.ana.gov.br/ServiceANA.asmx/DadosHidrometeorologicos?codEstacao={code}&DataInicio={ini}&DataFim={fim}'
    R = []
    for k in range(2):
        if time.time() > ANA_DEADLINE: break
        try:
            x = ET.fromstring(S.get(url, timeout=(10, 25)).content)
            R = []
            for n in x.iter('DadosHidrometereologicos'):
                g = lambda tag: (n.findtext(tag) or '').strip() or None
                if g('DataHora'): R.append((dt.datetime.strptime(g('DataHora')[:19], '%Y-%m-%d %H:%M:%S'), num(g('Nivel')), num(g('Vazao')), num(g('Chuva'))))
            if R: break
        except Exception: R = []
        time.sleep(2)
    if not R: return code, None
    R.sort(key=lambda r: r[0], reverse=True); t0 = R[0][0]
    def at(h):
        for r in R:
            if r[1] is not None and r[0] <= t0 - dt.timedelta(hours=h): return r[1]
    last = next((r[1] for r in R if r[1] is not None), None)
    w24 = [r for r in R if r[0] > t0 - dt.timedelta(hours=24)]
    mx = max([r[1] for r in w24 if r[1] is not None], default=None)
    q = next((r[2] for r in R if r[2] is not None), None)
    ch = round(sum(r[3] or 0 for r in w24), 1)
    return code, (t0, last, at(6), at(24), mx, q, ch)

@source('rios ANA')
def ana(d):
    global ANA_DEADLINE
    codes = [s['code'] for s in d['stations']]
    ANA_DEADLINE = time.time() + 150   # teto de 2,5 min: a ANA às vezes trava e derrubava a rodada inteira
    ex = ThreadPoolExecutor(8); fs = [ex.submit(ana_one, c) for c in codes]; res = {}
    try:
        for f in as_completed(fs, timeout=200):
            try: c, v = f.result(); res[c] = v
            except Exception: pass
    except FuturesTimeout: log('ANA: tempo esgotado, seguindo com', len(res), 'respostas')
    ex.shutdown(wait=False, cancel_futures=True)
    ok = 0; newest = None
    for s in d['stations']:
        a = res.get(s['code'])
        if not a: continue
        t, now, v6, v24, mx, q, r = a
        if (NOW - t).total_seconds() > 36 * 3600: continue
        ok += 1; newest = max(newest or t, t)
        s['t'] = t.strftime('%d/%m %H:%M')
        if s['code'] == '58305000':
            if q: s['qtrend'] = [round(q), s.get('q') or round(q)]; s['q'] = round(q)
            s['rain24'] = r; continue
        if now is None: continue
        s['now'] = now
        for k, v in (('d6', v6), ('d24', v24)):
            s[k] = None if v is None else round(now - v, 1)
            if isinstance(s[k], float) and s[k].is_integer(): s[k] = int(s[k])
        s['max24'] = mx; s['q'] = None if q is None else round(q); s['rain24'] = r
    if ok < 5: raise RuntimeError(f'só {ok} estações responderam')
    d['updated'] = NOW.strftime('%d/%m/%Y') + ', leituras até ' + hhmm(newest)
    return f'{ok} de {len(codes)} estações, {hhmm(newest)}'

# ------------------------------------------------------------------ INMET
SEV = {'Perigo Potencial': ('amarelo', 1), 'Perigo': ('laranja', 2), 'Grande Perigo': ('vermelho', 3)}
@source('avisos INMET')
def inmet(d):
    j = get('https://apiprevmet3.inmet.gov.br/avisos/ativos').json()
    out = []; lar = set(); total_rj = 92
    for a in (j.get('hoje') or []) + (j.get('futuro') or []):
        ms = [m.split(' - RJ')[0].strip() for m in (a.get('municipios') or '').split(',') if ' - RJ' in m]
        if not ms: continue
        cor, nv = SEV.get(a.get('severidade'), ('amarelo', 1))
        ini = dt.datetime.strptime(a['inicio'][:16], '%Y-%m-%d %H:%M'); fim = dt.datetime.strptime(a['fim'][:16], '%Y-%m-%d %H:%M')
        vig = ini <= NOW <= fim
        alcance = 'todo o estado' if len(ms) >= total_rj - 2 else f'{len(ms)} municípios'
        out.append(dict(id=a['id'], tipo=a.get('descricao', ''), sev=f"{a.get('severidade')} ({cor}) · {alcance}" + (' · EM VIGOR' if vig else ''),
                        ini=ini.strftime('%d/%m %Hh%M'), fim=fim.strftime('%d/%m %Hh%M'), _nv=nv, _vig=vig, _ms=ms, _cor=cor))
        if vig and nv >= 2: lar |= set(ms)
    out.sort(key=lambda a: (not a['_vig'], -a['_nv'], a['ini']))
    vig = [a for a in out if a['_vig']]
    if vig:
        top = vig[0]
        txt = f"Em vigor: aviso {top['_cor']} ({top['tipo']}) em {len(top['_ms'])} municípios do RJ até {top['fim']}."
        rest = [a for a in vig[1:]]
        if rest: txt += ' Também: ' + '; '.join(f"{a['_cor']} em {len(a['_ms'])} municípios até {a['fim']}" for a in rest) + '.'
    else: txt = 'Nenhum aviso do INMET em vigor para o RJ agora.'
    fut = [a for a in out if not a['_vig']]
    if fut: txt += ' Próximos: ' + '; '.join(f"{a['_cor']} de {a['ini']} a {a['fim']} ({len(a['_ms'])} municípios)" for a in fut) + '.'
    d['inmet'] = [{k: v for k, v in a.items() if not k.startswith('_')} for a in out]
    d['inmet_calor'] = [dict(id=a['id'], tipo=a['tipo'], cor=a['_cor'], nv=a['_nv'], vig=a['_vig'], ini=a['ini'], fim=a['fim'], ms=a['_ms'])
                        for a in out if re.search(r'calor|umidade', a['tipo'], re.I)]
    d['inmet_vento'] = [dict(id=a['id'], tipo=a['tipo'], cor=a['_cor'], nv=a['_nv'], vig=a['_vig'], ini=a['ini'], fim=a['fim'], ms=a['_ms'])
                        for a in out if re.search(r'vendaval|vento', a['tipo'], re.I)]
    d['inmet_laranja'] = sorted(lar)
    # municípios de cada aviso de chuva/tempestade laranja ou vermelho (hoje e futuros), para a análise da chuva prevista
    d['inmet_lar_dias'] = [dict(ini=a['ini'], fim=a['fim'], cor=a['_cor'], ms=sorted(a['_ms'])) for a in out if a['_nv'] >= 2 and not re.search(r'calor|umidade|vento|vendaval', a['tipo'], re.I)]
    d['inmet_txt'] = txt + f' Consulta de {NOW:%d/%m %Hh%M}.'
    d['_inmet_top'] = (vig[0]['_cor'], len(vig[0]['_ms'])) if vig else None
    return f'{len(out)} avisos'

# ------------------------------------------------------------------ Open-Meteo
def om(points, extra=''):
    out = []
    for i in range(0, len(points), 50):
        ch = points[i:i+50]
        url = ('https://api.open-meteo.com/v1/forecast?hourly=precipitation,wind_gusts_10m&timezone=America%2FSao_Paulo&forecast_days=6'
               f'&latitude={",".join(str(p[0]) for p in ch)}&longitude={",".join(str(p[1]) for p in ch)}' + extra)
        j = get(url).json(); out += j if isinstance(j, list) else [j]
    return out

@source('previsão Open-Meteo')
def forecast(d):
    O = json.load(open(os.path.join(STATIC, 'obm.json'))); A = [o for o in O if not o['esp']]
    st = (NOW + dt.timedelta(hours=1)).strftime('%Y-%m-%dT%H:00')
    U = om([(o['la'], o['lo']) for o in A])
    fc = []
    for x in U:
        t, p, g = x['hourly']['time'], x['hourly']['precipitation'], x['hourly']['wind_gusts_10m']
        i0 = t.index(st); p = [v or 0 for v in p]; g = [v or 0 for v in g]
        b, bt = -1, t[i0]
        for i in range(i0, i0 + 21):
            s = sum(p[i:i+4])
            if s > b: b, bt = s, t[i]
        s24 = sum(p[i0:i0+24]); s72 = sum(p[i0:i0+72])
        gi = max(range(i0, i0+24), key=lambda i: g[i])
        tt = lambda s: s[8:10] + 'T' + s[11:13]
        fc.append([round(b, 1), tt(bt), round(s24, 1), round(s72, 1), round(g[gi]), tt(t[gi])])
    d['_fc'] = fc
    F = d['forecast']['pts']; FX = om([(p['lat'], p['lon']) for p in F])
    days = [(NOW + dt.timedelta(days=k)).strftime('%Y-%m-%d') for k in range(5)]
    for p, x in zip(F, FX):
        t, pr = x['hourly']['time'], [v or 0 for v in x['hourly']['precipitation']]
        p['v'] = [round(sum(pr[i] for i, tt in enumerate(t) if tt.startswith(dd) and (k > 0 or tt >= st)), 1) for k, dd in enumerate(days)]
        p['tot'] = round(sum(p['v']), 1)
    fc_ = d['forecast']; fc_['ts'] = NOW.strftime('%d/%m/%Y %H:%M')
    fc_['days'] = [f'Hoje {int(st[11:13])}h–24h'] + [(NOW + dt.timedelta(days=k)).strftime('%d/%m') for k in range(1, 5)]
    fc_['hoje'] = f'das {int(st[11:13])}h às 24h de {NOW:%d/%m}'
    # comparação de modelos na capital (substitui o Windguru)
    w = d['windguru']; mods = [('GFS', 'gfs_seamless'), ('ECMWF', 'ecmwf_ifs025'), ('ICON', 'icon_seamless')]
    url = (f"https://api.open-meteo.com/v1/forecast?latitude={w['lat']}&longitude={w['lon']}&daily=precipitation_sum"
           f"&timezone=America%2FSao_Paulo&forecast_days=6&models={','.join(m for _, m in mods)}")
    j = get(url).json()['daily']
    w['models'] = [[n, [round(v or 0) for v in j[f'precipitation_sum_{m}']]] for n, m in mods]
    w['days'] = ['Hoje'] + [(NOW + dt.timedelta(days=k)).strftime('%d/%m') for k in range(1, 6)]
    w['ts'] = NOW.strftime('%d/%m/%Y %H:%M'); w['spot'] = 'capital'
    w['ini'] = f'{NOW:%d/%m} (dia inteiro); modelos GFS, ECMWF e ICON pelo Open-Meteo'
    return f'{len(fc)} quartéis e {len(F)} pontos'


# ------------------------------------------------------------------ calor e fogo
# Índice de calor (sensação térmica) pela fórmula do NWS/NOAA (Rothfusz, com os ajustes de umidade).
HI_CAT = [(54, 4), (41, 3), (32, 2), (27, 1)]   # perigo extremo, perigo, cautela extrema, cautela (°C)
def heat_index(t, rh):
    if t is None or rh is None: return None
    T = t * 9 / 5 + 32
    hi = 0.5 * (T + 61 + (T - 68) * 1.2 + rh * 0.094)
    if (hi + T) / 2 >= 80:
        hi = (-42.379 + 2.04901523*T + 10.14333127*rh - .22475541*T*rh - .00683783*T*T - .05481717*rh*rh
              + .00122874*T*T*rh + .00085282*T*rh*rh - .00000199*T*T*rh*rh)
        if rh < 13 and 80 <= T <= 112: hi -= ((13 - rh) / 4) * math.sqrt((17 - abs(T - 95)) / 17)
        elif rh > 85 and 80 <= T <= 87: hi += ((rh - 85) / 10) * ((87 - T) / 5)
    return (hi - 32) * 5 / 9
def hcat(h): return next((c for lim, c in HI_CAT if h is not None and h >= lim), 0)
def om_heat(points):
    out = []
    for i in range(0, len(points), 50):
        ch = points[i:i+50]
        url = ('https://api.open-meteo.com/v1/forecast?hourly=temperature_2m,relative_humidity_2m,wind_gusts_10m&timezone=America%2FSao_Paulo&forecast_days=4'
               f'&latitude={",".join(str(p[0]) for p in ch)}&longitude={",".join(str(p[1]) for p in ch)}')
        j = get(url).json(); out += j if isinstance(j, list) else [j]
    days = [(NOW + dt.timedelta(days=k)).strftime('%Y-%m-%d') for k in range(4)]
    res = []
    for x in out:
        h = x['hourly']; row = []
        for dd in days:
            ii = [i for i, t in enumerate(h['time']) if t.startswith(dd) and h['temperature_2m'][i] is not None]
            if not ii: row.append(None); continue
            tmax = max(h['temperature_2m'][i] for i in ii)
            his = [heat_index(h['temperature_2m'][i], h['relative_humidity_2m'][i]) for i in ii]
            hmax = max(v for v in his if v is not None)
            rhmin = min(h['relative_humidity_2m'][i] for i in ii if h['relative_humidity_2m'][i] is not None)
            gm = max([h['wind_gusts_10m'][i] or 0 for i in ii], default=0)
            row.append([round(tmax, 1), round(hmax, 1), round(rhmin), hcat(hmax), round(gm)])
        res.append(row)
    return res

@source('calor (Open-Meteo)')
def calor(d):
    from shapely.geometry import shape
    O = json.load(open(os.path.join(STATIC, 'obm.json'))); A = [o for o in O if not o['esp']]
    MP = []
    for f in d['mun']['features']:
        rp = shape(f['geometry']).representative_point(); MP.append((f['properties']['n'], round(rp.y, 3), round(rp.x, 3)))
    HM = om_heat([(la, lo) for _, la, lo in MP]); HQ = om_heat([(o['la'], o['lo']) for o in A])
    d['calor'] = dict(ts=NOW.strftime('%d/%m/%Y %H:%M'),
        fonte='Open-Meteo (previsão de temperatura e umidade, modelo de melhor ajuste); sensação térmica pelo índice de calor do NWS/NOAA',
        days=['Hoje'] + [(NOW + dt.timedelta(days=k)).strftime('%d/%m') for k in range(1, 4)],
        m=[[n, la, lo, h] for (n, la, lo), h in zip(MP, HM)], q={o['code']: h for o, h in zip(A, HQ)})
    top = max((x[3][0][1] for x in d['calor']['m'] if x[3][0]), default=None)
    return f'{len(MP)} municípios, máx. hoje {top:.0f} °C' if top is not None else f'{len(MP)} municípios'

@source('focos de incêndio INPE')
def focos(d):
    import csv, io
    O = json.load(open(os.path.join(STATIC, 'obm.json'))); A = [o for o in O if not o['esp']]
    utc = dt.datetime.utcnow()
    rows = []
    for k in (0, 1):
        dd = (utc - dt.timedelta(days=k)).strftime('%Y%m%d')
        r = S.get(f'https://dataserver-coids.inpe.br/queimadas/queimadas/focos/csv/diario/Brasil/focos_diario_br_{dd}.csv', timeout=60)
        if r.status_code == 404: continue
        r.raise_for_status(); r.encoding = 'utf-8'
        rows += [x for x in csv.DictReader(io.StringIO(r.text)) if x.get('estado_id') == '33' or nrm(x.get('estado')) == 'RIO DE JANEIRO']
    lim = utc - dt.timedelta(hours=48); cells = {}
    hav = lambda a, b, c, e: 6371 * 2 * math.asin(math.sqrt(math.sin(math.radians(c - a) / 2) ** 2 + math.cos(math.radians(a)) * math.cos(math.radians(c)) * math.sin(math.radians(e - b) / 2) ** 2))
    for x in rows:
        t = dt.datetime.strptime(x['data_hora_gmt'][:16], '%Y-%m-%d %H:%M')
        if t < lim: continue
        la, lo = float(x['lat']), float(x['lon']); key = (round(la, 2), round(lo, 2))
        c = cells.setdefault(key, dict(la=la, lo=lo, t=t, n=0, sat=set(), mun=(x.get('municipio') or '').title(), dsc=None, rf=None, frp=0))
        c['n'] += 1; c['sat'].add(x.get('satelite', '')); c['t'] = max(c['t'], t)
        c['dsc'] = num(x.get('numero_dias_sem_chuva')) if num(x.get('numero_dias_sem_chuva')) is not None else c['dsc']
        rf = num(x.get('risco_fogo')); c['rf'] = rf if rf is not None and rf >= 0 else c['rf']
        c['frp'] = max(c['frp'], num(x.get('frp')) or 0)
    F = []
    for c in sorted(cells.values(), key=lambda c: c['t'], reverse=True):
        q = min(A, key=lambda o: hav(c['la'], c['lo'], o['la'], o['lo'])); km = hav(c['la'], c['lo'], q['la'], q['lo'])
        tl = (c['t'] - dt.timedelta(hours=3))
        F.append([round(c['la'], 4), round(c['lo'], 4), tl.strftime('%d/%m %Hh%M'), c['n'], ', '.join(sorted(c['sat'])), c['mun'], c['dsc'], c['rf'], round(c['frp'], 1),
                  q['code'], q['desc'], round(km, 1), round((utc - c['t']).total_seconds() / 3600, 1)])
    d['focos'] = dict(ts=NOW.strftime('%d/%m/%Y %H:%M'), fonte='INPE, Programa Queimadas (focos de calor detectados por satélite, todos os satélites)', f=F, ndet=sum(c['n'] for c in cells.values()))
    return f'{len(F)} focos em 48 h'


# ------------------------------------------------------------------ vento (grade para a animação)
# ------------------------------------------------------------------ Risco de Fogo previsto do INPE por município
@source('risco de fogo INPE')
def riscofogo(d):
    # GeoTIFF diário do INPE (hoje e +3 dias). Baixa só o cabeçalho e os blocos do RJ; recalcula só quando o INPE publica arquivo novo.
    from shapely.geometry import shape
    import fogo_inpe as FI
    old = d.get('riscofogo') or {}
    lms = []
    for k in range(4):
        r = S.head(FI.RF_URL.format(k), timeout=30); r.raise_for_status(); lms.append(r.headers.get('Last-Modified', ''))
    if old.get('lm') == lms and old.get('m'):
        old['ts'] = NOW.strftime('%d/%m/%Y %H:%M'); return f"sem arquivo novo (INPE {old.get('gerado', '')})"
    muns = [(f['properties']['n'], shape(f['geometry'])) for f in d['mun']['features']]
    gen = dt.datetime.strptime(lms[0], '%a, %d %b %Y %H:%M:%S GMT') - dt.timedelta(hours=3)
    M = {n: [] for n, _ in muns}; ok = 0
    for k in range(4):
        url = FI.RF_URL.format(k)
        def fr(a, b, url=url):
            rr = S.get(url, headers={'Range': f'bytes={a}-{b}'}, timeout=60); rr.raise_for_status()
            if rr.status_code != 206 and a > 0: raise RuntimeError('servidor não aceitou leitura parcial')
            return rr.content[:b - a + 1]
        h, grid, c0, r0 = FI.read_box(fr)
        vals = [v for row in grid for v in row if v is not None]
        boas = sum(1 for v in vals if -0.001 <= v <= 1.001 or v == -999)
        if not vals or boas / len(vals) < 0.98: raise RuntimeError(f'T{k}: valores fora da faixa esperada')
        st = FI.mun_stats(h, grid, c0, r0, muns); ok += 1
        for n, _ in muns:
            x = st.get(n)
            M[n].append(None if not x or x[0] is None else [round(x[0] * 100), round(x[1] * 100), round(x[2] * 100), x[3]])
    dias = [(gen + dt.timedelta(days=k)).strftime('%d/%m') for k in range(4)]
    # histórico do dia (T0) por município, últimos 15 dias, para os relatórios cruzarem a ocorrência com o risco do próprio dia
    hist = dict(old.get('hist') or {}); hist[gen.strftime('%Y-%m-%d')] = {n: (v[0][0] if v and v[0] else None) for n, v in M.items()}
    hist = {k: hist[k] for k in sorted(hist)[-15:]}
    d['riscofogo'] = dict(hist=hist, ts=NOW.strftime('%d/%m/%Y %H:%M'), gerado=gen.strftime('%d/%m/%Y %Hh%M'), lm=lms, dias=dias,
                          fonte='INPE, Programa Queimadas, Risco de Fogo previsto (RF.PREV.T0 a T3, grade de 0,01 grau)',
                          campos='por dia: percentil 90 x100, mediana x100, % da área com risco alto ou crítico, pixels válidos', m=M)
    return f"{ok} dias, INPE {gen:%d/%m %Hh%M}"

@source('focos INPE 10 min (preliminar)')
def focos10(d):
    # Arquivos de 10 minutos do BDQueimadas (só lat, lon, satélite e hora). Entram como detecção preliminar, em camada própria,
    # sem mexer na lista oficial de focos nem no alerta por quartel.
    import fogo_inpe as FI
    from shapely.geometry import shape, Point
    from shapely.ops import unary_union
    html = get(FI.FOCOS10_DIR, timeout=30).text
    nomes = sorted(set(re.findall(r'focos_10min_(\d{8}_\d{4})\.csv', html)))
    if not nomes: raise RuntimeError('lista de arquivos vazia')
    utc = dt.datetime.utcnow(); lim = utc - dt.timedelta(hours=3)
    sel = [n for n in nomes if dt.datetime.strptime(n, '%Y%m%d_%H%M') >= lim]
    ult = dt.datetime.strptime(nomes[-1], '%Y%m%d_%H%M'); atraso = (utc - ult).total_seconds() / 60
    mun = [(f['properties']['n'], shape(f['geometry'])) for f in d['mun']['features']]
    st = unary_union([g for _, g in mun]).buffer(0.01)
    O = json.load(open(os.path.join(STATIC, 'obm.json'))); A = [o for o in O if not o['esp']]
    hav = lambda a, b, c, e: 6371 * 2 * math.asin(math.sqrt(math.sin(math.radians(c - a) / 2) ** 2 + math.cos(math.radians(a)) * math.cos(math.radians(c)) * math.sin(math.radians(e - b) / 2) ** 2))
    oficiais = [(f[0], f[1]) for f in (d.get('focos') or {}).get('f', [])]
    F = []; falhas = 0
    for n in sel:
        try: txt = get(FI.FOCOS10_DIR + f'focos_10min_{n}.csv', timeout=30).text
        except Exception: falhas += 1; continue
        for ln in txt.strip().splitlines()[1:]:
            c = [x.strip() for x in ln.split(',')]
            if len(c) < 4: continue
            la, lo = num(c[0]), num(c[1])
            if la is None or lo is None or not (-23.5 < la < -20.6 and -45.0 < lo < -40.8): continue
            if not st.contains(Point(lo, la)): continue
            t = dt.datetime.strptime(c[3][:16], '%Y-%m-%d %H:%M')
            mn = next((m for m, g in mun if g.contains(Point(lo, la))), '')
            q = min(A, key=lambda o: hav(la, lo, o['la'], o['lo'])); km = hav(la, lo, q['la'], q['lo'])
            ja = any(abs(la - a) < 0.02 and abs(lo - b) < 0.02 for a, b in oficiais)
            F.append([round(la, 4), round(lo, 4), (t - dt.timedelta(hours=3)).strftime('%d/%m %Hh%M'), c[2], mn, q['code'], q['desc'], round(km, 1),
                      round((utc - t).total_seconds() / 3600, 1), 1 if ja else 0])
    d['focos10'] = dict(ts=NOW.strftime('%d/%m/%Y %H:%M'), fonte='INPE, BDQueimadas, arquivos de 10 minutos (detecção preliminar)',
                        arquivos=len(sel), falhas=falhas, ultimo=(ult - dt.timedelta(hours=3)).strftime('%d/%m %Hh%M'), atraso_min=round(atraso), f=F)
    if falhas > len(sel) / 2: raise RuntimeError(f'{falhas} de {len(sel)} arquivos falharam')
    return f'{len(F)} detecções em 3 h, {len(sel)} arquivos'

@source('vento (Open-Meteo)')
def vento(d):
    lo0, lo1, la0, la1, st = -45.0, -40.75, -20.5, -23.5, 0.25   # oeste→leste, norte→sul
    nx = int(round((lo1 - lo0) / st)) + 1; ny = int(round((la0 - la1) / st)) + 1
    pts = [(round(la0 - j * st, 3), round(lo0 + i * st, 3)) for j in range(ny) for i in range(nx)]
    raw = []
    for k in range(0, len(pts), 100):
        ch = pts[k:k+100]
        url = ('https://api.open-meteo.com/v1/forecast?hourly=wind_speed_10m,wind_direction_10m,wind_gusts_10m&wind_speed_unit=ms&timezone=America%2FSao_Paulo&forecast_days=2'
               f'&latitude={",".join(str(p[0]) for p in ch)}&longitude={",".join(str(p[1]) for p in ch)}')
        j = get(url).json(); raw += j if isinstance(j, list) else [j]
    t = raw[0]['hourly']['time']; st0 = NOW.strftime('%Y-%m-%dT%H:00')
    i0 = t.index(st0) if st0 in t else 0
    steps = [i0 + h for h in (0, 6, 12, 24) if i0 + h < len(t)]
    U, V, G = [], [], []
    for i in steps:
        u, v, g = [], [], []
        for x in raw:
            sp = x['hourly']['wind_speed_10m'][i] or 0; di = x['hourly']['wind_direction_10m'][i] or 0; gu = x['hourly']['wind_gusts_10m'][i] or 0
            a = math.radians(di)   # direção de onde o vento vem
            u.append(round(-sp * math.sin(a), 1)); v.append(round(-sp * math.cos(a), 1)); g.append(round(gu * 3.6))
        U.append(u); V.append(v); G.append(g)
    d['vento'] = dict(ts=NOW.strftime('%d/%m/%Y %H:%M'), fonte='Open-Meteo (modelo de melhor ajuste), vento a 10 m',
                      t=[t[i][8:10] + '/' + t[i][5:7] + ' ' + t[i][11:13] + 'h' for i in steps], lbl=['Agora', '+6 h', '+12 h', '+24 h'][:len(steps)],
                      grid=dict(lo1=lo0, la1=la0, dx=st, dy=st, nx=nx, ny=ny), u=U, v=V, g=G)
    return f'{len(pts)} pontos, {len(steps)} horários'


# ------------------------------------------------------------------ mar: ondas (Open-Meteo Marine) e avisos da Marinha
COSTA = [('Paraty', -23.26, -44.58), ('Angra dos Reis (Ilha Grande)', -23.24, -44.20), ('Mangaratiba (Marambaia)', -23.10, -43.92),
         ('Rio · Guaratiba', -23.09, -43.57), ('Rio · Barra da Tijuca', -23.04, -43.38), ('Rio · Copacabana', -23.00, -43.18),
         ('Niterói (Itaipu)', -22.99, -43.05), ('Maricá', -22.98, -42.85), ('Saquarema', -22.96, -42.50), ('Arraial do Cabo', -23.01, -42.03),
         ('Cabo Frio', -22.90, -41.97), ('Armação dos Búzios', -22.78, -41.84), ('Rio das Ostras', -22.55, -41.88), ('Macaé', -22.42, -41.72),
         ('Quissamã', -22.15, -41.30), ('São João da Barra', -21.70, -40.95), ('São Francisco de Itabapoana', -21.35, -40.90)]
def dirtxt(g):
    if g is None: return '—'
    return ['N', 'NE', 'E', 'SE', 'S', 'SW', 'W', 'NW'][int(((g % 360) + 22.5) // 45) % 8]

@source('ondas (Open-Meteo Marine)')
def ondas(d):
    url = ('https://marine-api.open-meteo.com/v1/marine?hourly=wave_height,wave_direction,wave_period,swell_wave_height&timezone=America%2FSao_Paulo&forecast_days=4'
           f'&latitude={",".join(str(p[1]) for p in COSTA)}&longitude={",".join(str(p[2]) for p in COSTA)}')
    j = get(url).json(); j = j if isinstance(j, list) else [j]
    days = [(NOW + dt.timedelta(days=k)).strftime('%Y-%m-%d') for k in range(4)]
    nowh = NOW.strftime('%Y-%m-%dT%H:00'); P = []
    for (n, la, lo), x in zip(COSTA, j):
        h = x.get('hourly') or {}; t = h.get('time') or []
        row = []
        for dd in days:
            ii = [i for i, tt in enumerate(t) if tt.startswith(dd) and tt >= nowh[:10] and (h['wave_height'][i] is not None)]
            if dd == days[0]: ii = [i for i in ii if t[i] >= nowh] or ii
            if not ii: row.append(None); continue
            im = max(ii, key=lambda i: h['wave_height'][i])
            row.append([round(h['wave_height'][im], 1), dirtxt(h['wave_direction'][im]), round(h['wave_period'][im] or 0), t[im][11:13] + 'h'])
        P.append([n, la, lo, row])
    d['ondas'] = dict(ts=NOW.strftime('%d/%m/%Y %H:%M'), fonte='Open-Meteo Marine (modelos de ondas; previsão em mar aberto, perto da costa)',
                      days=['Hoje'] + [(NOW + dt.timedelta(days=k)).strftime('%d/%m') for k in range(1, 4)], p=P)
    mx = max((r[0] for x in P for r in x[3][:1] if r), default=0)
    return f'{len(P)} pontos, maior onda hoje {mx:.1f} m'.replace('.', ',')

@source('avisos da Marinha')
def marinha(d):
    r = S.get('https://www.marinha.mil.br/chm/dados-do-smm-avisos-de-mau-tempo/avisos-de-mau-tempo', timeout=40); r.raise_for_status()
    txt = re.sub(r'<[^>]+>', '\n', r.text); txt = re.sub(r'&nbsp;|&#160;', ' ', txt)
    txt = '\n'.join(l.strip() for l in txt.splitlines() if l.strip())
    blocos = re.split(r'(?=AVISO NR \d+/\d{4})', txt)
    out = []
    for b in blocos[1:]:
        b = b[:900]
        m = re.match(r'AVISO NR (\d+/\d{4})\s+(AVISO DE [^\n]+?)\s+EMITIDO ÀS\s+(\d{4}Z\s*[-–]\s*\w+\s*[-–]\s*\d{1,2}/\w{3}/\d{4})', b)
        if not m: continue
        corpo = b[m.end():]; v = re.search(r'VÁLIDO ATÉ \S+', corpo)
        corpo = corpo[:v.end()] if v else re.split(r'ESTE AVISO|ÁREA [A-Z]+\b|WARNING', corpo)[0]
        if not re.search(r'/RJ|RIO DE JANEIRO|CABO FRIO|ARRAIAL|ANGRA|PARATY|NITER', corpo, re.I): continue
        out.append(dict(nr=m.group(1), tipo=m.group(2).strip().title(), emit=m.group(3).strip(), txt=' '.join(corpo.split())[:400]))
    d['marinha'] = dict(ts=NOW.strftime('%d/%m/%Y %H:%M'), url='https://www.marinha.mil.br/chm/dados-do-smm-avisos-de-mau-tempo/avisos-de-mau-tempo', a=out)
    return f'{len(out)} avisos para o litoral do RJ'


# ------------------------------------------------------------------ abrigos temporários potenciais (OpenStreetMap), 1 vez por dia
PUBRE = re.compile(r'\b(municipal|estadual|federal|ciep|caic|cefet|faetec|pedro ii|naves do conhecimento|col[eé]gio de aplica[cç][aã]o)\b|^(e\.?\s?m\.?|c\.?\s?e\.?|e\.?\s?e\.?|edi|cm|ce)\s', re.I)
def _gzjson(path):
    import base64, gzip
    raw = open(path, 'rb').read()
    try: return json.loads(gzip.decompress(base64.b64decode(raw)))
    except Exception: return json.loads(gzip.decompress(raw))
def _setores():
    from shapely.geometry import Polygon, MultiPolygon
    base = os.path.join(os.path.dirname(STATIC), '..', 'site', 'risk')
    T = _gzjson(os.path.join(base, 'setores.topo.gz.txt')); A = _gzjson(os.path.join(base, 'attr.json.gz.txt'))
    (sx, sy), (tx, ty) = T['transform']['scale'], T['transform']['translate']
    dec = []
    for a in T['arcs']:
        x = y = 0; pts = []
        for dx, dy in a: x += dx; y += dy; pts.append((x * sx + tx, y * sy + ty))
        dec.append(pts)
    def ring(ix):
        out = []
        for i in ix:
            pts = dec[i] if i >= 0 else dec[~i][::-1]
            out += pts if not out else pts[1:]
        return out
    G = []
    for g in T['objects']['setores']['geometries']:
        try:
            if g['type'] == 'Polygon': geo = Polygon(ring(g['arcs'][0]), [ring(h) for h in g['arcs'][1:]])
            elif g['type'] == 'MultiPolygon': geo = MultiPolygon([Polygon(ring(p[0]), [ring(h) for h in p[1:]]) for p in g['arcs']])
            else: continue
            G.append((geo, g['properties']['i']))
        except Exception: pass
    return G, A

@source('abrigos potenciais (OpenStreetMap)')
def abrigos(d):
    old = d.get('abrigos')
    if old and old.get('t') and (time.time() - old['t']) < 23 * 3600: return f"mantido ({len(old['e'])} locais, consulta de {old['ts']})"
    from shapely.geometry import Point, shape
    from shapely.strtree import STRtree
    q = '[out:json][timeout:180];area["ISO3166-2"="BR-RJ"][admin_level=4]->.rj;(nwr["amenity"="school"](area.rj);nwr["leisure"="stadium"](area.rj););out center tags;'
    E = None
    for ep in ('https://overpass-api.de/api/interpreter', 'https://overpass.private.coffee/api/interpreter', 'https://maps.mail.ru/osm/tools/overpass/api/interpreter', 'https://overpass.kumi.systems/api/interpreter'):
        try:
            rr = S.post(ep, data={'data': q}, timeout=200, headers={'User-Agent': 'monitor-eventos-climaticos-rj/1.0', 'Accept': '*/*'})
            log('overpass', ep, rr.status_code, len(rr.content), rr.text[:160].replace('\n', ' ') if rr.content[:1] != b'{' else '')
            if rr.ok and rr.content[:1] == b'{': E = rr.json()['elements']; break
        except Exception as e: log('overpass', ep, repr(e)[:80])
    if E is None: raise RuntimeError('Overpass indisponível')
    G, A = _setores(); tree = STRtree([g for g, _ in G])
    MU = [(shape(f['geometry']), f['properties']['n']) for f in d['mun']['features']]; mtree = STRtree([m for m, _ in MU])
    O = [o for o in json.load(open(os.path.join(STATIC, 'obm.json'))) if not o['esp']]
    hav = lambda a, b, c, e: 6371 * 2 * math.asin(math.sqrt(math.sin(math.radians(c - a) / 2) ** 2 + math.cos(math.radians(a)) * math.cos(math.radians(c)) * math.sin(math.radians(e - b) / 2) ** 2))
    out = []
    for e in E:
        t = e.get('tags', {}); nm = (t.get('name') or '').strip()
        la = e.get('lat') or (e.get('center') or {}).get('lat'); lo = e.get('lon') or (e.get('center') or {}).get('lon')
        if la is None or not nm: continue
        if t.get('amenity') == 'school':
            if not (PUBRE.search(nm) or re.search(r'public|municipal|state|federal|government', t.get('operator:type', ''), re.I)): continue
            if re.search(r'particular|privad|ltda', nm, re.I): continue
            k = 'E'
        else: k = 'S'
        pt = Point(lo, la)
        rid = rin = -1
        for j in tree.query(pt):
            if G[j][0].contains(pt): i = G[j][1]; rid, rin = A['rid'][i], A['rin'][i]; break
        mun = next((MU[j][1] for j in mtree.query(pt) if MU[j][0].contains(pt)), '')
        if not mun: continue
        q1 = min(O, key=lambda o: hav(la, lo, o['la'], o['lo']))
        cap = t.get('capacity'); cap = int(cap) if cap and str(cap).isdigit() else None
        out.append([k, nm[:80], round(la, 5), round(lo, 5), mun, rid, rin, cap, q1['code'], q1['desc'], round(hav(la, lo, q1['la'], q1['lo']), 1)])
    d['abrigos'] = dict(t=int(time.time()), ts=NOW.strftime('%d/%m/%Y %H:%M'), ridN=A['ridN'], rinN=A['rinN'],
                        fonte='OpenStreetMap (© colaboradores do OSM, licença ODbL); risco do setor: CEPEDEC/SEDEC-RJ', e=out)
    return f"{sum(1 for x in out if x[0] == 'E')} escolas públicas e {sum(1 for x in out if x[0] == 'S')} estádios"

# ------------------------------------------------------------------ sirenes (experimental)
@source('sirenes')
def sirenes(d):
    # Mesma consulta pública que o mapa de sirenes faz (MapaControle?cmd=consultaEstacoesAtualiza).
    base = 'https://sirene.cbmerj.rj.gov.br:8443/sirenesestadorj/'
    get(base + 'MapaControle?cmd=consultaPluviometrosMapaPublico', timeout=30)
    r = get(base + 'MapaControle?cmd=consultaEstacoesAtualiza', timeout=40)
    L = json.loads(r.text); L = list(L.values()) if isinstance(L, dict) else L
    def g(o, *ks):
        for k in ks:
            o = (o or {}).get(k) if isinstance(o, dict) else None
        return o
    def coord(o):
        for a, b in (('latitude', 'longitude'), ('lat', 'lng'), ('lat', 'lon')):
            for src in (o, o.get('equipamento') or {}, o.get('pluviometro') or {}):
                if src.get(a) not in (None, '') and src.get(b) not in (None, ''): return float(src[a]), float(src[b])
        return None
    idx = {(round(s[0], 3), round(s[1], 3)): s for s in d['sirenes']['s']}
    n = 0
    for o in L:
        if not isinstance(o, dict): continue
        c = coord(o)
        if not c: continue
        s = idx.get((round(c[0], 3), round(c[1], 3)))
        if not s: continue
        stE = g(o, 'logStatusEstacaoTemp', 'fk_idStatusEstacao'); stA = g(o, 'logStatusEstacaoTemp', 'fk_idStatusAcaoEstacao')
        off = str(g(o, 'pluviometro', 'flagOffLine')) == '1'
        t1 = num(g(o, 'pluviometro', 'tempo1')); t2 = num(g(o, 'pluviometro', 'tempo2'))
        tocando = str(stE) == '1' and str(stA) not in ('4', '0', 'None')
        s[5] = 'tocando' if tocando else ('atrasada' if off or str(stE) in ('2', '3') else 'standby')
        h = t2 or 0
        s[6] = 0 if h < 0.2 else 1 if h <= 5 else 2 if h <= 25 else 3 if h <= 50 else 4
        if t1 is not None: s[7] = t1
        if t2 is not None: s[8] = t2
        md = g(o, 'pluviometro', 'modelo') or ''
        s[9] = (md[:5] + ' ' + md[11:16]) if re.match(r'\d\d/\d\d/\d{4} \d\d:\d\d', md) else NOW.strftime('%d/%m %H:%M'); n += 1
    if n < 40: raise RuntimeError(f'só {n} sirenes reconhecidas')
    d['sirenes']['ts'] = NOW.strftime('%d/%m/%Y %H:%M')
    return f"{n} sirenes, {sum(1 for x in d['sirenes']['s'] if x[5] == 'tocando')} tocando"

# ------------------------------------------------------------------ Defesa Civil de Niterói (SVIDA, dado aberto no ArcGIS da prefeitura)
NIT = 'https://services8.arcgis.com/TpaOLI1HCh5AcRQB/ArcGIS/rest/services/Grouplayer_SVIDA_SMDCG_view/FeatureServer/'
def nit_q(layer, fields):
    r = get(NIT + f'{layer}/query', params=dict(where='1=1', outFields=fields, returnGeometry='true', outSR='4326', f='json'), timeout=40).json()
    if 'error' in r: raise RuntimeError(str(r['error'])[:100])
    return r.get('features') or []

@source('Defesa Civil de Niterói')
def niteroi(d):
    # Pluviômetros (camada 15): chuva em 1 h, 4 h, 24 h e 96 h. Entram na tabela de chuva com o tipo 'N'.
    rows, newest = [], None
    for i, f in enumerate(nit_q(15, 'tx_estacao,dt_data,fl_pp1h,fl_pp4h,fl_pp24h,fl_pp96h')):
        a, g = f['attributes'], f.get('geometry') or {}
        nm = (a.get('tx_estacao') or '').strip()
        if not nm or 'TESTE' in nrm(nm) or g.get('y') is None: continue
        try: t = dt.datetime.strptime(a['dt_data'], '%d/%m/%Y %H:%M')
        except Exception: continue
        age = max(0, int((NOW - t).total_seconds() // 60))
        if age > 7 * 1440: continue  # estação desativada
        n = lambda k: (round(a[k], 1) if a.get(k) is not None else None)
        # O SVIDA não tem 3 h, 6 h nem 72 h. Na coluna de 6 h vai a chuva de 4 h (piso do valor de 6 h).
        rows.append([f'NIT{i+1}', nm, 'Niterói', 'RJ', round(g['y'], 5), round(g['x'], 5), 'N',
                     n('fl_pp1h'), None, n('fl_pp4h'), None, n('fl_pp24h'), None, None, n('fl_pp96h'), t.strftime('%d/%m %H:%M'), age])
        if age <= 60: newest = max(newest or t, t)
    if len(rows) < 10: raise RuntimeError(f'só {len(rows)} pluviômetros')
    d['plu']['st'] = [r for r in d['plu']['st'] if r[6] != 'N'] + rows
    # Sirenes (camada 12): status Mobilizada / Desmobilizada. Sem leitura recente dos pluviômetros, ficam "sem comunicação".
    p1 = {nrm(r[1]): r for r in rows}
    fresh = newest is not None
    sir = []
    for f in nit_q(12, 'tx_sirene,tx_status'):
        a, g = f['attributes'], f.get('geometry') or {}
        nm = (a.get('tx_sirene') or '').strip()
        if not nm or g.get('y') is None: continue
        st = nrm(a.get('tx_status'))
        est = 'tocando' if st.startswith('MOBILIZ') else ('standby' if fresh else 'atrasada')
        la, lo = round(g['y'], 5), round(g['x'], 5)
        pl = p1.get(nrm(re.sub(r'\s+(I+|\d)$', '', nm))) or min(rows, key=lambda r: (r[4] - la) ** 2 + (r[5] - lo) ** 2)
        h = pl[7] or 0
        ch = 0 if h < 0.2 else 1 if h <= 5 else 2 if h <= 25 else 3 if h <= 50 else 4
        sir.append([la, lo, nm, '', 'Niterói', est, ch, None, pl[7], pl[15], None, [], 'Defesa Civil de Niterói'])
    if len(sir) < 20: raise RuntimeError(f'só {len(sir)} sirenes')
    S_ = d['sirenes']; S_['s'] = [x for x in S_['s'] if x[4] != 'Niterói'] + sir
    S_['nit_ts'] = NOW.strftime('%d/%m/%Y %H:%M')
    try:
        e = nit_q(9, 'tx_estagio,dt_data')
        if e: d['nit_estagio'] = dict(est=e[0]['attributes'].get('tx_estagio'), ts=NOW.strftime('%d/%m/%Y %H:%M'))
    except Exception as ex: log('estágio Niterói', repr(ex))
    toc = sum(1 for x in sir if x[5] == 'tocando')
    return f"{len(rows)} pluviômetros, {len(sir)} sirenes, {toc} mobilizada(s), {hhmm(newest) if newest else 'sem leitura recente'}"

# ------------------------------------------------------------------ CEMADEN-RJ (experimental)
@source('risco CEMADEN-RJ')
def cemadenrj(d):
    # O painel da Defesa Civil entrega os dois mapas (hidrológico e deslizamento) como SVG com a cor de cada município.
    html = get('https://painelcemadenrj.defesacivil.rj.gov.br/monitoramento/v2/mapa/', timeout=40).text
    COR = {'dc3545': 'A', 'fd7e14': 'M', 'ffe510': 'B', 'ffff19': 'B', 'ffc107': 'M', '6f42c1': 'MA', '28a745': 'MB', '198754': 'MB'}
    regs = re.findall(r'<g id="([^"]+)">\s*<title>([^<]*)</title>.*?fill:\s*#([0-9a-fA-F]{6})', html, re.S)
    ts = re.findall(r'(\d\d/\d\d/\d{4}) às (\d\d:\d\d)', html)
    hid, geo, unk = {}, {}, set()
    for gid, title, cor in regs:
        k = slug(title or gid); v = COR.get(cor.lower())
        if v is None: unk.add(cor.lower()); continue
        (geo if k in hid else hid)[k] = v
    log('CEMADEN-RJ: regiões', len(regs), 'hid', len(hid), 'geo', len(geo), 'cores desconhecidas', unk)
    if len(hid) < 80: raise RuntimeError(f'só {len(hid)} municípios lidos')
    n = 0
    for f in d['mun']['features']:
        p = f['properties']; k = slug(p['n'])
        if k in hid: p['hid'] = hid[k]; n += 1
        if k in geo: p['geo'] = geo[k]
    d['cemaden']['ts'] = (ts[0][0] + ' ' + ts[0][1]) if ts else NOW.strftime('%d/%m/%Y %H:%M')
    return f"{n} municípios, {d['cemaden']['ts'][11:]}"

# ------------------------------------------------------------------ alertas por quartel
def alerts(d):
    from shapely.geometry import shape, Point, MultiPoint
    from shapely.ops import unary_union, voronoi_diagram
    O = json.load(open(os.path.join(STATIC, 'obm.json'))); A = [o for o in O if not o['esp']]
    FC = d.pop('_fc', None)
    if not FC: raise RuntimeError('sem previsão')
    for o, f in zip(A, FC): o['p4'], o['p4t'], o['p24'], o['d3'], o['gust'], o['gt'] = f
    mun = {f['properties']['n']: f for f in d['mun']['features']}
    geoms = {n: shape(f['geometry']) for n, f in mun.items()}
    state = unary_union(list(geoms.values())).buffer(0)
    km = lambda a, b, c, e: math.hypot((a-c)*111, (b-e)*111*math.cos(math.radians(a)))
    vd = voronoi_diagram(MultiPoint([(o['lo'], o['la']) for o in A]), envelope=state.envelope.buffer(1))
    for o in A:
        p = Point(o['lo'], o['la']); o['cell'] = [c for c in vd.geoms if c.contains(p)][0].intersection(state)
    for n, g in geoms.items():
        rp = g.representative_point(); best = min(A, key=lambda o: km(rp.y, rp.x, o['la'], o['lo'])); best.setdefault('serve', []).append(n)
    ST = [s for s in d['plu']['st'] if s[16] <= 120 and s[3] == 'RJ']
    RK = {'MB': 0, 'B': 1, 'M': 2, 'A': 3, 'MA': 4}
    for o in A:
        munis = sorted(set(o.get('serve', []) + [o['mun']])); o['munis'] = munis
        cb = o['cell'].buffer(0.02); ins = [s for s in ST if cb.contains(Point(s[5], s[4]))]
        o['a72'] = max([s[13] or 0 for s in ins], default=None)
        h = max(munis, key=lambda m: RK.get(mun[m]['properties']['hid'], 0)); g = max(munis, key=lambda m: RK.get(mun[m]['properties']['geo'], 0))
        o['hid'] = mun[h]['properties']['hid']; o['geo'] = mun[g]['properties']['geo']
        c = []
        if o['p4'] >= 30: c.append(f"previsão de {o['p4']:.0f} mm em 4 h (a partir de {o['p4t'][3:]}h de {o['p4t'][:2]}/{NOW:%m})")
        if o['p24'] >= 50: c.append(f"previsão de {o['p24']:.0f} mm em 24 h")
        if o['a72'] is not None and o['a72'] >= 50 and (RK.get(o['hid'], 0) >= 3 or RK.get(o['geo'], 0) >= 3):
            rk = ' e '.join(([f"risco hidrológico {'muito alto' if o['hid'] == 'MA' else 'alto'}"] if RK.get(o['hid'], 0) >= 3 else []) +
                            ([f"risco de deslizamento {'muito alto' if o['geo'] == 'MA' else 'alto'}"] if RK.get(o['geo'], 0) >= 3 else []))
            c.append(f"solo encharcado ({o['a72']:.0f} mm em 72 h) e {rk} no CEMADEN-RJ")
        o['a3'] = max([s[8] or 0 for s in ins if s[16] <= 60], default=0)
        if o['a3'] >= 30: c.append(f"chuva forte em curso ({o['a3']:.0f} mm em 3 h medidos)")
        o['cond'] = c; o['nivel'] = 2 if len(c) >= 2 else 1 if c else 0
        o['watch'] = o['nivel'] == 0 and (o['p4'] >= 20 or o['p24'] >= 35 or (o['a72'] or 0) >= 50)
        o['alert_by'] = None
        if o['p4'] >= 30:
            dd = int(o['p4t'][:2]); hh = int(o['p4t'][3:])
            base = NOW.replace(day=dd, hour=0, minute=0) if dd >= NOW.day else (NOW.replace(day=1, hour=0, minute=0) + dt.timedelta(days=32)).replace(day=dd)
            ab = base + dt.timedelta(hours=hh - 4)
            o['alert_by'] = ab.strftime('%d/%m %Hh') if ab > NOW else NOW.strftime('%d/%m') + ' agora'
        o['alert_by'] = o['alert_by'] or (NOW.strftime('%d/%m') + ' agora' if o['nivel'] else None)
    # GRD (PTO Operação Extremos)
    OS = json.load(open(os.path.join(STATIC, 'osrm_in.json')))
    M = [list(map(int, l.split(','))) for l in open(os.path.join(STATIC, 'osrm.csv')).read().strip().split('\n')]
    T = lambda s, e: M[OS['srcc'].index(s)][OS['dstc'].index(e)]
    for o in A: o['grd'] = bool(re.match(r'^\d+º GBM$', o['sig'])) or o['sig'] == 'GOCG'
    from collections import Counter
    ngrd = Counter(o['cba'] for o in A if o['grd']); used = set(); moved = {}
    hm = lambda m: f"{m//60}h{m%60:02d}" if m >= 60 else f"{m} min"
    def best(o):
        c = [T(g['code'], o['code']) for g in A if g['grd'] and g['nivel'] == 0 and g['cba'] == o['cba'] and g['code'] != o['code']]
        return min(c) if c else 999
    for o in sorted([x for x in A if x['nivel'] > 0], key=lambda x: (-x['nivel'], best(x), x['p4t'])):
        o['grd_sug'] = None
        if o['grd'] and o['nivel'] < 2: o['grd_txt'] = 'GRD própria em prontidão no quartel'; continue
        ok = lambda g: g['grd'] and g['nivel'] == 0 and g['code'] != o['code'] and g['code'] not in used and moved.get(g['cba'], 0) < ngrd[g['cba']] - 1
        cand = [g for g in A if ok(g)]
        same = sorted([g for g in cand if g['cba'] == o['cba']], key=lambda g: T(g['code'], o['code']))
        oth = sorted([g for g in cand if g['cba'] != o['cba']], key=lambda g: T(g['code'], o['code']))
        if same and T(same[0]['code'], o['code']) <= 90: g = same[0]; dec = 'Cmt do ' + o['cba']
        elif oth and T(oth[0]['code'], o['code']) <= 60: g = oth[0]; dec = 'EMG (apoio entre CBAs)'
        else:
            o['grd_sug'] = dict(sec=True, cba=o['cba'])
            o['grd_txt'] = f"Acionar GRD do apoio secundário do {o['cba']} (PTO 5.1.2); GRDs primárias próximas já empregadas ou a mais de 90 min; decisão: CHEMG ou Subchefe Operacional"; continue
        t = T(g['code'], o['code']); used.add(g['code']); moved[g['cba']] = moved.get(g['cba'], 0) + 1
        o['grd_sug'] = dict(de=g['desc'], cba=g['cba'], t=t, tt=hm(t), dec=dec, partir=NOW.strftime('%d/%m') + ' agora', chegar='', watch=g['watch'])
        o['grd_txt'] = ('GRD adicional' if o['grd'] else 'GRD') + f" do {g['desc']} ({g['cba']}), {hm(t)} por estrada; decisão: {dec}"
    # alerta de calor e fogo (independente do alerta de chuva)
    CQ = (d.get('calor') or {}).get('q', {}); FO = (d.get('focos') or {}).get('f', []); AVC = d.get('inmet_calor') or []
    for o in A:
        c = []; h = [x for x in (CQ.get(o['code']) or [])[:2] if x]
        o['chi'] = max((x[1] for x in h), default=None); o['crh'] = min((x[2] for x in h), default=None)
        if o['chi'] is not None and o['chi'] >= 41: c.append(f"sensação térmica de {o['chi']:.0f} °C prevista em 48 h (faixa de perigo do índice de calor NOAA)")
        av = [a for a in AVC if (a['vig'] or a['ini'][:5] == (NOW + dt.timedelta(days=1)).strftime('%d/%m')) and set(a['ms']) & set(o['munis'])]
        if av: c.append(f"aviso {av[0]['cor']} do INMET ({av[0]['tipo'].lower()}) até {av[0]['fim']}")
        cb = o['cell'].buffer(0.02); ins = [s for s in ST if cb.contains(Point(s[5], s[4]))]
        a96 = max([s[14] or 0 for s in ins], default=None)
        if o['crh'] is not None and o['crh'] <= 30 and a96 is not None and a96 < 1: c.append(f"tempo seco: umidade mínima de {o['crh']}% prevista e sem chuva nos pluviômetros da área em 4 dias")
        nf = [f for f in FO if f[12] <= 24 and o['cell'].buffer(0.01).contains(Point(f[1], f[0]))]
        if nf: c.append(f"{len(nf)} foco{'s' if len(nf) > 1 else ''} de incêndio (INPE) na área nas últimas 24 h")
        o['ccond'] = c; o['cnivel'] = 2 if len(c) >= 2 else 1 if c else 0
        w = []; gm = max([o.get('gust') or 0] + [x[4] for x in h if len(x) > 4])
        o['vg'] = gm
        if gm >= 60: w.append(f"rajada de até {gm:.0f} km/h prevista em 48 h" + (' (faixa de grande perigo do INMET)' if gm >= 100 else ' (faixa de perigo do INMET, 60 a 100 km/h)'))
        AVV = d.get('inmet_vento') or []
        av = [a for a in AVV if (a['vig'] or a['ini'][:5] == (NOW + dt.timedelta(days=1)).strftime('%d/%m')) and set(a['ms']) & set(o['munis'])]
        if av: w.append(f"aviso {av[0]['cor']} do INMET ({av[0]['tipo'].lower()}) até {av[0]['fim']}")
        o['vcond'] = w; o['vnivel'] = 2 if (len(w) >= 2 or gm >= 100) else 1 if w else 0
    AD = {o['code']: o for o in A}
    for u in d['obm']['u']:
        o = AD.get(u['c'])
        if not o: continue
        u.update(nv=o['nivel'], w=o['watch'], cond=o['cond'], ab=o['alert_by'], p4=o['p4'], p4t=o['p4t'], p24=o['p24'], a72=o['a72'], mu=o['munis'],
                 hid=o['hid'], geo=o['geo'], g=o['gust'], grd=o['grd'], gt=o.get('grd_txt') if o['nivel'] else None, gs=o.get('grd_sug') if o['nivel'] else None,
                 cn=o['cnivel'], cc=o['ccond'], chi=o['chi'], crh=o['crh'], vn=o['vnivel'], vc=o['vcond'], vg=o['vg'])
    d['obm']['ts'] = NOW.strftime('%d/%m/%Y %H:%M')

# ------------------------------------------------------------------ impacto
def impact(d):
    from collections import defaultdict
    B = json.load(open(os.path.join(STATIC, 'impact_base.json'))); R = 5.0; n = len(B['mun']); Mn = B['muns']
    def hav(a, b, c, e):
        p = math.pi/180; x = math.sin((c-a)*p/2)**2 + math.cos(a*p)*math.cos(c*p)*math.sin((e-b)*p/2)**2
        return 12742*math.asin(math.sqrt(x))
    MI = {nrm(m).replace("'", ''): i for i, m in enumerate(Mn)}
    G = defaultdict(list)
    for i in range(n): G[(int(B['lat'][i]*20), int(B['lon'][i]*20))].append(i)
    def near(la, lo):
        return [i for dy in range(-3, 4) for dx in range(-3, 4) for i in G.get((int(la*20)+dy, int(lo*20)+dx), []) if hav(la, lo, B['lat'][i], B['lon'][i]) <= R]
    def summ(ids):
        s = {'ridP': 0, 'ridD': 0, 'rinP': 0, 'rinD': 0, 'c9': 0, 'i70': 0, 'pcd': 0, 'pes': 0}; fc = defaultdict(int); bai = defaultdict(int)
        for i in ids:
            p = B['pes'][i]; s['pes'] += p; hi = False
            if B['rid'][i] == 5: s['ridP'] += p; s['ridD'] += B['dom'][i]; hi = True
            if B['rin'][i] == 5: s['rinP'] += p; s['rinD'] += B['dom'][i]; hi = True
            if hi:
                s['c9'] += B['c9'][i]; s['i70'] += B['i70'][i]; s['pcd'] += B['pcd'][i]
                if B['fcu'][i] >= 0: fc[B['fcu'][i]] += p
                if B['bibN'][B['bib'][i]]: bai[B['bibN'][B['bib'][i]]] += p
        s['expP'] = sum(B['pes'][i] for i in ids if B['rid'][i] == 5 or B['rin'][i] == 5)
        s['fcu'] = [[B['fN'][k], v] for k, v in sorted(fc.items(), key=lambda x: -x[1])][:8]; s['nfcu'] = len(fc)
        s['bai'] = [[k, v] for k, v in sorted(bai.items(), key=lambda x: -x[1])][:6]; return s
    v = lambda x: x or 0
    st = [r for r in d['plu']['st'] if r[16] <= 60 and r[4] is not None]
    strong = [r for r in st if v(r[7]) >= 10 or v(r[9]) >= 25 or v(r[8]) >= 30]
    zones = defaultdict(list)
    for r in strong: zones[r[2]].append(r)
    chuva = []; rings = []
    for m, rs in zones.items():
        ids = set()
        for r in rs: ids |= set(near(r[4], r[5])); rings.append([round(r[4], 4), round(r[5], 4), r[1], m, v(r[7]), v(r[8]), v(r[9])])
        s = summ(ids); s.update(mun=m, est=[r[1] for r in rs], r1=max(v(r[7]) for r in rs), r3=max(v(r[8]) for r in rs), r6=max(v(r[9]) for r in rs), a72=max(v(r[13]) for r in rs))
        chuva.append(s)
    chuva.sort(key=lambda s: -s['expP'])
    byM = defaultdict(list)
    for i in range(n): byM[B['mun'][i]].append(i)
    hid = []; geo = []
    for f in d['mun']['features']:
        p = f['properties']; mi = MI.get(nrm(p.get('n')).replace("'", ''))
        if mi is None: continue
        if p.get('hid') in ('A', 'MA'):
            s = summ(byM[mi]); hid.append(dict(mun=Mn[mi], niv=p['hid'], rinP=s['rinP'], rinD=s['rinD'], c9=s['c9'], i70=s['i70'], pcd=s['pcd'], nfcu=s['nfcu'], pes=s['pes']))
        if p.get('geo') in ('A', 'MA'):
            s = summ(byM[mi]); geo.append(dict(mun=Mn[mi], niv=p['geo'], ridP=s['ridP'], ridD=s['ridD'], c9=s['c9'], i70=s['i70'], pcd=s['pcd'], nfcu=s['nfcu'], pes=s['pes']))
    hid.sort(key=lambda x: (x['niv'] != 'MA', -x['rinP'])); geo.sort(key=lambda x: (x['niv'] != 'MA', -x['ridP']))
    zmap = {s['mun']: s for s in chuva}
    for u in d['obm']['u']:
        u['imp'] = None
        for m in u.get('mu', []):
            if m in zmap: z = zmap[m]; u['imp'] = dict(mun=m, ridP=z['ridP'], rinP=z['rinP'], nfcu=z['nfcu']); break
    d['impacto'] = dict(ts=NOW.strftime('%d/%m/%Y %H:%M'), raio=R, chuva=chuva, hid=hid, geo=geo, rings=rings,
                        tot=dict(expP=sum(s['expP'] for s in chuva), ridP=sum(s['ridP'] for s in chuva), rinP=sum(s['rinP'] for s in chuva),
                                 nfcu=sum(s['nfcu'] for s in chuva), hidRin=sum(h['rinP'] for h in hid)))

# ------------------------------------------------------------------ textos automáticos
def br(x, dec=0): return f'{x:.{dec}f}'.replace('.', ',')
def texts(d):
    G = NOW.strftime('%Hh%M')
    st = [s for s in d['plu']['st'] if s[16] <= 60]
    def top(i):
        seen = set(); out = []
        for s in sorted([s for s in st if (s[i] or 0) > 0], key=lambda s: -(s[i] or 0)):
            if s[2] in seen: continue
            seen.add(s[2]); out.append(s)
        return out
    t1, t3 = top(7), top(8)
    rios = [s for s in d['stations'] if s.get('now') is not None and s.get('d6') is not None]
    att = [s for s in rios if s.get('cotas') and s['cotas'][0] and s['now'] >= s['cotas'][0]]
    sobe = sorted([s for s in rios if (s.get('d6') or 0) >= 30], key=lambda s: -s['d6'])
    AL = sorted([u for u in d['obm']['u'] if u.get('nv')], key=lambda u: -u['nv'])
    sir = d['sirenes']['s']; toc = [s for s in sir if s[5] == 'tocando']; atr = [s for s in sir if s[5] == 'atrasada']
    hidA = sum(1 for f in d['mun']['features'] if f['properties']['hid'] in ('A', 'MA'))
    it = d.get('_inmet_top')
    def chuva_txt():
        if not t1 or (t1[0][7] or 0) < 5: return 'Sem chuva relevante na última hora nos pluviômetros com dado recente.'
        return 'Última hora: ' + ', '.join(f"{s[2]} {br(s[7])} mm" for s in t1[:5]) + '. Últimas 3 h: ' + ', '.join(f"{s[2]} {br(s[8])} mm" for s in t3[:5]) + '.'
    def rio_txt():
        p = []
        if att: p.append('Acima da cota de atenção: ' + ', '.join(f"{s['name']} ({br(s['now']/100, 2)} m, {'+' if s['d6'] >= 0 else ''}{s['d6']:.0f} cm em 6 h)" for s in att) + '.')
        if sobe: p.append('Subindo rápido: ' + ', '.join(f"{s['name']} +{s['d6']:.0f} cm em 6 h" for s in sobe[:5]) + '.')
        return ' '.join(p) or 'Nenhum rio acima da cota de atenção nem subindo rápido.'
    al_txt = (f"{len(AL)} quartéis em alerta: " + ', '.join(f"{u['d']} (nível {u['nv']})" for u in AL) + '.') if AL else 'Nenhum quartel em alerta.'
    sir_txt = (f"{len(toc)} sirene(s) tocando: " + ', '.join(f'{s[2]} ({s[4]})' for s in toc) + '.') if toc else f'Nenhuma sirene tocando; {len(atr)} sem comunicação recente.'
    in_txt = f"INMET: aviso {it[0]} em {it[1]} municípios." if it else 'INMET: sem aviso em vigor.'
    falhas = [k for k, v in STATUS.items() if not v.startswith('ok')]
    d['gerado'] = NOW.strftime('%Y-%m-%dT%H:%M:00-03:00'); d['gerado_txt'] = NOW.strftime('%d/%m/%Y às ') + G
    d['stamp'] = f"<b>{NOW:%d/%m/%Y} · {G}</b><br>Atualização automática<br>{in_txt}"
    d['lastupd'] = (f'<b>Última atualização automática: {NOW:%d/%m/%Y} às {G}.</b> <span class="src">Coleta a cada 15 minutos. ' +
                    ' · '.join(f'{k}: {v}' for k, v in STATUS.items()) + ('. <b>Fontes com falha mantêm o último dado obtido.</b>' if falhas else '') + '</span>')
    d['analise'] = [['Rios.', rio_txt()], ['Chuva medida.', chuva_txt()], ['Avisos.', d['inmet_txt']],
                    ['Risco CEMADEN-RJ.', f'{hidA} municípios em risco hidrológico alto ou muito alto (dado de {d["cemaden"]["ts"]}).'],
                    ['Quartéis.', al_txt], ['Sirenes.', sir_txt]]
    b = d['boletim']; b['n'] = 'automático'; b['titulo'] = 'Boletim automático · ' + NOW.strftime('%d/%m/%Y %Hh%M')
    b['emitido'] = NOW.strftime('%d/%m/%Y às ') + G; b['dados'] = ' · '.join(f'{k}: {v}' for k, v in STATUS.items())
    keep = b['secoes'][-1]
    b['secoes'] = [['1. Síntese', '<ul>' + ''.join(f'<li><b>{a}</b> {t}</li>' for a, t in d['analise']) + '</ul>'],
                   ['2. Chuva medida', f'<p>{chuva_txt()}</p><p>Nos municípios sem pluviômetro ativo, confirmar com a guarnição.</p>'],
                   ['3. Rios', f'<p>{rio_txt()}</p>'],
                   ['4. Previsão', f"<p>{d['inmet_txt']}</p>"],
                   ['5. Observação', '<p>Texto gerado automaticamente a partir dos dados. A análise do comando e os relatórios em PDF continuam sob demanda.</p>'], keep]
    d['boletim_wpp'] = (f"*BOLETIM AUTOMÁTICO · {NOW:%d/%m/%Y} {G}*\n\n*RIOS* {rio_txt()}\n\n*CHUVA* {chuva_txt()}\n\n*{in_txt}*\n\n*QUARTÉIS* {al_txt}\n\n*SIRENES* {sir_txt}\n\n"
                        "_Fontes: CEMADEN, Alerta Rio, ANA, CEMADEN-RJ, Defesa Civil de Niterói, INMET, Open-Meteo, sistema de sirenes._")

def main():
    d = load_base()
    try: d['hosp'] = json.load(open(os.path.join(STATIC, 'hosp.json')))
    except Exception as e: log('hosp.json', repr(e))
    for fn in (cemaden, alertario, ana, inmet, forecast, calor, focos, focos10, riscofogo, vento, ondas, marinha, sirenes, niteroi, cemadenrj, abrigos): fn(d)
    idade_alerta_rio(d)
    try: alerts(d); STATUS['quartéis e GRD'] = 'ok'
    except Exception as e: STATUS['quartéis e GRD'] = 'falhou: ' + str(e)[:100]; log('FAIL alerts', repr(e))
    try: impact(d); STATUS['impacto'] = 'ok'
    except Exception as e: STATUS['impacto'] = 'falhou: ' + str(e)[:100]; log('FAIL impact', repr(e))
    d.pop('_fc', None)
    texts(d); d.pop('_inmet_top', None)
    d['fontes'] = STATUS
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    json.dump(d, open(OUT, 'w'), ensure_ascii=False, separators=(',', ':'))
    snapshot_log(d)

def snapshot_log(d):
    # Cópia compacta da parte que muda a cada rodada (mesmos dados públicos do data.json), no log da execução,
    # para os relatórios internos lerem sem depender do site. Sem dado do Sisgeo.
    try:
        import gzip, base64
        skip = {'bg', 'land', 'named', 'states', 'rh', 'hosp', 'abrigos', 'labels'}
        o = {k: v for k, v in d.items() if k not in skip}
        o['mun'] = [f['properties'] for f in d['mun']['features']]
        o['obm'] = {'u': d['obm']['u']}
        if 'vento' in d: o['vento'] = {k: v for k, v in d['vento'].items() if k not in ('u', 'v')}
        b = base64.b64encode(gzip.compress(json.dumps(o, ensure_ascii=False, separators=(',', ':')).encode())).decode()
        for i in range(0, len(b), 30000): print(f'SNAP {i // 30000:03d} {b[i:i + 30000]}')
        print('SNAP END')
    except Exception as e: log('snapshot falhou', e)
    log('gravado', OUT, os.path.getsize(OUT), 'bytes'); log(json.dumps(STATUS, ensure_ascii=False, indent=1))
    if sum(1 for v in STATUS.values() if v.startswith('ok')) < 3: sys.exit('menos de 3 fontes funcionaram')

if __name__ == '__main__': main()
