"""第五刀:即時 play-along 模擬 + 起奏 cue。

把離線 demo 推進到真正的互動形態:
  載入伴奏譜 → 等中提琴起奏(自動偵測 或 指定時間)→ 邊拉邊伴。
落地宏觀生命週期狀態機 CALIBRATE → ARM → FOLLOW。
仍在錄音上模擬 live(前置靜音讓 cue 有意義);真實麥克風是下一刀。

跑法:
  python3 step5_playalong.py             # auto:自動偵測起奏
  python3 step5_playalong.py --start 1.5 # 指定起奏時間(秒)

產物:  out/mix_playalong.wav, out/step5_playalong.png
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import argparse
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from scipy.io import wavfile

from follower.score import demo_score
from follower.sense import Chroma
from follower.believe import Follower
from follower.accompany import render_accomp

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")
LEAD_IN_S = 1.5          # 前置靜音:中提琴不是 t=0 就進
LATENCY_S = 0.05
MAX_SLEW_BPM = 200.0
CALIB_S = 0.3            # CALIBRATE:量底噪的時間
ARM_K = 8.0             # ARM:觸發門檻 = 底噪 * ARM_K


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", type=float, default=None,
                    help="指定起奏時間(秒);省略則自動偵測")
    args = ap.parse_args()

    sr, wav = wavfile.read(os.path.join(OUT, "test_viola.wav"))
    solo = wav.astype(np.float32) / 32768.0
    lead = int(LEAD_IN_S * sr)
    rng = np.random.default_rng(1)
    padded = np.concatenate([0.003 * rng.standard_normal(lead), solo])   # 前置靜音 + 微噪

    sense = Chroma(sr)
    hop_s = sense.hop_seconds()
    foll = Follower(demo_score(), hop_s)

    accomp = 0.0
    max_step = MAX_SLEW_BPM / 60.0 * hop_s
    state = "CALIBRATE"
    calib_flux, noise_floor = [], 0.0
    cue_time = None
    ts, clk, fluxes = [], [], []

    for i, tc, c, flux in sense.frames_onset(padded):
        fluxes.append((tc, flux))
        if state == "CALIBRATE":
            calib_flux.append(flux)
            if tc >= CALIB_S:
                noise_floor = float(np.mean(calib_flux)) + 1e-9
                state = "ARM"
        elif state == "ARM":
            fire = (tc >= args.start) if args.start is not None \
                else (flux > ARM_K * noise_floor)
            if fire:
                cue_time = tc
                state = "FOLLOW"
        if state == "FOLLOW":
            b = foll.step(c)                                    # Believe
            pred = b.position + b.tempo / 60.0 * LATENCY_S      # Decide
            accomp += np.clip(pred - accomp, -max_step, max_step)  # Act
            ts.append(tc); clk.append(accomp)

    if cue_time is None:
        print("起奏未偵測到(檢查門檻)。"); return
    ts = np.array(ts); clk = np.maximum.accumulate(np.array(clk))

    # 渲染伴奏:beat -> 絕對真實時間(用 follower 時鐘軌跡反查)
    b2t = lambda b: np.interp(b, clk, ts)
    N = len(padded)
    acc = render_accomp(b2t, N, sr)
    mix = 0.7 * padded + 0.6 * acc[:N]
    mix = (mix / (np.max(np.abs(mix)) + 1e-9) * 0.95 * 32767).astype(np.int16)
    wavfile.write(os.path.join(OUT, "mix_playalong.wav"), sr, mix)

    # 圖:flux + cue;以及真值(起奏後平移)vs follower 時鐘
    gt = np.load(os.path.join(OUT, "ground_truth.npz"))
    t_true, phi_true = gt["t"], gt["phi"]
    ft = np.array(fluxes)
    fig, ax = plt.subplots(2, 1, figsize=(11, 6))
    ax[0].plot(ft[:, 0], ft[:, 1] / (ft[:, 1].max() + 1e-9), color="#ef6c00", lw=0.9)
    ax[0].axvline(cue_time, color="#1565c0", ls="--", lw=2, label=f"cue @ {cue_time:.2f}s")
    ax[0].axvspan(0, cue_time, color="gray", alpha=0.12)
    mode = "fixed" if args.start is not None else "auto-detect"
    ax[0].set_title(f"Onset flux + start cue ({mode})  |  CALIBRATE->ARM->FOLLOW")
    ax[0].set_ylabel("onset flux"); ax[0].legend(loc="upper right")

    ax[1].plot(t_true + cue_time, phi_true, label="soloist (true)", color="#d81b60", lw=2)
    ax[1].plot(ts, clk, label="accompaniment clock", color="#1565c0", lw=1.4)
    ax[1].axvline(cue_time, color="#1565c0", ls="--", lw=1)
    ax[1].set_xlabel("real time (s)"); ax[1].set_ylabel("score position (beat)")
    ax[1].legend(loc="upper left"); ax[1].set_title("Play-along: accompaniment tracks soloist after cue")
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, "step5_playalong.png"), dpi=110)

    print(f"mode={mode}  noise_floor={noise_floor:.4f}  cue={cue_time:.2f}s  lead-in={LEAD_IN_S}s")
    print("mix  :", os.path.join(OUT, "mix_playalong.wav"))
    print("plot :", os.path.join(OUT, "step5_playalong.png"))


if __name__ == "__main__":
    main()
