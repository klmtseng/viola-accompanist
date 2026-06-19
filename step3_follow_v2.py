"""第二刀:v2 follower(onset 錨 + Kalman tempo),與 v1 並排比較。

跑法:  python3 step3_follow_v2.py
產物:  out/step3_follow_v2.png  + 終端 v1/v2 指標對照
"""
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from scipy.io import wavfile

from follower.score import demo_score
from follower.synth import tempo_curve
from follower.sense import Chroma
from follower.believe import Follower, FollowerV2

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")


def metrics(tc, pos, t_true, phi_true):
    true_beat = np.interp(tc, t_true, phi_true)
    true_tempo = tempo_curve(true_beat)
    err_ms = (pos - true_beat) * (60.0 / true_tempo) * 1000.0
    warm = tc > 0.5
    ae = np.abs(err_ms[warm])
    return err_ms, true_beat, true_tempo, np.median(ae), np.percentile(ae, 95), ae.max()


def main():
    score = demo_score()
    gt = np.load(os.path.join(OUT, "ground_truth.npz"))
    t_true, phi_true = gt["t"], gt["phi"]
    sr, wav = wavfile.read(os.path.join(OUT, "test_viola.wav"))
    audio = wav.astype(np.float32) / 32768.0

    sense = Chroma(sr)
    hop_s = sense.hop_seconds()
    v1 = Follower(score, hop_s)
    v2 = FollowerV2(score, hop_s)

    rows = []
    for i, tc, c, flux in sense.frames_onset(audio):
        b1 = v1.step(c)
        t0 = time.perf_counter()
        b2 = v2.step(c, flux)
        proc_ms = (time.perf_counter() - t0) * 1000.0
        rows.append((tc, b1.position, b1.tempo, b2.position, b2.tempo, flux, proc_ms))

    a = np.array(rows)
    tc, p1, tmp1, p2, tmp2, flux, proc_ms = a.T

    e1, tbeat, ttempo, m1, p95_1, mx1 = metrics(tc, p1, t_true, phi_true)
    e2, _, _, m2, p95_2, mx2 = metrics(tc, p2, t_true, phi_true)
    jit1 = np.std(np.diff(tmp1[tc > 0.5]))
    jit2 = np.std(np.diff(tmp2[tc > 0.5]))
    pmed, pp95 = np.median(proc_ms), np.percentile(proc_ms, 95)
    hop_ms = hop_s * 1000.0

    fig, ax = plt.subplots(4, 1, figsize=(11, 11))
    ax[0].plot(tc, tbeat, label="true phi", color="#d81b60", lw=2)
    ax[0].plot(tc, p1, label="v1", color="#90a4ae", lw=1)
    ax[0].plot(tc, p2, label="v2 (onset+Kalman)", color="#1565c0", lw=1.4)
    ax[0].set_ylabel("beat"); ax[0].legend(loc="upper left")
    ax[0].set_title("Position: true vs v1 vs v2")

    ax[1].plot(tc, ttempo, label="true tempo", color="#d81b60", lw=2)
    ax[1].plot(tc, tmp1, label=f"v1 (jitter {jit1:.1f})", color="#90a4ae", lw=1)
    ax[1].plot(tc, tmp2, label=f"v2 (jitter {jit2:.1f})", color="#1565c0", lw=1.4)
    ax[1].set_ylabel("BPM"); ax[1].legend(loc="upper left"); ax[1].set_ylim(20, 240)
    ax[1].set_title("Tempo: v1 sawtooth vs v2 Kalman")

    ax[2].axhline(0, color="gray", lw=0.8)
    ax[2].plot(tc, e1, label=f"v1  median {m1:.0f}ms", color="#90a4ae", lw=1)
    ax[2].plot(tc, e2, label=f"v2  median {m2:.0f}ms", color="#6a1b9a", lw=1.2)
    ax[2].set_ylabel("alignment error (ms)"); ax[2].legend(loc="upper left")
    ax[2].set_title(f"Alignment error  v1 {m1:.0f}ms -> v2 {m2:.0f}ms (median)")

    fl = flux / (flux.max() + 1e-9)
    ax[3].plot(tc, fl, color="#ef6c00", lw=0.9)
    ax[3].set_ylabel("onset flux (norm)"); ax[3].set_xlabel("real time (s)")
    ax[3].set_title("Spectral-flux onset strength (the timing anchor v2 uses)")

    fig.tight_layout()
    out_png = os.path.join(OUT, "step3_follow_v2.png")
    fig.savefig(out_png, dpi=110)

    print(f"frames={len(a)}  hop={hop_ms:.1f}ms")
    print(f"{'':6} {'median':>8} {'p95':>8} {'max':>8} {'tempo-jitter':>13}")
    print(f"{'v1':6} {m1:8.1f} {p95_1:8.1f} {mx1:8.1f} {jit1:13.2f}")
    print(f"{'v2':6} {m2:8.1f} {p95_2:8.1f} {mx2:8.1f} {jit2:13.2f}")
    print(f"v2 per-frame compute (ms): median={pmed:.2f}  p95={pp95:.2f}  "
          f"headroom={hop_ms / pmed:.0f}x")
    print("plot :", out_png)


if __name__ == "__main__":
    main()
