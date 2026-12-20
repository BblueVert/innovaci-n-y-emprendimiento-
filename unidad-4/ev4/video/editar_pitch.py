"""Edición del video pitch Copiloto Kine (máx. 3:30, 4 integrantes).

Uso:  python3 editar_pitch.py <carpeta_trabajo>
La carpeta de trabajo debe tener raw/ con los videos descargados de Drive (carpeta "Pitch Innovación"):
  clau1.mp4, clau2.mp4, nestor.mov, benja.mp4  y, cuando exista, francisco.(mp4|mov)
Los cortes se definieron escuchando cada toma (transcripción palabra a palabra + detección de silencios).
"""
import json, os, re, subprocess, sys
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W, H, FPS = 1920, 1080, 30
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, '..', '..', '..')
FT = os.path.join(ROOT, 'unidad-2', 'ev2', 'fonts', 'ttf')
QR = os.path.join(HERE, '..', 'img')
BG, ACC, PUR, INK = (18, 16, 30), (255, 107, 53), (123, 63, 160), (245, 242, 250)


def font(n, s):
    return ImageFont.truetype(os.path.join(FT, n), s)


BEBAS = lambda s: font('bebas-neue-latin-400-normal.ttf', s)
JAK = lambda s: font('plus-jakarta-sans-latin-600-normal.ttf', s)
JAKR = lambda s: font('plus-jakarta-sans-latin-400-normal.ttf', s)
MONO = lambda s: font('dm-mono-latin-500-normal.ttf', s)

# ---------------------------------------------------------------- partes del pitch (orden del instrumento 4.1.3.2)
# cortes: lista de (inicio, fin) en segundos del archivo original; 'auto' = quitar silencios > 0,45 s
PARTES = [
    dict(id='clau1', src='clau1.mp4', quien='Claudia Cifuentes', sec='Pitch', cortes=[(0.0, 5.32)], rotulo=False,
         luz="curves=all='0/0 0.12/0.16 0.4/0.5 0.75/0.85 1/1'"),
    dict(id='clau2', src='clau2.mp4', quien='Claudia Cifuentes', sec='01 · Quién eres', cortes='auto',
         luz="curves=all='0/0 0.12/0.16 0.4/0.5 0.75/0.85 1/1'"),
    dict(id='nestor', src='nestor.mov', quien='Néstor Rivera', sec='02 · Qué haces', cortes='auto',
         quitar=[(24.14, 24.56),    # «cuánto gana por… por hora» → queda un solo «por»
                 (28.56, 29.34)]),  # «cobrar por cada tramo / cada tramo rural» → «cobrar por cada tramo rural»
    dict(id='francisco', src='francisco.mp4', quien='Francisco Ahumada', sec='03 · Por qué es único', cortes='auto',
         quitar=[(0.0, 0.6),       # inicio sin voz (deja ~0,4 s de margen para la transición antes de «Las apps…»)
                 (22.62, 28.08)],  # pausa larga sin voz (ruido bajo que no detecta silencedetect)
         luz="curves=all='0/0 0.12/0.16 0.4/0.5 0.75/0.85 1/1'"),
    dict(id='benja', src='benja.mp4', quien='Benjamín Vera Yáñez', sec='04 · Objetivo', denoise=True,
         luz="curves=all='0/0 0.12/0.2 0.35/0.52 0.65/0.8 1/1',eq=saturation=1.05", cortes=[
        (9.62, 15.56),    # Queremos que los especialistas en kinesiología ... región de O'Higgins
        (28.62, 32.58),   # dejen de basar sus noches trabajando en ordenar sus cuentas
        (42.40, 48.70),   # y comiencen, a partir de la recopilación de sus propios datos, a decidir dónde atender, cuánto cobrar
        (66.07, 75.61),   # y también el mismo sistema se encargará de ordenar sus finanzas ... promociones y ofertas
        (100.17, 107.03), # El mes de noviembre, Josselyn pudo revisar nuestro prototipo ...
        (112.14, 114.24), # y a partir de la grabación de esa reunión
        (117.96, 120.06), # podemos reunir hallazgos y patrones
        (133.12, 138.28), # (sin el «según» repetido) Según el itinerario planteado en nuestro proyecto, el lanzamiento e implementación
        (138.66, 143.76), # de este sistema sería en marzo del próximo año, partiendo con un sistema piloto
        (156.33, 160.36), # con la participación de 5 especialistas en kinesiología de la región
        (173.50, 177.39), # (sin el «con estos resultados» repetido) Con estos resultados esperamos poder postular a fondos Sercotec
        (181.36, 186.52), # pudiendo así llegar a más lugares del país y a nuevos especialistas y áreas de salud
        (202.60, 205.95), # Profe, para que pueda terminar de revisar nuestros trabajos
        (216.09, 219.65), # también le dejamos aquí un QR al prototipo
        (221.64, 224.79), # y otro al tablero completo del proyecto para que lo pueda revisar
        (227.03, 227.70), # Muchas gracias
    ], qr_desde=13),      # mostrar los QR desde el corte n.º 13 (índice 0)
]


