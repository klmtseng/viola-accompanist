"""把 Score + tempo 曲線「演奏」成音訊,並輸出真值時間映射 φ。

這一層才引入「真實時間」:tempo(beat) 決定每拍多長,
積分得到 beat→time;反過來內插就是真值 φ:time→樂譜位置(beat)。
之後 Believe 層估出來的 φ̂,就是拿這裡的 φ 當真值去算對齊誤差。
"""
import numpy as np
from .score import Score


def tempo_curve(beats, base_bpm=90.0, wobble_bpm=25.0, period_beats=8.0, total_beats=16.0):
    """忽快忽慢的 tempo(BPM),beat 的函數;結尾 3 拍漸慢 (ritardando) 到 60%。

    total_beats 必須傳「整曲長度」。早期版本用 beats.max() 推斷 total,
    導致純量/子陣列呼叫(如指標換算 step2:56)誤觸發 ritardando、tempo 被乘 0.6
    (validity audit N1)。改為顯式參數,預設 = demo_score 長度 16。
    """
    beats = np.asarray(beats, dtype=float)
    bpm = base_bpm + wobble_bpm * np.sin(2 * np.pi * beats / period_beats)
    rit = np.clip((beats - (total_beats - 3.0)) / 3.0, 0.0, 1.0)
    return bpm * (1.0 - 0.4 * rit)


def build_time_map(score: Score, n: int = 4000, tempo_fn=None):
    """數值積分 beat→time。回傳 (beats, times)。

    seconds_per_beat = 60 / tempo(beat);time(b) = ∫ 60/tempo dβ。
    tempo_fn:可選的自訂速度曲線 callable(beat→BPM);None 用內建 tempo_curve。
    (OOS 評估用自訂曲線,確保速度不是 in-sample 調過的那條。)
    """
    beats = np.linspace(0.0, score.total_beats, n)
    bpm = tempo_fn(beats) if tempo_fn is not None else tempo_curve(beats, total_beats=score.total_beats)
    spb = 60.0 / np.asarray(bpm, dtype=float)   # 每拍秒數
    dt = np.gradient(beats) * spb              # 每小段耗時
    times = np.cumsum(dt)
    times -= times[0]
    return beats, times


def true_phi(score: Score, sr: int, time_map=None):
    """真值 φ:對每個音訊取樣時刻,給出當下樂譜位置(beat)。回傳 (t, phi)。"""
    beats, times = time_map if time_map is not None else build_time_map(score)
    duration = float(times[-1])
    t = np.arange(int(duration * sr)) / sr
    phi = np.interp(t, times, beats)           # time → beat
    return t, phi


def render(score: Score, sr: int = 22050, vibrato_hz: float = 5.5,
           vibrato_semitones: float = 0.3, noise: float = 0.005, seed: int = 0,
           tempo_fn=None):
    """合成 viola 風音訊(泛音 + 揉音 + 包絡 + 底噪)。回傳 (audio, sr, t, phi)。"""
    rng = np.random.default_rng(seed)
    beats, times = build_time_map(score, tempo_fn=tempo_fn)
    b2t = lambda b: float(np.interp(b, beats, times))
    duration = float(times[-1])
    audio = np.zeros(int(duration * sr) + sr)          # +1s 尾巴緩衝

    harmonics = [1.0, 0.5, 0.33, 0.22, 0.15]           # 弦樂泛音衰減
    for note in score.notes:
        i0, i1 = int(b2t(note.start_beat) * sr), int(b2t(note.end_beat) * sr)
        n = i1 - i0
        if n <= 0:
            continue
        tloc = np.arange(n) / sr
        vib = vibrato_semitones * np.sin(2 * np.pi * vibrato_hz * tloc)   # 揉音
        f = note.freq * 2.0 ** (vib / 12.0)
        phase = 2 * np.pi * np.cumsum(f) / sr
        wave = sum(a * np.sin(k * phase) for k, a in enumerate(harmonics, 1))
        env = np.ones(n)                                # 簡單 attack/release 包絡
        atk, rel = min(int(0.02 * sr), n // 4), min(int(0.05 * sr), n // 4)
        if atk > 0:
            env[:atk] = np.linspace(0, 1, atk)
        if rel > 0:
            env[-rel:] = np.linspace(1, 0, rel)
        audio[i0:i1] += wave * env

    audio += noise * rng.standard_normal(audio.shape)   # 逼近真實收音
    audio /= np.max(np.abs(audio)) + 1e-9
    t, phi = true_phi(score, sr, (beats, times))
    return audio[: len(t)].astype(np.float32), sr, t, phi
