"""Sense 層:音訊幀 → chroma 觀測。

第一刀用 numpy/scipy STFT 自刻簡化 chroma(librosa 在停車場,接真實音訊再換)。
用 chroma 而非離散音名,是為了之後對揉音 / 雙音穩健(見 CLAUDE.md 限制)。
"""
import numpy as np

A4 = 440.0


class Chroma:
    def __init__(self, sr, n_fft=2048, hop=512, fmin=55.0, fmax=2000.0):
        self.sr, self.n_fft, self.hop = sr, n_fft, hop
        self.win = np.hanning(n_fft)
        freqs = np.fft.rfftfreq(n_fft, 1.0 / sr)
        with np.errstate(divide="ignore", invalid="ignore"):
            midi = 69 + 12 * np.log2(np.where(freqs > 0, freqs, np.nan) / A4)
        self.pc = np.mod(np.nan_to_num(np.round(midi)).astype(int), 12)
        self.valid = (freqs >= fmin) & (freqs <= fmax)

    def hop_seconds(self) -> float:
        return self.hop / self.sr

    def frames(self, audio):
        """逐幀產生 (frame_index, time_center_s, chroma12)。生成器。"""
        n = self.n_fft
        for i, start in enumerate(range(0, len(audio) - n, self.hop)):
            mag = np.abs(np.fft.rfft(audio[start:start + n] * self.win))
            c = np.zeros(12)
            np.add.at(c, self.pc[self.valid], mag[self.valid])
            s = c.sum()
            if s > 1e-9:
                c /= s
            yield i, (start + n / 2) / self.sr, c

    def frames_onset(self, audio):
        """同 frames(),但多回傳 spectral-flux onset 強度(原始值,未正規化)。

        生成 (frame_index, time_center_s, chroma12, flux)。flux = 正向頻譜變化量,
        拉弓發聲瞬間會出現尖峰,是最強的時間錨。正規化留給 Believe 層(需因果)。
        """
        n = self.n_fft
        prev = None
        for i, start in enumerate(range(0, len(audio) - n, self.hop)):
            mag = np.abs(np.fft.rfft(audio[start:start + n] * self.win))
            c = np.zeros(12)
            np.add.at(c, self.pc[self.valid], mag[self.valid])
            s = c.sum()
            if s > 1e-9:
                c /= s
            if prev is None:
                flux = 0.0
            else:
                d = mag - prev
                flux = float(np.sum(d[d > 0]))
            prev = mag
            yield i, (start + n / 2) / self.sr, c, flux
