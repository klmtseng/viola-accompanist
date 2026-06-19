// 樂譜 + 伴奏譜(樂譜時間 beats 為唯一座標)。移植自 follower/score.py + accompany.py。

// 非退化測試旋律:9 個不同 pitch class、相鄰皆異、上行到頂再下行。
export const NOTES = [50, 52, 54, 55, 57, 59, 61, 62, 64, 66, 67, 65, 63, 61, 59, 57]
  .map((midi, i) => ({ startBeat: i, durBeats: 1, midi }));

export const TOTAL_BEATS = NOTES.length; // 16

// 伴奏譜:每 2 拍一個和弦,錨在樂譜時間
export const ACCOMP = [
  { beat: 0, dur: 2, chord: [50, 54, 57] }, { beat: 2, dur: 2, chord: [50, 54, 57] },
  { beat: 4, dur: 2, chord: [55, 59, 62] }, { beat: 6, dur: 2, chord: [57, 61, 64] },
  { beat: 8, dur: 2, chord: [50, 54, 57] }, { beat: 10, dur: 2, chord: [55, 59, 62] },
  { beat: 12, dur: 2, chord: [57, 61, 64] }, { beat: 14, dur: 2, chord: [50, 54, 57] },
];

export function midiToFreq(m) {
  return 440 * Math.pow(2, (m - 69) / 12);
}

export function pitchAtBeat(b) {
  for (const n of NOTES) {
    if (n.startBeat <= b && b < n.startBeat + n.durBeats) return n.midi;
  }
  return null;
}

// 12 維 chroma 模板(單音 one-hot)
export function chromaTemplate(b) {
  const v = new Float32Array(12);
  const m = pitchAtBeat(b);
  if (m != null) v[((m % 12) + 12) % 12] = 1;
  return v;
}

// demo 中提琴的 tempo 曲線(BPM):忽快忽慢 + 結尾漸慢。移植自 synth.tempo_curve。
export function tempoCurve(beat) {
  const base = 90, wob = 25, period = 8;
  const bpm = base + wob * Math.sin((2 * Math.PI * beat) / period);
  const rit = Math.min(Math.max((beat - (TOTAL_BEATS - 3)) / 3, 0), 1);
  return bpm * (1 - 0.4 * rit);
}