def sh(*a):
    r = subprocess.run(a, capture_output=True, text=True)
    if r.returncode:
        print(r.stderr[-3000:]); sys.exit(1)
    return r


def dur(p):
    return float(sh('ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', p).stdout)


def auto_cortes(p, pad=0.14):
    log = subprocess.run(['ffmpeg', '-hide_banner', '-i', p, '-af', 'silencedetect=n=-35dB:d=0.45', '-f', 'null', '-'],
                         capture_output=True, text=True).stderr
    ss = [float(x) for x in re.findall(r'silence_start: ([\d.]+)', log)]
    se = [float(x) for x in re.findall(r'silence_end: ([\d.]+)', log)]
    D, t, out = dur(p), 0.0, []
    for s, e in zip(ss, se + [D]):
        if s - t > 0.2:
            out.append((max(0, t - pad if t else 0), min(D, s + pad)))
        t = e
    if D - t > 0.2:
        out.append((max(0, t - pad), D))
    return out


# ---------------------------------------------------------------- gráficas (PNG transparentes)
def rotulo(path, quien, sec):
    im = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    x, y = 80, 70
    tw = max(d.textlength(quien.upper(), font=BEBAS(64)), d.textlength(sec.upper(), font=MONO(24))) + 64
    d.rounded_rectangle([x, y, x + tw, y + 128], 18, fill=BG + (232,))
    d.rectangle([x, y + 18, x + 8, y + 110], fill=ACC)
    d.text((x + 32, y + 16), sec.upper(), font=MONO(24), fill=ACC)
    d.text((x + 32, y + 46), quien.upper(), font=BEBAS(64), fill=INK)
    im.save(path)


def tarjeta_qr(path):
    im = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    items = [('qr_profesional.png', 'PROTOTIPO', 'copiloto-kine.vercel.app'), ('qr_tablero.png', 'TABLERO DEL TOOLKIT', 'todo el proceso U1–U4')]
    x0, y0, cw = 1360, 90, 470
    for i, (f, t, s) in enumerate(items):
        y = y0 + i * 400
        d.rounded_rectangle([x0, y, x0 + cw, y + 370], 26, fill=(255, 255, 255, 245))
        q = Image.open(os.path.join(QR, f)).convert('RGBA').resize((250, 250), Image.NEAREST)
        im.paste(q, (x0 + 22, y + 60), q)
        d.text((x0 + 22, y + 18), t, font=MONO(24), fill=PUR)
        d.text((x0 + 290, y + 120), 'Escanea', font=BEBAS(54), fill=BG)
        d.text((x0 + 290, y + 178), 'con tu', font=JAKR(26), fill=BG)
        d.text((x0 + 290, y + 210), 'celular', font=JAKR(26), fill=BG)
        d.text((x0 + 22, y + 322), s, font=JAKR(22), fill=(90, 84, 110))
    im.save(path)


