"""Ayam Penyet Cabe-Cabe v2 — trailer superhero sinematik (gaya asli, tiada aset pihak ketiga).
Guna: python3 -I build.py <video_asal.mp4> <output.mp4> <scratch_dir>"""
import subprocess, sys, os, math, random
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageChops
SRC, OUT, D = sys.argv[1], sys.argv[2], sys.argv[3]
os.makedirs(D, exist_ok=True)
W, H, FPS, SR = 1080, 1920, 30, 48000
BLACK = '/usr/share/fonts/opentype/inter/InterDisplay-Black.otf'
BOLD = '/usr/share/fonts/opentype/inter/InterDisplay-Bold.otf'
CUT = 9.94  # suis ke gambar group dalam video asal
GRADE = ("eq=contrast=1.14:saturation=0.92:gamma=0.93:brightness=-0.02,"
         "colorbalance=rs=-0.07:gs=0.01:bs=0.09:rm=0.02:bm=-0.02:rh=0.09:gh=0.03:bh=-0.08")
BAR = 150  # bar sinematik atas/bawah

# ---------- timeline (masa output) ----------
# jenis: title | clip | freeze | group | end
SEG = [
 dict(k='title', d=2.2),
 dict(k='clip', a=0.0, b=1.6, sp=1.0),
 dict(k='freeze', at=1.6, d=1.0, no='HERO #1', name=['PEMBURU','AYAM']),
 dict(k='clip', a=1.6, b=6.4, sp=1.5),
 dict(k='freeze', at=6.4, d=1.0, no='HERO #2', name=['PENAKLUK','SAMBAL']),
 dict(k='clip', a=6.4, b=8.4, sp=1.25),
 dict(k='freeze', at=8.4, d=1.0, no='HERO #3 & #4', name=['DUO','MOD SENYAP']),
 dict(k='clip', a=8.4, b=CUT, sp=0.75),
 dict(k='group', a=CUT, b=13.95, d=4.0),
 dict(k='end', d=2.6),
]
t = 0.0
for s in SEG:
    if s['k'] == 'clip': s['d'] = (s['b'] - s['a']) / s['sp']
    s['t0'] = t; t += s['d']
TOTAL = t
HITS = [s['t0'] for s in SEG if s['k'] in ('freeze', 'group', 'end')]  # boom
print('durasi', round(TOTAL, 2), 'hits', [round(h, 2) for h in HITS])

# ---------- teks logam ----------
def metal_title(lines, size, track=0, gap=1.0):
    f = ImageFont.truetype(BLACK, size)
    def tw(l): return sum(f.getlength(c) for c in l) + track * (len(l) - 1)
    lw = [tw(l) for l in lines]; lh = int(size * gap)
    m = 60; w = int(max(lw)) + 2 * m; h = lh * len(lines) + 2 * m
    mask = Image.new('L', (w, h), 0); d = ImageDraw.Draw(mask)
    for i, l in enumerate(lines):
        x = m + (max(lw) - lw[i]) / 2; y = m + i * lh
        for c in l:
            d.text((x, y), c, font=f, fill=255); x += f.getlength(c) + track
    bb = mask.getbbox(); top, bot = bb[1], bb[3]
    # gradien keluli: terang atas, gelap tengah, garis terang, gelap bawah
    yy = np.linspace(0, 1, h)[:, None]; rel = np.clip((yy * h - top) / max(1, bot - top), 0, 1)
    def band(rel):
        r = np.interp(rel, [0, .45, .5, .53, .75, 1], [235, 150, 70, 245, 175, 110])
        return r
    base = band(rel)
    rgb = np.stack([base * 1.0, base * 0.97, base * 0.9], -1).repeat(w, 1)
    fill = Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8), 'RGB').convert('RGBA'); fill.putalpha(mask)
    edge = mask.filter(ImageFilter.MaxFilter(7))
    stroke = Image.new('RGBA', (w, h), (40, 22, 8, 255)); stroke.putalpha(edge)
    glow = Image.new('RGBA', (w, h), (255, 140, 40, 255)); glow.putalpha(edge.filter(ImageFilter.GaussianBlur(22)).point(lambda v: int(v * .75)))
    im = Image.alpha_composite(Image.alpha_composite(glow, stroke), fill)
    return im, mask

