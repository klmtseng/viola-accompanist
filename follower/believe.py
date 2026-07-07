"""Believe 層:線上機率估計 φ̂ =(樂譜位置, 速度)+ 信心值。

第一刀用簡化的線上 forward 濾波(HMM 風):在離散化的樂譜位置格點上
維護信念分布,每幀先「預測前進(由速度估計驅動)」再「用 chroma 觀測更新」。
這是 online + 機率 + 速度估計,符合架構承諾(非離線 DTW)。

- 位置 = 後驗期望值(平滑);信心 = 後驗峰值高度。
- 速度(BPM) = 位置估計的平滑導數,就是架構講的「速度狀態」。
注意:chroma 無法分辨八度(C3/C4 同 pitch class),靠位置連續性的預測先驗來消歧。
"""
from dataclasses import dataclass
import numpy as np
from scipy.ndimage import gaussian_filter1d
from .score import Score


@dataclass
class Belief:
    position: float     # 樂譜位置 (beat)
    tempo: float        # BPM(速度狀態)
    confidence: float   # 後驗峰值 0..1


class Follower:
    def __init__(self, score: Score, hop_s: float, dp=0.05, init_tempo=90.0,
                 beta=6.0, predict_sigma_beats=0.10):
        self.hop_s = hop_s
        self.dp = dp
        self.beta = beta
        self.predict_sigma_cells = predict_sigma_beats / dp
        self.grid = np.arange(0.0, score.total_beats + dp, dp)
        tpl = np.array([score.chroma_template_at_beat(b) for b in self.grid])
        self.templates_n = tpl / (np.linalg.norm(tpl, axis=1, keepdims=True) + 1e-9)
        self.belief = np.zeros(len(self.grid))
        self.belief[0] = 1.0
        self.tempo = init_tempo
        self._tempo_smooth = init_tempo
        self._last_pos = 0.0
        self._idx = np.arange(len(self.grid))

    def step(self, chroma) -> Belief:
        # 預測:依速度把信念往前推 + 擴散(轉移模型)
        shift = (self.tempo / 60.0) * self.hop_s / self.dp
        pred = np.interp(self._idx - shift, self._idx, self.belief, left=0.0, right=0.0)
        pred = gaussian_filter1d(pred, self.predict_sigma_cells, mode="nearest")

        # 更新:chroma 觀測似然(cosine 相似度)
        cn = chroma / (np.linalg.norm(chroma) + 1e-9)
        like = np.exp(self.beta * (self.templates_n @ cn))
        post = pred * like
        s = post.sum()
        post = (post / s) if s > 1e-12 else (pred / (pred.sum() + 1e-12))
        self.belief = post

        # 估計:位置取期望值(平滑),信心取峰值
        pos = float(self.grid @ post)
        conf = float(post.max())

        # 速度:位置導數,平滑(這就是速度狀態)
        inst = np.clip((pos - self._last_pos) / self.hop_s * 60.0, 0.0, 220.0)
        self._tempo_smooth = 0.88 * self._tempo_smooth + 0.12 * inst
        self.tempo = float(self._tempo_smooth)
        self._last_pos = pos
        return Belief(pos, self.tempo, conf)