def placa(path, k, titulo, linea, sub=''):
    im = Image.new('RGB', (W, H), BG); d = ImageDraw.Draw(im)
    glow = Image.new('RGB', (W, H), BG); ImageDraw.Draw(glow).ellipse([1150, 380, 2350, 1500], fill=(110, 45, 120))
    im = Image.blend(im, glow.filter(ImageFilter.GaussianBlur(220)), .55); d = ImageDraw.Draw(im)
    d.text((150, 300), k, font=MONO(30), fill=ACC)
    y = 350
    for ln in titulo:
        d.text((150, y), ln[0], font=BEBAS(140), fill=ln[1]); y += 132
    d.text((150, y + 40), linea, font=JAK(36), fill=INK)
    if sub:
        d.text((150, y + 100), sub, font=MONO(24), fill=(170, 160, 200))
    d.rectangle([150, 950, 1770, 952], fill=(60, 52, 90))
    d.text((150, 975), 'INNOVACIÓN Y EMPRENDIMIENTO III · DISEÑO DIGITAL · INACAP RANCAGUA', font=MONO(20), fill=(150, 140, 180))
    im.save(path)


# ---------------------------------------------------------------- audio: limpieza de voz
MODELO = os.path.join(HERE, 'modelos', 'sh.rnnn')   # RNNoise (reducción de ruido con red neuronal)


def limpiar_audio(src, out):
    """Voz limpia del archivo completo: ganancia previa, RNNoise, ruido residual, EQ de presencia, compresión."""
    vol = re.search(r'mean_volume: (-?[\d.]+)', subprocess.run(['ffmpeg', '-hide_banner', '-i', src, '-vn', '-af', 'volumedetect', '-f', 'null', '-'],
                                                               capture_output=True, text=True).stderr)
    pre = max(0.0, -22 - float(vol.group(1))) if vol else 0.0
    af = (f'volume={pre:.1f}dB,highpass=f=85,lowpass=f=12500,aresample=48000,'
          f'arnndn=m={MODELO}:mix=0.9,afftdn=nf=-34:nr=8,'
          'equalizer=f=200:t=q:w=1.0:g=-2.5,equalizer=f=3200:t=q:w=1.2:g=3,equalizer=f=7200:t=q:w=1.6:g=-2,'
          'acompressor=threshold=-21dB:ratio=3:attack=6:release=120:makeup=2,alimiter=limit=0.92')
    sh('ffmpeg', '-y', '-v', 'error', '-i', src, '-vn', '-af', af, '-ac', '1', '-ar', '48000', out)


