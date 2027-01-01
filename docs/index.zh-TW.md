---
description: >-
  KudioStudio 把一個資料夾的錄音檢查一遍，告訴你哪幾支有問題、在第幾秒，點一下就聽得到，
  也可以打開那支檔來修。
hide:
  - navigation
---

# KudioStudio

![KudioStudio](assets/banner.zh-TW.webp)

KudioStudio 把一個資料夾的錄音全部檢查一遍，告訴你哪幾支有問題、在第幾秒，點一下就聽得到。

給沒辦法從頭聽到尾的資料夾用，例如一整天的錄音，或要拿去訓練模型的語料。它只會讀取，不會改到任何錄音。沒檢查到的檔也會列出來，附上原因，免得沒人提，就以為沒問題。

![檢查結果：左邊是找到的東西，右邊是那一秒的圖](images/main.png){ .shot }

## 安裝 {#install}

```bash
pip install kudiostudio
kudiostudio
```

需要 Python 3.10 以上。[入門](getting-started.md)列出各個選用套件組、Linux 需要的東西，
以及第一次操作：先檢查一個資料夾，再處理其中一支檔。

## 檢查一個資料夾 {#checking-a-folder}

1. 把資料夾拖進視窗。子資料夾也會讀。
2. 按「開始檢查」。檢測預設勾四項，其他的在同一張清單裡，點一項就看得到它的設定。
3. 點清單裡的一列就會播，按 ++arrow-down++ 換下一列。每一處都從前 1 秒（「中途變化」是前 3 秒）播到後 15 秒，要早一點停就按空白鍵。