class FollowerV2:
    """第二刀:chroma + onset 觀測,tempo 用 2-state Kalman(位置, 速度)。

    對第一刀鋸齒落後的兩處修正:
    - onset 似然項:held note 時 flux≈0 → 中性,讓預測載著信念走;音界 flux 尖峰 → 銳化錨定時間。
    - Kalman 估 (位置, 速度):速度不再用位置導數硬算,平滑且回灌 HMM 預測,閉環。
    """

    def __init__(self, score: Score, hop_s: float, dp=0.05, init_tempo=90.0,
                 beta_c=6.0, beta_o=4.0, predict_sigma_beats=0.10,
                 onset_width_beats=0.12, R=0.05, gate_sigma_beats=1.2,
                 min_tempo_bpm=30.0):
        self.hop_s = hop_s
        self.dp = dp
        self.beta_c = beta_c
        self.beta_o = beta_o
        self.predict_sigma_cells = predict_sigma_beats / dp
        self.gate_sigma_cells = gate_sigma_beats / dp
        self.min_vel = min_tempo_bpm / 60.0
        self.grid = np.arange(0.0, score.total_beats + dp, dp)
        tpl = np.array([score.chroma_template_at_beat(b) for b in self.grid])
        self.templates_n = tpl / (np.linalg.norm(tpl, axis=1, keepdims=True) + 1e-9)
        oe = np.zeros(len(self.grid))                      # onset 期望:每個音起點一個高斯隆起
        for n in score.notes:
            oe += np.exp(-0.5 * ((self.grid - n.start_beat) / onset_width_beats) ** 2)
        self.onset_expect = np.clip(oe, 0.0, 1.0)
        self.belief = np.zeros(len(self.grid))
        self.belief[0] = 1.0
        self._idx = np.arange(len(self.grid))
        self._rmax = 1e-6
        # Kalman 狀態 x = [位置(beat), 速度(beat/s)]
        self.x = np.array([0.0, init_tempo / 60.0])
        self.P = np.diag([0.5, (20.0 / 60.0) ** 2])
        self.Q = np.diag([0.02 ** 2, (4.0 / 60.0) ** 2])
        self.R = R

    def step(self, chroma, flux) -> Belief:
        dt = self.hop_s
        F = np.array([[1.0, dt], [0.0, 1.0]])
        self.x = F @ self.x                                # Kalman 預測
        self.P = F @ self.P @ F.T + self.Q
        vel = self.x[1]

        shift = vel * dt / self.dp                         # HMM 預測:用 Kalman 速度推進
        pred = np.interp(self._idx - shift, self._idx, self.belief, left=0.0, right=0.0)
        pred = gaussian_filter1d(pred, self.predict_sigma_cells, mode="nearest")

        cn = chroma / (np.linalg.norm(chroma) + 1e-9)      # 觀測:chroma + onset
        self._rmax = max(self._rmax * 0.999, flux)
        o = flux / (self._rmax + 1e-9)
        like = np.exp(self.beta_c * (self.templates_n @ cn)
                      + self.beta_o * o * self.onset_expect)
        # gate:把觀測限制在「預測位置附近」的窗口,殺掉遠處同 pitch-class 的假峰
        gate = np.exp(-0.5 * ((self._idx - self.x[0] / self.dp) / self.gate_sigma_cells) ** 2)
        post = pred * like * gate
        s = post.sum()
        post = (post / s) if s > 1e-12 else (pred / (pred.sum() + 1e-12))
        self.belief = post

        z = float(self.grid @ post)                        # 量測 = 後驗期望位置(已 gate,單峰)
        H = np.array([1.0, 0.0])                            # Kalman 更新
        S = H @ self.P @ H + self.R
        K = self.P @ H / S
        self.x = self.x + K * (z - H @ self.x)
        self.P = (np.eye(2) - np.outer(K, H)) @ self.P
        self.x[1] = max(self.x[1], self.min_vel)           # 速度下限,防後半段塌成凍結

        pos = float(self.x[0])
        tempo = float(np.clip(self.x[1] * 60.0, 20.0, 220.0))
        return Belief(pos, tempo, float(post.max()))


class FollowerOLTW:
    """M8:band-constrained online DTW,嚴格前向 + 軟單調。

    打 v1 的「滑走 / 整段跟丟」:
    - 候選只在『預測位置附近的前向窗』→ 遠處同 pitch-class 假峰進不來。
    - 位置軟單調(只准小幅回修 back_tol)→ 不會滑回前面同音。
    - tempo 有下限 → 預測永遠往前爬,不會像 v2 那樣速度塌成凍結。

    參數為第一原理選的合理值,**不在評估旋律上調**(避免重蹈 in-sample 過擬合)。
    """

    def __init__(self, score: Score, hop_s: float, dp=0.05, init_tempo=90.0,
                 beta=6.0, win=0.75, max_adv=0.15, back_tol=0.1,
                 min_tempo=30.0, max_tempo=220.0):
        self.hop_s = hop_s
        self.dp = dp
        self.beta = beta
        self.win = win              # 對稱搜尋窗(beat),避免前向偏置
        self.max_adv = max_adv      # 每幀最大前進(beat),抑制跳動
        self.back_tol = back_tol    # 允許的小幅回修(beat)
        self.min_bpm = min_tempo
        self.max_bpm = max_tempo
        self.grid = np.arange(0.0, score.total_beats + dp, dp)
        tpl = np.array([score.chroma_template_at_beat(b) for b in self.grid])
        self.tpl_n = tpl / (np.linalg.norm(tpl, axis=1, keepdims=True) + 1e-9)
        self.pos = 0.0
        self.tempo = init_tempo
        self._tsmooth = init_tempo

    def step(self, chroma) -> Belief:
        pred = self.pos + (self.tempo / 60.0) * self.hop_s          # tempo 驅動,只用來置中搜尋窗
        lo, hi = pred - self.win, pred + self.win                  # 對稱帶狀約束
        i0 = max(0, int(lo / self.dp))
        i1 = min(len(self.grid), int(hi / self.dp) + 1)
        cn = chroma / (np.linalg.norm(chroma) + 1e-9)

        if i1 <= i0:
            target, conf = pred, 0.0
        else:
            sim = self.tpl_n[i0:i1] @ cn
            w = np.exp(self.beta * sim)
            s = w.sum()
            if s < 1e-9:
                target, conf = pred, 0.0
            else:
                w /= s
                target = float(self.grid[i0:i1] @ w)                # 窗內 soft-argmax(對稱→不偏)
                conf = float(w.max())

        adv = float(np.clip(target - self.pos, -self.back_tol, self.max_adv))  # 直接追匹配,限速 + 軟單調
        new_pos = self.pos + adv

        inst = min(max(adv / self.hop_s * 60.0, 0.0), 220.0)
        self._tsmooth = 0.85 * self._tsmooth + 0.15 * inst
        self.tempo = float(np.clip(self._tsmooth, self.min_bpm, self.max_bpm))  # 下限防凍結
        self.pos = new_pos
        return Belief(new_pos, self.tempo, conf)
