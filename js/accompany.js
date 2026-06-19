// Act 層發聲:用 Web Audio 即時奏出伴奏和弦。移植自 follower/accompany.py。

import { midiToFreq } from './score.js';

// 在 when 時刻奏一個和弦(每個音一個 oscillator + ADSR gain)
export function playChord(ctx, dest, midis, when = ctx.currentTime, dur = 1.6) {
  const peak = 0.18 / midis.length;
  for (const m of midis) {
    const osc = ctx.createOscillator();
    const g = ctx.createGain();
    osc.type = 'triangle';
    osc.frequency.value = midiToFreq(m);
    g.gain.setValueAtTime(0.0001, when);
    g.gain.linearRampToValueAtTime(peak, when + 0.012);
    g.gain.exponentialRampToValueAtTime(0.0001, when + dur);
    osc.connect(g).connect(dest);
    osc.start(when);
    osc.stop(when + dur + 0.05);
  }
}
