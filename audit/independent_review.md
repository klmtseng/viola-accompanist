# 獨立 reviewer 報告 + 作者驗證(Stage 2 + Stage 3)

獨立 general-purpose subagent(未參與建造)對抗式複查,我(作者)逐項用唯讀檢查驗證。
原則:不照單全收、不護短。

## Reviewer 發現 × 我的驗證裁決

| # | 嚴重度 | 發現 | 我的驗證 | 裁決 |
|---|---|---|---|---|
| **N1** | critical | `tempo_curve` 用 `beats.max()` 推 total → **純量呼叫恆觸發 ritardando、tempo ×0.6**,使 `err_ms` 放大 1.667× | 證實:`tempo_curve(0/4/8)=54`(應 90)。但 **bug 只在 step2(純量 :56)**;step3(:27 陣列, max≈16)**正確**。 | **真 bug,已修**。但 reviewer 把影響歸錯:**C1 的 110ms 來自 step3(正確),不是 66ms**。修後 step2 186→**109.6ms**,與 step3 一致 → **解開先前停車場的 186-vs-110 懸案**。 |
| **N2** | major | JS 測試獨奏者恆 90 BPM = follower initTempo → **預測模型零誤差**,比 Python(53–115 變速)更簡單 | 證實(`va_test.mjs:8` + `believe.js:20`) | 成立,**強化 F1**:C2 連「變速理想音訊」都沒測 |
| **N3** | major | JS 只移植 v1(`believe.js` 無 FollowerV2/Kalman/gate/onset);`flux` 算了但 follower 沒用 | 證實:`believe.js` 只有 `class Follower`;flux 僅 `main.js:98` 供 ARM cue | 成立(惟須註記:v1 其實是我們**較好**的 follower,v2 是失敗實驗;網頁用 v1 是對的。但 v1 無 gate/onset → 對真實樂曲(重複音/八度/和弦)穩健性未證) |
| **N4** | major | demo 旋律從退化版改成「9 個不同 pc」是在**同一段測資上事後設計**,專門繞過 gate 弱點(in-sample 設計) | 證實(`score.py:50-56` 註解自承) | 成立。**最重要的有效性瑕疵之一**:好看數字部分是測試設計買來的 |
| **N5** | major | `rtf_sweep.py` 把同一段 wav `np.tile` 重複貼 → 解碼太可預測;offline-on-tiled ≠ 真串流路徑 → C4「算力足夠」**低估成本、過度外推** | 證實(`:23-32`) | 成立:**C4 降級**,RTF 0.42 只能當「離線參考」,串流未真正測 |
| **N6** | major | `_looks_english`(`wakeword:82` letters≥dur)對**短/慢英文指令**會 false-negative → 掉回 whisper-zh | 證實邏輯 | 成立:C6 的 1.8s 不具代表性 |
| N7/N8 | minor | warmup>0.5s 排除掩蓋起步收斂;v2 魔術數在同測資手調 | 合理 | 接受 |
| N9 | — | 確認對齊指標 `interp` 無 lookahead、grid 期望值非誤差地板 | 與我 F 清單一致 | 清白 |

## 結論
- Reviewer **正確找到我漏掉的 N1 算術 bug**(印證 skill 教訓:內部審計漏算術 bug),且 N4/N5 比我的 F 清單更深。
- 但 reviewer 在 **N1→C1 的量級歸因錯誤**,我用資料路徑追蹤更正:C1=110ms 成立。
- 兩段式審計各自抓到對方漏的:F1(循環)是內部抓的,N1(算術)+N4(in-sample 設計)+N5(串流外推)是獨立 reviewer 抓的。**第二段不可省略,再次驗證。**
