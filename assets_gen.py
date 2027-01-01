"""Процедурные текстуры и звуки игры «Призрак Нова Проспект»."""
import math
import os
import random
import struct
import tempfile
import wave

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

TMP = tempfile.mkdtemp(prefix="npg_")
RATE = 22050
_images, _textures = {}, {}


# ---------- шум и вспомогательные функции ----------
def value_noise(size, cells, rng):
    """Бесшовный value-noise в диапазоне 0..1."""
    grid = rng.random((cells, cells))
    pos = np.arange(size) * cells / size
    i = pos.astype(int)
    f = pos - i
    f = f * f * (3 - 2 * f)
    j = (i + 1) % cells
    a, b = grid[np.ix_(i, i)], grid[np.ix_(i, j)]
    c, d = grid[np.ix_(j, i)], grid[np.ix_(j, j)]
    top = a + (b - a) * f[None, :]
    bottom = c + (d - c) * f[None, :]
    return top + (bottom - top) * f[:, None]


def surface(size, color, rng, contrast=60):
    noise = sum(value_noise(size, c, rng) * w for c, w in ((4, .45), (16, .3), (64, .17), (256, .08)))
    grain = rng.normal(0, 4, (size, size))
    shade = (noise - .5) * contrast + grain
    data = np.array(color, float) + shade[..., None]
    return Image.fromarray(np.uint8(np.clip(data, 0, 255)))


def cracks(img, count, rnd, fill=(38, 40, 38)):
    d = ImageDraw.Draw(img)
    n = img.width
    for _ in range(count):
        x, y = rnd.uniform(0, n), rnd.uniform(0, n)
        angle = rnd.uniform(0, math.tau)
        for step in range(rnd.randint(12, 35)):
            angle += rnd.uniform(-.6, .6)
            nx, ny = x + math.cos(angle) * 8, y + math.sin(angle) * 8
            d.line((x, y, nx, ny), fill=fill, width=2 if step < 8 else 1)
            x, y = nx, ny


def stains(img, count, color, rnd, radius=(15, 60), alpha=70):
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    for _ in range(count):
        x, y = rnd.randrange(img.width), rnd.randrange(img.height)
        r = rnd.randint(*radius)
        d.ellipse((x - r, y - r * .6, x + r, y + r * .6), fill=color + (rnd.randint(25, alpha),))
        if rnd.random() < .5:
            d.line((x, y, x, y + r * 3), fill=color + (alpha,), width=rnd.randint(2, 7))
    layer = layer.filter(ImageFilter.GaussianBlur(5))
    return Image.alpha_composite(img.convert("RGBA"), layer).convert("RGB")


# ---------- текстуры ----------
def concrete(n, rng, rnd):
    img = surface(n, (112, 116, 108), rng)
    img = stains(img, 25, (45, 48, 35), rnd)
    cracks(img, 11, rnd)
    d = ImageDraw.Draw(img)
    for _ in range(500):
        x, y, r = rnd.randrange(n), rnd.randrange(n), rnd.randint(1, 3)
        d.ellipse((x, y, x + r, y + r), fill=(65, 68, 64))
    return img


def tile(n, rng, rnd):
    img = surface(n, (158, 172, 158), rng, 30)
    d = ImageDraw.Draw(img)
    step = n // 6
    for row in range(6):
        for col in range(6):
            x, y = col * step, row * step
            d.line((x + 5, y + 5, x + step - 7, y + 5), fill=(198, 210, 196), width=2)
            if rnd.random() < .12:
                d.polygon([(x, y), (x + rnd.randint(15, 40), y), (x, y + rnd.randint(15, 40))], fill=(82, 80, 68))
    for p in range(0, n + 1, step):
        d.line((p, 0, p, n), fill=(68, 70, 54), width=5)
        d.line((0, p, n, p), fill=(68, 70, 54), width=5)
    img = stains(img, 35, (92, 74, 35), rnd)
    cracks(img, 5, rnd)
    return img


def bars(n, rng, rnd):
    img = surface(n, (78, 66, 58), rng, 55)
    img = stains(img, 70, (150, 70, 22), rnd, (5, 28), 180)
    d = ImageDraw.Draw(img)
    for x in range(0, n, 64):
        d.line((x + 8, 0, x + 8, n), fill=(140, 125, 110), width=3)
        d.line((x + 30, 0, x + 30, n), fill=(42, 32, 28), width=5)
    return img


def metal(n, rng, rnd):
    img = surface(n, (52, 66, 80), rng, 35)
    d = ImageDraw.Draw(img)
    half = n // 2
    for x in (0, half):
        for y in (0, half):
            d.rectangle((x + 5, y + 5, x + half - 5, y + half - 5), outline=(22, 30, 40), width=7)
            d.line((x + 13, y + 13, x + half - 13, y + 13), fill=(105, 128, 148), width=3)
            for bx in (x + 24, x + half - 32):
                for by in (y + 24, y + half - 32):
                    d.ellipse((bx, by, bx + 9, by + 9), fill=(130, 145, 155), outline=(20, 25, 30))
    for _ in range(180):
        x, y = rnd.randrange(n), rnd.randrange(n)
        d.line((x, y, x + rnd.randint(5, 35), y + rnd.randint(-4, 4)), fill=(110, 125, 138))
    return img


