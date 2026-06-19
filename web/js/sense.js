// Sense 層:AnalyserNode 頻譜 → chroma + onset flux。移植自 follower/sense.py。

export class Sense {
  constructor(analyser, sampleRate, fmin = 55, fmax = 2000) {
    this.analyser = analyser;
    this.N = analyser.frequencyBinCount; // = fftSize / 2
    this.fftSize = analyser.fftSize;
    this.sr = sampleRate;
    this.db = new Float32Array(this.N);
    this.prevMag = null;
    // 預先算每個 FFT bin 的 pitch class 與有效遮罩
    this.pc = new Int16Array(this.N);
    this.valid = new Uint8Array(this.N);
    for (let i = 0; i < this.N; i++) {
      const f = (i * this.sr) / this.fftSize;
      if (f >= fmin && f <= fmax) {
        this.valid[i] = 1;
        const midi = 69 + 12 * Math.log2(f / 440);
        this.pc[i] = ((Math.round(midi) % 12) + 12) % 12;
      }
    }
  }

  // 取一幀:回傳 { chroma:Float32Array(12), flux:number }
  frame() {
    this.analyser.getFloatFrequencyData(this.db);
    const mag = new Float32Array(this.N);
    for (let i = 0; i < this.N; i++) {
      const d = this.db[i];
      mag[i] = isFinite(d) ? Math.pow(10, d / 20) : 0; // dB -> 線性
    }
    const chroma = new Float32Array(12);
    for (let i = 0; i < this.N; i++) if (this.valid[i]) chroma[this.pc[i]] += mag[i];
    let s = 0;
    for (let k = 0; k < 12; k++) s += chroma[k];
    if (s > 1e-9) for (let k = 0; k < 12; k++) chroma[k] /= s;

    let flux = 0;
    if (this.prevMag) {
      for (let i = 0; i < this.N; i++) {
        const dm = mag[i] - this.prevMag[i];
        if (dm > 0) flux += dm;
      }
    }
    this.prevMag = mag;
    return { chroma, flux };
  }
}
