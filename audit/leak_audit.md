# Validity Audit — viola-accompanist score-following + STT 基準

日期:2026-06-29。第 1 段:單一建造者(我)的內部機械審計。第 2 段見 `independent_review.md`。

## 受審的 headline 宣稱
- C1「v1 follower 中位對齊誤差 ~110ms(step2/3)」
- C2「JS 版 follower 移植成功,node 實測中位 67ms、會跟譜」
- C3「parakeet-0.6b 比 whisper-base/small 快 ~5–14×(英文短語音)」
- C4「parakeet 離線 RTF 0.42 / 串流塊 ≥560ms 跟得上(算力足夠)」
- C5「whisper-base 對台灣繁中比 small 好(small CER 21% vs base 7%)」
- C6「resident parakeet 整合後英文指令 ~1.8s」

---

## 確認的問題(機械驗證,附 file:line)

### F1 — JS 跟譜測試是**循環驗證**(MAJOR;直接擊中 C2)
`/tmp/va_test.mjs:12` 觀測 = `chromaTemplate(trueBeat)`(樂譜自身的 one-hot 模板)+`:14` 0.05 微噪;`:17` 餵入 `f.step(c,dt)`,而 `web/js/believe.js` 的似然正是拿**同一組 `chromaTemplate` 建的模板**比對。
→ 等於把「答案」當觀測餵進去。67ms 只證明 grid+預測機制在**近乎完美觀測**下能追,**完全沒驗證真實音訊特徵**(STFT chroma、八度歧義、噪音)。**C2 不能當作「JS 在真實/合成音訊上會跟譜」的證據。**

### F2 — STT 基準 **warmup 不對稱**(MAJOR;擊中 C3)
`/tmp/compare.py:33` parakeet 在計時前先做一次 warmup 解碼 → **模型載入/ORT init 排除在計時外**。
`:36-38` whisper 用 `subprocess.run([whisper-cli...])`,**每次都開新進程、從磁碟重載模型** → 載入**計入**計時。
→ 「快 5–14×」是 **parakeet(熱解碼)vs whisper(冷載入+解碼)**,不對等。公平比法:兩邊都含或都不含載入。另:執行緒不同(`:37` whisper `-t 4` vs parakeet `num_threads=2`)。

### F3 — 30s padding 混淆短語音 RTF(MAJOR,已部分揭露;擊中 C3)
whisper.cpp 一律把音訊補滿到 30 秒窗才算,故 3.8s 英文 clip 的 whisper RTF(2.56/7.57)被 padding 灌大。短語音比較對 parakeet 有利。已在對話中說明,但 headline「5–14×」仍以此為基礎。

### F4 — 統計效力 n=1(MAJOR;擊中 C1/C2/C3/C5)
所有 headline 都是**單一樣本點估計**:1 段測試旋律、1 條 tempo 曲線、每語言 1 個 clip。無 CI、無重複、無 block-bootstrap。67ms/110ms/RTF 0.42/5–14×/CER 7%與21% 都不能附信賴區間,也未驗證對「不同曲子/速度/說話者」的穩健性。

### F5 — 外部效度:全在**理想化同分布合成音訊**(MAJOR;擊中 C1/C4)
`follower/synth.py` 產生乾淨單聲部(鋸齒+泛音+輕揉音),音高 = 樂譜本身;`sense.py` 的 chroma 自然高度吻合模板。真實中提琴的**雙音(破壞單一 f0)、深揉音、弓噪、房間殘響、不同音色**全未測。**C1 的 110ms 與 C4 的算力結論不保證轉移到真琴。**

### F6 — 繁/簡 CER 混淆(MINOR–MAJOR;擊中 C5)
whisper-small 輸出**簡體**(天气/公园),對繁體 ground truth 逐字算 CER → 被計為錯。small「CER 21%」**混入了正字法差異**,非純辨識錯誤。「small 更差」結論部分被此混淆灌大(方向仍可能對:對繁中使用者簡體輸出確實是缺點,但 21% 這個數字不可直接當辨識錯誤率)。

### F7 — 「whisper-base 30s RTF ~0.33」是**外插非實測**(MINOR;擊中 C3 的補充)
由 9.85s/30s 推得,未實際跑 30s clip 驗證。

---

## 沒問題的部分(查過、清白)
- **對齊誤差指標本身無 lookahead**:`step2/step3` 的 `err_ms=(pos − true_beat)`,其中 `true_beat=interp(tc, t_true, phi_true)` 取**同一 wall-clock 時刻**的真值,比的是「t 時刻的因果估計 vs t 時刻的真實位置」。正確、因果。
- **follower 本身因果**:Decide 的「預測」是在**樂譜時間**上前推(補系統延遲),用的是當下及過去的估計,非偷看未來音訊。合法。
- **RTF 量測算術**:proc/audio_duration,直接,無複利/年化類陷阱(此處不適用)。