def wet_floor(n, rng, rnd):
    base = np.array(surface(n, (60, 66, 68), rng, 50), float)
    mask = np.clip((value_noise(n, 6, rng) - .52) * 7, 0, 1)[..., None]
    water = base * .45 + np.array((12, 32, 42))
    ripple = np.clip((value_noise(n, 32, rng) - .68) * 4, 0, 1)[..., None]
    water += ripple * mask * np.array((70, 110, 120))
    img = Image.fromarray(np.uint8(np.clip(base * (1 - mask) + water * mask, 0, 255)))
    cracks(img, 7, rnd, (30, 34, 34))
    return img


def crt(n, rng, rnd, ghost=False):
    img = surface(n, (12, 55, 36), rng, 30)
    d = ImageDraw.Draw(img)
    line = (75, 160, 112)
    d.rectangle((150, 110, 362, 470), outline=line, width=4)
    for a, b in (((0, 0), (150, 110)), ((n, 0), (362, 110)), ((0, n), (150, 470)), ((n, n), (362, 470))):
        d.line(a + b, fill=line, width=3)
    for x in (45, 420):
        for y in range(150, 400, 38):
            d.line((x, y, x + 48, y + 5), fill=line, width=3)
    if ghost:
        glow = Image.new("RGB", img.size)
        g = ImageDraw.Draw(glow)
        g.ellipse((228, 160, 284, 222), fill=(130, 240, 185))
        g.polygon([(218, 228), (294, 228), (312, 420), (200, 420)], fill=(90, 190, 140))
        glow = glow.filter(ImageFilter.GaussianBlur(7))
        img = Image.fromarray(np.uint8(np.clip(np.array(img, int) + np.array(glow, int), 0, 255)))
        d = ImageDraw.Draw(img)
    d.text((18, 18), "NOVA PROSPEKT  CAM 05", fill=(160, 255, 200))
    data = np.array(img, float)
    data[::4] *= .35
    y, x = np.mgrid[-1:1:n * 1j, -1:1:n * 1j]
    data *= np.clip(1.25 - (x * x + y * y) * .45, 0, 1)[..., None]
    return Image.fromarray(np.uint8(np.clip(data, 0, 255)))


MAKERS = {"concrete": concrete, "tile": tile, "bars": bars, "metal": metal,
          "wet_floor": wet_floor, "crt": crt,
          "crt_ghost": lambda n, rng, rnd: crt(n, rng, rnd, True)}


def image(name, size=512):
    if name not in _images:
        seed = list(MAKERS).index(name) + 29
        _images[name] = MAKERS[name](512, np.random.default_rng(seed), random.Random(seed))
    return _images[name] if size == 512 else _images[name].resize((size, size), Image.LANCZOS)


def texture(name, size=512):
    """Текстура Ursina с кэшем. Импорт здесь, чтобы генератор работал и без окна."""
    if (name, size) not in _textures:
        from ursina import Texture
        _textures[name, size] = Texture(image(name, size))
    return _textures[name, size]


# ---------- звук ----------
def synth(duration, freqs=(), noise=0.0, decay=5.0, smooth=0.0, volume=.8):
    rng = random.Random(int(duration * 1000) + len(freqs))
    out, low = [], 0.0
    for i in range(int(RATE * duration)):
        t = i / RATE
        tone = sum(math.sin(math.tau * f * t) for f in freqs) / max(1, len(freqs))
        low = low * smooth + rng.uniform(-1, 1) * (1 - smooth)
        env = math.exp(-decay * t) * min(1, t * 400)
        out.append(max(-1, min(1, (tone * (1 - noise) + low * noise) * env * volume)))
    return out


def mix(*layers):
    length = max(map(len, layers))
    return [max(-1, min(1, sum(s[i] for s in layers if i < len(s)))) for i in range(length)]


def write_wav(name, samples):
    path = os.path.join(TMP, name + ".wav")
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(struct.pack("<%dh" % len(samples), *(int(s * 32000) for s in samples)))
    return path


def generate_sounds():
    silence = [0.0] * int(RATE * .25)
    beep = synth(.4, (425,), decay=.5, volume=.35)
    hum = [(math.sin(math.tau * 48 * i / RATE) * .35 + math.sin(math.tau * 97 * i / RATE) * .12
            + math.sin(math.tau * 143 * i / RATE) * .05) * (.8 + .2 * math.sin(math.tau * i / (RATE * 4)))
           for i in range(RATE * 4)]
    sounds = {
        "step_concrete": synth(.16, (75,), .65, 28, .85),
        "step_tile": synth(.13, (210, 340), .55, 35, .4),
        "flashlight": mix(synth(.05, (2400,), .3, 80), [0.0] * 900 + synth(.04, (1500,), .4, 90)),
        "crowbar": mix(synth(.5, (523, 1187, 1873), .1, 10), synth(.08, (), 1, 40, .3)),
        "pistol": mix(synth(.35, (), 1, 18, .2, 1), synth(.25, (95,), 0, 14)),
        "shotgun": mix(synth(.8, (), 1, 7, .65, 1.8), synth(.6, (52,), 0, 7)),
        "call_beep": beep + silence + beep,
        "call_static": synth(.9, (60,), .95, 1.5, .15, .35),
        "hum": hum,
    }
    return {name: write_wav(name, data) for name, data in sounds.items()}


def load_sounds(loader):
    from panda3d.core import Filename
    result = {k: loader.loadSfx(Filename.fromOsSpecific(p)) for k, p in generate_sounds().items()}
    result["hum"].setLoop(True)
    return result
