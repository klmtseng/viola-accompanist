// demo 中提琴:瀏覽器內合成一段「忽快忽慢 + 揉音」的中提琴,餵給 follower。
// 讓使用者手邊沒琴、不開麥克風也能驗收整個跟譜迴圈。移植自 follower/synth.py。

import { NOTES, TOTAL_BEATS, midiToFreq, tempoCurve } from './score.js';

// 建 beat->time 對應表(積分 60/tempo),回傳內插函數
function buildBeatToTime() {
  const map = [];
  let t = 0;
  const dB = 0.01;
  for (let b = 0; b <= TOTAL_BEATS + 1e-6; b += dB) {
    map.push({ b, t });
    t += dB * (60 / tempoCurve(b));
  }
  return (beat) => {
    for (let i = 1; i < map.length; i++) {
      if (map[i].b >= beat) {
        const a = map[i - 1], c = map[i];
        const fr = (beat - a.b) / ((c.b - a.b) || 1);
        return a.t + fr * (c.t - a.t);
      }
    }
    return map[map.length - 1].t;
  };
}

// 把合成中提琴連到 dest(通常是會同時送到 analyser 與喇叭的 monitor 節點)。
// 回傳 { duration, stop() }。
export function startDemoViola(ctx, dest, leadInS = 0.6) {
  const b2t = buildBeatToTime();
  const t0 = ctx.currentTime + leadInS; // 前置靜音,讓 ARM 有東西等

  const osc = ctx.createOscillator();
  osc.type = 'sawtooth';
  const g = ctx.createGain();
  g.gain.value = 0.0001;

  // 揉音:LFO 調變 detune(±30 cents ≈ 0.3 半音)
  const lfo = ctx.createOscillator();
  lfo.frequency.value = 5.5;
  const lfoGain = ctx.createGain();
  lfoGain.gain.value = 30;
  lfo.connect(lfoGain).connect(osc.detune);

  osc.connect(g).connect(dest);

  for (const n of NOTES) {
    const ts = t0 + b2t(n.startBeat);
    const te = t0 + b2t(n.startBeat + n.durBeats);
    osc.frequency.setValueAtTime(midiToFreq(n.midi), ts);
    g.gain.setValueAtTime(0.0001, ts);
    g.gain.linearRampToValueAtTime(0.25, ts + 0.02);
    g.gain.setValueAtTime(0.25, Math.max(te - 0.06, ts + 0.03));
    g.gain.linearRampToValueAtTime(0.0001, te);
  }

  const duration = b2t(TOTAL_BEATS);
  osc.start(t0);
  lfo.start(t0);
  osc.stop(t0 + duration + 0.3);
  lfo.stop(t0 + duration + 0.3);

  return {
    duration,
    startTime: t0,
    stop() {
      try { osc.stop(); lfo.stop(); } catch (e) { /* already stopped */ }
    },
  };
}