## 判讀
- 偏誤方向:F1/F2/F3 **全部指向同一方向——高估我方(JS 跟譜能力、parakeet 速度優勢)**。依 skill 原則(偏誤同向 → 高度可疑),C2 與 C3 的量級**不可信,需降級**。
- C1/C4/C5/C6 多被 F4/F5 擊中:結論方向可能仍對,但**數字是 n=1 理想化點估計,不能當定論**。
- 核心因果性(指標、follower)是**乾淨的**——問題在**測試設計(循環)、量測公平、統計效力、外部效度**,不在 lookahead。

---

## Stage 3 — 最終裁決與更正(內部審計 + 獨立 reviewer 合併後)

| 宣稱 | 裁決 | 理由 |
|---|---|---|
| C1 v1 中位 ~110ms | **數字成立、意義降級** | N1 修後 step2/step3 一致 = 109.6ms(110ms 來自正確的 step3,非 66ms)。但 n=1 + in-sample 旋律(N4)+ 理想化合成(F5)→ 只代表「v1 在同分布合成音訊」,**非真實樂曲** |
| C2 JS 67ms 會跟譜 | **撤回** | F1 循環觀測 + N2 恆速零預測誤差 + N3 網頁實際只跑 v1。不構成跟譜證據 |
| C3 parakeet 快 5–14× | **降級(量級不可信,方向可能對)** | F2 warmup 不對稱(parakeet 熱解碼 vs whisper 冷載入)+ F3 30s padding |
| C4 串流算力足夠 | **降級** | N5:測的是 offline-on-tiled,非真串流路徑。RTF 0.42 僅留作離線參考 |
| C5 base 對繁中優於 small | **降級(方向保留,數字不可用)** | F6 繁簡混淆使 21% 非純辨識錯誤 |
| C6 resident 英文指令 1.8s | **降級** | n=1 + N6 路由對短/慢英文有 fallback 風險 |

**已修**:N1(`synth.py:tempo_curve` 改顯式 `total_beats`;step2 重跑 186→109.6,與 step3 一致)。

**未修(結構性,需後續)**:F1/N2 JS 循環測試;N3 v2 未移植 JS;N4 in-sample 旋律設計;F5 真實音訊未測;N5 真串流未測。

**單一最重要的下一步**:建立**非循環、out-of-sample** 的跟譜評估——用一段**沒參與調參**的旋律+tempo、**真實 STFT chroma(非餵模板)**、最好是**真實中提琴錄音**。在此之前,「能不能跟真實樂曲」屬**未證**;目前所有跟譜數字只證明「管線會跑 + 在理想同分布合成音訊上會跟」。

### OOS 評估結果(`step6_oos_eval.py`,2026-06-30)
16 段隨機旋律(含八度/重複音高,不避歧義)× 各自隨機速度曲線,參數固定,真實 chroma(解 N4/F4/循環;**F5 真實音訊仍未解**)。
- **median-of-medians = 165ms**(in-sample 宣稱是 110ms → **in-sample 樂觀約 50%**)。
- IQR [112, 261]ms,worst 351ms,**1/16 整段跟丟**(final gap 2.47 拍)。
- 只算沒跟丟的 15 段 = 123ms。僅 1/16 接近 50ms 目標。
- **結論**:v1 follower 在多樣(合成)音樂上**尚未達音樂可用**(離 <50ms 目標遠、離散大、有跟丟風險)。真實中提琴(雙音/深揉音/殘響)只會更差 → 這是 in-sample 110ms 沒揭露的真相,也正是 M8(online DTW / forward HMM 正解)該做的理由。

### M8 嘗試 = 負結果(`step7_oos_compare.py`,2026-06-30)
在 step6 同一把 OOS 尺上比 v1 vs FollowerOLTW(嚴格前向 online DTW),兩個 principled 變體:
- 變體1(前向窗 1.5):0/16 跟丟但 median 2755ms——soft-argmax 在前向偏置窗結構性跑在前面。
- 變體2(對稱窗+限速直追):**16/16 跟丟、median 4449ms**——band constraint 一旦 lag 出窗就無法重定位(死亡螺旋)。
- **OLTW 兩版都遠輸 v1。** band 擋住滑走的同時也擋住 lag-recovery;v1 全格 HMM 雖理論會滑走,實務上反能在任何位置重定位、更穩 → **v1 仍是最佳基線**。
- **誠實收手**:兩次失敗即停,不再生變體(繼續用 step6 挑最佳 = 對那 16 段過擬合 / multiple-testing)。
- 連同 v2-Kalman(也更差),**3 種設計試過、v1 最佳、無一達 <50ms**。M8 是真正的研究問題,需專門投入 + **另一組 held-out 集**最終驗證(step6 已成 dev set)。
