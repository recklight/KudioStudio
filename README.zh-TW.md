# KudioStudio

![KudioStudio](https://raw.githubusercontent.com/recklight/KudioStudio/master/docs/assets/banner.zh-TW.webp)

[English](https://github.com/recklight/KudioStudio/blob/master/README.md) | **繁體中文**

[![PyPI](https://img.shields.io/pypi/v/kudiostudio.svg)](https://pypi.org/project/kudiostudio/)
[![Python](https://img.shields.io/badge/python-3.10%2B-blue.svg)](https://www.python.org/)
[![GUI](https://img.shields.io/badge/GUI-pywebview-1fc6f0.svg)](https://pywebview.flowrl.com/)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](https://github.com/recklight/KudioStudio/blob/master/LICENSE.txt)
[![kudio](https://img.shields.io/pypi/v/kudio.svg?label=kudio)](https://pypi.org/project/kudio/)

KudioStudio 把一個資料夾的錄音全部檢查一遍，告訴你哪幾支有問題、在第幾秒，點一下就聽得到。

給沒辦法從頭聽到尾的資料夾用，例如一整天的錄音，或要拿去訓練模型的語料。它只會讀取，不會改到任何錄音。沒檢查到的檔也會列出來，附上原因，免得沒人提，就以為沒問題。

**使用說明在 [recklight.github.io/KudioStudio](https://recklight.github.io/KudioStudio/zh-TW/)**。

![檢查結果：左邊是找到的東西，右邊是那一秒的圖](https://raw.githubusercontent.com/recklight/KudioStudio/master/docs/images/main.zh-TW.png)

## 安裝

```bash
pip install kudiostudio
kudiostudio
```

KudioStudio 需要 Python 3.10 以上，以及 kudio 5.5.0 以上，後者 pip 會一起裝好。視窗透過 [pywebview](https://pywebview.flowrl.com/)，
用系統本來就有的網頁元件畫出來：Windows 10 與 11 是 WebView2，macOS 是 WebKit。KudioStudio 沒有在 macOS 上測過。
Linux 上 pywebview 需要 GTK 或 Qt，聲音需要 PortAudio 的函式庫；沒有網頁元件時，
同一個頁面會改在預設瀏覽器開啟。詳細說明見[入門](https://recklight.github.io/KudioStudio/zh-TW/getting-started/)。

較重的元件都是選用套件組：

| Extra | 加入的功能 |
|---|---|
| `pip install "kudio[pesq]"` | PESQ，以及建立在它之上的 CSIG、CBAK 與 COVL。它要從原始碼編譯，需要 C 編譯器，所以不在 `[eval]` 也不在 `[all]` 裡 |
| `pip install "kudiostudio[dnsmos]"` | DNSMOS 主觀分數預測（權重沒有隨附） |
| `pip install "kudiostudio[enhance]"` | 基於 PyTorch 的學習式降噪，透過 [kudioenhance](https://pypi.org/project/kudioenhance/) |
| `pip install "kudiostudio[all]"` | 以上全部，PESQ 除外 |

```bash
kudiostudio clip.wav           # 啟動時開啟一個檔案
kudiostudio manifest.json      # 語料庫的 manifest 會在 Manifest 面板開啟
kudiostudio --browser          # 改在預設瀏覽器開啟同一個頁面
kudiostudio --lang zh_TW       # 以繁體中文介面啟動
```

## 檢查一個資料夾

1. 把資料夾拖進視窗。子資料夾也會讀。
2. 按「開始檢查」。檢測預設勾四項，其他的在同一張清單裡，點一項就看得到它的設定。
3. 點清單裡的一列就會播，按 ↓ 換下一列。每一處都從前 1 秒（「中途變化」是前 3 秒）播到後 15 秒，要早一點停就按空白鍵。

| 檢測 | 抓什麼 | 預設勾選 |
|---|---|---|
| [音量和音質](https://recklight.github.io/KudioStudio/zh-TW/checks/#level-and-quality) | 削波、音量小太多、少了高頻、位元數不夠、大半是靜音 | ✓ |
| [背景噪音](https://recklight.github.io/KudioStudio/zh-TW/checks/#background-noise) | 講話沒有比噪音大多少的錄音，並寫出大幾 dB |  |
| [斷掉、沒聲音的聲道](https://recklight.github.io/KudioStudio/zh-TW/checks/#dropouts-and-silent-channels) | 中間變成 0 的空洞、卡住不動的數值、沒有訊號的聲道、還沒錄完就沒聲音 | ✓ |
| [中途變化](https://recklight.github.io/KudioStudio/zh-TW/checks/#changes-part-of-the-way-through) | 背景從哪裡開始變大或變小，而且之後都那樣，例如調了增益 |  |
| [錄音格式](https://recklight.github.io/KudioStudio/zh-TW/checks/#recording-format) | 聲道數、取樣率、樣本格式或長度和你填的不一樣的檔 |  |
| [固定頻率的雜音](https://recklight.github.io/KudioStudio/zh-TW/checks/#steady-tones-and-hum) | 電源的嗡嗡聲、嘯叫、哨音，並寫出頻率 | ✓ |
| [可能有人講話](https://recklight.github.io/KudioStudio/zh-TW/checks/#possible-speech) | 哪幾段可能有人在講話，讓你去聽 |  |
| [前後檔接不接得起來](https://recklight.github.io/KudioStudio/zh-TW/checks/#do-neighbouring-files-join) | 一支長錄音切成好幾個檔，前一支的結尾和後一支的開頭接不上 |  |
| [重複的片段](https://recklight.github.io/KudioStudio/zh-TW/checks/#repeated-passages) | 整支一樣的檔，和出現兩次的片段 | ✓ |
| [和整批不一樣](https://recklight.github.io/KudioStudio/zh-TW/checks/#unlike-the-other-files) | 比整批大聲、小聲或吵很多的檔，和頻譜不一樣的檔 |  |
| [檔案有沒有變過](https://recklight.github.io/KudioStudio/zh-TW/checks/#changed-since-the-list) | 和當初做的 SHA256 清單對不起來的檔 |  |

「可能有人講話」只是告訴你該去聽哪裡。門檻是用語音定的（VoiceBank-DEMAND 測試集，乾淨和有雜音的各 824 句），加上我用程式做出來的毛病，沒有用真的錄音機錄壞的檔試過。每一項抓不到什麼、哪些情況沒問題也會列出來，寫在[各項檢測](https://recklight.github.io/KudioStudio/zh-TW/checks/)。

結果可以存成 CSV：每個發現一列的、每支錄音的數值、每個資料夾的統計，各一份。也可以存一份 SHA256 清單，以後拿來看檔案有沒有變過。

## 找到之後

按「到單檔編輯」，會在「單檔編輯」那一頁打開這支錄音，停在那個位置。那一頁有波形、頻譜圖，和這些工具：

![單檔編輯：波形、頻譜圖和工具](https://raw.githubusercontent.com/recklight/KudioStudio/master/docs/images/edit.zh-TW.png)

| 面板 | 用途 |
|---|---|
| [分析](https://recklight.github.io/KudioStudio/zh-TW/panels/inspect/) | 分析圖（STFT、mel、MFCC）、選取範圍，以及含 true peak 與響度曲線的「音量」讀數 |
| [指標](https://recklight.github.io/KudioStudio/zh-TW/panels/metrics/) | 沒有參考訊號時找出錄音本身的問題，有參考訊號時評分 |
| [音高](https://recklight.github.io/KudioStudio/zh-TW/panels/pitch/) | 畫在頻譜圖上的 f0 輪廓，以及轉成標記的有聲區段 |
| [效果](https://recklight.github.io/KudioStudio/zh-TW/panels/effects/) | 一次套用一種 kudio 效果到選取範圍或整段音訊，套用前先試聽 |
| [增強](https://recklight.github.io/KudioStudio/zh-TW/panels/enhance/) | 統計式降噪器與學習式模型 |
| [比較](https://recklight.github.io/KudioStudio/zh-TW/panels/compare/) | 在同一段音訊上跑每一種降噪器並排名，每一列點一下就能聽 |
| [錄音](https://recklight.github.io/KudioStudio/zh-TW/panels/record/) | 固定長度的錄音，或錄到按停止為止，錄的同時畫出來 |
| [合成](https://recklight.github.io/KudioStudio/zh-TW/panels/synthesize/) | 用乾淨語音與雜訊資料夾建立含噪資料集，可加上房間與電話線路 |
| [Manifest](https://recklight.github.io/KudioStudio/zh-TW/panels/manifest/) | 把那個資料集讀回來：遺失的檔案，以及雜訊 × SNR 的覆蓋情況 |
| [批次](https://recklight.github.io/KudioStudio/zh-TW/panels/batch/) | 整個資料夾轉檔、正規化或降噪，並列出沒能達標的檔案 |
| [Claude](https://recklight.github.io/KudioStudio/zh-TW/panels/ask-claude/) | 用你自己的 API 金鑰，請 Claude 把這段音訊的數據講成文字，並建議下一步 |

面板執行的都是有文件的 [`kudio`](https://pypi.org/project/kudio/) 函式，面板上也看得到會執行哪一行。此外還有：每個接合處都會交叉淡化的剪下與貼上、與剛開啟時的檔案做 A/B 比較、關掉程式也還在的標記，
以及把整段編輯紀錄寫成一份能產生完全相同樣本的 Python 腳本
（[編輯與標記](https://recklight.github.io/KudioStudio/zh-TW/editing/)）。
視窗大小、字型與文字顏色、另存新檔的位元深度等幾項設定在「檔案 → 設定…」
（[設定](https://recklight.github.io/KudioStudio/zh-TW/window/#settings)）；在任一張圖上按右鍵，
會列出在那個位置能做的事（[右鍵選單](https://recklight.github.io/KudioStudio/zh-TW/window/#the-right-click-menu)）。

## 外掛

別的套件可以加上自己的面板，做法在[撰寫面板](https://recklight.github.io/KudioStudio/zh-TW/plugins/)。

## 開發

```bash
git clone https://github.com/recklight/KudioStudio.git
cd KudioStudio
pip install -e ".[dev]"
pytest -q
```

`tools/smoke.py` 執行單元測試涵蓋不到的端對端檢查；`pip install -e ".[docs]"` 之後執行
`mkdocs serve`，可以在本機建置這份說明。

## 相關專案

- **[kudio](https://pypi.org/project/kudio/)**：底層的音訊工具組。
- **[kudioenhance](https://pypi.org/project/kudioenhance/)**：訓練本程式所載入的降噪模型。

## 授權

MIT，請見 [LICENSE.txt](https://github.com/recklight/KudioStudio/blob/master/LICENSE.txt)。
