"""合成行简宣传短片的配乐与音效（48 kHz 立体声 WAV）。

全部声音由本脚本用 numpy/scipy 现场合成，不使用任何外部音频素材。
时间点与 promo.html 中的场景起点、动画节点一一对应（120 BPM，一拍 0.5 秒，每两秒一小节）。

用法：python3 make_audio.py <输出.wav>
"""

import sys
import wave

import numpy as np
from scipy import signal

SR = 48000
DUR = 52.0
N = int(SR * DUR)
BEAT = 0.5
rng = np.random.default_rng(20261222)

# 场景起点，与 promo.html 的 T 保持一致。
T = {"hook": 0, "brand": 4, "today": 6, "capture": 10, "ai": 14, "plan": 18, "focus": 22, "countdown": 26,
     "review": 29, "campus": 32, "theme": 36, "sync": 40, "montage": 44, "end": 46}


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


def snare():
    t = t_axis(0.22)
    n = sos_filter(rng.standard_normal(len(t)), "bandpass", (1200, 9000)) * np.exp(-t / 0.055)
    return n * 0.8 + np.sin(2 * np.pi * np.cumsum(180 + 90 * np.exp(-t / 0.012)) / SR) * np.exp(-t / 0.05) * 0.6


def lead(m, dur=0.42):
    """主旋律音色：带轻微失谐的方波，低通后加快速衰减。"""
    t = t_axis(dur)
    f = midi_hz(m) * (1 + 0.0025 * np.sin(2 * np.pi * 5.5 * t))
    x = sum(np.sin(2 * np.pi * np.cumsum(f * d) / SR * h) / h for d in (0.997, 1.003) for h in (1, 3, 5))
    return sos_filter(x, "lowpass", 4200) * env_ad(len(t), 0.006, 0.17) * np.clip((dur - t) / 0.03, 0, 1) * 0.4


def clock(high=True):
    t = t_axis(0.09)
    f = 1900 if high else 1450
    return (np.sin(2 * np.pi * f * t) + 0.5 * np.sin(2 * np.pi * f * 2.7 * t)) * np.exp(-t / 0.013)


def key_tap():
    t = t_axis(0.05)
    n = sos_filter(rng.standard_normal(len(t)), "bandpass", (1800, 6500)) * np.exp(-t / 0.006)
    return n + 0.35 * np.sin(2 * np.pi * (240 + 60 * rng.random()) * t) * np.exp(-t / 0.012)


def slash():
    """换肤刀口：高频快速下扫。"""
    t = t_axis(0.42)
    x = sos_filter(rng.standard_normal(len(t)), "highpass", 3500) * np.exp(-((t - 0.13) / 0.075) ** 2)
    return x + 0.35 * np.sin(2 * np.pi * np.cumsum(3400 * np.exp(-t / 0.16) + 500) / SR) * np.exp(-((t - 0.13) / 0.08) ** 2)


def suck(length=0.6):
    """倒吸：反向的冲击尾音，用在画面向中心坍缩时。"""
    t = t_axis(length)
    x = sos_filter(rng.standard_normal(len(t)), "bandpass", (500, 7000)) * np.exp(-t / (length / 4))
    x = x + 0.6 * np.sin(2 * np.pi * np.cumsum(90 + 420 * np.exp(-t / 0.15)) / SR) * np.exp(-t / (length / 3))
    return x[::-1]


# ---------------- 编曲 ----------------
F, G, Em, Am, C = [53, 57, 60, 65], [55, 59, 62, 67], [52, 55, 59, 64], [57, 60, 64, 69], [48, 55, 60, 64]
MELODY = {  # 每小节八个八分音符，0 为休止
    "F": (81, 0, 84, 81, 0, 79, 77, 0), "G": (79, 0, 83, 79, 0, 77, 74, 0),
    "Em": (76, 0, 79, 83, 0, 79, 76, 0), "Am": (76, 0, 81, 84, 0, 83, 81, 79), "C": (79, 0, 84, 88, 0, 86, 84, 0),
}
CH = {"F": F, "G": G, "Em": Em, "Am": Am, "C": C}


