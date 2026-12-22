"""render.mjs 的子进程：从标准输入读取同一帧的若干子采样 JPEG，按线性光求平均，写出带动态模糊的帧。"""
import io
import os
import struct
import sys

import numpy as np
from PIL import Image

out = sys.argv[1]
TO_LIN = ((np.arange(256) / 255.0) ** 2.2 * 4095.94).astype(np.uint32)
TO_SRGB = (np.clip(np.arange(4097) / 4095.94, 0, 1) ** (1 / 2.2) * 255 + 0.5).astype(np.uint8)
rd = sys.stdin.buffer
while True:
    head = rd.read(8)
    if len(head) < 8:
        break
    idx, n = struct.unpack("<II", head)
    acc = None
    for _ in range(n):
        size = struct.unpack("<I", rd.read(4))[0]
        a = TO_LIN[np.asarray(Image.open(io.BytesIO(rd.read(size))).convert("RGB"))]
        acc = a if acc is None else acc + a
    Image.fromarray(TO_SRGB[acc // n]).save(os.path.join(out, f"frame_{idx:05d}.jpg"), quality=96, subsampling=0)
