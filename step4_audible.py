"""垂直切片:讓它出聲。

用 v1 follower 的伴奏時鐘(Act 層)驅動 numpy 合成鋼琴伴奏,跟中提琴混音。
做兩版對照,用耳朵判斷 110ms 對齊誤差到底礙不礙事:
  - mix_following.wav : 伴奏「會聽」(我們的系統,跟著 follower 的時鐘)
  - mix_fixed.wav     : 伴奏「不聽」(固定 90 BPM 笨 backing track)

跑法:  python3 step4_audible.py
所有合成純 numpy,零安裝。伴奏譜在 ACCOMP(樂譜時間 beats);真實時間由時鐘換算。
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from scipy.io import wavfile

from follower.score import demo_score
from follower.sense import Chroma
from follower.believe import Follower

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")
LATENCY_S = 0.05
MAX_SLEW_BPM = 200.0

# 伴奏譜:(起始 beat, 持續 beat, [和弦 midi...]),全部錨在樂譜時間
ACCOMP = [
    (0, 2, [50, 54, 57]), (2, 2, [50, 54, 57]),     # D
    (4, 2, [55, 59, 62]), (6, 2, [57, 61, 64]),     # G, A
    (8, 2, [50, 54, 57]), (10, 2, [55, 59, 62]),    # D, G
    (12, 2, [57, 61, 64]), (14, 2, [50, 54, 57]),   # A, D
]


def midi_to_freq(m):
    return 440.0 * 2.0 ** ((m - 69) / 12.0)


def piano_note(freq, dur_s, sr, decay=3.5):
    n = int(dur_s * sr)
    if n <= 0:
        return np.zeros(0)
    t = np.arange(n) / sr
    wave = sum(a * np.sin(2 * np.pi * freq * (k + 1) * t)
               for k, a in enumerate((1.0, 0.45, 0.22, 0.11)))
    return wave * np.exp(-decay * t)


def render_accomp(beat_to_time, total_samples, sr):
    """把 ACCOMP 依 beat→time 對應表渲染成音訊。"""
    buf = np.zeros(total_samples + sr)
    for bs, bd, chord in ACCOMP:
        t0 = float(beat_to_time(bs))
        t1 = float(beat_to_time(bs + bd))
        i0 = int(t0 * sr)
        for m in chord:
            note = piano_note(midi_to_freq(m), max(t1 - t0, 0.05), sr) / len(chord)
            buf[i0:i0 + len(note)] += note
    return buf[:total_samples]


def run_follower(audio, sr):
    """跑 v1 follower,回傳 Act 伴奏時鐘軌跡 (frame_times, accomp_beats)。"""
    sense = Chroma(sr)
    hop_s = sense.hop_seconds()
    foll = Follower(demo_score(), hop_s)
    accomp = 0.0
    max_step = MAX_SLEW_BPM / 60.0 * hop_s
    ts, clk = [], []
    for i, tc, c in sense.frames(audio):
        b = foll.step(c)
        pred = b.position + b.tempo / 60.0 * LATENCY_S    # Decide:預測補延遲
        accomp += np.clip(pred - accomp, -max_step, max_step)
        ts.append(tc); clk.append(accomp)
    return np.array(ts), np.maximum.accumulate(np.array(clk))


def main():
    sr, wav = wavfile.read(os.path.join(OUT, "test_viola.wav"))
    solo = wav.astype(np.float32) / 32768.0
    N = len(solo)

    # 1) 會聽:伴奏跟 follower 的時鐘 -> beat→time = 反查時鐘軌跡
    ts, clk = run_follower(solo, sr)
    b2t_follow = lambda b: np.interp(b, clk, ts)

    # 2) 不聽:固定 90 BPM(每 beat 60/90 秒)
    b2t_fixed = lambda b: np.asarray(b) * (60.0 / 90.0)

    acc_follow = render_accomp(b2t_follow, N, sr)
    acc_fixed = render_accomp(b2t_fixed, N, sr)

    def mix(acc):
        m = 0.7 * solo + 0.6 * acc[:N]
        return (m / (np.max(np.abs(m)) + 1e-9) * 0.95 * 32767).astype(np.int16)

    wavfile.write(os.path.join(OUT, "mix_following.wav"), sr, mix(acc_follow))
    wavfile.write(os.path.join(OUT, "mix_fixed.wav"), sr, mix(acc_fixed))

    # 對照圖:兩種伴奏時鐘 vs 真值
    gt = np.load(os.path.join(OUT, "ground_truth.npz"))
    t_true, phi_true = gt["t"], gt["phi"]
    fig, ax = plt.subplots(figsize=(11, 4))
    ax.plot(t_true, phi_true, label="soloist (true)", color="#d81b60", lw=2)
    ax.plot(ts, clk, label="following accompaniment clock", color="#1565c0", lw=1.4)
    ax.plot(t_true, phi_true * 0 + np.interp(t_true, [0, t_true[-1]],
            [0, 16]), label="fixed-tempo accompaniment", color="#2e7d32", ls="--", lw=1.2)
    ax.set_xlabel("real time (s)"); ax.set_ylabel("score position (beat)")
    ax.legend(loc="upper left"); ax.set_title("Following vs fixed-tempo accompaniment")
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, "step4_clocks.png"), dpi=110)

    print("mix_following:", os.path.join(OUT, "mix_following.wav"))
    print("mix_fixed    :", os.path.join(OUT, "mix_fixed.wav"))
    print("clocks plot  :", os.path.join(OUT, "step4_clocks.png"))
    print(f"duration={N/sr:.2f}s")


if __name__ == "__main__":
    main()
