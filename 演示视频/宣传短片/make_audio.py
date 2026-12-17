"""合成行简宣传短片的配乐与音效（48 kHz 立体声 WAV）。

全部声音由本脚本用 numpy/scipy 现场合成，不使用任何外部音频素材。
时间点与 promo.html 中的场景起点、动画节点一一对应（120 BPM，一拍 0.5 秒）。

用法：python3 make_audio.py <输出.wav>
"""

import sys
import wave

import numpy as np
from scipy import signal

SR = 48000
DUR = 26.0
N = int(SR * DUR)
BEAT = 0.5
rng = np.random.default_rng(20261217)

# 场景起点，与 promo.html 的 T 保持一致。
SCENES = {"hook": 0.0, "today": 3.0, "ai": 6.5, "plan": 10.5, "campus": 14.0, "sync": 17.5, "end": 21.0}
# 除开场外，场景内动画比场景起点早 SCENE_LEAD 秒开始（与 promo.html 一致）。
SCENE_LEAD = 0.2
WIPE_CENTER = [SCENES[k] for k in ("today", "ai", "plan", "campus", "sync", "end")]


def t_axis(sec):
    return np.arange(int(SR * sec)) / SR


def midi_hz(m):
    return 440.0 * 2 ** ((m - 69) / 12)


def add(buf, start, sig, gain=1.0, pan=0.0):
    """把单声道信号按增益与声像混入立体声缓冲区。"""
    i = int(round(start * SR))
    if i >= buf.shape[1] or i + len(sig) <= 0:
        return
    j0 = max(0, -i)
    i = max(0, i)
    sig = sig[j0:]
    n = min(len(sig), buf.shape[1] - i)
    left = np.cos((pan + 1) * np.pi / 4)
    right = np.sin((pan + 1) * np.pi / 4)
    buf[0, i:i + n] += sig[:n] * gain * left * np.sqrt(2)
    buf[1, i:i + n] += sig[:n] * gain * right * np.sqrt(2)


def sos_filter(x, kind, freq, order=2):
    sos = signal.butter(order, freq, btype=kind, fs=SR, output="sos")
    return signal.sosfilt(sos, x)


def env_ad(n, attack, decay_tau):
    t = np.arange(n) / SR
    a = np.clip(t / max(attack, 1e-4), 0, 1)
    return a * np.exp(-np.maximum(t - attack, 0) / decay_tau)


# ---------------- 乐器 ----------------
def kick(strength=1.0):
    t = t_axis(0.42)
    f = 46 + 110 * np.exp(-t / 0.045)
    ph = 2 * np.pi * np.cumsum(f) / SR
    body = np.sin(ph) * np.exp(-t / 0.16)
    click = rng.standard_normal(len(t)) * np.exp(-t / 0.004) * 0.35
    return (body + sos_filter(click, "highpass", 2000)) * strength


def clap():
    t = t_axis(0.3)
    n = rng.standard_normal(len(t))
    e = np.zeros_like(t)
    for k, off in enumerate((0.0, 0.011, 0.022)):
        e += (t >= off) * np.exp(-np.maximum(t - off, 0) / (0.008 if k < 2 else 0.09))
    x = sos_filter(n * e, "bandpass", (900, 5200))
    tone = np.sin(2 * np.pi * 190 * t) * np.exp(-t / 0.05) * 0.4
    return x * 0.9 + tone


def hat(open_=False):
    t = t_axis(0.25 if open_ else 0.06)
    n = rng.standard_normal(len(t))
    x = sos_filter(n, "highpass", 7000)
    return x * np.exp(-t / (0.07 if open_ else 0.014))


def pluck(m, dur=0.35):
    t = t_axis(dur)
    f = midi_hz(m)
    x = sum(np.sin(2 * np.pi * f * h * t) / h ** 1.6 for h in (1, 2, 3, 4))
    x += 0.25 * np.sin(2 * np.pi * f * 2.005 * t)
    return x * env_ad(len(t), 0.003, 0.12) * 0.5