def in_groove(t):
    return 6 <= t < 21.75 or 26 <= t < 43.75 or 46 <= t < 50


def build_music():
    mus, drums = np.zeros((2, N)), np.zeros((2, N))
    loop = ["F", "G", "Em", "Am"]
    chords = [(0.0, "Am"), (2.0, "G"), (4.0, "C")] + [(6.0 + 2 * i, loop[i % 4]) for i in range(8)]
    chords += [(22.0, "Am"), (24.0, "F")] + [(26.0 + 2 * i, loop[i % 4]) for i in range(9)]
    chords += [(44.0, "G"), (46.0, "F"), (48.0, "G")]
    for start, name in chords:
        ch = CH[name]
        calm, hook = 22 <= start < 26, start < 4
        add(mus, start, pad_chord([n + 12 for n in ch], 2.3), 0.34 if calm or start == 4 else 0.22, pan=-0.35)
        add(mus, start, pad_chord([n + 12.07 for n in ch], 2.3), 0.34 if calm or start == 4 else 0.22, pan=0.35)
        root = ch[0] - 12
        for k in range(8):  # 低音：八分音符，切分处跳八度
            s = start + k * BEAT / 2
            if in_groove(s):
                add(mus, s, bass_note(root - (12 if root > 43 else 0) + (12 if k in (3, 6) else 0), BEAT / 2 * 0.92), 0.27 if k % 2 == 0 else 0.19)
        if start == 4 or calm:
            add(mus, start, bass_note(root - (12 if root > 43 else 0), 1.9), 0.26)
        arp = [ch[0] + 24, ch[2] + 12, ch[1] + 24, ch[3] + 12]
        for k in range(16):  # 琶音：十六分音符，专注段稀疏
            s = start + k * BEAT / 4
            if (hook and (k % 2 or s >= 3.5)) or (calm and k % 4) or 44 <= s < 46 or (4 <= s < 6 and k % 2):
                continue
            add(mus, s, pluck(arp[(k // 4 if calm else k) % 4] + (12 if 32 <= s < 44 and k % 8 == 7 else 0), 0.35), 0.2 if calm else 0.17, pan=0.45 if k % 2 else -0.45)
        if start >= 10 and in_groove(start) and not 26 <= start < 28:  # 主旋律，带四分之三拍回声
            for k, m in enumerate(MELODY[name]):
                s = start + k * BEAT / 2
                if m and in_groove(s):
                    add(mus, s, lead(m), 0.15)
                    add(mus, s + 0.375, lead(m), 0.05, pan=0.6)
                    add(mus, s + 0.75, lead(m), 0.025, pan=-0.6)

    for i in range(int(50 / BEAT)):  # 鼓组
        b = i * BEAT
        if in_groove(b):
            add(drums, b, kick(), 0.66)
            if i % 2 == 1:
                add(drums, b, clap(), 0.36, pan=0.06)
                add(drums, b, snare(), 0.2)
            for k in range(4):
                add(drums, b + k * BEAT / 4, hat(open_=(k == 2 and i % 4 == 3)), (0.12, 0.07, 0.24, 0.07)[k], pan=0.3)
            if i % 8 == 7:
                add(drums, b + 0.375, kick(0.7), 0.5)
        elif 2 <= b < 3.5:
            add(drums, b, kick(0.8), 0.55)
            add(drums, b + 0.25, hat(), 0.2, pan=0.3)
        elif 22 <= b < 25:  # 专注：心跳
            add(drums, b, kick(0.5), 0.34 if i % 2 == 0 else 0.0)
            if i % 2 == 0:
                add(drums, b + 0.2, kick(0.35), 0.24)
    rolls = [(5.5, 6, 4), (17.5, 18, 4), (21.5, 22, 4), (25.0, 25.9, 8), (31.5, 32, 4), (39.5, 40, 4), (43.5, 44, 6)]
    for a, b, n in rolls:
        for k in range(n):
            add(drums, a + (b - a) * k / n, snare(), 0.12 + 0.22 * k / n, pan=0.2 * (-1) ** k)
    for k in range(8):  # 快切：每 0.25 秒一记
        add(drums, 44 + k * 0.25, kick(), 0.6)
        add(drums, 44 + k * 0.25, clap(), 0.26 + 0.02 * k)
    for k in range(8):
        add(drums, 45 + k * 0.125, snare(), 0.1 + 0.03 * k)

    duck = np.ones(N)  # 侧链：底鼓落下时压低音乐
    for i in range(int(50 / BEAT)):
        if in_groove(i * BEAT):
            a, n = int(i * BEAT * SR), int(0.24 * SR)
            duck[a:a + n] = np.minimum(duck[a:a + n], 0.4 + 0.6 * (np.arange(n) / n) ** 0.7)
    for a, b in ((3.9, 4.0), (45.92, 46.0)):  # 重击前留一口气
        i, j = int(a * SR), int(b * SR)
        duck[i:j] *= np.linspace(1, 0, j - i)
        drums[:, i:j] *= np.linspace(1, 0, j - i)
    mus *= duck

    add(mus, 50.0, pad_chord([60, 64, 67, 72], 2.0), 0.34)  # 收尾和弦
    add(mus, 50.0, bass_note(36, 1.8), 0.3)
    for k, m in enumerate((72, 76, 79, 84, 88)):
        add(mus, 50.0 + k * 0.07, bell(m, 1.9), 0.2, pan=-0.5 + 0.25 * k)
    add(drums, 50.0, kick(), 0.8)
    add(drums, 50.0, impact(), 0.3)
    return mus, drums


# ---------------- 音效：每个声音对应 promo.html 里的一个动作 ----------------
def build_sfx():
    fx = np.zeros((2, N))

    def wh(center, length=0.7, gain=0.5, lo=300, hi=5000, pan=0.0):
        add(fx, center - length * 0.55, whoosh(length, lo, hi), gain, pan)

    def head(t0):  # 标题：副标题滑入 + 逐字落下
        wh(t0 + 0.2, 0.45, 0.16, 400, 3000)
        for k in range(6):
            add(fx, t0 + 0.24 + k * 0.036, tick(), 0.07, pan=-0.5 + 0.2 * k)
        add(fx, t0 + 0.42, stamp(), 0.34)

    def card(t, pitch=1.0, pan=0.0, gain=0.42):
        add(fx, t + 0.05, pop(pitch), gain, pan)
        add(fx, t, whoosh(0.2, 1500, 6000, 0.4), 0.12, pan)

    def tap(t):
        add(fx, t, key_tap(), 0.7)
        add(fx, t + 0.02, pop(1.6), 0.2)

    # 开场：四记重击 → 提问 → 坍缩
    for k in range(4):
        add(fx, k * 0.5, stamp(), 0.85)
        add(fx, k * 0.5, impact()[: SR // 2] * np.linspace(1, 0, SR // 2), 0.3)
        add(fx, k * 0.5 + 0.02, bell((69, 72, 76, 79)[k], 0.5), 0.16)
        if k:
            wh(k * 0.5, 0.24, 0.3, 700, 6000, pan=(-1) ** k * 0.4)
    add(fx, 2.0, impact(), 0.5)
    add(fx, 2.02, boing(230), 0.42)
    for k in range(4):
        card(2.5 + k * 0.125, 0.9 + k * 0.15, (-0.5, 0.5, -0.4, 0.4)[k], 0.34)
    add(fx, 3.38, suck(0.58), 0.6)
    # 品牌亮相
    add(fx, 4.0, impact(), 0.85)
    for k in range(3):
        add(fx, 4.17 + k * 0.11, bell((79, 84, 88)[k], 1.2), 0.24, pan=-0.3 + 0.3 * k)
    add(fx, 4.45, stamp(), 0.3)
    wh(5.58, 0.5, 0.3, 200, 2500)
    # 换场：转身、圆形展开、条纹、推移
    for c, g in ((6.18, 0.6), (10.05, 0.45), (14.02, 0.6), (17.95, 0.62), (22.0, 0.6), (29.0, 0.6), (31.95, 0.62), (36.0, 0.6), (40.05, 0.6)):
        wh(c, 0.8, g, pan=-0.25)
        wh(c + 0.06, 0.6, g * 0.4, 1500, 9000, pan=0.4)
    for t0 in (6.35, 10.2, 14.25, 18.25, 26.35, 29.2, 32.4, 36.25, 40.3):
        head(t0)
    # 今日
    card(7.0); card(7.5, 0.8, -0.5, 0.25); card(8.0, 0.9, 0.5, 0.25)
    wh(8.7, 0.6, 0.18, 200, 2000)
    tap(9.7)
    # 一句话记待办：打字、识别、应用
    for k in range(12):
        add(fx, 10.75 + (k + 1) / 12, key_tap(), 0.42, pan=-0.2 + 0.04 * k)
    card(12.0, 1.1); add(fx, 12.05, ding(88), 0.2)
    card(12.15, 1.25, -0.4, 0.3); card(12.4, 1.4, 0.4, 0.3)
    tap(12.9); add(fx, 13.05, ding(91), 0.3); card(13.05, 1.2)
    wh(10.75, 0.6, 0.22, 200, 2200); wh(12.05, 0.5, 0.22, 250, 3000)
    # AI 助手
    card(15.0)
    for k in range(5):
        add(fx, 15.4 + k * 0.1, tick(), 0.12, pan=(-1) ** k * 0.3)
    card(16.0, 1.15); add(fx, 16.02, ding(86), 0.22)
    card(16.5, 1.3); add(fx, 16.52, ding(91), 0.26)
    # 计划
    card(19.0); card(18.8, 0.8, -0.5, 0.25); wh(20.22, 0.5, 0.26, 250, 3000)
    for t, m in ((20.5, 88), (21.0, 91)):
        tap(t - 0.02); add(fx, t + 0.04, ding(m), 0.34)
    # 专注：时钟与穿越
    head(22.4)
    for k in range(6):
        add(fx, 22.5 + k * 0.5, clock(k % 2 == 0), 0.3, pan=0.2 * (-1) ** k)
    for k in range(12):
        add(fx, 22.9 + 2.3 * (k / 12) ** 0.9, clock(k % 2 == 0), 0.09, pan=0.4 * (-1) ** k)
    add(fx, 24.9, riser(1.1), 0.5)
    wh(25.88, 0.7, 0.7, 200, 6000)
    add(fx, 26.0, impact(), 0.6)
    # 倒数日
    card(26.75, 0.9)
    for k in range(4):
        card(27.0 + k * 0.25, 1.0 + 0.12 * k, (-0.4, 0.4)[k % 2], 0.36)
    # 回看
    for k in range(3):
        card(29.5 + k * 0.25, 1.0 + 0.15 * k, -0.45 + 0.45 * k)
        add(fx, 29.55 + k * 0.25, bell((84, 88, 91)[k], 0.8), 0.14)
    card(30.0, 0.8, 0.5, 0.2); card(30.5, 1.1); add(fx, 30.55, ding(88), 0.2)
    # 校园
    card(33.0); wh(33.9, 0.35, 0.25, 600, 5000, pan=0.4)
    add(fx, 34.0, boing(300, 0.45), 0.42, pan=0.3); add(fx, 34.0, stamp(), 0.45, pan=0.3)
    card(34.02, 1.2)
    # 换肤
    for k, c in enumerate((37.31, 38.31, 38.9)):
        add(fx, c - 0.13, slash(), 0.5, pan=(0.3, -0.3, 0.3)[k])
        add(fx, c + 0.03, bell((83, 79, 84)[k], 0.9), 0.14)
    # 跨端
    wh(40.4, 0.5, 0.25, 200, 2400); add(fx, 40.7, stamp(), 0.25)
    for k in range(3):
        add(fx, 41.0 + k / 3, bell(91 + 2 * k, 0.5), 0.1, pan=0.4 - 0.4 * k)
    for k in range(4):
        card(41.5 + k * 0.25, 1.0 + 0.12 * k, -0.4, 0.36)
    add(fx, 42.3, ding(91), 0.26)
    # 快切与收尾
    for k in range(8):
        wh(44 + k * 0.25, 0.22, 0.34, 700, 7000, pan=(-1) ** k * 0.5)
        add(fx, 44 + k * 0.25, stamp(), 0.42)
    add(fx, 44.6, riser(1.35), 0.5)
    add(fx, 46.0, impact(), 0.95)
    for k in range(3):
        add(fx, 46.2 + k * 0.1, bell((79, 84, 88)[k], 1.2), 0.2, pan=-0.3 + 0.3 * k)
    wh(46.3, 0.6, 0.3, 200, 2500)
    for k in range(5):
        wh((46.2, 46.45, 46.55, 46.65, 46.75)[k], 0.4, 0.14, 300, 3000, pan=(0, -0.5, 0.5, -0.7, 0.7)[k])
    add(fx, 46.55, stamp(), 0.35)
    wh(47.6, 0.4, 0.14, 2000, 9000)
    for k in range(4):
        card(47.75 + k * 0.125, 1.0 + 0.15 * k, -0.45 + 0.3 * k, 0.3)
    for k, m in enumerate((84, 88, 91, 96)):
        add(fx, 48.3 + k * 0.08, bell(m, 1.1), 0.1, pan=-0.45 + 0.3 * k)
    return fx


def reverb(x, seconds=1.6, wet=0.22):
    n = int(SR * seconds)
    t = np.arange(n) / SR
    ir = rng.standard_normal((2, n)) * np.exp(-t / (seconds / 5.5))
    ir = np.stack([sos_filter(ir[c], "lowpass", 6000) for c in range(2)])
    ir /= np.sqrt(np.sum(ir ** 2, axis=1, keepdims=True))
    out = np.stack([signal.fftconvolve(x[c], ir[c])[: x.shape[1]] for c in range(2)])
    return x + out * wet


def limiter(x, ceiling, look=0.004):
    """前视限幅：只在超过上限的瞬间压低增益，保留鼓点冲击又不削顶。"""
    from scipy.ndimage import minimum_filter1d, uniform_filter1d
    need = np.minimum(1.0, ceiling / np.maximum(np.max(np.abs(x), axis=0), 1e-9))
    n = int(look * SR)
    g = minimum_filter1d(need, 2 * n + 1)
    return x * uniform_filter1d(g, n)


def loudness(x):
    """ITU-R BS.1770 综合响度（LUFS）。"""
    k1 = signal.sosfilt([[1.53512485958697, -2.69169618940638, 1.19839281085285, 1, -1.69065929318241, 0.73248077421585]], x)
    k2 = signal.sosfilt([[1, -2, 1, 1, -1.99004745483398, 0.99007225036621]], k1)
    w, h = int(0.4 * SR), int(0.1 * SR)
    e = np.array([np.sum(np.mean(k2[:, i:i + w] ** 2, axis=1)) for i in range(0, x.shape[1] - w, h)])
    lk = lambda v: -0.691 + 10 * np.log10(np.maximum(v, 1e-12))
    e = e[lk(e) > -70]
    return lk(np.mean(e[lk(e) > lk(np.mean(e)) - 10]))


def main(path):
    mus, drums = build_music()
    fx = build_sfx()
    mix = reverb(mus, 1.8, 0.28) * 0.92 + reverb(drums, 0.6, 0.08) + reverb(fx, 1.0, 0.18) * 0.85
    mix = sos_filter(mix, "highpass", 30)
    fade = np.ones(N)
    fi, fo = int(0.004 * SR), int(0.9 * SR)
    fade[:fi] = np.linspace(0, 1, fi)
    fade[-fo:] = np.linspace(1, 0, fo) ** 1.5
    mix *= fade
    dry, gain = mix / np.max(np.abs(mix)), 1.0
    for _ in range(6):  # 迭代到 -14.5 LUFS，上限留足余量，避免 AAC 编码后过冲
        mix = limiter(np.tanh(dry * gain * 0.9) / 0.9, 10 ** (-4.2 / 20))
        gain *= 10 ** ((-14.5 - loudness(mix)) / 20)
    pcm = (mix.T * 32767).astype("<i2")
    with wave.open(path, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())
    print(f"wrote {path}  {DUR:.1f}s  peak {20 * np.log10(np.max(np.abs(mix))):.1f} dBFS  loudness {loudness(mix):.1f} LUFS")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "promo_audio.wav")
