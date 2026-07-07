"""第七刀:M8 OLTW vs v1,在 step6 的同一把 OOS 尺上並排比。

用與 step6 完全相同的 seed/旋律/速度/音訊(同 rng 呼叫順序),兩個 follower 跑同一段音訊。
誠實規則:OLTW 參數是第一原理選的,**沒在這些旋律上調**。

跑法:  python3 step7_oos_compare.py    產物: out/step7_oos_compare.png
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from follower.synth import render
from follower.sense import Chroma
from follower.believe import Follower, FollowerOLTW
from step6_oos_eval import random_melody, random_tempo_fn, N, SEED


def run_follower(make_foll, score, hop_s, frames, tfn, t_true, phi_true):
    foll = make_foll(score, hop_s)
    errs, last_pos, last_true = [], 0.0, 0.0
    for tc, c in frames:
        bel = foll.step(c)
        true_beat = float(np.interp(tc, t_true, phi_true))
        err_ms = (bel.position - true_beat) * (60.0 / float(tfn(true_beat))) * 1000.0
        if tc > 0.5:
            errs.append(abs(err_ms))
        last_pos, last_true = bel.position, true_beat
    errs = np.array(errs)
    gap = abs(last_pos - last_true)
    return float(np.median(errs)), float(np.percentile(errs, 95)), gap, gap > 1.0


def main():
    rng = np.random.default_rng(SEED)
    v1, oltw = [], []
    for _ in range(N):
        # 與 step6 相同的呼叫順序 -> 相同旋律/速度/音訊
        score = random_melody(rng)
        tfn = random_tempo_fn(rng)
        audio, sr, t_true, phi_true = render(score, sr=22050, seed=int(rng.integers(1_000_000)), tempo_fn=tfn)
        sense = Chroma(sr)
        frames = [(tc, c) for _, tc, c in sense.frames(audio)]  # 兩個 follower 吃同一批幀
        v1.append(run_follower(Follower, score, sense.hop_seconds(), frames, tfn, t_true, phi_true))
        oltw.append(run_follower(FollowerOLTW, score, sense.hop_seconds(), frames, tfn, t_true, phi_true))

    def agg(rows):
        meds = np.array([r[0] for r in rows])
        lost = sum(r[3] for r in rows)
        return meds, lost

    m1, l1 = agg(v1)
    m2, l2 = agg(oltw)

    print(f"OOS A/B  N={N}  (同旋律/速度/音訊;OLTW 參數未在此調)\n")
    print(f"{'#':>2} {'v1 med':>8} {'v1 gap':>7} {'OLTW med':>9} {'OLTW gap':>9}")
    for i in range(N):
        f1 = "L" if v1[i][3] else " "
        f2 = "L" if oltw[i][3] else " "
        print(f"{i:>2} {m1[i]:>7.0f}{f1} {v1[i][2]:>6.2f} {m2[i]:>8.0f}{f2} {oltw[i][2]:>8.2f}")
    print("\n--- 聚合 ---")
    print(f"{'':12}{'v1':>10}{'OLTW(M8)':>12}")
    print(f"{'median(ms)':12}{np.median(m1):>10.0f}{np.median(m2):>12.0f}")
    print(f"{'IQR25(ms)':12}{np.percentile(m1,25):>10.0f}{np.percentile(m2,25):>12.0f}")
    print(f"{'IQR75(ms)':12}{np.percentile(m1,75):>10.0f}{np.percentile(m2,75):>12.0f}")
    print(f"{'worst(ms)':12}{m1.max():>10.0f}{m2.max():>12.0f}")
    print(f"{'lost/N':12}{l1:>10}/{N}{l2:>9}/{N}")

    x = np.arange(N)
    fig, ax = plt.subplots(figsize=(11, 4))
    ax.bar(x - 0.2, m1, 0.4, label=f"v1 (med {np.median(m1):.0f}, lost {l1})", color="#90a4ae")
    ax.bar(x + 0.2, m2, 0.4, label=f"OLTW/M8 (med {np.median(m2):.0f}, lost {l2})", color="#1565c0")
    ax.axhline(50, color="#2e7d32", ls=":", label="50ms target")
    ax.set_xlabel("melody #"); ax.set_ylabel("median align err (ms)")
    ax.set_title("OOS A/B: v1 vs M8 online-DTW (held-out melodies, params not tuned here)")
    ax.legend()
    fig.tight_layout()
    fig.savefig(os.path.join(os.path.dirname(os.path.abspath(__file__)), "out", "step7_oos_compare.png"), dpi=110)
    print("plot saved")


if __name__ == "__main__":
    main()