def bass_note(m, dur):
    t = t_axis(dur)
    f = midi_hz(m)
    x = np.sin(2 * np.pi * f * t) + 0.35 * np.sin(2 * np.pi * 2 * f * t) + 0.12 * np.sin(2 * np.pi * 3 * f * t)
    e = np.clip(t / 0.006, 0, 1) * np.clip((dur - t) / 0.03, 0, 1) * np.exp(-t / 0.5)
    return x * e


def pad_chord(notes, dur):
    t = t_axis(dur)
    x = np.zeros_like(t)
    for m in notes:
        f = midi_hz(m)
        for det in (-0.12, 0.0, 0.11):
            ff = f * 2 ** (det / 12)
            # 简单锯齿（6 个谐波）
            x += sum(np.sin(2 * np.pi * ff * h * t + det * h) / h for h in range(1, 7))
    x = sos_filter(x, "lowpass", 2400)
    e = np.clip(t / 0.25, 0, 1) * np.clip((dur - t) / 0.3, 0, 1)
    return x * e / (len(notes) * 3)


def bell(m, dur=1.6):
    t = t_axis(dur)
    f = midi_hz(m)
    x = (np.sin(2 * np.pi * f * t) * np.exp(-t / 0.7)
         + 0.5 * np.sin(2 * np.pi * f * 2.0 * t) * np.exp(-t / 0.4)
         + 0.3 * np.sin(2 * np.pi * f * 3.01 * t) * np.exp(-t / 0.22)
         + 0.15 * np.sin(2 * np.pi * f * 4.17 * t) * np.exp(-t / 0.12))
    return x * np.clip(t / 0.002, 0, 1) * 0.5


# ---------------- 音效 ----------------
def whoosh(length=0.7, lo=300, hi=5000, rise=0.55):
    n = int(SR * length)
    noise = rng.standard_normal(n)
    out = np.zeros(n)
    block = 480
    zi = None
    for b in range(0, n, block):
        p = b / n
        fc = lo * (hi / lo) ** (np.sin(np.pi * min(p / rise, 1) / 2) if p < rise else 1 - (p - rise) / (1 - rise) * 0.6)
        sos = signal.butter(2, [max(fc * 0.5, 40), min(fc * 1.6, SR / 2 - 100)], btype="bandpass", fs=SR, output="sos")
        if zi is None:
            zi = signal.sosfilt_zi(sos) * 0
        seg_, zi = signal.sosfilt(sos, noise[b:b + block], zi=zi)
        out[b:b + block] = seg_
    t = np.arange(n) / n
    e = np.where(t < rise, (t / rise) ** 2, np.exp(-(t - rise) / 0.12))
    return out * e


def pop(pitch=1.0):
    t = t_axis(0.16)
    f = (520 + 900 * (1 - np.exp(-t / 0.02))) * pitch
    ph = 2 * np.pi * np.cumsum(f) / SR
    x = np.sin(ph) * np.exp(-t / 0.045)
    click = sos_filter(rng.standard_normal(len(t)), "highpass", 3000) * np.exp(-t / 0.003) * 0.3
    return x + click


def stamp():
    t = t_axis(0.35)
    f = 70 + 120 * np.exp(-t / 0.03)
    body = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.09)
    snap = sos_filter(rng.standard_normal(len(t)), "bandpass", (1500, 7000)) * np.exp(-t / 0.02) * 0.5
    return body + snap


def tick():
    t = t_axis(0.06)
    return np.sin(2 * np.pi * 2600 * t) * np.exp(-t / 0.012) * 0.8


