// 主控:生命週期狀態機 CALIBRATE→ARM→FOLLOW + UI。

import { ACCOMP, TOTAL_BEATS } from './score.js';
import { Sense } from './sense.js';
import { Follower } from './believe.js';
import { playChord } from './accompany.js';
import { startDemoViola } from './demoviola.js';

const CALIB_S = 0.3;     // 量底噪
const ARM_K = 8.0;       // 起奏門檻 = 底噪 * ARM_K
const LATENCY_S = 0.08;  // Decide:預測補延遲(含輸出延遲)

const els = {};
['state', 'pos', 'tempo', 'conf', 'bar', 'beat', 'hint'].forEach((id) => {
  els[id] = document.getElementById(id);
});
const btnDemo = document.getElementById('btnDemo');
const btnLive = document.getElementById('btnLive');
const btnStop = document.getElementById('btnStop');

let ctx = null;
let running = false;
let raf = 0;
let micStream = null;

function setState(s) {
  els.state.textContent = s;
  els.state.className = 'state ' + s.toLowerCase();
}

function ui(pos, tempo, conf) {
  els.pos.textContent = pos.toFixed(2);
  els.tempo.textContent = tempo.toFixed(0);
  els.conf.textContent = conf.toFixed(2);
  els.beat.textContent = `${Math.floor(pos)} / ${TOTAL_BEATS}`;
  els.bar.style.width = `${Math.min(100, (pos / TOTAL_BEATS) * 100)}%`;
}

async function start(mode) {
  if (running) stop();
  running = true;
  btnDemo.disabled = btnLive.disabled = true;
  btnStop.disabled = false;
  els.hint.textContent = mode === 'live'
    ? '⚠️ 請戴耳機,避免伴奏聲被麥克風收回去。對著麥克風拉中提琴。'
    : 'demo:瀏覽器內合成中提琴,你應該聽到它 + 跟著進來的鋼琴伴奏。';

  ctx = new (window.AudioContext || window.webkitAudioContext)();
  await ctx.resume();

  const analyser = ctx.createAnalyser();
  analyser.fftSize = 4096;
  analyser.smoothingTimeConstant = 0.2;

  // monitor 節點:demo 中提琴 → analyser(分析)+ 喇叭(可聽)
  const monitor = ctx.createGain();
  monitor.gain.value = 1.0;
  monitor.connect(analyser);

  if (mode === 'demo') {
    monitor.connect(ctx.destination); // demo 中提琴可聽
    startDemoViola(ctx, monitor);
  } else {
    // live:麥克風 → analyser(不接喇叭,避免回授)
    micStream = await navigator.mediaDevices.getUserMedia({
      audio: { echoCancellation: false, noiseSuppression: false, autoGainControl: false },
    });
    ctx.createMediaStreamSource(micStream).connect(analyser);
  }

  const sense = new Sense(analyser, ctx.sampleRate);
  const follower = new Follower();

  let phase = 'CALIBRATE';
  setState(phase);
  const calibFlux = [];
  let noiseFloor = 0;
  let nextChord = 0;
  let lastT = ctx.currentTime;
  const startT = ctx.currentTime;

  function tick() {
    if (!running) return;
    const now = ctx.currentTime;
    const dt = Math.max(now - lastT, 1e-3);
    lastT = now;
    const elapsed = now - startT;
    const { chroma, flux } = sense.frame();

    if (phase === 'CALIBRATE') {
      calibFlux.push(flux);
      if (elapsed >= CALIB_S) {
        noiseFloor = calibFlux.reduce((a, b) => a + b, 0) / calibFlux.length + 1e-9;
        phase = 'ARM';
        setState(phase);
      }
    } else if (phase === 'ARM') {
      if (flux > ARM_K * noiseFloor) {
        phase = 'FOLLOW';
        setState(phase);
      }
    }

    if (phase === 'FOLLOW') {
      const b = follower.step(chroma, dt);
      const predicted = b.position + (b.tempo / 60) * LATENCY_S; // Decide
      // Act:估計位置越過和弦起點就奏它
      while (nextChord < ACCOMP.length && ACCOMP[nextChord].beat <= predicted) {
        playChord(ctx, ctx.destination, ACCOMP[nextChord].chord);
        nextChord++;
      }
      ui(b.position, b.tempo, b.confidence);
      if (b.position >= TOTAL_BEATS - 0.05) {
        els.hint.textContent = '🎵 整曲跟完。按 Stop 或重新開始。';
      }
    }
    raf = requestAnimationFrame(tick);
  }
  raf = requestAnimationFrame(tick);
}

function stop() {
  running = false;
  cancelAnimationFrame(raf);
  if (micStream) { micStream.getTracks().forEach((t) => t.stop()); micStream = null; }
  if (ctx) { ctx.close(); ctx = null; }
  setState('STOPPED');
  btnDemo.disabled = btnLive.disabled = false;
  btnStop.disabled = true;
}

btnDemo.addEventListener('click', () => start('demo'));
btnLive.addEventListener('click', () => start('live'));
btnStop.addEventListener('click', stop);
