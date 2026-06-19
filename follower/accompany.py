"""Act 層發聲:把伴奏譜(樂譜時間 beats)依時鐘映射渲染成音訊。

伴奏事件全錨在樂譜時間;真實時間由 beat_to_time(φ 或伴奏時鐘的反查)決定。
鋼琴音色是 numpy 隨手刻的(音色在停車場,先別分心)。
"""
import numpy as np

# (起始 beat, 持續 beat, [和弦 midi...])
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


def render_accomp(beat_to_time, total_samples, sr, accomp=ACCOMP):
    """把伴奏譜依 beat→time 渲染成音訊緩衝。"""
    buf = np.zeros(total_samples + sr)
    for bs, bd, chord in accomp:
        t0, t1 = float(beat_to_time(bs)), float(beat_to_time(bs + bd))
        i0 = int(t0 * sr)
        for m in chord:
            note = piano_note(midi_to_freq(m), max(t1 - t0, 0.05), sr) / len(chord)
            buf[i0:i0 + len(note)] += note
    return buf[:total_samples]
