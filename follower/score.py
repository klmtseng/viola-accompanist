"""樂譜表示 + chroma 模板。

Score 只用「樂譜時間」(beats) 當座標,完全不碰真實時間。
真實時間怎麼對應,由 synth 的 tempo 曲線決定(那是「演奏」,不是「樂譜」)。
這正是核心抽象:樂譜時間是唯一座標系,φ 才把它接到真實時間。
"""
from dataclasses import dataclass
import numpy as np


@dataclass
class Note:
    start_beat: float
    dur_beats: float
    midi: int

    @property
    def end_beat(self) -> float:
        return self.start_beat + self.dur_beats

    @property
    def freq(self) -> float:
        return 440.0 * 2.0 ** ((self.midi - 69) / 12.0)


class Score:
    def __init__(self, notes):
        self.notes = sorted(notes, key=lambda n: n.start_beat)

    @property
    def total_beats(self) -> float:
        return max(n.end_beat for n in self.notes)

    def pitch_at_beat(self, beat):
        """該拍正在響的 midi pitch(單音假設)。無音回 None。"""
        for n in self.notes:
            if n.start_beat <= beat < n.end_beat:
                return n.midi
        return None

    def chroma_template_at_beat(self, beat) -> np.ndarray:
        """該拍的 12 維 chroma 模板,供 Believe 層比對(用 chroma 而非離散音名)。"""
        v = np.zeros(12)
        m = self.pitch_at_beat(beat)
        if m is not None:
            v[m % 12] = 1.0
        return v


def demo_score() -> Score:
    """非退化測試旋律:9 個不同 pitch class、相鄰音皆異、上行到頂再下行。

    (舊版 [48,52,55,..] 只有 {0,4,7} 三個 pc 在循環,是 chroma 跟譜的病理最壞情況;
     此版相鄰 pc 全不同,且同 pc 相隔 >5 拍,落在 gate 窗口外。)
    """
    midis = [50, 52, 54, 55, 57, 59, 61, 62, 64, 66, 67, 65, 63, 61, 59, 57]
    notes, b = [], 0.0
    for m in midis:
        notes.append(Note(b, 1.0, m))
        b += 1.0
    return Score(notes)