| 檢測 | 抓什麼 | 預設勾選 |
|---|---|---|
| [音量和音質](checks.md#level-and-quality) | 削波、音量小太多、少了高頻、位元數不夠、大半是靜音 | ✓ |
| [背景噪音](checks.md#background-noise) | 講話沒有比噪音大多少的錄音，並寫出大幾 dB |  |
| [斷掉、沒聲音的聲道](checks.md#dropouts-and-silent-channels) | 中間變成 0 的空洞、卡住不動的數值、沒有訊號的聲道、還沒錄完就沒聲音 | ✓ |
| [中途變化](checks.md#changes-part-of-the-way-through) | 背景從哪裡開始變大或變小，而且之後都那樣，例如調了增益 |  |
| [錄音格式](checks.md#recording-format) | 聲道數、取樣率、樣本格式或長度和你填的不一樣的檔 |  |
| [固定頻率的雜音](checks.md#steady-tones-and-hum) | 電源的嗡嗡聲、嘯叫、哨音，並寫出頻率 | ✓ |
| [可能有人講話](checks.md#possible-speech) | 哪幾段可能有人在講話，讓你去聽 |  |
| [前後檔接不接得起來](checks.md#do-neighbouring-files-join) | 一支長錄音切成好幾個檔，前一支的結尾和後一支的開頭接不上 |  |
| [重複的片段](checks.md#repeated-passages) | 整支一樣的檔，和出現兩次的片段 | ✓ |
| [和整批不一樣](checks.md#unlike-the-other-files) | 比整批大聲、小聲或吵很多的檔，和頻譜不一樣的檔 |  |
| [檔案有沒有變過](checks.md#changed-since-the-list) | 和當初做的 SHA256 清單對不起來的檔 |  |

「可能有人講話」只是告訴你該去聽哪裡。門檻是用語音定的（VoiceBank-DEMAND 測試集，乾淨和有雜音的各 824 句），加上我用程式做出來的毛病，沒有用真的錄音機錄壞的檔試過。每一項抓不到什麼、哪些情況沒問題也會列出來，寫在[各項檢測](checks.md)。

結果可以存成 CSV：每個發現一列的、每支錄音的數值、每個資料夾的統計，各一份。也可以存一份 SHA256 清單，以後拿來看檔案有沒有變過。整頁的用法在[檢測錄音](panels/survey.md)。

## 找到之後 {#once-something-is-found}

按「到單檔編輯」，會在「單檔編輯」那一頁打開這支錄音，停在那個位置。那裡的面板執行的都是 [kudio](https://pypi.org/project/kudio/) 有文件的函式，kudio 是我寫的 Python 語音音訊工具組；面板上看得到會執行哪一行。編輯記錄下來的是確切的呼叫，隨機效果抽到的 seed、讀取的檔案完整路徑都在裡面，所以在這裡試出來的做法可以直接搬進程式碼。

![單檔編輯：波形、頻譜圖和工具](images/edit.png){ .shot }

| 面板 | 用途 | 背後的 kudio |
|---|---|---|
| [分析](panels/inspect.md) | 分析圖的設定、選取範圍，以及「音量」讀數 | `STFT`, `melspectrogram`, `mfcc`, `audio_report`, `loudness_over_time`, `true_peak` |
| [指標](panels/metrics.md) | 沒有參考訊號時找出錄音本身的問題，有參考訊號時評分 | `audio_report`, `tonal_lines`, `srmr`, `wada_snr`, `dnsmos`, `find_delay`, `eval_metrics`, `pesq`, `snr`, `si_sdr`, `segmental_snr`, `llr`, `itakura_saito`, `cepstral_distance`, `wss`, `fw_segmental_snr`, `lsd`, `composite`, `ncm`, `csii` |
| [音高](panels/pitch.md) | 畫在頻譜圖上的 f0 輪廓，以及轉成標記的有聲區段 | `f0` |
| [效果](panels/effects.md) | 一次套用一種效果到選取範圍或整段音訊，套用前先試聽 | `kudio.effects`, `rir`, `apply_rir`, `rt60` |
| [增強](panels/enhance.md) | 七種統計式降噪器搭配四種雜訊估計器、`trad_enhance`、小波濾波，以及學習式模型 | `spectral_enhance`, `trad_enhance`, `wavelet_low_pass_filter`, kudioenhance |
| [比較](panels/compare.md) | 在同一段音訊上比較七種統計式降噪器、四種雜訊估計器，或兩者的完整組合，並排名；給它一個學習式模型，就多一列。每一列點一下就能聽 | `compare_enhancers` |
| [錄音](panels/record.md) | 固定長度的錄音，或錄到按停止為止，錄的同時畫出來 | `record`, `StreamRecorder`, `SpectrogramStream`, `StreamEnhancer` |
| [合成](panels/synthesize.md) | 用一個乾淨語音資料夾和一個雜訊資料夾建立含噪資料集，可加上房間與電話線路 | `Synthesizer` |
| [Manifest](panels/manifest.md) | 把那個資料集讀回來：遺失的檔案，以及雜訊 × SNR 的覆蓋情況 | `load_manifest` |
| [批次](panels/batch.md) | 整個資料夾轉檔、正規化、降噪，或另外做一份加了殘響的副本，並列出沒能達標的檔案 | `convert_folder`, `enhance_folder`, `rir`, `apply_rir` |

## 接下來看哪裡 {#where-to-go-next}

<div class="grid cards" markdown>

-   __[入門](getting-started.md)__

    ---

    安裝、選用套件組、命令列，以及第一次操作：先檢查一個資料夾，再處理一支檔。

-   __[檢測錄音](panels/survey.md)__

    ---

    選檢測、看找到的東西、表格和圖表，以及存結果。

-   __[各項檢測](checks.md)__

    ---

    每一項抓什麼、抓不到什麼，還有門檻是拿什麼定的。

-   __[視窗導覽](window.md)__

    ---

    視窗每個區塊是什麼，怎麼選取、縮放、播放，以及所有快捷鍵。

-   __[編輯與標記](editing.md)__

    ---

    每個接合處都有交叉淡化的剪下與貼上、與原始音訊做 A/B 比較、關掉程式也還在的標記，
    以及把編輯匯出成腳本。

-   __[面板](panels/inspect.md)__

    ---

    工具列上每個工具各一頁，列出每個控制項與它呼叫的函式。

-   __[撰寫面板](plugins.md)__

    ---

    在自己的套件裡寫一個工具，放上工具列。

-   __[疑難排解](troubleshooting.md)__

    ---

    視窗、聲音或某個面板沒有照預期運作時，可能的原因與處理方式。

</div>

## 相關專案 {#related-projects}

[kudio](https://pypi.org/project/kudio/)
:   底層的工具組：檔案、特徵、效果、房間與通道、資料集合成、降噪、指標與錄音。
    它自己的說明在 [recklight.github.io/Kudio](https://recklight.github.io/Kudio/zh-TW/)。

[kudioenhance](https://pypi.org/project/kudioenhance/)
:   訓練「增強」與「比較」面板載入的學習式降噪模型。