def plain(text, size, color, font=BOLD, track=6):
    f = ImageFont.truetype(font, size)
    w = int(sum(f.getlength(c) for c in text) + track * len(text)) + 40; h = int(size * 1.4) + 20
    im = Image.new('RGBA', (w, h), (0, 0, 0, 0)); d = ImageDraw.Draw(im); x = 20
    for c in text:
        d.text((x, 10), c, font=f, fill=color); x += f.getlength(c) + track
    return im

def ease(u): u = min(max(u, 0), 1); return 1 - (1 - u) ** 3

def place(canvas, im, cx, cy, scale=1.0, alpha=1.0, sweep=None, mask=None):
    """letak imej di tengah (cx,cy) dengan skala, alpha dan sapuan cahaya pilihan."""
    if alpha <= 0.01: return
    im = im.copy()
    if sweep is not None and mask is not None:
        w, h = im.size; xs = np.arange(w)[None, :] + np.arange(h)[:, None] * 0.45
        c = sweep * (w + h * .45 + 400) - 200
        b = np.exp(-((xs - c) / 55.0) ** 2) * (np.asarray(mask) / 255.0)
        a = np.asarray(im).astype(np.float32); a[..., :3] += (b[..., None] * 230)
        im = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), 'RGBA')
    if scale != 1.0:
        im = im.resize((max(1, int(im.width * scale)), max(1, int(im.height * scale))), Image.BICUBIC)
    if alpha < 1:
        r, g, b_, a_ = im.split(); im.putalpha(a_.point(lambda v: int(v * alpha)))
    canvas.alpha_composite(im, (int(cx - im.width / 2), int(cy - im.height / 2)))

def flare(canvas, cx, cy, strength):
    if strength <= 0.01: return
    lay = Image.new('RGBA', (W, 200), (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    d.ellipse([cx - 700, 92, cx + 700, 108], fill=(120, 190, 255, int(200 * strength)))
    d.ellipse([cx - 160, 80, cx + 160, 120], fill=(255, 255, 255, int(255 * strength)))
    lay = lay.filter(ImageFilter.GaussianBlur(9))
    canvas.alpha_composite(lay, (0, int(cy - 100)))

random.seed(7)
EMBERS = [[random.uniform(0, W), random.uniform(0, H), random.uniform(30, 120), random.uniform(2, 6), random.uniform(0, 6.28)] for _ in range(70)]
def embers(canvas, tt, k=1.0):
    lay = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    for x, y, v, r, ph in EMBERS:
        yy = (y - v * tt) % H; xx = x + 25 * math.sin(tt * 1.3 + ph)
        a = int(200 * k * (0.5 + 0.5 * math.sin(tt * 4 + ph)))
        d.ellipse([xx - r, yy - r, xx + r, yy + r], fill=(255, 150, 50, a))
    canvas.alpha_composite(lay.filter(ImageFilter.GaussianBlur(1.6)))

# vignette
yy, xx = np.mgrid[0:H, 0:W]; rr = np.sqrt(((xx - W / 2) / (W * .62)) ** 2 + ((yy - H / 2) / (H * .62)) ** 2)
VIG = np.clip(1.15 - 0.55 * rr ** 2, 0.35, 1.0)[..., None].astype(np.float32)

# ---------- aset teks ----------
T1, M1 = metal_title(['BILA LAPAR', 'MELANDA...'], 118, track=4)
FRZ = {}
for s in SEG:
    if s['k'] == 'freeze': FRZ[id(s)] = (metal_title(s['name'], 128, track=3, gap=1.0), plain(s['no'], 44, (255, 150, 50, 255)))
TG, MG = metal_title(['GENG', 'KENYANG'], 160, track=6, gap=0.95)
SUBG = plain('BERSATU DI AYAM PENYET CABE-CABE', 40, (255, 225, 190, 255), track=7)
TE, ME = metal_title(['AYAM PENYET', 'CABE-CABE'], 112, track=4)
SUBE = plain('MISI SETERUSNYA? TAG GENG KORANG.', 40, (255, 200, 140, 255), track=6)

# ---------- baca frame dari ffmpeg ----------
def frames(a, b, sp, vf_extra=''):
    vf = f"trim={a}:{b},setpts=(PTS-STARTPTS)/{sp},fps={FPS},{GRADE}{vf_extra},format=rgb24"
    p = subprocess.Popen(['ffmpeg', '-v', 'error', '-i', SRC, '-vf', vf, '-f', 'rawvideo', '-'], stdout=subprocess.PIPE)
    out = []
    while True:
        buf = p.stdout.read(W * H * 3)
        if len(buf) < W * H * 3: break
        out.append(np.frombuffer(buf, np.uint8).reshape(H, W, 3))
    p.wait(); return out

def one_frame(at):
    return frames(at, at + 0.05, 1.0)[0]

enc = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                        '-vf', 'noise=alls=4:allf=t', '-c:v', 'libx264', '-preset', 'slow', '-crf', '21', '-maxrate', '9M', '-bufsize', '18M', '-pix_fmt', 'yuv420p', f'{D}/video.mp4'],
                       stdin=subprocess.PIPE)
