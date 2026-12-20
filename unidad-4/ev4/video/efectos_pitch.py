"""Capa de efectos del pitch: subtítulos animados palabra a palabra + rotoscopia (texto gigante detrás del sujeto).

Uso:  python3 efectos_pitch.py <carpeta_trabajo>     (después de editar_pitch.py, que deja pitch_base.mp4)
"""
import json, os, re, subprocess, sys, unicodedata
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
FT = os.path.abspath(os.path.join(HERE, '..', '..', '..', 'unidad-2', 'ev2', 'fonts', 'ttf'))
W, H, FPS = 1920, 1080, 30
ORANGE, YELLOW, INK, BG = (255, 107, 53), (245, 165, 36), (245, 242, 250), (18, 16, 30)

# palabras que el reconocimiento escribe mal → forma correcta en pantalla
FIX = {'inacaprancagua': 'INACAP Rancagua', 'inacap': 'INACAP', 'benzina': 'bencina', 'cercotec': 'Sercotec', 'petrotipo': 'prototipo',
       'pretotipo': 'prototipo', 'madera': 'manera', 'síntema': 'sistema', 'tender': 'atender', 'anotan': 'anota', 'jocelyn': 'Josselyn',
       'joselyn': 'Josselyn', 'kini': 'Kine', 'kini.': 'Kine.', 'agenda pro': 'AgendaPro', 'quine': 'Kine', 'kine.': 'Kine.', 'plantado': 'planteado', 'podiendo': 'pudiendo'}

# frases mal reconocidas → texto correcto (se reparte el tiempo entre las palabras nuevas)
FRASES = [('inacaprancaba', 'INACAP Rancagua'), ('inacaprancagua', 'INACAP Rancagua'), ('aguas buenas', 'Aguas Buenas'),
          ('o higgins', "O'Higgins"), ('region dojin', "región de O'Higgins"), ('agenda pro', 'AgendaPro'),
          ('pudo realizar', 'pudo revisar'), ('en confundo', 'en conjunto'), ('quinizologia', 'kinesiología'), ('quincealogia', 'kinesiología'),
          ('san profe', 'salud. Profe,'), ('cuatro siglos', 'cuatro ciclos'), ('copiloto guinea', 'Copiloto Kine'), ('copiloto quini', 'Copiloto Kine'), ('ya no la inventamos', 'No la inventamos'), ('un al lado rural', 'un traslado rural'),
          ('9 990', '$9.990'), ('plus las apps', 'Las apps'), ('esta obligacion', 'esta aplicación'),
          ('solos gendas', 'solo agendan'), ('solo agenda', 'solo agendan'), ('son la agenda', 'solo agendan'), ('fondos sercotec', 'fondos Sercotec')]


def corregir(ws):
    toks = lambda: [norm(w[2]) for w in ws]
    for mal, bien in FRASES:
        f = mal.split(); t = toks(); i = 0
        while i <= len(t) - len(f):
            if t[i:i + len(f)] == f:
                a, b = ws[i][0], ws[i + len(f) - 1][1]
                punct = re.sub(r"^.*?([.,?!]*)$", r"\1", ws[i + len(f) - 1][2])
                nw = bien.split(); step = (b - a) / len(nw)
                rep = [[round(a + k * step, 3), round(a + (k + 1) * step, 3), x] for k, x in enumerate(nw)]
                if punct and not rep[-1][2].endswith(punct):
                    rep[-1][2] += punct
                ws[i:i + len(f)] = rep; t = toks(); i += len(nw)
            else:
                i += 1
    return ws


# momentos de rotoscopia: (frase que se busca en lo dicho, etiqueta pequeña, líneas grandes [(texto, color)])
MOMENTOS = [
    ('casi una hora', 'CADA NOCHE ANOTANDO', [('1 HORA', ORANGE)]),
    ('35', 'ENERO Y FEBRERO', [('−35%', ORANGE)]),
    ('ganancia real', 'CADA ATENCIÓN EN', [('GANANCIA', INK), ('REAL', ORANGE)]),
    ('realizo que le conviene', 'LA PREGUNTA DE JOSSELYN', [('¿QUÉ ME', INK), ('CONVIENE?', ORANGE)]),
    ('en un minuto', 'CIERRE DEL DÍA', [('1 MINUTO', ORANGE)]),
    ('21 de 21', 'COMPLETA SIN ERRORES', [('21/21 TAREAS', ORANGE)]),
    ('y cuesta', 'AL MES · 3 MESES GRATIS', [('$9.990', ORANGE)]),
    ('mes de marzo', 'PILOTO CON 5 KINES', [('MARZO', ORANGE)]),
    ('fondo sercotec', 'POSTULACIÓN A FONDOS', [('SERCOTEC', ORANGE)]),
]


