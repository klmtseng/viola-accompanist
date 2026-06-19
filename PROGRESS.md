# PROGRESS — Viola Accompanist

> 這是「活的工作狀態」=外部化的心智堆疊。動手前讀它,動手後改它。
> 規矩在 `CLAUDE.md`,這裡只記「現在在哪」。

## 北極星(這個專案到底要證明什麼)
online 機率追蹤,能在中提琴忽快忽慢 / 揉音 / 雙音下,穩定跟住獨奏者。

## 當前這刀
**M6.1 網頁骨架 + demo 模式 + 部署(進行中,2026-06-19)。**
完整路線圖見 `~/.claude/plans/reactive-hopping-forest.md`(M0–M5 done;M6 手機App→M7 OMR→M8 收緊…)。
- 移植 v1 follower + CALIBRATE→ARM→FOLLOW 成 JS/Web Audio。
- demo 模式:瀏覽器內合成中提琴 → 跟譜 → Web Audio 伴奏(免琴、免麥克風即可驗收)。
- 退出:`web/` 部署到 Vercel,**手機開網址、demo 模式能跟譜出聲**。
- 檔案:`web/index.html` + `web/js/{score,sense,believe,accompany,demoviola,main}.js`;部署用 `/gh-vercel-publish`。
- 回授坑(手機喇叭近麥克風)→ live 模式提示戴耳機(M6.2)。

---

**即時 play-along 模擬 + 起奏 cue 完成(2026-06-19)。**
- `step5_playalong.py` 落地 CALIBRATE→ARM→FOLLOW;兩種 cue 模式都過:
  - auto-detect:前置靜音 1.5s,onset 自動抓到起奏 @1.49s(精準)。
  - fixed:`--start 1.5` 指定起奏。
- 產出 `mix_playalong.wav`(靜音→進場→伴奏同步加入)、`step5_playalong.png`。
- 仍是錄音上模擬 live。**真實麥克風即時迴圈 = 下一刀**(需 sounddevice 或 arecord 管道 + 耳機監聽;且要使用者實際拉琴)。

### 環境(實機)
- aplay / arecord / pw-play 有;sounddevice/pyaudio 無。音效卡 CS4206 + 麥克風存在。
- 真實即時迴圈 = 下一刀,需安裝音訊 I/O 或 arecord 管道,且**耳機監聽**避回授。

---

**垂直切片完成(2026-06-19)。**
- `step4_audible.py`:v1 伴奏時鐘 → numpy 鋼琴伴奏 → 跟中提琴混音。零安裝。
- 產出 `mix_following.wav`(會聽)/ `mix_fixed.wav`(固定 90BPM 笨伴奏)/ `step4_clocks.png`。
- 時鐘圖:following 緊貼獨奏者(有 ~110ms 小階梯抖動);fixed 中段掉隊 1–2 拍。
- **端到端 Sense→Believe→Decide→Act→發聲 全鏈打通(用合成測資)。**

### 下一刀待選(視耳朵判決)
- 110ms 聽起來 OK → 接真實錄音 / 或做 Act 的真正即時發聲 / 或 OMR 進譜。
- 110ms 聽起來鬆 → 上 online DTW / left-to-right HMM 把 follower 壓到 <50ms。

---

**方向 B 完成(2026-06-19)。**

### 方向 B 結論(換非退化測資 [50,52,54,55,57,59,61,62,64,66,67,65,63,61,59,57])
- **7.5s 凍結 = 退化測資造成的**,換公平旋律後消失。v2 max 7518ms → 923ms。
- **但 v2(260ms)仍輸 v1(110ms)**:殘留是**系統性落後**(Kalman 平滑延遲),不是不穩。
- 本質 = stability↔responsiveness 取捨現形:v1 不延遲但抖(jitter 7.2)、v2 穩但落後(jitter 4.5)。
- **兩者都還沒到 <50ms 目標。** 現況最佳 = v1 median 110ms。
- 旁:同一 v1 在 step2(186ms)vs step3(110ms)數字不同 → 停車場待查(疑似 metric 細節)。

### 下一刀待選
- **A(正解)**:估計器改**嚴格前向 online DTW / left-to-right HMM** + 預測式 Decide 補延遲 → 同時拿低延遲與低抖動,目標 <50ms。
- **VSlice**:接受 v1 ~110ms 當暫時基線,先把整條迴圈打通到會發聲 / 接真實音訊(垂直切片),follower 之後再深化。

---

**第二刀:撞牆,timebox 到點停手,等使用者決定方向(2026-06-19)。**
- 做了 (a) onset 似然 (b) Kalman tempo + (補) gate 窗口 + 速度下限 → 全部**沒救回 v2**。
- **v2 後半段凍結**:median 507ms / max 7.5s(v1 反而較穩,median 114ms)。
- 兩次 timebox 修正都失敗,依紀律停手浮上來討論,不再盲調。

### 病灶(兩個交纏)
1. **測資是自找的最壞情況**:demo 旋律 pitch class 只有 {0,4,7} 在循環 → chroma 全域多峰歧義,後半每音都跟前半同 pc。
2. **v2 估計器設計脆弱**:拿「belief 期望值」當 Kalman 量測,信念一多峰,期望值卡住 → 速度判 0 → 凍結;gate 以「卡住的預測」為中心反而把停滯焊死。

### 待選方向(下一刀,擇一)
- **B(便宜先做,建議)**:把 demo 旋律改成 pitch-class 多樣(非退化),重測 v2 → 分清「演算法爛」還是「測資不公平」。
- **A(正解但較重)**:估計器改成**嚴格前向**的 online DTW / left-to-right HMM(轉移只准前進),不靠 Kalman-on-mean。
- **C**:退回 v1 穩定基線,在它「硬往前推」的骨架上,更小心地疊 onset 錨。

## 退出條件(第二刀,沿用)
中位對齊誤差 < ~50ms 且 tempo 平滑貼合真值;指標可重跑;每幀仍在預算內。
**現況最佳穩定基線 = v1(median 114ms)。**

---

## 岔路堆疊(detour stack)
鑽進子問題前 push 一行（含開始時間 + 預算）；解決後 pop。

_（空）_

## 停車場(parking lot:記下來,之後再說,別當場解)

- 接真實音訊後,改用 librosa 做更穩健的 chroma / pyin pitch(第一刀先用 numpy STFT 自刻簡化 chroma)。
- soundfile / pretty_midi / mido 等接真實錄音 + MIDI 發聲時再裝。
- 同一 v1 在 step2(186ms)vs step3(110ms)中位誤差不同,疑 metric 計算細節差異,待查。

---

## 已完成的刀(逆序,只留一行摘要)

- 2026-06-19 **第一刀**:合成測資 + Sense→Believe→Decide→Act 最小迴圈跑通(`step1/step2`)。
  - **未知#2(算力)= 解決**:每幀 0.15ms,**152× 即時餘裕**,本機 CPU 毫無壓力。
  - **未知#1(追蹤)= 會跟但太鬆**:中位對齊誤差 186ms(p95 764ms)。
  - **根因診斷**:held note 期間 chroma 不變 → 信念被釘在該音高區、無法定位音內位置 → **鋸齒狀落後**;且 tempo 用位置導數硬算 → 劇烈震盪,回灌預測使誤差更糟。修法 = onset 錨 + 正式 tempo 狀態。
- 2026-06-19 訂定開工紀律與架構抽象,建立 CLAUDE.md / PROGRESS.md。