def emit(img_rgba_or_arr, vignette=True, bars=True, flash=0.0):
    a = np.asarray(img_rgba_or_arr.convert('RGB') if isinstance(img_rgba_or_arr, Image.Image) else img_rgba_or_arr).astype(np.float32)
    if vignette: a *= VIG
    if flash > 0: a = a * (1 - flash) + 255 * flash
    a = np.clip(a, 0, 255).astype(np.uint8)
    if bars: a[:BAR] = 0; a[-BAR:] = 0
    enc.stdin.write(a.tobytes())

def hit_flash(tt):  # flash putih ringkas pada setiap boom
    f = 0.0
    for h in HITS:
        if 0 <= tt - h < 0.2: f = max(f, 0.75 * (1 - (tt - h) / 0.2))
    return f

def push(arr, z):  # zoom tengah
    if z <= 1.0001: return Image.fromarray(arr)
    im = Image.fromarray(arr); w, h = int(W / z), int(H / z)
    return im.crop(((W - w) // 2, (H - h) // 2, (W - w) // 2 + w, (H - h) // 2 + h)).resize((W, H), Image.BILINEAR)

# group: siap latar kabur + foto berbingkai
def group_frames(a, b):
    vf = (f"trim={a}:{b},setpts=PTS-STARTPTS,fps={FPS},crop=1080:808:0:556,{GRADE},split[x][y];"
          f"[x]scale=2570:1920,crop=1080:1920,gblur=sigma=40,eq=brightness=-0.22[bg];"
          f"[y]scale=1000:-2,pad=iw+12:ih+12:6:6:0xD8B080[fg];[bg][fg]overlay=(W-w)/2:(H-h)/2+170,format=rgb24")
    p = subprocess.Popen(['ffmpeg', '-v', 'error', '-i', SRC, '-filter_complex', vf, '-f', 'rawvideo', '-'], stdout=subprocess.PIPE)
    out = []
    while True:
        buf = p.stdout.read(W * H * 3)
        if len(buf) < W * H * 3: break
        out.append(np.frombuffer(buf, np.uint8).reshape(H, W, 3))
    p.wait(); return out

n_out = 0
for s in SEG:
    N = int(round(s['d'] * FPS)); t0 = s['t0']
    if s['k'] == 'title':
        for i in range(N):
            tt = i / FPS; c = Image.new('RGBA', (W, H), (6, 8, 12, 255))
            embers(c, tt + 3, k=min(1, tt / 0.6))
            u = ease((tt - 0.25) / 1.1)
            place(c, T1, W / 2, H / 2 - 40, scale=1.18 - 0.18 * u, alpha=u, sweep=(tt - 0.6) / 1.2, mask=M1.resize(T1.size))
            flare(c, int(-300 + 900 * (tt / s['d'])), H / 2 - 40, 0.8 * math.sin(math.pi * min(1, tt / s['d'])))
            emit(c, bars=False, flash=hit_flash(t0 + tt)); n_out += 1
    elif s['k'] == 'clip':
        fr = frames(s['a'], s['b'], s['sp'])
        for i in range(N):
            tt = t0 + i / FPS
            emit(fr[min(i, len(fr) - 1)], flash=hit_flash(tt)); n_out += 1
    elif s['k'] == 'freeze':
        base = one_frame(s['at']).astype(np.float32)
        g = base.mean(-1, keepdims=True); base = g * 0.55 + base * 0.45
        base = base * np.array([0.82, 0.95, 1.08]) * 0.8
        base = np.clip(base, 0, 255).astype(np.uint8)
        (TN, MN), NO = FRZ[id(s)]
        for i in range(N):
            tt = i / FPS; c = push(base, 1.0 + 0.07 * (tt / s['d'])).convert('RGBA')
            u = ease(tt / 0.35)
            place(c, NO, W / 2, 1280, alpha=u)
            place(c, TN, W / 2, 1450, scale=1.25 - 0.25 * u, alpha=u, sweep=(tt - 0.15) / 0.7, mask=MN)
            flare(c, int(W / 2 + 900 * (tt / s['d'] - 0.3)), 1450, 0.7 * max(0, 1 - tt / 0.6))
            emit(c, flash=hit_flash(t0 + tt)); n_out += 1
    elif s['k'] == 'group':
        fr = group_frames(s['a'], s['b'])
        for i in range(N):
            tt = i / FPS; z = 1.0 + 0.06 * (tt / s['d']) + 0.15 * math.exp(-9 * tt)
            c = push(fr[min(i, len(fr) - 1)], z).convert('RGBA')
            embers(c, tt, k=0.6)
            u = ease((tt - 0.3) / 0.8)
            place(c, TG, W / 2, 400, scale=1.2 - 0.2 * u, alpha=u, sweep=(tt - 0.7) / 1.1, mask=MG)
            place(c, SUBG, W / 2, 615, alpha=ease((tt - 1.3) / 0.6))
            flare(c, int(-400 + 1900 * ((tt - 0.4) / 1.6)), 400, 0.9 * max(0, math.sin(math.pi * min(1, max(0, (tt - 0.4) / 1.6)))))
            emit(c, flash=hit_flash(t0 + tt)); n_out += 1
    elif s['k'] == 'end':
        for i in range(N):
            tt = i / FPS; c = Image.new('RGBA', (W, H), (6, 8, 12, 255))
            embers(c, tt + 9, k=1.0)
            u = ease((tt - 0.1) / 0.9)
            place(c, TE, W / 2, H / 2 - 60, scale=1.15 - 0.15 * u, alpha=u, sweep=(tt - 0.3) / 1.0, mask=ME)
            place(c, SUBE, W / 2, H / 2 + 170, alpha=ease((tt - 0.9) / 0.5))
            fo = max(0, (tt - (s['d'] - 0.4)) / 0.4)
            a = np.asarray(c.convert('RGB')).astype(np.float32) * (1 - fo)
            emit(a.astype(np.uint8), bars=False, flash=hit_flash(t0 + tt)); n_out += 1
enc.stdin.close(); enc.wait()

# ---------- bunyi sinematik (sintesis sendiri) ----------
n = int(TOTAL * SR) + SR; sfx = np.zeros(n)
rng = np.random.default_rng(3)
def add(sig, at, g=1.0):
    i = int(at * SR); j = min(n, i + len(sig)); sfx[i:j] += g * sig[:j - i]
def lp(x, k):  # lowpass ringkas
    return np.convolve(x, np.ones(k) / k, mode='same')
def boom(big=False):
    L = int(SR * (3.0 if big else 1.8)); tt = np.arange(L) / SR
    f = 30 + 55 * np.exp(-tt * 4); ph = 2 * np.pi * np.cumsum(f) / SR
    sub = np.sin(ph) * np.exp(-tt * (1.3 if big else 2.2))
    hit = lp(rng.standard_normal(L), 25) * np.exp(-tt * 18) * 2.2
    body = lp(rng.standard_normal(L), 6) * np.exp(-tt * 6) * 0.25
    return (sub * 1.0 + hit + body) * (1.0 if big else 0.85)
def whoosh(d=0.5):
    L = int(SR * d); tt = np.arange(L) / SR; env = np.sin(np.pi * tt / d) ** 2
    x = rng.standard_normal(L); return (lp(x, 12) - lp(x, 60)) * env * 1.4
def riser(d):
    L = int(SR * d); tt = np.arange(L) / SR; u = tt / d
    tone = np.sin(2 * np.pi * np.cumsum(180 + 600 * u ** 2) / SR) * 0.12
    x = rng.standard_normal(L); noise = (x - lp(x, 8)) * 0.5
    return (tone + noise) * u ** 2.2
def drone(d):
    L = int(SR * d); tt = np.arange(L) / SR
    s = sum(np.sin(2 * np.pi * f * tt) * a for f, a in [(55, .5), (82.4, .3), (110, .2), (164.8, .08)])
    env = np.minimum(1, tt / 0.8) * np.minimum(1, (d - tt) / 0.6)
    return s * env * (0.8 + 0.2 * np.sin(2 * np.pi * 0.5 * tt)) * 0.35
add(drone(2.4), 0.0); add(boom(), 0.15, 0.9); add(riser(1.9), 0.3, 0.9)
for h in HITS:
    big = h >= SEG[-2]['t0'] - 0.01
    add(whoosh(0.45), h - 0.4, 0.8); add(boom(big), h, 1.0 if big else 0.85)
add(drone(SEG[-1]['d'] + 0.3), SEG[-1]['t0'], 0.9)
sfx = sfx[:int(TOTAL * SR)]; sfx = sfx / (np.abs(sfx).max() + 1e-9) * 0.9
pcm = (np.stack([sfx, sfx], -1) * 32767).astype(np.int16)
import wave
with wave.open(f'{D}/sfx.wav', 'wb') as wf:
    wf.setnchannels(2); wf.setsampwidth(2); wf.setframerate(SR); wf.writeframes(pcm.tobytes())

# muzik asal bermula bila footage masuk, diperlahankan; dipadam sebelum end card
mstart = SEG[1]['t0']; mend = SEG[-1]['t0']
af = (f"[0:a]atrim=0:13.95,asetpts=PTS-STARTPTS,volume=0.45,afade=t=out:st={mend - mstart - 0.8}:d=0.8,"
      f"adelay={int(mstart * 1000)}|{int(mstart * 1000)},apad[m];"
      f"[1:a]aecho=0.8:0.6:70|140:0.35|0.25[s];[m][s]amix=inputs=2:normalize=0:duration=longest,atrim=0:{TOTAL},"
      f"afade=t=out:st={TOTAL - 0.5}:d=0.5,loudnorm=I=-14:TP=-1:LRA=11[a]")
subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', SRC, '-i', f'{D}/sfx.wav', '-i', f'{D}/video.mp4', '-filter_complex', af,
                '-map', '2:v', '-map', '[a]', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '192k', '-ar', '48000', '-movflags', '+faststart',
                '-t', f'{TOTAL}', OUT], check=True)
print('siap', OUT, 'frames', n_out)