# ---------------------------------------------------------------- color: balance por clip + look común
def grado(src, cortes):
    """Neutraliza blancos (gray-world amortiguado) y exposición de cada video, para que las 4 partes calcen."""
    import numpy as np
    px = []
    for s, e in cortes[:: max(1, len(cortes) // 6)][:6]:
        r = subprocess.run(['ffmpeg', '-v', 'error', '-ss', f'{(s + e) / 2:.2f}', '-i', src, '-frames:v', '1', '-vf', 'scale=160:-2',
                            '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], capture_output=True)
        px.append(np.frombuffer(r.stdout, np.uint8).reshape(-1, 3).astype(float))
    a = np.concatenate(px); lum = a.mean(1); a = a[(lum > 35) & (lum < 215)]
    m = a.mean(0); g = m.mean() / m; g = 1 + (g - 1) * 0.55
    y = float((a @ [0.299, 0.587, 0.114]).mean()) / 255
    gamma = min(1.35, max(0.85, np.log(0.47) / np.log(max(0.05, y))))
    return (f'colorchannelmixer=rr={g[0]:.3f}:gg={g[1]:.3f}:bb={g[2]:.3f},'
            f'eq=gamma={gamma:.3f}:contrast=1.06:saturation=1.12,'
            'colorbalance=rs=-0.01:bs=0.015:rh=0.035:gh=0.01:bh=-0.025')


# ---------------------------------------------------------------- render de cada parte
def render_parte(p, wd):
    src = next((os.path.join(wd, 'raw', f) for f in sorted(os.listdir(os.path.join(wd, 'raw')))
                if os.path.splitext(f)[0] == os.path.splitext(p['src'])[0]), None)
    out = os.path.join(wd, 'partes', p['id'] + '.mp4')
    if not src:
        placa(os.path.join(wd, 'gfx', 'pend.png'), '03 · POR QUÉ ES ÚNICO', [('FRANCISCO', INK), ('AHUMADA', ACC)],
              'Aquí va la parte de Francisco (~50 s).', 'VIDEO PENDIENTE · se inserta al subirlo a la carpeta del pitch')
        fijo(os.path.join(wd, 'gfx', 'pend.png'), 3, out)
        return out, None
    cortes = auto_cortes(src) if p['cortes'] == 'auto' else p['cortes']
    for q0, q1 in p.get('quitar', []):                 # repeticiones/autocorrecciones detectadas al escuchar
        nuevo = []
        for s, e in cortes:
            if q1 <= s or q0 >= e:
                nuevo.append((s, e))
            else:
                if q0 > s + 0.05: nuevo.append((s, q0))
                if q1 < e - 0.05: nuevo.append((q1, e))
        cortes = nuevo
    clean = os.path.join(wd, 'partes', p['id'] + '_voz.wav')
    limpiar_audio(src, clean)
    look = grado(src, cortes) + (',' + p['luz'] if p.get('luz') else '')
    rotulo(os.path.join(wd, 'gfx', p['id'] + '_rot.png'), p['quien'], p['sec'])
    inputs, fc, va = [], [], []
    for i, (s, e) in enumerate(cortes):
        d = e - s
        inputs += ['-ss', f'{s:.3f}', '-t', f'{d:.3f}', '-i', src, '-ss', f'{s:.3f}', '-t', f'{d:.3f}', '-i', clean]
        z = 1.0 if i % 2 == 0 else 1.07      # leve zoom alterno: disimula los cortes (jump cuts)
        fc.append(f'[{2 * i}:v]fps={FPS},{look},split[a{i}][b{i}];'
                  f'[a{i}]scale=480:270:force_original_aspect_ratio=increase,crop=480:270,boxblur=12:2,scale={W}:{H},eq=brightness=-0.16:saturation=1.2[bg{i}];'
                  f'[b{i}]scale=-2:{int(H * z)},crop=min(iw\\,{W}):{H}[fg{i}];'
                  f'[bg{i}][fg{i}]overlay=(W-w)/2:(H-h)/2,setsar=1,trim=duration={d:.3f}[v{i}];'
                  f'[{2 * i + 1}:a]asetpts=PTS-STARTPTS,afade=t=in:d=0.03,afade=t=out:st={max(0, d - 0.05):.3f}:d=0.05[x{i}]')
        va.append(f'[v{i}][x{i}]')
    n = len(cortes)
    fc.append(''.join(va) + f'concat=n={n}:v=1:a=1[vc][ac]')
    fc.append('[ac]loudnorm=I=-16:TP=-1.5:LRA=7,aresample=48000[ao]')
    last, k = 'vc', 2 * n
    if p.get('rotulo', True):
        inputs += ['-loop', '1', '-t', '5', '-i', os.path.join(wd, 'gfx', p['id'] + '_rot.png')]
        fc.append(f'[{k}:v]format=rgba,fade=t=in:st=0.45:d=0.35:alpha=1,fade=t=out:st=4.3:d=0.4:alpha=1[r];[{last}][r]overlay=0:0:eof_action=pass[vr]')
        last, k = 'vr', k + 1
    if 'qr_desde' in p:
        t0 = sum(e - s for s, e in cortes[:p['qr_desde']])
        tarjeta_qr(os.path.join(wd, 'gfx', 'qr.png'))
        inputs += ['-loop', '1', '-i', os.path.join(wd, 'gfx', 'qr.png')]
        fc.append(f'[{k}:v]format=rgba,fade=t=in:st={t0:.2f}:d=0.4:alpha=1[q];[{last}][q]overlay=0:0:shortest=1[vq]')
        last = 'vq'
    fc.append(f'[{last}]vignette=angle=PI/7,format=yuv420p[vo]')
    sh('ffmpeg', '-y', '-v', 'error', *inputs, '-filter_complex', ';'.join(fc), '-map', '[vo]', '-map', '[ao]',
       '-c:v', 'libx264', '-preset', 'medium', '-crf', '19', '-r', str(FPS), '-video_track_timescale', '15360',
       '-c:a', 'aac', '-b:a', '192k', '-ac', '2', '-ar', '48000', out)
    return out, cortes


def fijo(img, seg, out):
    sh('ffmpeg', '-y', '-v', 'error', '-loop', '1', '-t', str(seg), '-i', img, '-f', 'lavfi', '-t', str(seg), '-i', 'anullsrc=r=48000:cl=stereo',
       '-vf', f'fps={FPS},format=yuv420p', '-c:v', 'libx264', '-crf', '19', '-video_track_timescale', '15360',
       '-c:a', 'aac', '-b:a', '192k', '-shortest', out)


# transiciones entre partes (más fluido que el corte seco): (tipo xfade, duración)
TRANS = [('fade', 0.25), ('smoothleft', 0.4), ('circleopen', 0.45), ('smoothup', 0.4), ('fadeblack', 0.6)]


def main(wd):
    for x in ('partes', 'gfx'):
        os.makedirs(os.path.join(wd, x), exist_ok=True)
    clips, info = [], []
    solo = [x for x in os.environ.get('SOLO', '').split(',') if x]   # SOLO=francisco → re-renderiza solo esa parte
    prev = {}
    if solo and os.path.exists(os.path.join(wd, 'resumen.json')):
        prev = {(r[0], r[1]): r[3] for r in json.load(open(os.path.join(wd, 'resumen.json')))}
    for p in PARTES:
        reuse = os.path.join(wd, 'partes', p['id'] + '.mp4')
        if solo and p['id'] not in solo and os.path.exists(reuse):
            out, cortes = reuse, prev.get((p['quien'], p['sec']))
        else:
            out, cortes = render_parte(p, wd)
        clips.append(out); info.append((p['quien'], p['sec'], dur(out), cortes))
        print(f'{p["sec"]:24s} {p["quien"]:22s} {dur(out):6.1f} s', flush=True)
    placa(os.path.join(wd, 'gfx', 'cierre.png'), 'COPILOTO KINE', [('SABE CUÁNTO GANAS', INK), ('Y QUÉ TE CONVIENE', ACC)],
          'sin anotar nada de noche.', 'FRANCISCO AHUMADA · CLAUDIA CIFUENTES · NÉSTOR RIVERA · BENJAMÍN VERA YÁÑEZ')
    fijo(os.path.join(wd, 'gfx', 'cierre.png'), 4, os.path.join(wd, 'partes', 'cierre.mp4'))
    clips.append(os.path.join(wd, 'partes', 'cierre.mp4'))
    ins, fc, t = [], [], 0.0
    for c in clips:
        ins += ['-i', c]
    lv, la = '0:v', '0:a'
    for i in range(1, len(clips)):
        typ, d = TRANS[i - 1]
        t += dur(clips[i - 1]) - d
        fc.append(f'[{lv}][{i}:v]xfade=transition={typ}:duration={d}:offset={t:.3f}[v{i}];[{la}][{i}:a]acrossfade=d={d}:c1=tri:c2=tri[a{i}]')
        lv, la = f'v{i}', f'a{i}'
    final = os.path.join(wd, 'pitch_base.mp4')
    sh('ffmpeg', '-y', '-v', 'error', *ins, '-filter_complex', ';'.join(fc), '-map', f'[{lv}]', '-map', f'[{la}]',
       '-c:v', 'libx264', '-preset', 'medium', '-crf', '19', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '192k', '-movflags', '+faststart', final)
    T = dur(final)
    print(f'TOTAL {int(T // 60)}:{T % 60:04.1f}  →  {final}')
    json.dump(info, open(os.path.join(wd, 'resumen.json'), 'w'), ensure_ascii=False, indent=1)


if __name__ == '__main__':
    main(sys.argv[1])