def boing(base=260, length=0.5):
    t = t_axis(length)
    f = base * (1 + 0.35 * np.exp(-t / 0.12) * np.sin(2 * np.pi * 14 * t))
    x = np.sin(2 * np.pi * np.cumsum(f) / SR) + 0.3 * np.sin(2 * np.pi * np.cumsum(2 * f) / SR)
    thud = np.sin(2 * np.pi * np.cumsum(60 + 80 * np.exp(-t / 0.02)) / SR) * np.exp(-t / 0.07)
    return x * np.exp(-t / 0.16) * 0.6 + thud * 0.8


def ding(m=88):
    return bell(m, 0.9) * 0.8 + bell(m + 7, 0.9) * 0.35


def riser(length=1.0):
    t = t_axis(length)
    noise = sos_filter(rng.standard_normal(len(t)), "highpass", 1500)
    f = 200 * (8 ** (t / length))
    tone = np.sin(2 * np.pi * np.cumsum(f) / SR) * 0.25
    e = (t / length) ** 2.2
    return (noise * 0.6 + tone) * e


def impact():
    t = t_axis(2.0)
    sub = np.sin(2 * np.pi * np.cumsum(38 + 70 * np.exp(-t / 0.05)) / SR) * np.exp(-t / 0.45)
    crash = sos_filter(rng.standard_normal(len(t)), "highpass", 4000) * np.exp(-t / 0.55) * 0.45
    return sub * 1.1 + crash


# ---------------- 编曲 ----------------
def build_music():
    mus = np.zeros((2, N))
    drums = np.zeros((2, N))
    # 和弦表（C 大调 IV–V–iii–vi 循环，结尾回到 I）
    F, G, Em, Am, C = [53, 57, 60, 65], [55, 59, 62, 67], [52, 55, 59, 64], [57, 60, 64, 69], [48, 55, 60, 64, 67]
    chords = []
    t = 0.0
    seq = [F, G, Em, Am] * 3
    for ch in seq:
        if t >= 20.0:
            break
        chords.append((t, 2.0, ch))
        t += 2.0
    chords += [(20.0, 1.0, G), (21.0, 1.0, F), (22.0, 1.0, G), (23.0, 3.0, C)]

    for start, dur, ch in chords:
        add(mus, start, pad_chord([n + 12 for n in ch[:4]], dur + 0.25), 0.24)
        # 低音：八分音符，主音
        root = ch[0] - 12 if ch[0] >= 48 else ch[0]
        steps = int(dur / (BEAT / 2))
        for k in range(steps):
            s = start + k * BEAT / 2
            if s < 3.0 or s >= 24.0:
                continue
            m = root - 12 if k % 2 == 0 else root
            add(mus, s, bass_note(m, BEAT / 2 * 0.9), 0.22 if k % 2 == 0 else 0.16)
        # 拨弦琶音：十六分音符
        arp = [ch[0] + 24, ch[2] + 12, ch[1] + 24, ch[3] + 12]
        steps16 = int(dur / (BEAT / 4))
        for k in range(steps16):
            s = start + k * BEAT / 4
            if s >= 24.0:
                break
            if s < 3.0 and k % 2 == 1:
                continue
            m = arp[k % len(arp)] + (12 if (s >= 17.5 and k % 8 == 7) else 0)
            add(mus, s, pluck(m), 0.21 if s >= 3.0 else 0.2, pan=0.35 if k % 2 else -0.35)

    # 鼓组
    b = 0.0
    while b < 24.0 - 1e-6:
        beat_i = int(round(b / BEAT))
        full = 3.0 <= b < 20.5 or 21.0 <= b < 24.0
        intro = b < 3.0
        if full:
            add(drums, b, kick(), 0.6)
            if beat_i % 2 == 1:
                add(drums, b, clap(), 0.42, pan=0.05)
            add(drums, b + BEAT / 2, hat(open_=beat_i % 4 == 3), 0.26, pan=0.25)
            add(drums, b, hat(), 0.12, pan=-0.25)
        elif intro and beat_i % 2 == 0:
            add(drums, b, kick(0.6), 0.5)
            add(drums, b + BEAT / 2, hat(), 0.18, pan=0.25)
        b += BEAT
    # 转场前军鼓填充 20.5–21.0
    for k in range(8):
        add(drums, 20.5 + k * BEAT / 8, clap(), 0.10 + 0.03 * k, pan=0.0)
    # 进主歌前的小填充 2.5–3.0
    for k in range(4):
        add(drums, 2.5 + k * BEAT / 4, clap(), 0.10 + 0.04 * k)

    # 侧链压缩：每拍底鼓时压低音乐
    duck = np.ones(N)
    b = 3.0
    while b < 24.0:
        i = int(b * SR)
        n = int(0.22 * SR)
        tt = np.arange(n) / n
        duck[i:i + n] = np.minimum(duck[i:i + n], 0.45 + 0.55 * tt ** 0.6)
        b += BEAT
    mus *= duck

    # 结尾和弦：24.0 处重音收束
    add(mus, 24.0, pad_chord([60, 64, 67, 72, 76], 2.0), 0.3)
    for k, m in enumerate((72, 76, 79, 84)):
        add(mus, 24.0 + k * 0.06, bell(m, 2.0), 0.22, pan=-0.3 + 0.2 * k)
    add(drums, 24.0, kick(), 0.9)
    add(drums, 24.0, impact(), 0.35)
    return mus, drums


