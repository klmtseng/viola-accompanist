"""第六刀:out-of-sample 跟譜評估(validity audit 後的可信數字)。

解掉 N4(in-sample 旋律設計)、F4(n=1)、F1/N2(循環觀測):
  - N 段**隨機**旋律,含八度跳/重複音高,**不刻意避開** gate 弱點(非 in-sample 設計)。
  - 每段**各自不同**的隨機速度曲線(非調參用的那條 90/25/8+rit)。
  - 走**真實音訊路徑**:synth → STFT chroma(`sense.py`),非餵模板 → 非循環。
  - follower 參數**全程固定預設**(這些旋律/速度沒參與調參)→ 對參數而言是 OOS。

**仍未解 F5**:全是合成音訊;真實中提琴音色/雙音/殘響/弓噪未測 → 需真錄音。

跑法:  python3 step6_oos_eval.py      產物: out/step6_oos.png + 終端分布
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from follower.score import Note, Score
from follower.synth import render
from follower.sense import Chroma
from follower.believe import Follower

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")
N = 16
SEED = 12345


def random_melody(rng):
    """隨機 walk 旋律(含八度與重複音高,刻意不避開歧義)。"""
    n_notes = int(rng.integers(14, 22))
    midi = int(rng.integers(50, 72))
    steps = [-12, -7, -5, -4, -3, -2, -1, 1, 2, 3, 4, 5, 7, 12]  # 含八度跳
    notes, b = [], 0.0
    for _ in range(n_notes):
        dur = float(rng.choice([0.5, 1.0, 1.0, 1.0, 1.5, 2.0]))
        notes.append(Note(b, dur, midi))
        b += dur
        midi = int(np.clip(midi + rng.choice(steps), 48, 88))
    return Score(notes)


def random_tempo_fn(rng):
    """與調參用曲線不同的隨機速度曲線(wobble / 線性 accel-rit / 分段 random walk)。"""
    base = float(rng.uniform(70, 110))
    kind = int(rng.integers(0, 3))
    if kind == 0:
        amp, period, ph = rng.uniform(8, 28), rng.uniform(3, 11), rng.uniform(0, 6.28)
        return lambda x: base + amp * np.sin(2 * np.pi * np.asarray(x, float) / period + ph)
    if kind == 1:
        slope = rng.uniform(-3, 3)
        return lambda x: np.clip(base + slope * np.asarray(x, float), 40, 160)
    cb = np.linspace(0, 44, 10)
    ct = np.clip(base + np.cumsum(rng.uniform(-12, 12, 10)), 45, 150)
    return lambda x: np.interp(np.asarray(x, float), cb, ct)


def eval_one(rng):
    score = random_melody(rng)
    tfn = random_tempo_fn(rng)
    audio, sr, t_true, phi_true = render(score, sr=22050, seed=int(rng.integers(1_000_000)), tempo_fn=tfn)
    sense = Chroma(sr)
    foll = Follower(score, sense.hop_seconds())  # 參數全預設(OOS)
    errs, last_pos, last_true = [], 0.0, 0.0
    for _, tc, c in sense.frames(audio):
        bel = foll.step(c)
        true_beat = float(np.interp(tc, t_true, phi_true))
        true_tempo = float(tfn(true_beat))
        err_ms = (bel.position - true_beat) * (60.0 / true_tempo) * 1000.0
        if tc > 0.5:
            errs.append(abs(err_ms))
        last_pos, last_true = bel.position, true_beat
    errs = np.array(errs)
    final_gap = abs(last_pos - last_true)            # beats
    return dict(beats=score.total_beats, med=float(np.median(errs)),
                p95=float(np.percentile(errs, 95)), final_gap=final_gap, lost=final_gap > 1.0)


def main():
    rng = np.random.default_rng(SEED)
    rows = [eval_one(rng) for _ in range(N)]
    meds = np.array([r["med"] for r in rows])
    lost = sum(r["lost"] for r in rows)

    print(f"OOS 跟譜評估  N={N} 段隨機旋律×隨機速度(參數固定、真實 chroma、非循環)\n")
    print(f"{'#':>2} {'beats':>5} {'median(ms)':>11} {'p95(ms)':>9} {'final gap(beat)':>15} {'':>5}")
    for i, r in enumerate(rows):
        flag = "LOST" if r["lost"] else ""
        print(f"{i:>2} {r['beats']:>5.0f} {r['med']:>11.0f} {r['p95']:>9.0f} {r['final_gap']:>15.2f} {flag:>5}")
    kept = meds[[not r["lost"] for r in rows]]
    print("\n--- 聚合 ---")
    print(f"全部 median-of-medians = {np.median(meds):.0f}ms   IQR=[{np.percentile(meds,25):.0f}, {np.percentile(meds,75):.0f}]ms   worst={meds.max():.0f}ms")
    print(f"跟丟(final gap>1拍): {lost}/{N}")
    if len(kept):
        print(f"只算沒跟丟的 {len(kept)} 段: median={np.median(kept):.0f}ms")

    fig, ax = plt.subplots(figsize=(9, 4))
    colors = ["#c62828" if r["lost"] else "#1565c0" for r in rows]
    ax.bar(range(N), meds, color=colors)
    ax.axhline(np.median(meds), color="#333", ls="--", label=f"median {np.median(meds):.0f}ms")
    ax.axhline(50, color="#2e7d32", ls=":", label="50ms target")
    ax.set_xlabel("melody # (red = lost track)"); ax.set_ylabel("median align err (ms)")
    ax.set_title(f"OOS score-following: {N} held-out melodies×tempos (params fixed, real chroma)")
    ax.legend()
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, "step6_oos.png"), dpi=110)
    print("plot:", os.path.join(OUT, "step6_oos.png"))


if __name__ == "__main__":
    main()