def norm(t):
    t = unicodedata.normalize('NFD', t.lower())
    return re.sub(r'[^a-z0-9ñ ]', '', ''.join(c for c in t if unicodedata.category(c) != 'Mn')).strip()


def sh(*a):
    r = subprocess.run(a, capture_output=True, text=True)
    if r.returncode:
        print(r.stderr[-3000:]); sys.exit(1)
    return r


# ---------------------------------------------------------------- 1. transcripción del montaje
def transcribir(wd, base):
    cache = os.path.join(wd, 'palabras.json')
    if os.path.exists(cache) and os.path.getmtime(cache) > os.path.getmtime(base):
        return json.load(open(cache))
    import wave
    from faster_whisper import WhisperModel
    wav = os.path.join(wd, 'base.wav')
    sh('ffmpeg', '-y', '-v', 'error', '-i', base, '-ac', '1', '-ar', '16000', wav)
    w = wave.open(wav); a = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768
    m = WhisperModel('medium', device='cpu', compute_type='int8', cpu_threads=4)
    segs, _ = m.transcribe(a, language='es', word_timestamps=True, condition_on_previous_text=False,
                           initial_prompt="Copiloto Kine, Josselyn Toledo, San Fernando, AgendaPro, Aguas Buenas, Las Cabras, Sercotec, O'Higgins, prototipo, kinesióloga.")
    ws = []
    for s in segs:
        for x in s.words:
            t = x.word.strip()
            if not t:
                continue
            k = norm(t)
            if k in FIX:
                t = FIX[k] + re.sub(r'^.*?([.,?!]*)$', r'\1', t)
            ws.append([round(x.start, 3), round(x.end, 3), t])
    json.dump(ws, open(cache, 'w'), ensure_ascii=False)
    return ws


# ---------------------------------------------------------------- 2. rotoscopia
def buscar(ws, frase):
    f = norm(frase).split()
    toks = [norm(w[2]) for w in ws]
    for i in range(len(toks) - len(f) + 1):
        if all(toks[i + j].startswith(f[j]) for j in range(len(f))):
            return ws[i][0], ws[i + len(f) - 1][1]
    return None


def fit_font(d, lines, maxw, maxh):
    size = 600
    while size > 80:
        fnt = ImageFont.truetype(os.path.join(FT, 'bebas-neue-latin-400-normal.ttf'), size)
        if max(d.textlength(t, font=fnt) for t, _ in lines) <= maxw and size * 0.88 * len(lines) <= maxh:
            return fnt, size
        size -= 10
    return fnt, size