def build_sfx():
    fx = np.zeros((2, N))
    s = SCENES
    # 转场呼啸
    for c in WIPE_CENTER:
        add(fx, c - 0.38, whoosh(0.7), 0.55, pan=-0.3)
    # 开场
    add(fx, s["hook"] + 0.0, pop(0.9), 0.35)
    add(fx, s["hook"] + 0.0, whoosh(0.55, 150, 1800, 0.7), 0.25)
    add(fx, s["hook"] + 0.12, stamp(), 0.55)
    add(fx, s["hook"] + 0.50, stamp(), 0.75)
    add(fx, s["hook"] + 0.50, tick(), 0.25)
    add(fx, s["hook"] + 0.80, tick(), 0.3, pan=0.5)
    add(fx, s["hook"] + 0.85, whoosh(0.22, 800, 4000, 0.9), 0.25)
    add(fx, s["hook"] + 1.05, boing(240), 0.55)
    add(fx, s["hook"] + 1.30, pop(1.0), 0.45, pan=-0.4)
    add(fx, s["hook"] + 1.50, pop(1.2), 0.45, pan=0.4)
    for k, off in enumerate((0.3, 0.45, 1.0, 1.2, 1.6)):
        add(fx, s["hook"] + off, bell(96 + (k % 3) * 2, 0.4), 0.05, pan=(-1) ** k * 0.6)

    # 功能场景通用：标题落下 + 手机上浮 + 卡片弹出
    feature = {
        "today": [(1.10, "pop", 1.0), (1.70, "pop", 1.25)],
        "ai": [(1.05, "pop", 1.0), (2.25, "pop", 1.2), (2.28, "ding", 91)],
        "plan": [(1.05, "pop", 1.0), (1.60, "pop", 1.3), (2.15, "ding", 88)],
        "campus": [(1.05, "pop", 1.0), (1.55, "pop", 1.3), (1.95, "boing", 330), (2.05, "pop", 1.15)],
    }
    for name, evs in feature.items():
        t0 = s[name] - SCENE_LEAD
        add(fx, t0 + 0.08, tick(), 0.25)
        add(fx, t0 + 0.25, stamp(), 0.55)
        add(fx, t0 + 0.12, whoosh(0.55, 150, 1600, 0.6), 0.22, pan=0.2)
        for off, kind, arg in evs:
            if kind == "pop":
                add(fx, t0 + off, pop(arg), 0.5, pan=0.15)
                add(fx, t0 + off + 0.02, whoosh(0.18, 1500, 6000, 0.4), 0.12)
            elif kind == "ding":
                add(fx, t0 + off, ding(arg), 0.32)
            elif kind == "boing":
                add(fx, t0 + off, boing(arg, 0.4), 0.35)
    # AI 输入中：轻点击
    for k in range(6):
        add(fx, s["ai"] - SCENE_LEAD + 1.65 + k * 0.1, tick(), 0.08, pan=(-1) ** k * 0.3)

    # 跨端同步
    t0 = s["sync"] - SCENE_LEAD
    add(fx, t0 + 0.08, tick(), 0.25)
    add(fx, t0 + 0.25, stamp(), 0.55)
    add(fx, t0 + 0.12, whoosh(0.6, 150, 1600, 0.6), 0.25)
    add(fx, t0 + 0.45, whoosh(0.5, 200, 2400, 0.6), 0.2, pan=0.4)
    add(fx, t0 + 1.05, pop(1.4), 0.4)
    for k in range(3):
        add(fx, t0 + 1.2 + k * 0.35, bell(91 + k * 2, 0.5), 0.07, pan=0.3 - k * 0.3)
    add(fx, t0 + 1.55, pop(1.0), 0.45)
    add(fx, t0 + 1.58, ding(86), 0.3)
    for k in range(3):
        add(fx, t0 + 2.0 + k * 0.18, pop(1.0 + k * 0.18), 0.4, pan=-0.4)

    # 进入结尾
    add(fx, 20.0, riser(1.0), 0.5)
    add(fx, 21.0, impact(), 0.6)
    t0 = s["end"] - SCENE_LEAD
    add(fx, t0 + 0.27, boing(200, 0.5), 0.5)
    add(fx, t0 + 0.30, ding(84), 0.35)
    add(fx, t0 + 0.45, stamp(), 0.6)
    for k, off in enumerate((0.6, 0.75, 0.85)):
        add(fx, t0 + off, whoosh(0.45, 200, 2200, 0.6), 0.16, pan=(-0.5, 0.5, 0.0)[k])
    add(fx, t0 + 1.05, whoosh(0.4, 2000, 9000, 0.5), 0.18)
    for k, m in enumerate((84, 88, 91, 96)):
        add(fx, t0 + 1.05 + k * 0.08, bell(m, 1.0), 0.09, pan=-0.45 + 0.3 * k)
    return fx


