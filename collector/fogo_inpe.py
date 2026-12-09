# Risco de Fogo previsto do INPE (Programa Queimadas) por município, a partir dos GeoTIFF RF.PREV.T0 a T3.
# Os arquivos têm 17 MB cada (Brasil inteiro, 0,01 grau). Aqui só se baixam o cabeçalho e os blocos (tiles)
# que cobrem o RJ, por pedidos parciais (HTTP Range). Sem dependência nova: TIFF e LZW lidos à mão.
import math, struct

RF_URL = 'https://dataserver-coids.inpe.br/queimadas/queimadas/riscofogo_meteorologia/previsto/risco_fogo/RF.PREV.T{}.tif'
FOCOS10_DIR = 'https://dataserver-coids.inpe.br/queimadas/queimadas/focos/csv/10min/'
RJ_BOX = (-44.95, -23.40, -40.90, -20.70)   # lon min, lat min, lon max, lat max

# ---------------------------------------------------------------- LZW do TIFF (código de 9 a 12 bits, MSB primeiro)
def lzw_decode(data):
    out = bytearray(); tab = [bytes([i]) for i in range(256)] + [b'', b'']
    width = 9; bitpos = 0; n = len(data) * 8; prev = None
    while bitpos + width <= n:
        b = bitpos >> 3; s = bitpos & 7
        chunk = int.from_bytes(data[b:b + 3].ljust(3, b'\0'), 'big')
        code = (chunk >> (24 - s - width)) & ((1 << width) - 1); bitpos += width
        if code == 256:
            tab = tab[:258]; width = 9; prev = None; continue
        if code == 257: break
        if prev is None:
            ent = tab[code]; out += ent; prev = ent; continue
        if code < len(tab): ent = tab[code]; tab.append(prev + ent[:1])
        else: ent = prev + prev[:1]; tab.append(ent)
        out += ent; prev = ent
        L = len(tab)
        if L == 511: width = 10
        elif L == 1023: width = 11
        elif L == 2047: width = 12
    return bytes(out)

# ---------------------------------------------------------------- leitura parcial do GeoTIFF
def tiff_header(buf):
    le = buf[:2] == b'II'; E = '<' if le else '>'
    ifd = struct.unpack(E + 'I', buf[4:8])[0]
    n = struct.unpack(E + 'H', buf[ifd:ifd + 2])[0]; T = {}
    SZ = {1: 1, 2: 1, 3: 2, 4: 4, 5: 8, 7: 1, 11: 4, 12: 8, 16: 8}; FM = {1: 'B', 3: 'H', 4: 'I', 12: 'd', 16: 'Q'}
    for i in range(n):
        o = ifd + 2 + i * 12
        tag, typ, cnt = struct.unpack(E + 'HHI', buf[o:o + 8])
        size = SZ.get(typ, 1) * cnt
        off = o + 8 if size <= 4 else struct.unpack(E + 'I', buf[o + 8:o + 12])[0]
        if typ not in FM and typ != 2: continue   # tipos sem uso aqui (racional, indefinido)
        if off + size > len(buf): raise ValueError(f'tag {tag} fora do cabeçalho baixado')
        raw = buf[off:off + size]
        T[tag] = raw.decode('latin1').rstrip('\0') if typ == 2 else list(struct.unpack(E + FM[typ] * cnt, raw))
    h = dict(E=E, w=T[256][0], h=T[257][0], bits=T[258][0], comp=T[259][0], tw=T[322][0], th=T[323][0],
             off=T[324], cnt=T[325], pred=T.get(317, [1])[0], fmt=T.get(339, [1])[0])
    sc, tp = T[33550], T[33922]
    h['x0'], h['y0'], h['dx'], h['dy'] = tp[3] - tp[0] * sc[0], tp[4] + tp[1] * sc[1], sc[0], sc[1]
    if h['comp'] != 5 or h['bits'] != 64 or h['fmt'] != 3 or h['pred'] != 1:
        raise ValueError(f"formato inesperado (compressão {h['comp']}, {h['bits']} bits, tipo {h['fmt']}, preditor {h['pred']})")
    return h

def read_box(fetch_range, box=RJ_BOX):
    """fetch_range(a, b) devolve os bytes a..b (inclusive). Retorna (h, grid, c0, r0) com a grade do recorte."""
    buf = fetch_range(0, 65535); h = tiff_header(buf)
    lo0, la0, lo1, la1 = box
    c0 = max(0, int((lo0 - h['x0']) / h['dx'])); c1 = min(h['w'] - 1, int((lo1 - h['x0']) / h['dx']))
    r0 = max(0, int((h['y0'] - la1) / h['dy'])); r1 = min(h['h'] - 1, int((h['y0'] - la0) / h['dy']))
    tpr = math.ceil(h['w'] / h['tw'])
    W, H = c1 - c0 + 1, r1 - r0 + 1; grid = [[None] * W for _ in range(H)]
    for tr in range(r0 // h['th'], r1 // h['th'] + 1):
        for tc in range(c0 // h['tw'], c1 // h['tw'] + 1):
            k = tr * tpr + tc; a = h['off'][k]; nb = h['cnt'][k]
            raw = lzw_decode(fetch_range(a, a + nb - 1))
            vals = struct.unpack(h['E'] + 'd' * (len(raw) // 8), raw[:len(raw) // 8 * 8])
            for rr in range(h['th']):
                R = tr * h['th'] + rr
                if R < r0 or R > r1: continue
                for cc in range(h['tw']):
                    C = tc * h['tw'] + cc
                    if C < c0 or C > c1: continue
                    i = rr * h['tw'] + cc
                    if i < len(vals): grid[R - r0][C - c0] = vals[i]
    return h, grid, c0, r0

# ---------------------------------------------------------------- estatística por município
def mun_stats(h, grid, c0, r0, muns):
    """muns: lista de (nome, geometria shapely). Retorna {nome: (p90, mediana, fração >= 0,70, n válidos)}."""
    import numpy as np, shapely
    H, W = len(grid), len(grid[0])
    G = np.array([[np.nan if v is None else v for v in row] for row in grid], dtype=float)
    xs = h['x0'] + (np.arange(W) + c0 + 0.5) * h['dx']; ys = h['y0'] - (np.arange(H) + r0 + 0.5) * h['dy']
    X, Y = np.meshgrid(xs, ys)
    out = {}
    for nome, g in muns:
        bx = g.bounds
        sel = (X >= bx[0]) & (X <= bx[2]) & (Y >= bx[1]) & (Y <= bx[3])
        if not sel.any(): out[nome] = None; continue
        inside = np.zeros_like(sel); inside[sel] = shapely.contains_xy(g, X[sel], Y[sel])
        v = G[inside]; v = v[(v >= 0) & (v <= 1)]
        if v.size == 0: out[nome] = (None, None, None, 0); continue
        out[nome] = (float(np.percentile(v, 90)), float(np.median(v)), float((v >= 0.70).mean()), int(v.size))
    return out

def rcls(v):
    return None if v is None else 0 if v < 0.15 else 1 if v < 0.40 else 2 if v < 0.70 else 3 if v < 0.95 else 4
