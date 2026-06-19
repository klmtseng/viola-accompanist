// Believe 層:v1 線上 forward 濾波(估 φ̂=位置,速度 + 信心)。移植自 follower/believe.py 的 Follower。
// 每幀:預測(依 tempo 推進信念)→ chroma 似然更新 → 期望位置 + 平滑 tempo。

import { TOTAL_BEATS, chromaTemplate } from './score.js';

function gaussianKernel(sigmaCells) {
  const r = Math.max(1, Math.ceil(sigmaCells * 3));
  const k = new Float32Array(2 * r + 1);
  let s = 0;
  for (let i = -r; i <= r; i++) {
    const v = Math.exp(-0.5 * (i / sigmaCells) ** 2);
    k[i + r] = v;
    s += v;
  }
  for (let i = 0; i < k.length; i++) k[i] /= s;
  return { k, r };
}

export class Follower {
  constructor(dp = 0.05, initTempo = 90, beta = 6, predictSigmaBeats = 0.1) {
    this.dp = dp;
    this.beta = beta;
    this.n = Math.floor(TOTAL_BEATS / dp) + 1;
    this.grid = new Float32Array(this.n);
    this.tpl = [];
    for (let i = 0; i < this.n; i++) {
      this.grid[i] = i * dp;
      const t = chromaTemplate(this.grid[i]);
      let nrm = 0;
      for (let k = 0; k < 12; k++) nrm += t[k] * t[k];
      nrm = Math.sqrt(nrm) + 1e-9;
      const tn = new Float32Array(12);
      for (let k = 0; k < 12; k++) tn[k] = t[k] / nrm;
      this.tpl.push(tn);
    }
    this.belief = new Float32Array(this.n);
    this.belief[0] = 1;
    this.tempo = initTempo;
    this.tempoSmooth = initTempo;
    this.lastPos = 0;
    const g = gaussianKernel(predictSigmaBeats / dp);
    this.kernel = g.k;
    this.kr = g.r;
  }

  // step(chroma, dt秒) -> { position, tempo, confidence }
  step(chroma, dt) {
    const n = this.n;
    // 預測:依 tempo 把信念往前推(線性內插平移)
    const shift = (this.tempo / 60) * dt / this.dp;
    const pred = new Float32Array(n);
    for (let i = 0; i < n; i++) {
      const src = i - shift;
      const i0 = Math.floor(src);
      const fr = src - i0;
      let v = 0;
      if (i0 >= 0 && i0 < n) v += this.belief[i0] * (1 - fr);
      if (i0 + 1 >= 0 && i0 + 1 < n) v += this.belief[i0 + 1] * fr;
      pred[i] = v;
    }
    // 高斯擴散
    const sm = new Float32Array(n);
    for (let i = 0; i < n; i++) {
      let acc = 0;
      for (let j = -this.kr; j <= this.kr; j++) {
        let idx = i + j;
        if (idx < 0) idx = 0;
        else if (idx >= n) idx = n - 1;
        acc += pred[idx] * this.kernel[j + this.kr];
      }
      sm[i] = acc;
    }
    // chroma 似然(cosine 相似度)
    let cnorm = 0;
    for (let k = 0; k < 12; k++) cnorm += chroma[k] * chroma[k];
    cnorm = Math.sqrt(cnorm) + 1e-9;
    const cn = new Float32Array(12);
    for (let k = 0; k < 12; k++) cn[k] = chroma[k] / cnorm;

    const post = new Float32Array(n);
    let s = 0;
    for (let i = 0; i < n; i++) {
      let sim = 0;
      const t = this.tpl[i];
      for (let k = 0; k < 12; k++) sim += t[k] * cn[k];
      const v = sm[i] * Math.exp(this.beta * sim);
      post[i] = v;
      s += v;
    }
    if (s < 1e-12) {
      s = 0;
      for (let i = 0; i < n; i++) { post[i] = sm[i]; s += sm[i]; }
      s += 1e-12;
    }
    let pos = 0, peak = 0;
    for (let i = 0; i < n; i++) {
      post[i] /= s;
      pos += this.grid[i] * post[i];
      if (post[i] > peak) peak = post[i];
    }
    this.belief = post;

    // tempo:位置導數,平滑(速度狀態)
    let inst = ((pos - this.lastPos) / dt) * 60;
    if (inst < 0) inst = 0;
    else if (inst > 220) inst = 220;
    this.tempoSmooth = 0.88 * this.tempoSmooth + 0.12 * inst;
    this.tempo = this.tempoSmooth;
    this.lastPos = pos;
    return { position: pos, tempo: this.tempo, confidence: peak };
  }
}