def reverb(x, seconds=1.6, wet=0.22):
    n = int(SR * seconds)
    t = np.arange(n) / SR
    ir = rng.standard_normal((2, n)) * np.exp(-t / (seconds / 5.5))
    ir = np.stack([sos_filter(ir[c], "lowpass", 6000) for c in range(2)])
    ir /= np.sqrt(np.sum(ir ** 2, axis=1, keepdims=True))
    out = np.stack([signal.fftconvolve(x[c], ir[c])[: x.shape[1]] for c in range(2)])
    return x + out * wet


def main(path):
    mus, drums = build_music()
    fx = build_sfx()
    mix = reverb(mus, 1.8, 0.3) * 0.9 + reverb(drums, 0.6, 0.08) + reverb(fx, 1.0, 0.18) * 0.95
    mix = sos_filter(mix, "highpass", 28)
    # 开头 30ms 淡入，结尾 1.2s 淡出
    fade = np.ones(N)
    fi = int(0.03 * SR)
    fade[:fi] = np.linspace(0, 1, fi)
    fo = int(1.2 * SR)
    fade[-fo:] = np.linspace(1, 0, fo) ** 1.5
    mix *= fade
    mix /= np.max(np.abs(mix)) + 1e-9
    mix = np.tanh(mix * 1.6) / np.tanh(1.6)
    mix *= 10 ** (-1.0 / 20) / np.max(np.abs(mix))
    pcm = (mix.T * 32767).astype("<i2")
    with wave.open(path, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())
    rms = np.sqrt(np.mean(mix ** 2))
    print(f"wrote {path}  {DUR:.1f}s  peak -1.0 dBFS  rms {20 * np.log10(rms):.1f} dBFS")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "promo_audio.wav")
