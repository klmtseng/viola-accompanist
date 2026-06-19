"""第一刀 Step 2:跑通 Sense -> Believe -> Decide -> Act 最小迴圈。

從 out/ 讀回 Step 1 的測資與真值 φ(刻意解耦,順便驗證存檔可用),
逐幀跑跟譜,記錄對齊誤差(ms)與每幀耗時,輸出最終對齊圖。

跑法:  python3 step2_follow.py
產物:  out/step2_follow.png
回答兩個最致命的未知:(1) online 追蹤跟不跟得上;(2) 每幀在預算內跑得完嗎。

注意:Decide / Act 第一版先寫在本檔(假零件),正式化見 PROGRESS 停車場。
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
from follower.believe import Follower

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")
LATENCY_S = 0.05          # 假設的系統往返延遲,Decide 用它預測補償
MAX_SLEW_BPM = 200.0      # Act 虛擬伴奏時鐘的最大速率


def main():
    score = demo_score()
    gt = np.load(os.path.join(OUT, "ground_truth.npz"))
    t_true, phi_true = gt["t"], gt["phi"]
    sr, wav = wavfile.read(os.path.join(OUT, "test_viola.wav"))
    audio = wav.astype(np.float32) / 32768.0

    sense = Chroma(sr)
    hop_s = sense.hop_seconds()
    foll = Follower(score, hop_s)

    accomp = 0.0           # Act:虛擬伴奏時鐘位置 (beat)
    max_step = MAX_SLEW_BPM / 60.0 * hop_s
    rows = []
    for i, tc, c in sense.frames(audio):
        t0 = time.perf_counter()
        b = foll.step(c)                                   # Believe
        pred_pos = b.position + b.tempo / 60.0 * LATENCY_S  # Decide:預測補延遲
        accomp += np.clip(pred_pos - accomp, -max_step, max_step)  # Act:限速跟隨
        dt_proc = time.perf_counter() - t0

        true_beat = float(np.interp(tc, t_true, phi_true))
        true_tempo = float(tempo_curve(true_beat))
        sec_per_beat = 60.0 / true_tempo
        err_ms = (b.position - true_beat) * sec_per_beat * 1000.0
        rows.append((tc, b.position, true_beat, accomp, b.tempo, true_tempo,
                     b.confidence, err_ms, dt_proc * 1000.0))

    a = np.array(rows)
    (tc, pos, tbeat, accomp_a, tempo, ttempo, conf, err_ms, proc_ms) = a.T

    # --- 指標(跳過開頭 0.5s 暖機)---
    warm = tc > 0.5
    abs_err = np.abs(err_ms[warm])
    hop_ms = hop_s * 1000.0
    jitter = np.std(np.diff(tempo[warm]))
    med, p95, mx = np.median(abs_err), np.percentile(abs_err, 95), abs_err.max()
    pmed, pp95, pmax = np.median(proc_ms), np.percentile(proc_ms, 95), proc_ms.max()
    rt_factor = hop_ms / pmed

    # --- 四聯圖 ---
    fig, ax = plt.subplots(4, 1, figsize=(11, 11))
    ax[0].plot(tc, tbeat, label="true phi", color="#d81b60", lw=2)
    ax[0].plot(tc, pos, label="estimated phi_hat", color="#1565c0", lw=1.2)
    ax[0].plot(tc, accomp_a, label="accompaniment clock", color="#2e7d32", lw=1, ls="--")
    ax[0].set_ylabel("beat"); ax[0].legend(loc="upper left")
    ax[0].set_title("Score following: true vs estimated position (+ accompaniment clock)")

    ax[1].plot(tc, ttempo, label="true tempo", color="#d81b60", lw=2)
    ax[1].plot(tc, tempo, label="estimated tempo", color="#1565c0", lw=1.2)
    ax[1].set_ylabel("BPM"); ax[1].legend(loc="upper left")
    ax[1].set_title("Tempo estimate vs truth")

    ax[2].axhline(0, color="gray", lw=0.8)
    ax[2].plot(tc, err_ms, color="#6a1b9a", lw=1)
    ax[2].fill_between(tc, err_ms, alpha=0.2, color="#6a1b9a")
    ax[2].set_ylabel("alignment error (ms)")
    ax[2].set_title(f"Alignment error  |  median={med:.0f}ms  p95={p95:.0f}ms  max={mx:.0f}ms")

    ax[3].axhline(hop_ms, color="#c62828", ls="--", label=f"frame budget = {hop_ms:.1f} ms")
    ax[3].plot(tc, proc_ms, color="#ef6c00", lw=1, label="per-frame compute")
    ax[3].set_ylim(0, max(hop_ms * 1.3, pmax * 1.2))
    ax[3].set_ylabel("ms"); ax[3].set_xlabel("real time (s)"); ax[3].legend(loc="upper left")
    ax[3].set_title(f"Per-frame compute vs budget  |  {rt_factor:.0f}x real-time headroom")

    fig.tight_layout()
    out_png = os.path.join(OUT, "step2_follow.png")
    fig.savefig(out_png, dpi=110)

    print(f"frames={len(a)}  hop={hop_ms:.1f}ms")
    print(f"alignment error (ms):  median={med:.1f}  p95={p95:.1f}  max={mx:.1f}")
    print(f"tempo jitter (std d-tempo/frame): {jitter:.2f} BPM")
    print(f"per-frame compute (ms): median={pmed:.2f}  p95={pp95:.2f}  max={pmax:.2f}")
    print(f"real-time headroom: {rt_factor:.0f}x  (budget {hop_ms:.1f}ms / median {pmed:.2f}ms)")
    print("plot :", out_png)


if __name__ == "__main__":
    main()