def capa_texto(kicker, lines, k, n, cara_abajo=None):
    """Texto gigante animado (pop + leve deriva) para el cuadro k de n.
    Devuelve: relleno (va DETRÁS del sujeto), contorno blanco (va DELANTE, salvo en el rostro) y etiqueta (DELANTE)."""
    im = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    fnt, size = fit_font(d, lines, 1880, 940)
    lh = int(size * 0.88)
    total = lh * len(lines)
    y = (H - total) // 2 - 30
    if cara_abajo and len(lines) == 1:          # una línea: bajo el rostro (sobre el pecho), para que no lo tape
        y = int(min(H - total - 95, max(y, cara_abajo - 0.12 * total)))
    dil = Image.new('L', (W, H), 0); dd = ImageDraw.Draw(dil)       # texto engrosado
    core = Image.new('L', (W, H), 0); dc = ImageDraw.Draw(core)     # texto normal
    mono = ImageFont.truetype(os.path.join(FT, 'dm-mono-latin-500-normal.ttf'), 36)
    kw = d.textlength(kicker, font=mono)
    top = Image.new('RGBA', (W, H), (0, 0, 0, 0)); dt = ImageDraw.Draw(top)
    ky = min(H - 76, y + total + 10)
    dt.rounded_rectangle([(W - kw) / 2 - 24, ky, (W + kw) / 2 + 24, ky + 56], 28, fill=ORANGE + (255,))
    dt.text(((W - kw) / 2, ky + 7), kicker, font=mono, fill=BG)
    for t, c in lines:
        tw = d.textlength(t, font=fnt); x = (W - tw) / 2
        d.text((x + 10, y + 12), t, font=fnt, fill=(0, 0, 0, 120))     # sombra
        d.text((x, y), t, font=fnt, fill=c + (255,))
        dd.text((x, y), t, font=fnt, fill=255, stroke_width=7, stroke_fill=255)
        dc.text((x, y), t, font=fnt, fill=255)
        y += lh
    ring = Image.fromarray(np.clip(np.asarray(dil, np.int16) - np.asarray(core, np.int16), 0, 255).astype(np.uint8))
    ol = Image.new('RGBA', (W, H), (255, 255, 255, 0)); ol.putalpha(ring)
    e = min(1, k / 7)                       # pop de entrada
    sc = 1.22 - 0.22 * (1 - (1 - e) ** 3) + 0.025 * (k / n)   # + deriva lenta
    res = []
    for L in (im, ol):
        big = L.resize((int(W * sc), int(H * sc)), Image.BICUBIC)
        o = Image.new('RGBA', (W, H), (0, 0, 0, 0)); o.paste(big, ((W - big.width) // 2, (H - big.height) // 2)); res.append(o)
    out, ol = res
    a = min(1, k / 5, (n - 1 - k) / 5)
    if a < 1:
        for L in (out, ol, top):
            L.putalpha(L.getchannel('A').point(lambda v: int(v * max(0, a))))
    return out, ol, top


FACE = None


def rostro(fr, prev):
    """Caja del rostro (detector Haar de OpenCV); se queda con la detección más grande. Si no detecta, usa la anterior."""
    global FACE
    import cv2
    if FACE is None:
        FACE = cv2.CascadeClassifier(os.path.join(HERE, 'modelos', 'haarcascade_frontalface_default.xml'))
    g = cv2.cvtColor(np.asarray(fr), cv2.COLOR_RGB2GRAY)
    r = FACE.detectMultiScale(g, 1.1, 5, minSize=(110, 110))
    if len(r) == 0:
        return prev
    x, y, w, h = max(r.tolist(), key=lambda b: b[2] * b[3])
    if prev is not None:                     # suaviza el movimiento de la caja
        x, y, w, h = [int(0.6 * a + 0.4 * b) for a, b in zip((x, y, w, h), prev)]
    return (x, y, w, h)


def mascara_rostro(box):
    """Elipse difuminada que cubre rostro + pelo: ahí NO se dibuja el contorno blanco."""
    m = Image.new('L', (W, H), 0)
    if box:
        x, y, w, h = box
        ImageDraw.Draw(m).ellipse([x - 0.28 * w, y - 0.45 * h, x + 1.28 * w, y + 1.3 * h], fill=255)
        m = m.filter(ImageFilter.GaussianBlur(18))
    return m


def mayor_componente(m):
    try:
        from scipy import ndimage
    except ImportError:
        return m
    lab, n = ndimage.label(m > 128)
    if n <= 1:
        return m
    sizes = ndimage.sum(np.ones_like(lab), lab, range(1, n + 1))
    keep = lab == (1 + int(np.argmax(sizes)))
    return np.where(keep, m, 0).astype(np.uint8)


def rotoscopia(wd, base, ws):
    meta = os.path.join(wd, 'roto', 'meta.json')
    if os.environ.get('REUSAR_ROTO') and os.path.exists(meta):      # solo cambian subtítulos/tarjetas
        return [tuple(x) for x in json.load(open(meta))]
    from rembg import new_session, remove
    ses = new_session('u2net_human_seg')
    out = []
    for i, (frase, kicker, lines) in enumerate(MOMENTOS):
        r = buscar(ws, frase)
        if not r:
            print('  (no encontrado)', frase); continue
        t0 = max(0, r[0] - 0.25); t1 = max(r[1] + 0.7, t0 + 1.9); t1 = min(t1, t0 + 2.8)
        fd = os.path.join(wd, 'roto', f'm{i}'); os.makedirs(fd, exist_ok=True)
        for f in os.listdir(fd):
            os.remove(os.path.join(fd, f))
        sh('ffmpeg', '-y', '-v', 'error', '-ss', f'{t0:.3f}', '-t', f'{t1 - t0:.3f}', '-i', base, '-vf', f'fps={FPS}', os.path.join(fd, 'f%04d.png'))
        frames = sorted(f for f in os.listdir(fd) if f.startswith('f'))
        n, prev, fbox = len(frames), None, None
        fm = rostro(Image.open(os.path.join(fd, frames[n // 2])).convert('RGB'), None)
        cara_abajo = fm[1] + fm[3] if fm else None
        f0 = np.asarray(Image.open(os.path.join(fd, frames[n // 2])).convert('L'), np.float32)
        edge = np.abs(np.diff(f0, axis=1)).mean(0)
        vertical, x0, x1 = False, 0, W
        sc = {pw: min(edge[(W - pw) // 2 - 3:(W - pw) // 2 + 3].max(), edge[(W + pw) // 2 - 3:(W + pw) // 2 + 3].max()) / np.median(edge)
              for pw in (608, 650)}                                # panel vertical centrado (zoom 1,00 / 1,07)
        pw = max(sc, key=sc.get)
        if sc[pw] > 3:
            vertical, x0, x1 = True, (W - pw) // 2 + 6, (W + pw) // 2 - 6
        for k, f in enumerate(frames):
            fr = Image.open(os.path.join(fd, f)).convert('RGB')
            if vertical:
                mc = np.array(remove(fr.crop((x0, 0, x1, H)), only_mask=True, session=ses, post_process_mask=True))
                m = np.zeros((H, W), np.uint8); m[:, x0:x1] = mc
            else:
                m = np.array(remove(fr, only_mask=True, session=ses, post_process_mask=True))
            m = mayor_componente(m).astype(np.float32)
            if prev is not None:
                m = 0.65 * m + 0.35 * prev            # suaviza parpadeo entre cuadros
            prev = m
            mask = Image.fromarray(m.clip(0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.6))
            fx = min(1, k / 5, (n - 1 - k) / 5)       # entrada/salida del efecto
            dark = Image.blend(fr, Image.new('RGB', (W, H), BG), 0.55 * fx)
            txt, ol, top = capa_texto(kicker, lines, k, n, cara_abajo)
            comp = dark.convert('RGBA'); comp.alpha_composite(txt)
            comp = comp.convert('RGB'); comp.paste(fr, (0, 0), mask)   # el sujeto queda delante del texto
            fbox = rostro(fr, fbox)
            # contorno blanco por encima del sujeto (para leer la palabra completa), nunca sobre el rostro
            sobre = np.asarray(mask, np.float32) / 255 * (1 - np.asarray(mascara_rostro(fbox), np.float32) / 255)
            ol.putalpha(Image.fromarray((np.asarray(ol.getchannel('A'), np.float32) * sobre).astype(np.uint8)))
            comp = comp.convert('RGBA'); comp.alpha_composite(ol); comp.alpha_composite(top); comp = comp.convert('RGB')
            comp.save(os.path.join(fd, 'c' + f[1:]))
        clip = os.path.join(wd, 'roto', f'm{i}.mp4')
        sh('ffmpeg', '-y', '-v', 'error', '-framerate', str(FPS), '-i', os.path.join(fd, 'c%04d.png'), '-c:v', 'libx264', '-crf', '18', '-pix_fmt', 'yuv420p', clip)
        out.append((t0, t0 + n / FPS, clip)); print(f'  rotoscopia {t0:6.2f}s  {lines[0][0]}', flush=True)
    json.dump(out, open(meta, 'w'))
    return out


# ---------------------------------------------------------------- 3. subtítulos animados (ASS)
def ts(t):
    t = max(0, t); return f'{int(t // 3600)}:{int(t % 3600 // 60):02d}:{t % 60:05.2f}'


def subtitulos(wd, ws, huecos):
    chunks, cur = [], []
    for w in ws:
        if cur and (len(cur) >= 3 or len(' '.join(x[2] for x in cur + [w])) > 22 or w[0] - cur[-1][1] > 0.35 or cur[-1][2][-1] in '.,?!:'):
            chunks.append(cur); cur = []
        cur.append(w)
    if cur:
        chunks.append(cur)
    ev = []
    for ci, c in enumerate(chunks):
        end = c[-1][1] + 0.25
        if ci + 1 < len(chunks):
            end = min(end, chunks[ci + 1][0][0])
        for i, w in enumerate(c):
            a = c[0][0] if i == 0 else w[0]
            b = c[i + 1][0] if i + 1 < len(c) else end
            if any(a < h1 and b > h0 for h0, h1 in huecos):   # sin subtítulo durante la rotoscopia
                continue
            parts = []
            for j, x in enumerate(c):
                t = x[2].upper().replace('{', '').replace('}', '')
                hot = '&H24A5F5&' if re.search(r'\d', t) else '&H356BFF&'
                if j == i:
                    parts.append(r'{\c' + hot + r'\t(0,90,\fscx118\fscy118)\t(90,200,\fscx100\fscy100)}' + t + r'{\r}')
                elif j < i:
                    parts.append(t)
                else:
                    parts.append(r'{\alpha&H70&}' + t + r'{\r}')
            head = r'{' + (r'\fad(90,0)\move(960,1000,960,975,0,140)' if i == 0 else r'\pos(960,975)') + '}'
            ev.append(f'Dialogue: 0,{ts(a)},{ts(b)},Cap,,0,0,0,,{head}' + ' '.join(parts))
    ass = os.path.join(wd, 'subtitulos.ass')
    open(ass, 'w').write('\n'.join([
        '[Script Info]', 'ScriptType: v4.00+', 'PlayResX: 1920', 'PlayResY: 1080', 'WrapStyle: 2', '',
        '[V4+ Styles]',
        'Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding',
        'Style: Cap,Bebas Neue,104,&H00FAF2F5,&H00FFFFFF,&H001E1012,&H8C000000,0,0,0,0,100,100,2,0,1,7,4,2,60,60,80,1', '',
        '[Events]', 'Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text', *ev, '']))
    return ass


# ---------------------------------------------------------------- 4. tarjetas de datos en los lados desenfocados (video de Claudia)
# (frase que la activa, lado, etiqueta, título, líneas)
TARJETAS = [
    ('somos francisco', 'L', 'EL EQUIPO', 'DISEÑO DIGITAL', ['Francisco Ahumada', 'Claudia Cifuentes', 'Néstor Rivera', 'Benjamín Vera Yáñez']),
    ('estudiantes de diseno', 'R', 'DESDE', 'INACAP RANCAGUA', ['Innovación y', 'Emprendimiento III']),
    ('josselyn toledo', 'L', 'LA USUARIA', 'JOSSELYN TOLEDO', ['Kinesióloga independiente', 'San Fernando, O’Higgins']),
    ('cuatro lugares', 'R', 'ATIENDE EN', '4 LUGARES', ['01  Clínica', '02  Domicilios', '03  Piscina temperada', '04  Gimnasio']),
    ('un domicilio', 'L', 'DOMICILIO RURAL', 'AGUAS BUENAS', ['30 min de camino', 'que nadie le paga']),
    ('como ella', 'R', 'EL MERCADO', '~1.500 KINES', ['en la Región de O’Higgins', 'con el mismo problema']),
]
TARJETAS_FRAN = [
    ('agendan', 'L', 'HOY USA', 'APPS + EXCEL', ['Las apps solo agendan', 'Las planillas, a mano']),
    ('la unica', 'R', 'LA ÚNICA QUE CRUZA', 'TODO EN UNO', ['01  Agenda', '02  Traslado rural', '03  Impuestos', '04  Experiencia del paciente']),
    ('no la inventamos', 'L', 'VALIDADA EN', '4 CICLOS', ['Con la propia Josselyn', 'y con Sercotec']),
    ('con tres meses', 'R', 'PRECIO', '$9.990 / MES', ['3 meses gratis', '1 tramo rural ya la paga']),
]


def tarjeta(path, kicker, titulo, lineas):
    cw = 500
    body = ImageFont.truetype(os.path.join(FT, 'plus-jakarta-sans-latin-500-normal.ttf'), 30)
    mono = ImageFont.truetype(os.path.join(FT, 'dm-mono-latin-500-normal.ttf'), 22)
    tf = ImageFont.truetype(os.path.join(FT, 'bebas-neue-latin-400-normal.ttf'), 76)
    ch = 150 + 44 * len(lineas)
    im = Image.new('RGBA', (cw + 30, ch + 30), (0, 0, 0, 0))
    sh_ = Image.new('RGBA', im.size, (0, 0, 0, 0)); ImageDraw.Draw(sh_).rounded_rectangle([10, 16, cw + 10, ch + 16], 28, fill=(0, 0, 0, 120))
    im.alpha_composite(sh_.filter(ImageFilter.GaussianBlur(10)))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([0, 0, cw, ch], 28, fill=BG + (228,), outline=(255, 255, 255, 40), width=2)
    d.rectangle([0, 34, 8, 74], fill=ORANGE)
    d.text((34, 28), kicker, font=mono, fill=ORANGE)
    d.text((34, 56), titulo, font=tf, fill=INK)
    for i, l in enumerate(lineas):
        d.text((34, 146 + 44 * i), l, font=body, fill=(205, 198, 225))
    im.save(path)
    return im.size


def tarjetas(wd, ws, fin, lista=None, ini=0.0, tag='c'):
    """Devuelve [(png, t0, t1, lado, (w, h))] para las tarjetas de Claudia."""
    os.makedirs(os.path.join(wd, 'gfx'), exist_ok=True)
    hits = []
    sub = [w for w in ws if w[0] >= ini]
    for i, (frase, lado, k, t, ls) in enumerate(lista or TARJETAS):
        r = buscar(sub, frase)
        if r and r[0] < fin:
            png = os.path.join(wd, 'gfx', f'tarjeta_{tag}{i}.png')
            hits.append([png, r[0], None, lado, tarjeta(png, k, t, ls)])
    for i, h in enumerate(hits):          # cada tarjeta dura hasta que llega la siguiente del mismo lado (máx. 9 s)
        nxt = [x[1] for x in hits[i + 1:] if x[3] == h[3]]
        h[2] = min(h[1] + 9, nxt[0] if nxt else fin, fin)
    return hits


def main(wd):
    base = os.path.join(wd, 'pitch_base.mp4')
    print('· transcribiendo el montaje…', flush=True)
    ws = corregir(transcribir(wd, base))
    print('· rotoscopia…', flush=True)
    roto = rotoscopia(wd, base, ws)
    ass = subtitulos(wd, ws, [(a, b) for a, b, _ in roto])
    print('· render final…', flush=True)
    ins, fc, last, nin = ['-i', base], [], '0:v', 1
    fin_clau = (buscar(ws, 'kinesiologos en') or (40, 40))[1] + 0.4     # fin de la parte de Claudia
    fr0 = buscar(ws, 'las apps') or buscar(ws, 'solo agendan'); fr1 = buscar(ws, 'esta aplicacion') or buscar(ws, 'paga esta')
    grupo = tarjetas(wd, ws, fin_clau)
    if fr0 and fr1:
        grupo += tarjetas(wd, ws, fr1[1] + 0.4, TARJETAS_FRAN, fr0[0] - 2.5, 'f')
    for j, (png, t0, t1, lado, (cw, chh)) in enumerate(grupo):
        k, d = nin, t1 - t0
        ins += ['-loop', '1', '-t', f'{d:.3f}', '-i', png]; nin += 1
        x = 90 if lado == 'L' else W - 90 - cw + 30
        sgn = -1 if lado == 'L' else 1           # entra deslizándose desde su borde
        y = 330 if lado == 'L' else 300
        fc.append(f"[{k}:v]format=rgba,fade=t=in:st=0:d=0.3:alpha=1,fade=t=out:st={max(0, d - 0.3):.3f}:d=0.3:alpha=1,setpts=PTS+{t0:.3f}/TB[t{j}];"
                  f"[{last}][t{j}]overlay=x='{x}+{sgn}*180*pow(max(0\\,1-(t-{t0:.3f})/0.4)\\,3)':y={y}:eof_action=pass[c{j}]")
        last = f'c{j}'
    for k0, (a, b, clip) in enumerate(roto, 1):
        k = nin
        ins += ['-i', clip]; nin += 1
        fc.append(f'[{k}:v]setpts=PTS+{a:.3f}/TB[r{k}];[{last}][r{k}]overlay=eof_action=pass[o{k}]'); last = f'o{k}'
    fc.append(f"[{last}]ass={ass}:fontsdir={FT}[v]")
    final = os.path.join(wd, 'Pitch_Copiloto_Kine.mp4')
    sh('ffmpeg', '-y', '-v', 'error', *ins, '-filter_complex', ';'.join(fc), '-map', '[v]', '-map', '0:a',
       '-c:v', 'libx264', '-preset', 'medium', '-crf', '20', '-pix_fmt', 'yuv420p', '-c:a', 'copy', '-movflags', '+faststart', final)
    print('OK →', final)


if __name__ == '__main__':
    main(sys.argv[1])
