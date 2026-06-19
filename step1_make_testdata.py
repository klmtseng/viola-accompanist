"""第一刀 Step 1:生成合成中提琴測資 + 真值 φ,畫圖確認長對。

跑法:  python3 step1_make_testdata.py
產物:  out/test_viola.wav, out/ground_truth.npz, out/step1_testdata.png
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from scipy import signal
from scipy.io import wavfile

from follower.score import demo_score
from follower.synth import render, build_time_map, tempo_curve

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")
os.makedirs(OUT, exist_ok=True)


def main():
    sr = 22050
    score = demo_score()
    audio, sr, t, phi = render(score, sr=sr)
    beats, times = build_time_map(score)
    bpm = tempo_curve(beats)

    wavfile.write(os.path.join(OUT, "test_viola.wav"), sr,
                  (audio * 32767).astype(np.int16))
    np.savez(os.path.join(OUT, "ground_truth.npz"), t=t, phi=phi, sr=sr,
             note_starts=np.array([n.start_beat for n in score.notes]),
             note_midis=np.array([n.midi for n in score.notes]))

    fig, axes = plt.subplots(3, 1, figsize=(11, 9))

    axes[0].plot(beats, bpm, color="#0288d1")
    axes[0].set_title("Performance tempo (wobbling + final ritardando) — ground truth")
    axes[0].set_xlabel("score position (beat)"); axes[0].set_ylabel("BPM")
    axes[0].grid(alpha=0.3)

    axes[1].plot(t, phi, color="#d81b60")
    for n in score.notes:
        axes[1].axvline(np.interp(n.start_beat, beats, times), color="gray", alpha=0.15)
    axes[1].set_title("Ground-truth phi:  real time -> score position (beat)")
    axes[1].set_xlabel("real time (s)"); axes[1].set_ylabel("beat")
    axes[1].grid(alpha=0.3)

    f, tt, Sxx = signal.spectrogram(audio, sr, nperseg=2048, noverlap=1536)
    axes[2].pcolormesh(tt, f, 10 * np.log10(Sxx + 1e-10), shading="gouraud", cmap="magma")
    for n in score.notes:
        t0 = np.interp(n.start_beat, beats, times)
        t1 = np.interp(n.end_beat, beats, times)
        axes[2].hlines(n.freq, t0, t1, color="cyan", lw=1.5)
    axes[2].set_ylim(0, 1500)
    axes[2].set_title("Spectrogram + note fundamentals (cyan) — notes land at right time/freq")
    axes[2].set_xlabel("real time (s)"); axes[2].set_ylabel("Hz")

    fig.tight_layout()
    out_png = os.path.join(OUT, "step1_testdata.png")
    fig.savefig(out_png, dpi=110)

    print("audio:", os.path.join(OUT, "test_viola.wav"))
    print("truth:", os.path.join(OUT, "ground_truth.npz"))
    print("plot :", out_png)
    print(f"duration={t[-1]:.2f}s  notes={len(score.notes)}  "
          f"beats={score.total_beats:.0f}  bpm=[{bpm.min():.0f},{bpm.max():.0f}]")


if __name__ == "__main__":
    main()
