# -*- coding: utf-8 -*-
"""Traditional Chinese (Taiwan) translations of the interface text.

Keys are the English strings exactly as the code writes them; an
f-string is keyed by its template, with ``{}`` where each value goes.
A translation that needs the values in another order numbers them
(``{1} ... {0}``). Anything missing here is shown in English.
"""

MESSAGES = {
    'audio files to open on start-up; a corpus manifest (.json) opens in the Manifest panel':
        '啟動時要開啟的音訊檔；語料庫 manifest（.json）會在 Manifest 面板中開啟',
    'debug logging':
        '除錯記錄',
    'A/B — the original, {} LU against the edit; turn on Match loudness to compare fairly':
        'A/B — 原始音訊，比編輯版本 {} LU；開啟「響度對齊」才能公平比較',
    'Files':
        '檔案',
    'Markers':
        '標記',
    '&File':
        '檔案(&F)',
    '&Open…':
        '開啟(&O)…',
    'Open &manifest…':
        '開啟 manifest(&M)…',
    'Sa&ve':
        '儲存(&V)',
    'Save &As…':
        '另存新檔(&A)…',
    'Save &selection as…':
        '將選取範圍另存為(&S)…',
    '&Export analysis image…':
        '匯出分析圖(&E)…',
    'Export edits as &Python script…':
        '將編輯匯出為 &Python 腳本…',
    '&Quit':
        '結束(&Q)',
    '&Edit':
        '編輯(&E)',
    '&Undo':
        '復原(&U)',
    'R&edo':
        '重做(&E)',
    '&Revert to original':
        '還原為原始音訊(&R)',
    'Cu&t\tCtrl+X':
        '剪下(&T)\tCtrl+X',
    '&Copy\tCtrl+C':
        '複製(&C)\tCtrl+C',
    '&Paste\tCtrl+V':
        '貼上(&P)\tCtrl+V',
    '&Delete\tDel':
        '刪除(&D)\tDel',
    'Crop to selectio&n':
        '裁切至選取範圍(&N)',
    '&Insert silence…':
        '插入靜音(&I)…',
    'Splice cross&fade…':
        '接合交叉淡化(&F)…',
    'Se&ttings…':
        '設定(&T)…',
    'Select &All':
        '全選(&A)',
    '&Clear selection':
        '清除選取(&C)',
    '&Playback':
        '播放(&P)',
    '&Play / Stop\tSpace':
        '播放 / 停止(&P)\tSpace',
    'Playhead to &start\tHome':
        '播放頭回到開頭(&S)\tHome',
    '&Loop':
        '循環(&L)',
    '&A/B compare original':
        '與原始音訊 &A/B 比較',
    '&View':
        '檢視(&V)',
    'Zoom to &selection':
        '縮放至選取範圍(&S)',
    'Zoom &out to whole clip':
        '縮小至整段音訊(&O)',
    '&Help':
        '說明(&H)',
    'Open audio':
        '開啟音訊',
    'Open a corpus manifest':
        '開啟語料庫 manifest',
    'Save audio as':
        '音訊另存為',
    'WAV (*.wav)':
        'WAV 檔 (*.wav)',
    'Save selection as':
        '選取範圍另存為',
    'Export analysis image':
        '匯出分析圖',
    'PNG (*.png)':
        'PNG 圖片 (*.png)',
    'Exported {}':
        '已匯出 {}',
    'Export edits as Python script':
        '將編輯匯出為 Python 腳本',
    'Python (*.py)':
        'Python 腳本 (*.py)',
    'Exported {} edit(s) to {}':
        '已將 {} 個編輯匯出到 {}',
    'Insert silence':
        '插入靜音',
    'Seconds:':
        '秒數：',
    'Splice crossfade':
        '接合交叉淡化',
    'Milliseconds blended at each cut and paste.\n0 disables it, at the cost of a click where two pieces meet.':
        '每次剪下與貼上時混合的毫秒數。\n設為 0 即停用，代價是兩段接合處會出現喀聲。',
    'A/B — monitoring the edit':
        'A/B — 監聽編輯版本',
    'A/B — the original, level as-is (too short to measure loudness)':
        'A/B — 原始音訊，音量維持原樣（太短，無法量測響度）',
    'A/B — the original, levelled to the edit ({} LU applied)':
        'A/B — 原始音訊，已對齊編輯版本的響度（套用 {} LU）',
    'Plugin: {}':
        '外掛：{}',
    'Plugin {} was left out — {}':
        '外掛 {} 未載入 — {}',
    'ValueError: it has no script, the module that draws it':
        'ValueError: 沒有寫 script，也就是畫面板的那個模組',
    'ValueError: it has no id':
        'ValueError: 它沒有 id',
    'ValueError: its id {} is already on the rail':
        'ValueError: 它的 id {} 已經在工具列上',
    "ValueError: its id {} names the window's own commands":
        'ValueError: 它的 id {} 是視窗本身指令的名稱',
    'Record over the open clip?':
        '要錄音取代目前開啟的音訊嗎？',
    'It replaces the open clip, and whatever is not saved in it is lost: the edits since it was opened or last saved, with any that Revert to original took out, or the whole take if it was recorded here and never saved.':
        '目前開啟的音訊會被取代，還沒存檔的部分就沒了：開啟或上次存檔之後的編輯（包括剛才還原掉的），或在這裡錄下、還沒存過檔的整段錄音。',
    'Open another file?':
        '要開啟另一個檔案嗎？',
    'Quit without saving?':
        '不儲存就結束嗎？',
    'Quit without saving':
        '不儲存，結束',
    'If you quit now, whatever is not saved in the open clip is lost: the edits since it was opened or last saved, with any that Revert to original took out, or the whole take if it was recorded here and never saved.':
        '現在結束，目前的音訊還沒存檔的部分就沒了：開啟或上次存檔之後的編輯（包括剛才還原掉的），或在這裡錄下、還沒存過檔的整段錄音。',
    'Quit without saving the results?':
        '不儲存檢查結果就結束嗎？',
    'Start without saving the last results?':
        '不儲存前一次的結果就開始嗎？',
    'Start without saving':
        '不儲存，開始檢查',
    'The last check took {}, and its results are in no file. The new one takes their place, and they are lost.':
        '前一次檢查花了 {}，結果還沒存成檔案，開始新的檢查就沒了。',
    'The check is done: {}.':
        '檢查跑完了：{}。',
    'The check took {}, and its results are in no file. If you quit now they are lost.':
        '這次檢查花了 {}，結果還沒存成檔案，現在結束就沒了。',
    'Stop the check and quit?':
        '還在檢查，要停止並結束嗎？',
    'Stop and quit':
        '停止並結束',
    'Stop saving and quit?':
        '結果還在存，要停止並結束嗎？',
    'The results are still being saved. If you quit now, none of these files is kept.':
        '結果還沒存完，現在結束，這次存的檔都不會留下。',
    'The check is still listing the files.':
        '還在列出檔案。',
    'The check is at {}, file {} of {}.':
        '檢查到「{}」，第 {} 支，共 {} 支。',
    'The check is at file {} of {}.':
        '檢查到第 {} 支，共 {} 支。',
    'If you quit now it stops, and what it has found is lost.':
        '現在結束就會停下來，已經找到的也沒了。',
    'Quit while recording?':
        '還在錄音，要結束嗎？',
    'Quit without the recording':
        '不要這段錄音，結束',
    'A recording is running. Close the window now and the whole of it is lost.':
        '正在錄音，現在關掉視窗，這一段就沒了。',
    'The audio cannot be changed while recording — stop the recording first, or wait for it to end.':
        '錄音時不能修改音訊 — 請先停止錄音，或等它錄完。',
    '{} finished during the recording, so its result was not applied: the audio cannot be changed until the recording ends.':
        '{}在錄音途中做完，結果沒有套用：錄音結束之前不能修改音訊。',
    '&User guide':
        '使用說明(&U)',
    'The user guide opens in your browser: {}':
        '使用說明會在瀏覽器開啟：{}',
    '&About':
        '關於(&A)',
    'Nothing to save.':
        '沒有可儲存的內容。',
    'Select a range first — Ctrl+A selects everything.':
        '請先選取一個範圍 — Ctrl+A 可全選。',
    'Nothing to export.':
        '沒有可匯出的內容。',
    'Could not write {}':
        '無法寫入 {}',
    'No edits to export yet.':
        '目前還沒有可匯出的編輯。',
    ' (and {} more, listed at the top of the script)':
        '（另有 {} 項，列在腳本開頭）',
    'Exported {} edit(s) to {}, but it will not reproduce them as it stands — {}{}':
        '已將 {} 個編輯匯出到 {}，但以目前狀態無法重現這些編輯 — {}{}',
    'Select a range to cut — Ctrl+A selects everything.':
        '請選取要剪下的範圍 — Ctrl+A 可全選。',
    'Select a range to copy.':
        '請選取要複製的範圍。',
    'The clipboard is empty.':
        '剪貼簿是空的。',
    'Select a range to delete.':
        '請選取要刪除的範圍。',
    'Splices now crossfade over {} ms.':
        '接合處現在會以 {} ms 交叉淡化。',
    'Splices are now hard cuts — expect a click at every join.':
        '接合處現在是硬切 — 每個接點都可能出現喀聲。',
    '{}  ·  {}s  ·  {} Hz  ·  {} samples':
        '{}  ·  {} 秒  ·  {} Hz  ·  {} 個樣本',
    'Stopping what is running, then quitting.':
        '正在停止執行中的工作，停好就結束。',
    'Quitting when {} finishes — a running job cannot be stopped half-way.':
        '將在{}完成後結束 — 執行中的工作無法中途停止。',
    'Quitting when {} and {} finish — a running job cannot be stopped half-way.':
        '將在{}與{}完成後結束 — 執行中的工作無法中途停止。',
    'Stopping when {} finishes — a running job cannot be stopped half-way. Ctrl+C again stops now, with the job unfinished.':
        '將在{}完成後停止 — 執行中的工作無法中途停止。再按一次 Ctrl+C 會立刻停止，工作做到哪裡就停在哪裡。',
    'Stopping when {} and {} finish — a running job cannot be stopped half-way. Ctrl+C again stops now, with the jobs unfinished.':
        '將在{}與{}完成後停止 — 執行中的工作無法中途停止。再按一次 Ctrl+C 會立刻停止，工作做到哪裡就停在哪裡。',
    '{} · {} was not opened':
        '{} · 沒有開啟 {}',
    '{} · {} was not opened; others in the Files list: {}':
        '{} · 沒有開啟 {}，其他 {} 個檔在檔案清單裡',
    'Not found: {} — left out of the Files list.':
        '找不到：{} — 沒有放進檔案清單。',
    'Not found: {} and {} more — left out of the Files list.':
        '找不到：{} 和另外 {} 個 — 沒有放進檔案清單。',
    'Not opened: {} — the window could not tell where it is on disk. Open it from the File menu instead.':
        '沒有開啟：{} — 視窗查不到它在磁碟上的位置，請改從「檔案」選單開啟。',
    'Not opened: {} and {} more — the window could not tell where they are on disk. Open them from the File menu instead.':
        '沒有開啟：{} 和另外 {} 個 — 視窗查不到它們在磁碟上的位置，請改從「檔案」選單開啟。',
    'Save failed — {}: {}':
        '儲存失敗 — {}: {}',
    'Saved as WAV, FLAC or AIFF only — {} asks for {}.':
        '只能存成 WAV、FLAC 或 AIFF — {} 指定的是 {}。',
    'Replace {}?':
        '要取代 {} 嗎？',
    'Replace':
        '取代',
    'It is the file this audio was opened from.':
        '這是這段音訊當初開啟的檔案。',
    'Export failed — {}: {}':
        '匯出失敗 — {}: {}',
    'Load an audio file first.':
        '請先載入音訊檔。',
    'Batch':
        '批次',
    'Check':
        '檢測',
    # the Survey panel
    'Files list':
        '檔案清單',
    'source':
        '來源',
    "Samples in a row at full scale that count as clipping: three is kudio's own; two or one match tools that count shorter runs.":
        '連續幾個滿刻度樣本才算削波：3 是 kudio 自己的；2 或 1 對應算得比較短的工具。',
    'show':
        '顯示',
    'Put the {} listed in the Files list':
        '把清單上的 {} 支放進單檔編輯',
    'Put the {} on the chart in the Files list':
        '把圖上的 {} 支放進單檔編輯',
    'subtract':
        '減去哪個資料夾',
    'nothing':
        '不減',
    'The files on show replace the Files list, to go through one by one with the arrow keys.':
        '顯示中的檔案取代檔案清單，可以用方向鍵一支一支看。',
    'Rate':
        '取樣率',
    'none':
        '沒有',
    'repeat':
        '重複',
    'Seconds':
        '秒',
    'Clipped':
        '削波',
    'Full scale':
        '滿刻度',
    'Flat tops':
        '平頂',
    'Grid bits':
        '格點位元',
    'Lines':
        '窄頻線',
    'Voice':
        '人聲',
    'Join':
        '接縫',
    'Spectrum diff':
        '頻譜差',
    'Findings':
        '發現',
    '{} of {} — {}':
        '第 {} 支，共 {} 支 — {}',
    'Checking {} files …':
        '正在檢查 {} 支檔案…',
    'Folder spectra':
        '資料夾頻譜',
    'Timeline':
        '時間軸',
    "Each folder's takes averaged into one spectrum, laid over each other or taken from one of them.":
        '每個資料夾的檔案平均成一條頻譜，疊在一起看，或是都減去其中一個資料夾。',
    'The takes at the time their names give, one value each, with the gaps between them.':
        '依檔名裡的時間排開每支檔，每支一個數值，並標出中間的空檔。',
    'Point at the chart to read it, drag across it to zoom in and double-click to see it all; a click on a name in the legend hides or shows it.':
        '滑鼠移到圖上會讀出數值，拖曳一段可以放大，雙擊回到全部；點圖例裡的名稱可以隱藏或顯示那一條。',
    'Nothing to draw.':
        '沒有可以畫的東西。',
    'mean power':
        '功率平均',
    'median of the takes':
        '各檔的中位數',
    'average':
        '平均方式',
    'Mean power: the loud takes weigh most, as in a model trained on the folder. Median: the typical take, which one loud take cannot move.':
        '功率平均：大聲的檔份量最重，和用這個資料夾訓練模型時一樣。中位數：典型的一支檔，單一支大聲的檔拉不動它。',
    'Take one folder\'s spectrum from the others: what one class of recording holds that the other does not.':
        '其他資料夾都減去這個資料夾的頻譜：看出一類錄音有、另一類沒有的成分。',
    'dB over {}':
        '比 {} 高出的 dB',
    'dB re full scale per Hz':
        'dB（相對滿刻度，每 Hz）',
    '{} folder(s) at another rate than the reference left out.':
        '有 {} 個資料夾的取樣率和參考資料夾不同，沒有畫出來。',
    'Band level':
        '頻段位準',
    'Nyquist':
        '奈奎斯特頻率',
    'the file name':
        '檔名',
    'when the file was written':
        '檔案寫入的時間',
    'value':
        '數值',
    'band from':
        '頻段從',
    'band to':
        '頻段到',
    'time from':
        '時間取自',
    'name pattern':
        '檔名樣式',
    'The file name: the date and time it holds. When the file was written: the take\'s end, so its length is taken off.':
        '檔名：用檔名裡的日期和時間。檔案寫入的時間：那是錄音結束的時間，所以會再減去檔案長度。',
    'A regular expression whose groups are year, month, day, hour, minute, second and, if there is one, milliseconds. Empty, it reads 20261111_143111, 2026-11-11T14:31:11 and the like.':
        '正規表示式，群組依序是年、月、日、時、分、秒，有的話再加上毫秒。留空時可以讀 20261111_143111、2026-11-11T14:31:11 這類寫法。',
    'Draw':
        '畫出',
    'time':
        '時間',
    '{} takes on the clock, {}.':
        '時間軸上有 {} 支檔，{}。',
    '{} takes on the clock, {}; {} without a time.':
        '時間軸上有 {} 支檔，{}；{} 支讀不到時間。',
    '{} gap(s), the longest {} s':
        '{} 個空檔，最長 {} 秒',
    'no gap':
        '沒有空檔',
    'the pattern needs six groups: year, month, day, hour, minute, second':
        '樣式需要六個群組：年、月、日、時、分、秒',
    'The check failed — {}':
        '檢查失敗 — {}',
    '{} files in the Files list.':
        '檔案清單裡有 {} 支檔案。',
    'No file to put in the list.':
        '沒有檔案可放進清單。',
    '{}/{} file(s) written to {}':
        '已將 {}/{} 個檔案寫入 {}',
    'Batch complete — {}/{} written, {} failed':
        '批次完成 — 已寫入 {}/{} 個，{} 個失敗',
    'Batch complete — {}/{} written, {} failed.':
        '批次完成 — 已寫入 {}/{} 個，{} 個失敗。',
    'Batch complete — {}/{} written, {} failed, {} missed the loudness target.':
        '批次完成 — 已寫入 {}/{} 個，{} 個失敗，{} 個未達響度目標。',
    'Batch complete — {}/{} written, {} missed the loudness target.':
        '批次完成 — 已寫入 {}/{} 個，{} 個未達響度目標。',
    '{} — conversion: {}':
        '{} — 轉換：{}',
    '{} — denoise: {}':
        '{} — 降噪：{}',
    '{} — levelling: {}':
        '{} — 響度調整：{}',
    '{} — reverberant copy: {}':
        '{} — 殘響副本：{}',
    '{} LU over':
        '高了 {} LU',
    '{} LU under':
        '低了 {} LU',
    'Reverberant copies: {}/{} written to {} — each file its own room, from seed {}; the same seed makes the same rooms again.':
        '殘響副本：已將 {}/{} 個寫入 {} — 每個檔案各有自己的房間，seed 為 {}；相同的 seed 會再產生相同的房間。',
    'within ±{} LU of {} LUFS, true peak at or under {} dBTP':
        '在 {1} LUFS 的 ±{0} LU 內，true peak 不超過 {2} dBTP',
    'Loudness, read back from disk: {} of {} file(s) {}. {} — listed below.':
        '從磁碟讀回的響度：{} / {} 個檔案{}。{} — 列於下方。',
    'a reverberant pass needs a seed; draw one first':
        '殘響處理需要 seed；請先抽一個',
    'too short to measure — {} s, and BS.1770 needs {} s':
        '太短無法量測 — {} 秒，而 BS.1770 需要 {} 秒',
    'silent — there is no level to raise':
        '靜音 — 沒有音量可以拉高',
    '; {} LU short':
        '；差 {} LU',
    'clipped at full scale — {} LUFS needs a peak above 0 dBFS{}':
        '在滿刻度削波 — {} LUFS 需要高於 0 dBFS 的峰值{}',
    'peaks at {} dBFS — kept in a float file, clipped in any fixed-point copy':
        '峰值 {} dBFS — 浮點檔案可保留，任何定點格式的副本都會削波',
    'true peak {} dBTP, over the {} dBTP ceiling':
        'true peak {} dBTP，超過 {} dBTP 上限',
    'input folder':
        '輸入資料夾',
    'output folder':
        '輸出資料夾',
    'downmix to mono':
        '混為單聲道',
    'trim leading/trailing silence':
        '修剪開頭與結尾的靜音',
    'Peak scales by the loudest sample, which says nothing about how\nloud a file sounds: one stray transient normalises a whole clip\nto a whisper. LUFS (ITU-R BS.1770) levels by perceived loudness,\nwhich is what a dataset of mixed sources actually needs.':
        '峰值正規化依最大的樣本縮放，這與檔案聽起來多大聲無關：\n一個突發的瞬態就會把整段音訊正規化成耳語。LUFS（ITU-R BS.1770）\n依感知響度調整，這才是混合來源的資料集真正需要的。',
    'How far from the target a file may land and still count as on\nit. 1 LU is what `kudio loudness --target` allows.':
        '檔案落點離目標多遠仍算達標。\n1 LU 是 `kudio loudness --target` 允許的範圍。',
    "The true-peak ceiling. A quiet file levelled up can be at the\ntarget with its waveform overshooting full scale between the\nsamples, and that clips in the next converter or codec it meets.\n-1 dBTP is EBU R 128's ceiling.":
        'true peak 上限。被拉高音量的安靜檔案可能響度達標，\n但波形在樣本之間超出滿刻度，遇到下一個轉換器或編解碼器時就會削波。\n-1 dBTP 是 EBU R 128 的上限。',
    'Denoise every file on the way through (kudio.enhance_folder).\nA separate pass from the conversion, because it reads the whole\nfile to estimate the noise — and because a folder of already-clean\naudio comes out worse, not better.':
        '在處理過程中為每個檔案降噪（kudio.enhance_folder）。\n這是與轉換分開的一輪，因為它要讀取整個檔案來估計雜訊 —\n而且一個本來就乾淨的資料夾，處理後只會更差，不會更好。',
    'Reverberant copy — keep the dry tree too':
        '殘響副本 — 同時保留乾聲樹',
    'Write every converted file again, in a room, to a second tree\nwith the same layout. The dry files stay where they are, so the\ntwo pair by path: input and target for dereverberation, or two\nconditions of one corpus.':
        '把每個轉換後的檔案在一個房間中再寫一次，存到結構相同的\n第二棵樹。乾聲檔案留在原處，所以兩者可依路徑配對：\n作為去殘響的輸入與目標，或同一語料庫的兩種條件。',
    'How long the tail takes to fall 60 dB. A treated studio is under\n0.3 s, a living room around 0.5, a hall over 1.5.':
        '殘響尾巴衰減 60 dB 所需的時間。處理過的錄音室低於 0.3 秒，\n客廳約 0.5 秒，音樂廳超過 1.5 秒。',
    'Direct-to-reverberant ratio — distance, in a readable unit.\nA close microphone is +10 dB or more; a metre or two away is\naround 0; the far end of a hall is negative.':
        '直達聲與殘響比 — 以容易理解的單位表示距離。\n近距離麥克風為 +10 dB 以上；一兩公尺外約為 0；\n音樂廳的遠端則是負值。',
    "Every file gets a room of its own, drawn from this seed and the\nfile's path, so the same seed rebuilds the same rooms. Random\ndraws one at Run, and the result says which.":
        '每個檔案都有自己的房間，由這個 seed 與檔案路徑決定，\n所以相同的 seed 會重建相同的房間。選擇隨機時會在執行時\n抽一個，結果中會註明是哪一個。',
    'beside the output: <output>{}':
        '位於輸出旁：<output>{}',
    'Run':
        '執行',
    'Batch conversion':
        '批次轉換',
    'Converting …':
        '轉換中…',
    'Noise floor down {} dB on average — a measurement of what was removed, not of whether it sounds better. Open one and listen.':
        '底噪平均降低 {} dB — 這是量測去除了多少，不代表聽起來更好。請開一個來聽聽看。',
    'Levelled to {} LUFS after the denoise pass, which takes level out with the noise.':
        '已在降噪之後調整到 {} LUFS，因為降噪會連同雜訊拿掉一些音量。',
    'Peak-normalised to {} after the denoise pass, which takes level out with the noise.':
        '已在降噪之後把峰值正規化到 {}，因為降噪會連同雜訊拿掉一些音量。',
    ', {} missed the loudness target':
        '，{} 個未達響度目標',
    'Loudness, read back from disk: all {} file(s) {}.':
        '從磁碟讀回的響度：全部 {} 個檔案{}。',
    'Batch failed — {}':
        '批次失敗 — {}',
    'too short to measure — BS.1770 needs {} s, so it was not written':
        '太短無法量測 — BS.1770 需要 {} 秒，因此沒有寫出',
    'could not be read back — {}':
        '無法讀回 — {}',
    'true peak ≤':
        'true peak ≤',
    # the Batch form's own labels; sr, subtype, top_db and the rest are
    # kudio's names and stay as they are
    'input':
        '輸入',
    'output':
        '輸出',
    'check':
        '檢查',
    'within':
        '容許',
    'to':
        '存到',
    "Output mirrors the input's folder structure, so two files with the same name in different subfolders do not collide. Existing files are renamed rather than overwritten (kudio.check_file).":
        '輸出會保留輸入的資料夾結構，所以不同子資料夾中的同名檔案不會互相衝突。既有檔案會被重新命名而不是覆寫（kudio.check_file）。',
    'With a LUFS target every written file is read back and measured, and the ones that did not get there are listed with the reason.':
        '設定 LUFS 目標時，每個寫出的檔案都會被讀回並量測，未達標的檔案會連同原因列出。',
    'Running…':
        '執行中…',
    'Select a valid input folder.':
        '請選擇有效的輸入資料夾。',
    'Select an output folder.':
        '請選擇輸出資料夾。',
    'The reverberant copies need a folder of their own — not the output folder, nor one inside it or around it.':
        '殘響副本需要自己的資料夾 — 不能是輸出資料夾，也不能在它裡面或包住它。',
    'A batch job is already running.':
        '已有批次工作在執行中。',
    '… and {} more':
        '… 另有 {} 個',
    '{} failed:':
        '{} 個失敗：',
    '{} could not get there':
        '{} 個未能達標',
    '{} got there with too little headroom':
        '{} 個達標但餘裕不足',
    '{} could not get there and {} got there with too little headroom':
        '{} 個未能達標，{} 個達標但餘裕不足',
    'could not get there':
        '未能達標',
    'on target, too little headroom':
        '已達標，但餘裕不足',
    'could not get there:':
        '未能達標：',
    'on target, too little headroom:':
        '已達標，但餘裕不足：',
    '\n\n{} failed:\n':
        '\n\n{} 個失敗：\n',
    ' and ':
        ' 與',
    'Add files…':
        '加入檔案…',
    'Remove':
        '移除',
    'Clear':
        '清除',
    'Added {} file(s).':
        '已加入 {} 個檔案。',
    'none — a real recording has no clean version':
        '無 — 真實錄音沒有乾淨版本',
    "the original, before this session's edits":
        '原始音訊（本次工作階段編輯之前）',
    'a file…':
        '檔案…',
    'gain rules, one noise estimator':
        '增益規則（固定一種雜訊估計器）',
    'noise estimators, one gain rule':
        '雜訊估計器（固定一種增益規則）',
    'everything — the full grid':
        '全部 — 完整網格',
    'floor dBFS':
        '底噪 dBFS',
    'Compare':
        '比較',
    'The {} moved this clip more than the {} did ({} dB against {} dB).':
        '這段音訊受{}的影響比{}大（{} dB 對 {} dB）。',
    'no reference file selected':
        '未選擇參考檔案',
    'Browse…':
        '瀏覽…',
    'Which axis to vary. Enhancement is two choices — a gain rule and a noise estimator — and which of them moves the result more depends on the recording; the full grid measures both and says which it was for this clip.':
        '要變動哪一個軸。增強包含兩個選擇 — 增益規則與雜訊估計器 — 哪一個對結果影響較大要看錄音；完整網格兩者都會量，並說明這一段是哪一個。',
    'optional: a kudioenhance run directory':
        '選用：kudioenhance 的執行目錄',
    'optional: a run directory, or published weights: {}':
        '選用：執行目錄，或已發布的權重：{}',
    "Rank a trained model, a run directory or the name of published weights, in the same table as the statistical methods. 'Is the model actually better than log-MMSE' is not a question two separate printouts answer.":
        '把訓練好的模型（執行目錄，或已發布權重的名稱）與統計式方法排在同一張表裡。「模型真的比 log-MMSE 好嗎」不是兩份分開的輸出能回答的問題。',
    'PESQ / STOI (slow; PESQ needs kudio[pesq])':
        'PESQ / STOI（較慢；PESQ 需要 kudio[pesq]）',
    'compare only the selected range':
        '只比較選取範圍',
    'Faster, and lets you judge one difficult passage. Noise estimation sees only that range, which is a real difference in the result.':
        '較快，也能讓你評判某一段困難的片段。雜訊估計只看得到那個範圍，這會讓結果確實不同。',
    'Run comparison':
        '執行比較',
    '♪  Audition':
        '♪  試聽',
    'Apply this one':
        '套用這一個',
    'Save all…':
        '全部儲存…',
    'Reference':
        '參考訊號',
    'File':
        '檔案',
    'Gain rule':
        '增益規則',
    'Noise estimate':
        '雜訊估計',
    'Learned model':
        '學習式模型',
    'Select the clean reference':
        '選擇乾淨的參考訊號',
    'Running {} combination(s) …':
        '正在執行 {} 種組合…',
    'Comparison failed — {}':
        '比較失敗 — {}',
    'Comparison finished — {}/{} combination(s) succeeded.':
        '比較完成 — {}/{} 種組合成功。',
    'The gain rule and the noise estimator moved this clip about equally ({} dB against {} dB), so neither is the one to spend the effort on.':
        '增益規則與雜訊估計器對這段音訊的影響差不多（{} dB 對 {} dB），所以兩者都不特別值得花力氣。',
    'noise estimator':
        '雜訊估計器',
    'gain rule':
        '增益規則',
    'Applied {}. A/B it against the original with Ctrl+B.':
        '已套用 {}。用 Ctrl+B 與原始音訊做 A/B 比較。',
    'Save every result to':
        '將所有結果儲存到',
    'Wrote {} file(s) to {}':
        '已將 {} 個檔案寫入 {}',
    'Select a kudioenhance run directory':
        '選擇 kudioenhance 執行目錄',
    'Every method sees identical audio and identical framing, so the differences are the methods. Click a row to hear it — a low noise floor is easiest to reach by deleting the speech too.\n\nThese are for noisy audio. The cleaner the recording, the less noise there is to take out and the more the distortion a method adds can cost: on a clean one the weaker methods measure worse than doing nothing, and with a clean reference the ΔSNR column shows which. They also need to hear the noise on its own: a clip with no pauses gives the noise estimator almost nothing to work from.':
        '每種方法看到的音訊與分幀完全相同，所以差異都來自方法本身。點一列即可試聽 — 要達到很低的底噪，最簡單的方式就是連語音一起刪掉。\n\n這些方法適用於含噪音訊。錄音越乾淨，可去除的雜訊越少，方法本身帶來的失真代價就越明顯：在乾淨的錄音上，較弱的方法量起來會比不處理還差；有乾淨的參考訊號時，ΔSNR 那一欄會顯示是哪幾個。它們也需要聽到單獨的雜訊：沒有停頓的音訊幾乎無法讓雜訊估計器發揮。',
    'Comparing…':
        '比較中…',
    'This session has no original to compare against.':
        '此工作階段沒有可比較的原始音訊。',
    'Too short to compare — select at least 512 samples.':
        '太短無法比較 — 請選取至少 512 個樣本。',
    'A comparison is already running.':
        '已有比較在執行中。',
    'The audio changed while the comparison ran, so its results describe audio that is no longer there — run it again.':
        '比較執行期間音訊被改動了，所以結果描述的是已不存在的音訊 — 請重新執行。',
    'Every method failed.':
        '所有方法都失敗了。',
    'Comparison finished — nothing succeeded.':
        '比較完成 — 沒有任何一項成功。',
    'No reference, so there is no quality score. The quietest residue is <b>{} + {}</b> at {} dBFS — which is also what you get by deleting the speech. Audition before believing it.':
        '沒有參考訊號，所以沒有品質分數。殘留最小的是 <b>{} + {}</b>，為 {} dBFS — 這也正是把語音刪掉會得到的結果。相信之前請先試聽。',
    'Select one row to apply it.':
        '請選一列來套用。',
    '♪  Audition A→B':
        '♪  試聽 A→B',
    'Auditioning {} — nothing has been committed.':
        '試聽中：{} — 尚未提交任何變更。',
    'Select a reference file first.':
        '請先選擇參考檔案。',
    '<b>No method beat leaving it alone</b> — the closest was {} + {} at {} dB ΔSNR. That usually means the reference is not clean: scoring against the noisy recording measures how much you changed it, not whether you improved it.':
        '<b>沒有任何方法勝過不處理</b> — 最接近的是 {} + {}，ΔSNR 為 {} dB。這通常表示參考訊號不乾淨：拿含噪錄音評分，量到的是你改動了多少，而不是有沒有改善。',
    ' — nothing has been committed.':
        ' — 尚未提交任何變更。',
    'Saved {} of {} — {}: {}':
        '已儲存 {} / {} — {}: {}',
    'Best against the reference: <b>{} + {}</b> at {} dB SI-SDR, {} dB better than leaving it alone.':
        '相對於參考訊號最佳：<b>{} + {}</b>，SI-SDR {} dB，比不處理好 {} dB。',
    'Best against the reference: <b>{} + {}</b> at {} dB SI-SDR, though at {} dB ΔSNR it did not beat leaving it alone.':
        '相對於參考訊號最佳：<b>{} + {}</b>，SI-SDR {} dB，但 ΔSNR 為 {} dB，沒有勝過不處理。',
    'Best against the reference: <b>{} + {}</b> at {} dB SI-SDR.':
        '相對於參考訊號最佳：<b>{} + {}</b>，SI-SDR {} dB。',
    '<b>{} + {}</b> beat leaving it alone by the most, {} dB ΔSNR.':
        '勝過不處理最多的是 <b>{} + {}</b>，ΔSNR {} dB。',
    'No learned row: {} is not a folder.':
        '沒有學習式模型那一列：{} 不是資料夾。',
    'No learned row: {} is neither a folder nor published weights ({}).':
        '沒有學習式模型那一列：{} 既不是資料夾，也不是已發布的權重（{}）。',
    'Auditioning ':
        '試聽中：',
    'Effects':
        '效果',
    '{} s at {} Hz, direct sound at {} ms — applied from there':
        '{} 秒，{} Hz，直達聲在 {} ms — 從那裡開始套用',
    '{} s at {} Hz, direct sound at {} ms':
        '{} 秒，{} Hz，直達聲在 {} ms',
    '♪  Preview':
        '♪  預覽',
    'Hear the effect on the selection without applying it.\nLoops, and re-renders as you change the parameters.':
        '試聽效果套用在選取範圍上的結果而不實際套用。\n會循環播放，並在你調整參數時重新算繪。',
    'Apply':
        '套用',
    'Undo':
        '復原',
    'Revert to original':
        '還原為原始音訊',
    'Effect':
        '效果',
    'zero-phase (no time shift)':
        '零相位（無時間偏移）',
    ' semitones':
        ' 半音',
    'The same seed is the same room, so a dataset built from it can\nbe rebuilt. -1 draws a new one each time.':
        '相同的 seed 就是相同的房間，所以用它建立的資料集可以重建。\n-1 表示每次都抽一個新的。',
    'pick an impulse response .wav …':
        '選擇脈衝響應 .wav …',
    'start at the direct sound':
        '從直達聲開始',
    'A measured response begins with the time the sound took to reach\nthe microphone. Left in, it delays the audio by that much, and a\nprocessed selection comes back late against its neighbours.\nThis starts the response at its loudest sample, which is the\ndirect sound in any ordinary room -- where kudio.rir puts it.':
        '量測到的響應開頭是聲音傳到麥克風所花的時間。\n若保留，音訊會被延遲同樣的時間，處理過的選取範圍會比前後晚出現。\n這個選項讓響應從最大的樣本開始，在一般房間中那就是直達聲\n — 也就是 kudio.rir 放置它的位置。',
    'G.711 companding. `none` band-limits and resamples without it,\nwhich separates what the line did from what the codec did.':
        'G.711 壓擴。`none` 只做頻帶限制與重新取樣而不壓擴，\n可以把線路造成的影響與編解碼器造成的影響分開。',
    'Add triangular dither, two steps wide, before rounding. It raises\nthe noise floor and decorrelates the error from the signal,\nwhich is what stops quiet passages sounding granular.':
        '在量化前加入兩個步階寬的三角形抖動。它會提高底噪，\n並讓誤差與訊號去相關，這能避免安靜段落聽起來有顆粒感。',
    'Fraction of packets to drop. Achieved exactly, so a corpus\nlabelled 5% carries 5%.':
        '要丟棄的封包比例。會精確達成，所以標示 5% 的語料庫\n就真的有 5%。',
    'Packet length. 20 ms is G.711 over RTP. The loss rate is a\nfraction of packets, so this changes whether the damage arrives\nas many short holes or a few long ones — not how much of it.':
        '封包長度。20 ms 是 RTP 上的 G.711。遺失率是封包的比例，\n所以這改變的是損壞以許多短洞還是少數長洞的形式出現 —\n而不是損壞的總量。',
    ' pkt':
        ' 個封包',
    'Mean run length. Real links lose packets in runs — a fade, a\nqueue overflowing — and a run is far harder to conceal than the\nsame packets scattered about, because there is no recent speech\nleft to repeat.\n\n`independent` is not runs of 1: independent draws land side by\nside sometimes, so they already average 1/(1-loss) — 1.05\npackets at 5%. Asking for 1 is asking for something less\nclustered than leaving it alone.':
        '平均連續長度。真實鏈路會成串遺失封包 — 訊號衰落、佇列溢位 —\n而一串遺失遠比同樣數量的分散遺失難以補償，\n因為已經沒有最近的語音可以重複。\n\n`independent` 並不是長度 1：獨立的抽樣有時會相鄰，\n所以平均已是 1/(1-loss) — 在 5% 時為 1.05 個封包。\n要求 1 等於要求比不設定還要分散。',
    "`hold` repeats the last packet that arrived, the crudest\nconcealment a decoder does. Whether it measures better or worse\nthan a hole is decided by whether the repeat lands in phase —\nan accident of the talker's pitch against the packet length —\nso a waveform metric cannot choose a concealment strategy.\n\nAcross a burst it tiles one 20 ms packet over the whole gap,\nand there it is unambiguously worse.":
        '`hold` 會重複最後一個收到的封包，這是解碼器最粗糙的補償方式。\n它量起來比空洞好還是差，取決於重複的內容是否剛好同相 —\n那是說話者音高與封包長度之間的巧合 —\n所以波形指標無法用來選擇補償策略。\n\n遇到成串遺失時，它會把一個 20 ms 的封包鋪滿整個空洞，\n此時就明顯更差。',
    'pick a noise .wav …':
        '選擇雜訊 .wav …',
    'Save segments…':
        '儲存片段…',
    'Write each non-silent segment as its own .wav.':
        '把每個非靜音片段各自寫成一個 .wav。',
    'Select a noise file':
        '選擇雜訊檔',
    'Select an impulse response':
        '選擇脈衝響應',
    ' — applied from there':
        ' — 從那裡開始套用',
    'Applied {}':
        '已套用 {}',
    'Save segments to':
        '將片段儲存到',
    'Wrote {} segment(s) to {}':
        '已將 {} 個片段寫入 {}',
    'Applies to the selected range when there is a selection, otherwise to the whole clip. Every Apply is undoable — Preview does not change anything at all.':
        '有選取範圍時套用到選取範圍，否則套用到整段音訊。每次套用都可以復原 — 預覽則完全不會改變任何東西。',
    '{} is silent — there is no room in it to apply.':
        '{} 是靜音 — 裡面沒有房間可以套用。',
    'no noise file selected':
        '未選擇雜訊檔',
    '{} segment(s)':
        '{} 個片段',
    "split_on_silence → {} segment(s), {}s of non-silent audio (nothing modified) — 'Save segments…' writes them out":
        'split_on_silence → {} 個片段，共 {} 秒非靜音音訊（未修改任何內容）— 用「儲存片段…」寫出',
    'Run split_on_silence first.':
        '請先執行 split_on_silence。',
    'Nothing to undo.':
        '沒有可復原的動作。',
    'Nothing to redo.':
        '沒有可重做的動作。',
    'No original to revert to.':
        '沒有可還原的原始音訊。',
    '{} does not change the audio, so there is nothing to preview.':
        '{} 不會改變音訊，所以沒有東西可以預覽。',
    'Could not read {} — {}: {}':
        '無法讀取 {} — {}: {}',
    '{}\ncannot be measured — {}':
        '{}\n無法量測 — {}',
    'no impulse response loaded':
        '未載入脈衝響應',
    'the impulse response is at {} Hz and the audio at {} Hz':
        '脈衝響應為 {} Hz，而音訊為 {} Hz',
    '{} failed — {}: {}':
        '{} 失敗 — {}: {}',
    'Preview failed — {}: {}':
        '預覽失敗 — {}: {}',
    'Plays the selection backwards.':
        '反向播放選取範圍。',
    'Subtracts the mean, per channel. An offset that drifts over a long recording is a very low frequency — use highpass for that.':
        '減去平均值（逐聲道）。在長時間錄音中漂移的偏移屬於極低頻 — 那種情況請用 highpass。',
    "Measured against this recording's own noise floor, so it survives a room trim_silence cannot handle.":
        '以這段錄音自己的底噪為基準量測，所以 trim_silence 處理不了的房間它也能應付。',
    'Learned models need the kudioenhance package and PyTorch: pip install "kudiostudio[enhance]" installs both':
        '學習式模型需要 kudioenhance 套件與 PyTorch：執行 pip install "kudiostudio[enhance]" 就會兩個一起安裝',
    'Enhance':
        '增強',
    'trad_enhance (fixed spectral subtraction)':
        'trad_enhance（固定頻譜減法）',
    'learned model (kudioenhance)':
        '學習式模型（kudioenhance）',
    'Analysis frame. Longer frames resolve the noise better and smear transients more.':
        '分析幀。較長的幀能更準確地解析雜訊，但會讓瞬態更模糊。',
    'run directory from kudioenhance, e.g. runs/exp1':
        'kudioenhance 的執行目錄，例如 runs/exp1',
    'run directory, or published weights: {}':
        '執行目錄，或已發布的權重：{}',
    "resample to the model's rate if they differ":
        '若取樣率不同，重新取樣到模型的取樣率',
    'The clip is resampled to the rate the model was trained at, then the result is resampled back, so the session keeps its own rate.':
        '音訊會先重新取樣到模型訓練時的取樣率，結果再取樣回來，所以工作階段保有原本的取樣率。',
    'Hear the denoise without committing it. Runs on the whole clip,\nexactly as Denoise will, then loops the selected part.':
        '試聽降噪結果而不提交。會像「降噪」一樣處理整段音訊，\n然後循環播放選取的部分。',
    'Denoise':
        '降噪',
    'Method':
        '方法',
    'How much it changed the input':
        '對輸入的改變程度',
    'Rendering a preview of {} …':
        '正在算繪 {} 的預覽…',
    'Previewing — nothing has been committed.':
        '預覽中 — 尚未提交任何變更。',
    'Preview failed — {}':
        '預覽失敗 — {}',
    'Running {} …':
        '正在執行 {}…',
    'SNR {} dB   ·   SI-SDR {} dB   ·   segSNR {} dB\nThese measure the distance from the audio as it was before this run — they are not quality scores, and a good denoise moves them away from zero. For quality, use the Metrics panel with a clean reference.':
        'SNR {} dB   ·   SI-SDR {} dB   ·   segSNR {} dB\n這些量的是與本次執行前音訊的差距 — 它們不是品質分數，好的降噪會讓它們遠離零。要評估品質，請在「指標」面板搭配乾淨的參考訊號使用。',
    '{} finished.':
        '{} 完成。',
    'The audio changed while {} ran, so its result was dropped: it was made from the audio before the change. Run it again.':
        '{} 執行期間音訊被改動了，所以結果已捨棄：它是從改動之前的音訊算出來的。請重新執行。',
    '{} failed — {}':
        '{} 失敗 — {}',
    'this model was trained at {} Hz but the clip is {} Hz — enable resampling, or convert it in the Batch panel':
        '此模型以 {} Hz 訓練，但音訊為 {} Hz — 請啟用重新取樣，或在「批次」面板轉換',
    'Denoising always processes the whole clip — noise estimation needs the full signal. Preview does the same, then loops whatever is selected, and commits nothing.':
        '降噪一律處理整段音訊 — 雜訊估計需要完整的訊號。預覽也一樣，之後循環播放選取的部分，且不提交任何變更。',
    "kudioenhance is installed — point 'run_dir' at a directory it produced (it holds the model, its normalisation statistics and the STFT geometry they were trained with), or type the name of weights it publishes, downloaded the first time they are used.":
        '已安裝 kudioenhance — 把「run_dir」指向它產生的目錄（裡面有模型、正規化統計量，以及訓練時使用的 STFT 參數），或輸入它發布的權重名稱，第一次使用時會下載。',
    'Denoising…':
        '降噪中…',
    'learned model ({})':
        '學習式模型（{}）',
    'A denoising job is already running.':
        '已有降噪工作在執行中。',
    'noise estimate':
        '雜訊估計',
    "Minima-controlled recursive averaging: tracks the noise while speech is present, by watching each bin's running minimum. The general-purpose choice, and what trad_enhance uses. It starts from the opening frame, so after a quiet opening it can leave noise in some bins for the first second or two.":
        'MCRA（minima-controlled recursive averaging）：看每個頻率格的移動最小值，所以有人說話時也能繼續追蹤雜訊。一般情況選它就好，trad_enhance 用的也是它。它從第一幀開始估計，所以開頭安靜的錄音，前一兩秒可能有些頻率格還留著雜訊。',
    'A low quantile of each bin over the whole file, scaled to the mean of steady noise (the 15th percentile of noise power is 0.16 of its mean, 7.9 dB low). Offline only — it needs to see the future — and usually the most accurate of these when the noise is steady and the file is not one continuous shout.':
        '每個頻率格在整個檔案上的一個低分位數，再放大到穩定雜訊的平均值（雜訊功率的第 15 百分位數是平均值的 0.16 倍，低了 7.9 dB）。它要看到後面的聲音，所以只能離線用；雜訊穩定、檔案又不是從頭吼到尾時，通常是這幾種裡最準的。',
    'Average of the first few frames, assumed to be room tone. Exact when that is true and badly wrong when it is not.':
        '前幾幀的平均，假設那是房間底噪。真的是底噪時很準，不是的時候就錯得離譜。',
    'Running minimum over a sliding window, bias-compensated. Follows non-stationary noise faster than MCRA and is noisier.':
        '滑動視窗內的移動最小值，並補償它的偏差。追蹤變動的雜訊比 MCRA 快，代價是估計值跳動得比較厲害。',
    'Choose an effect':
        '選一個效果',
    'Compare ways of denoising':
        '比較幾種降噪的做法',
    'Open a manifest':
        '開一份 manifest',
    'Pitch over time':
        '音高隨時間的變化',
    'Record from a microphone':
        '用麥克風錄音',
    'Mix speech with noise':
        '把語音和雜訊混在一起',
    'Select a kudioenhance run directory first.':
        '請先選擇 kudioenhance 執行目錄。',
    'Select a kudioenhance run directory, or type the name of published weights ({}), first.':
        '請先選擇 kudioenhance 執行目錄，或輸入已發布權重的名稱（{}）。',
    'Manifest (*.json);;All files (*)':
        'Manifest (*.json);;所有檔案 (*)',
    'Manifest':
        'Manifest',
    'Every one of the {} combinations has rows, but unevenly — {} to {} each.':
        '全部 {} 種組合都有資料列，但不平均 — 每種 {} 到 {} 列。',
    'Loop the {} file without loading it.':
        '循環播放 {} 檔案而不載入。',
    'Nothing to cover.':
        '沒有可涵蓋的內容。',
    '{} of {} noise × SNR combinations have no rows, although {} rows are enough to cover every one. One run never leaves holes like that: rows have gone missing, or this manifest is more than one run.':
        '{} / {} 種 雜訊 × SNR 組合沒有資料列，雖然 {} 列已足以涵蓋全部。單次執行不會留下這種缺口：有資料列遺失了，或這份 manifest 不只一次執行。',
    '{} of {} noise × SNR combinations have no rows, although {} rows per room are enough to cover every one. One run never leaves holes like that: rows have gone missing, or this manifest is more than one run.':
        '{} / {} 種 雜訊 × SNR 組合沒有資料列，雖然每個房間 {} 列已足以涵蓋全部。單次執行不會留下這種缺口：有資料列遺失了，或這份 manifest 不只一次執行。',
    '{} of {} noise × SNR combinations have no rows — {} rows in {} rooms are {} per room, and each room repeats the same combinations, so they cannot cover {}; in reg mode that takes at least {} clean files.':
        '{} / {} 種 雜訊 × SNR 組合沒有資料列 — {} 列分在 {} 個房間，每個房間 {} 列，而每個房間重複的是同樣的組合，所以涵蓋不了 {} 種；在 reg 模式下至少需要 {} 個乾淨檔案。',
    'Every one of the {} combinations has {} row(s).':
        '全部 {} 種組合都有 {} 列。',
    'Every one of the {} combinations has {} or {} rows.':
        '全部 {} 種組合都有 {} 或 {} 列。',
    'not on disk: {}':
        '不在磁碟上：{}',
    'no manifest open':
        '未開啟 manifest',
    'Open…':
        '開啟…',
    'Reload':
        '重新載入',
    'Read the manifest again and look for every file again — after a synthesis run has rewritten it, or a folder has been moved back.':
        '重新讀取 manifest 並再次尋找每個檔案 — 用於合成執行改寫了它之後，或資料夾被移回原位之後。',
    'Open a manifest.json — the Synthesize panel writes one beside every corpus.':
        '開啟 manifest.json — 「合成」面板會在每個語料庫旁寫出一份。',
    'only rows with a file missing':
        '只顯示有檔案遺失的列',
    'Open':
        '開啟',
    "Load this row's noisy file into the session, as File → Open would. Double-clicking a row does the same.":
        '把這一列的 noisy 檔案載入工作階段，就像「檔案 → 開啟」一樣。雙擊一列也有相同效果。',
    'Rows per noise × SNR among the rows shown. Double-click a cell to show just those rows.':
        '目前顯示的列中，每種 雜訊 × SNR 的列數。雙擊格子即可只顯示那些列。',
    'Rows per noise × SNR':
        '每種 雜訊 × SNR 的列數',
    'Reading {} and looking for its files …':
        '正在讀取 {} 並尋找其檔案…',
    '{} row(s)':
        '{} 列',
    'Could not read {} — {}':
        '無法讀取 {} — {}',
    'Select a row to hear it.':
        '請選一列來試聽。',
    'This row has no target — the corpus was written without reverberant targets.':
        '這一列沒有 target — 這個語料庫寫出時沒有殘響目標音。',
    'Not on disk: {}':
        '不在磁碟上：{}',
    'Auditioning the {} file, {} — nothing has been loaded.':
        '試聽 {} 檔案 {} — 未載入任何東西。',
    '{} of {} noise × SNR combinations have no rows — {} row(s) cannot cover {} combinations; in reg mode that takes at least {} clean files.':
        '{} / {} 種 雜訊 × SNR 組合沒有資料列 — {} 列無法涵蓋 {} 種組合；在 reg 模式下至少需要 {} 個乾淨檔案。',
    'paths shown relative to {}':
        '路徑相對於 {} 顯示',
    'not on disk: {}, looked for under {}':
        '不在磁碟上：{}，已在 {} 下尋找',
    "Relative paths are looked for under the current folder, then the manifest's folder and the folders above it. Auditioning plays a file without loading it; Open loads the noisy one for editing.":
        '相對路徑會先在目前資料夾下尋找，再找 manifest 所在的資料夾與其上層資料夾。試聽會播放檔案而不載入；「開啟」會載入 noisy 檔案以供編輯。',
    'A manifest is still being read.':
        '仍在讀取 manifest。',
    'Reading…':
        '讀取中…',
    '{} with a file missing':
        '{} 列有檔案遺失',
    'relative paths found under {}':
        '相對路徑在 {} 下找到',
    '{} — {} row(s).':
        '{} — {} 列。',
    '{} — {} row(s), {} with a file missing.':
        '{} — {} 列，{} 列有檔案遺失。',
    'showing {} of {}':
        '顯示 {} / {}',
    "Rows with a file missing, per noise × SNR: {} in all. Untick 'only rows with a file missing' for the corpus's own coverage.":
        '每種 雜訊 × SNR 中有檔案遺失的列：共 {} 列。取消勾選「只顯示有檔案遺失的列」即可看語料庫本身的覆蓋情況。',
    'Select a row first.':
        '請先選一列。',
    '{} is not on disk — nothing to open.':
        '{} 不在磁碟上 — 沒有東西可開啟。',
    'row {}: {} is {}, expected a path':
        '第 {} 列：{} 是 {}，應為路徑',
    'row {}: {} is {}, expected text or null':
        '第 {} 列：{} 是 {}，應為文字或 null',
    'row {}: {} is {}, expected a number or null':
        '第 {} 列：{} 是 {}，應為數字或 null',
    'every file on disk':
        '每個檔案都在磁碟上',
    'Could not play {} — {}: {}':
        '無法播放 {} — {}: {}',
    'Metrics':
        '指標',
    'Original (before edits)':
        '原始音訊（編輯之前）',
    'File…':
        '檔案…',
    'pip install "kudio[pesq]" (builds from source: needs a C compiler — on Windows, the MSVC Build Tools)':
        'pip install "kudio[pesq]"（從原始碼編譯：需要 C 編譯器 — 在 Windows 上需要 MSVC Build Tools）',
    'could not be computed for this pair':
        '這一對無法計算',
    'Line up with the reference first':
        '先與參考訊號對齊',
    'Every metric here but PESQ compares sample i of one signal with\nsample i of the other. A clip scored against itself reads +145 dB; one\nsample of delay costs 134 of them, and a millisecond scores worse\nthan not processing at all — with nothing in the number to say\nwhich of the two happened.\n\nThe delay is measured and reported either way. This decides\nwhether it is taken out before scoring.':
        '這裡除了 PESQ，每個指標都是拿一個訊號的第 i 個樣本與另一個的第 i 個樣本比較。\n一段音訊拿自己評分會得到 +145 dB；延遲一個樣本就少掉 134 dB，\n延遲一毫秒的分數比完全不處理還差 — 而數字本身\n無法告訴你是哪一種情況。\n\n延遲無論如何都會被量測並回報。這個選項決定\n評分前是否先把它去除。',
    'Evaluate':
        '評估',
    'Against a clean reference':
        '與乾淨參考訊號比較',
    'Which PESQ scale the table reports.\n\nMOS-LQO is what kudio reports by default. raw P.862 is the\nnarrowband score before the P.862.1 mapping. The two are\ndifferent scales, not different roundings: raw 2.03 is about\n1.66 MOS-LQO. Papers quote both, so check which one a paper used.':
        '表格回報的 PESQ 尺度。\n\nMOS-LQO 是 kudio 預設回報的分數。raw P.862 是\n經過 P.862.1 映射之前的窄頻分數。兩者是不同的尺度，\n不是不同的捨入方式：raw 2.03 大約等於 1.66 MOS-LQO。\n論文兩種都有人用，比較之前先確認對方用的是哪一種。',
    'PESQ scale':
        'PESQ 尺度',
    'Inspect this audio':
        '檢查這段音訊',
    'Predict opinion score (DNSMOS)':
        '預測主觀分數（DNSMOS）',
    'ITU-T P.835: what a listener would say, with no reference.\nNeeds onnxruntime and the DNS-Challenge weights, which kudio\ndoes not ship.':
        'ITU-T P.835：不需參考訊號，預測聽者會怎麼評價。\n需要 onnxruntime 與 DNS-Challenge 權重，kudio\n沒有隨附。',
    'No reference needed':
        '不需要參考訊號',
    'Running DNSMOS …':
        '正在執行 DNSMOS…',
    'DNSMOS — {}':
        'DNSMOS — {}',
    'DNSMOS unavailable — see the panel for what is missing.':
        'DNSMOS 無法使用 — 缺少的項目請見面板說明。',
    'n/a (shorter than 400 ms)':
        '不適用（短於 400 ms）',
    'Inspection complete.':
        '檢查完成。',
    'not installed':
        '未安裝',
    'not defined at {} Hz (PESQ is 8 or 16 kHz)':
        '在 {} Hz 下沒有定義（PESQ 僅支援 8 或 16 kHz）',
    'Computing PESQ / STOI / SDR and the rest …':
        '正在計算 PESQ / STOI / SDR 與其餘指標…',
    'Estimate reverberation and SNR (SRMR, WADA-SNR)':
        '估計殘響與 SNR（SRMR、WADA-SNR）',
    'Two more things a recording can say about itself.\n\nSRMR: how reverberant it is, as the energy of the slow\nmodulations syllables make over the faster ones a room adds.\nHigher is drier, and a figure means something only next to the\nsame speech somewhere else. It is scored at 8 and 16 kHz only,\nso other rates are measured on a 16 kHz copy.\n\nWADA-SNR: how far the speech sits above its noise, read from how\npeaked the samples are. Good for sorting recordings; read\nanything above 30 dB as clean rather than as a figure.':
        '錄音還能自己回答的兩件事。\n\nSRMR：殘響有多重，以音節造成的慢速調變能量，\n除以房間加上去的較快調變能量來表示。\n越高表示越乾，數字只有和同一段語音在別處的版本\n並列時才有意義。它只在 8 與 16 kHz 下計算，\n其他取樣率會在 16 kHz 的複本上量測。\n\nWADA-SNR：語音比它的雜訊高出多少，從樣本值\n有多集中來讀出。適合用來排序錄音；30 dB 以上\n請當成「乾淨」，不要當成一個數字來讀。',
    'Estimating reverberation and SNR …':
        '正在估計殘響與 SNR…',
    'Estimate complete.':
        '估計完成。',
    'Estimate failed — {}':
        '估計失敗 — {}',
    'SRMR (higher is drier)':
        'SRMR（越高越乾）',
    'SRMR (on a {} kHz copy; higher is drier)':
        'SRMR（在 {} kHz 的複本上量測；越高越乾）',
    'n/a — the reference is silent':
        '不適用 — 參考訊號是靜音',
    'n/a — its pauses are digital silence':
        '不適用 — 停頓是數位靜音',
    'n/a — too short to measure':
        '不適用 — 太短，無法量測',
    'n/a — too loud to compute in float64':
        '不適用 — 音量太大，float64 算不了',
    'n/a — the noise is not Gaussian, or drowns the speech':
        '不適用 — 雜訊不是高斯分布，或蓋過了語音',
    'n/a — next to no noise to measure':
        '不適用 — 幾乎沒有雜訊可量',
    'Cepstral distance':
        '倒頻譜距離',
    'not defined at {} Hz (8 or 16 kHz only)':
        '在 {} Hz 下沒有定義（僅限 8 或 16 kHz）',
    'needs PESQ, which is not installed':
        '需要 PESQ，但沒有安裝',
    'CSIG (signal)':
        'CSIG（訊號）',
    'CBAK (background)':
        'CBAK（背景）',
    'COVL (overall)':
        'COVL（整體）',
    'PESQ inside them (raw P.862)':
        '其中所用的 PESQ（raw P.862）',
    'PESQ inside them (wideband MOS-LQO)':
        '其中所用的 PESQ（寬頻 MOS-LQO）',
    'CSII (high level)':
        'CSII（高位準）',
    'CSII (mid level)':
        'CSII（中位準）',
    'CSII (low level)':
        'CSII（低位準）',
    'not defined at {} Hz (8 kHz or more)':
        '在 {} Hz 下沒有定義（需要 8 kHz 以上）',
    'n/a — no frame of the reference is at this level':
        '不適用 — 參考訊號沒有音框落在這一級',
    'n/a — one frame at this level, too few':
        '不適用 — 這一級只有一個音框，太少',
    'n/a — this clip is silent':
        '不適用 — 這段音訊是靜音',
    # a reason the table does not know is kudio's own sentence, in English
    'n/a — {}':
        '不適用 — {}',
    'This clip has NaN or inf samples; repair it before scoring.':
        '這段音訊有 NaN 或 inf 樣本；請先修復再評分。',
    'The reference has NaN or inf samples; repair it before scoring.':
        '參考訊號有 NaN 或 inf 樣本；請先修復再評分。',
    'This clip {}; lined up with the reference before scoring.':
        '這段音訊比參考訊號{}；評分前已對齊。',
    'Evaluation complete.':
        '評估完成。',
    'Evaluation failed — {}':
        '評估失敗 — {}',
    'Metric':
        '指標',
    'Value':
        '數值',
    'Clipping, level, DC offset, noise floor and the bandwidth the content really occupies — the questions you can still ask about a recording that has no clean version anywhere.':
        '削波、音量、DC 偏移、底噪，以及內容實際佔用的頻寬 — 對一段沒有任何乾淨版本的錄音，你仍然可以問的問題。',
    'Another job is already running.':
        '已有其他工作在執行中。',
    'Nothing wrong with the recording itself. This says the audio is technically sound, not that it sounds good — for that, try the DNSMOS button below.':
        '錄音本身沒有問題。這只表示音訊在技術上沒問題，不代表它聽起來好 — 若要評估聽感，請試試下方的 DNSMOS 按鈕。',
    'Nothing found once the channels were mixed into one. To look at each of them, use Check. This does not say that it sounds good either — for that, try the DNSMOS button below.':
        '混成一個聲道後沒有找到問題，要逐聲道看，用「檢測」。這也不代表它聽起來好 — 若要評估聽感，請試試下方的 DNSMOS 按鈕。',
    'PESQ, STOI and SDR back-ends available.':
        'PESQ、STOI 與 SDR 後端皆可使用。',
    'no original audio in this session':
        '此工作階段沒有原始音訊',
    'Sample-rate mismatch: reference {} Hz vs current {} Hz.':
        '取樣率不符：參考訊號 {} Hz，目前音訊 {} Hz。',
    'Nothing to compare.':
        '沒有可比較的內容。',
    'Segmental SNR':
        '分段 SNR',
    'Compared samples':
        '比較的樣本數',
    'An evaluation is already running.':
        '已有評估在執行中。',
    'Alignment':
        '對齊',
    'The reference does not look like this recording.':
        '參考訊號看起來不像這段錄音。',
    'SIG (speech)':
        'SIG（語音）',
    'BAK (background)':
        'BAK（背景）',
    'OVRL (overall)':
        'OVRL（整體）',
    'Windows averaged':
        '平均的視窗數',
    'Inspection failed — {}: {}':
        '檢查失敗 — {}: {}',
    'Peak':
        '峰值',
    'Loudness (BS.1770)':
        '響度（BS.1770）',
    'Clipped samples':
        '削波樣本數',
    'DC offset':
        'DC 偏移',
    'Silence':
        '靜音',
    'Noise floor':
        '底噪',
    'Estimated SNR':
        '估計 SNR',
    'Bandwidth':
        '頻寬',
    '{} Hz of {} Hz available':
        '可用 {1} Hz 中的 {0} Hz',
    # the full-scale count, the band limit and the sample grid in the table
    '{} ({}%), {} at full scale':
        '{} 個（{}%），滿刻度 {} 個',
    'Band limit':
        '頻寬上限',
    'none found':
        '沒有找到',
    'mirror image above {} Hz — linear interpolation from {} Hz':
        '{} Hz 以上是鏡像 — 從 {} Hz 線性內插',
    'edge at {} Hz — upsampled from {} Hz, or a codec':
        '邊緣在 {} Hz — 從 {} Hz 升頻，或是編解碼器',
    'edge at {} Hz — a codec or a filter':
        '邊緣在 {} Hz — 編解碼器或濾波器',
    '{} or {}':
        '{} 或 {}',
    'Sample grid':
        '樣本格點',
    '{} bits (steps of {} at 16 bits)':
        '{} 位元（以 16 位元計，格距 {}）',
    'not judged (float or processed audio, or fewer than 16 different values)':
        '無法判斷（浮點或處理過的音訊，或不同的值少於 16 個）',
    'Narrowband lines':
        '窄頻線',
    'none {} dB above their surroundings':
        '沒有比周圍高 {} dB 的',
    '{}, the strongest at {} Hz, {} dB above its surroundings':
        '{} 條，最強的在 {} Hz，比周圍高 {} dB',
    'Comb':
        '梳狀',
    '{} Hz × {} (harmonics {}–{})':
        '{} Hz × {}（第 {}–{} 次諧波）',
    'Note':
        '附註',
    'On a {} Hz recording, loudness and WADA-SNR take in the ultrasound no one hears: a floor above 20 kHz raises the loudness and moves the SNR. SRMR and DNSMOS are scored on a 16 kHz copy and see nothing above 8 kHz.':
        '在 {} Hz 的錄音上，響度和 WADA-SNR 會把人聽不到的超音波也算進去：20 kHz 以上的底噪會抬高響度、影響 SNR。SRMR 和 DNSMOS 是在 16 kHz 的副本上算的，8 kHz 以上都看不到。',
    '{} unavailable — {}':
        '{} 無法使用 — {}',
    'Reference unavailable — {}':
        '參考訊號無法使用 — {}',
    '⚠ Reference':
        '⚠ 參考訊號',
    'these do not look like the same recording — the scores below are about two unrelated signals':
        '這兩者看起來不像同一段錄音 — 下方分數描述的是兩個無關的訊號',
    '⚠ Not aligned':
        '⚠ 未對齊',
    '{} ms of offset is left in; the scores below are mostly measuring it':
        '保留了 {} ms 的偏移；下方分數主要是在量測這個偏移',
    'Pitch':
        '音高',
    'Speech (65–400 Hz)':
        '語音（65–400 Hz）',
    'Low voice (60–250 Hz)':
        '低音聲線（60–250 Hz）',
    'High voice (150–600 Hz)':
        '高音聲線（150–600 Hz）',
    'Singing / wide (50–1000 Hz)':
        '歌唱 / 寬範圍（50–1000 Hz）',
    'Custom':
        '自訂',
    "pYIN compares a frame against itself one period later, so the\nframe has to hold two periods of the lowest pitch you ask for.\nkudio refuses the combination rather than returning an empty\ntrack, which would read as 'this recording has no pitch'.":
        'pYIN 會把一幀與自己晚一個週期的版本比較，所以\n幀長必須容納你要求的最低音高的兩個週期。\nkudio 會拒絕不合的組合，而不是回傳空的軌跡，\n否則看起來會像「這段錄音沒有音高」。',
    'Draw the contour over the spectrogram':
        '在頻譜圖上繪製輪廓',
    'Only on the STFT view — on a mel or MFCC image the vertical axis\nis a band index, so a curve in Hz would land in the wrong place.':
        '只在 STFT 視圖上 — 在 mel 或 MFCC 圖上，縱軸是頻帶索引，\n以 Hz 表示的曲線會落在錯誤的位置。',
    'Track pitch':
        '追蹤音高',
    'Voiced spans → markers':
        '有聲區段 → 標記',
    'Add each voiced run to the marker list, where it can be renamed,\nsaved beside the file, or exported as a label track.':
        '把每個有聲區段加到標記清單，可以在那裡重新命名、\n存在檔案旁，或匯出為標籤軌。',
    'Tracking pitch — pYIN runs over the whole clip at once.':
        '正在追蹤音高 — pYIN 會一次處理整段音訊。',
    'median {} Hz\n5–95%  {}–{} Hz ({} semitones)\n{} of frames voiced, {} span(s)':
        '中位數 {} Hz\n5–95%  {}–{} Hz（{} 個半音）\n{} 的幀為有聲，{} 個區段',
    'Pitch: {}':
        '音高：{}',
    'Added {} marker(s) for the voiced spans.':
        '已為有聲區段新增 {} 個標記。',
    'Added {} marker(s) for the voiced spans, in place of the {} added last time.':
        '已為有聲區段新增 {} 個標記，取代上次加入的 {} 個。',
    'Pitch tracking failed — {}':
        '音高追蹤失敗 — {}',
    'A selection is tracked on its own if there is one, so you can ask about one phrase rather than the whole take. The contour is measured from the audio as it is now — any edit drops it, because a curve left on screen describing audio that has been replaced is worse than no curve.':
        '若有選取範圍，會只追蹤選取範圍，讓你可以針對某一句而不是整段錄音提問。輪廓是根據目前的音訊量測的 — 任何編輯都會讓它消失，因為畫面上留著一條描述已被取代音訊的曲線，比沒有曲線更糟。',
    'Tracking…':
        '追蹤中…',
    'the whole clip':
        '整段音訊',
    'the selection, {}–{} s':
        '選取範圍，{}–{} 秒',
    'Another job is still running.':
        '仍有其他工作在執行中。',
    'Nothing voiced in this range. A voice below fmin is not found — it is reported as something wrong above it, so an empty answer is the honest one. Try a wider range.':
        '這個範圍內沒有有聲的部分。低於 fmin 的聲音不會被找到 — 它會被回報成高於 fmin 的某個錯誤值，所以空的答案才是誠實的。請試試更寬的範圍。',
    'No voiced frames found.':
        '找不到有聲的幀。',
    'voiced {}':
        '有聲 {}',
    'fixed length':
        '固定長度',
    'until stopped':
        '錄到停止為止',
    'Record':
        '錄音',
    'System default':
        '系統預設',
    'Last input that starts (the system names no default)':
        '最後一個能啟動的輸入裝置（系統沒有指定預設輸入）',
    'off — show what the microphone sends':
        '關閉 — 顯示麥克風送來的原始訊號',
    'Denoise the rolling display as it arrives (kudio.StreamEnhancer).\nMonitoring only — the take is committed exactly as recorded.\nOnly the per-frame methods can stream; the rest need the whole\nspectrogram and are in the Enhance panel.':
        '在滾動畫面收到音訊時即時降噪（kudio.StreamEnhancer）。\n僅供監聽 — 錄音會完全照錄製時的樣子提交。\n只有逐幀方法能串流處理；其他方法需要整張頻譜圖，\n請在「增強」面板使用。',
    '● Record':
        '● 錄音',
    'Refresh devices':
        '重新整理裝置',
    'no take yet':
        '尚未錄音',
    'Mode':
        '模式',
    'Device':
        '裝置',
    'monitor through':
        '監聽經過',
    'Recording {}s at {} Hz …':
        '正在以 {1} Hz 錄製 {0} 秒…',
    '■ Stop':
        '■ 停止',
    'Recording at {} Hz — press Stop when done.':
        '正在以 {} Hz 錄音 — 完成時請按停止。',
    '● Start':
        '● 開始',
    'Recorded {}s at {} Hz.':
        '已以 {1} Hz 錄製 {0} 秒。',
    'peak {} dBFS':
        '峰值 {} dBFS',
    'Recording failed — {}':
        '錄音失敗 — {}',
    'The device failed as the recording stopped, and the {} s it had were kept — {}':
        '停止錄音時裝置出錯，已經錄到的 {} 秒有留下來 — {}',
    'Playback failed — {}':
        '播放失敗 — {}',
    'The recording replaces the current audio and becomes the new baseline for Undo and Metrics. Needs kudio[audio]. Every take is checked for clipping and level as soon as it lands — a clipped take is best redone, since nothing downstream can undo it.':
        '錄音會取代目前的音訊，並成為復原與指標的新基準。需要 kudio[audio]。每次錄音一完成就會檢查削波與音量 — 削波的錄音最好重錄，因為後續任何處理都無法挽回。',
    'sounddevice device indices (kudio.list_devices)':
        'sounddevice 裝置索引（kudio.list_devices）',
    'No input devices found — is kudio[audio] installed?':
        '找不到輸入裝置 — 是否已安裝 kudio[audio]？',
    '{} is installed but the system offers it no input device: check that a microphone is connected and enabled in the sound settings.':
        '{} 已經安裝，但系統沒有提供任何輸入裝置給它：請確認麥克風已接上，並在音效設定中啟用。',
    'Recording…':
        '錄音中…',
    'A recording is already in progress.':
        '已有錄音在進行中。',
    'Nothing was captured — check the input device.':
        '沒有錄到任何東西 — 請檢查輸入裝置。',
    "Reached the recorder's length cap — stopping.":
        '已達錄音器的長度上限 — 停止中。',
    '{} — removing {} dB right now  ·  {} ms behind':
        '{} — 目前去除 {} dB  ·  延遲 {} ms',
    'Recorded, but: {}':
        '已錄音，但：{}',
    'live monitoring stopped — see the log':
        '即時監聽已停止 — 請見記錄',
    '  ·  take looks clean':
        '  ·  錄音看起來沒有問題',
    'Live monitoring unavailable — {}: {}':
        '即時監聽無法使用 — {}: {}',
    'Synthesize':
        '合成',
    'no SNR values given':
        '未提供 SNR 值',
    'folder of clean audio':
        '乾淨音訊資料夾',
    'folder of noise audio':
        '雜訊音訊資料夾',
    'output folder for the mixture':
        '混合音的輸出資料夾',
    'Signal-to-noise ratios in dB, one corpus axis per value.\n\nFractional values are allowed: 2.5 is written `_2p5dB`, because\na decimal point in a file name reads as the start of the suffix.\nA whole number keeps its plain name, so `0` is still `_0dB`.':
        '以 dB 為單位的訊雜比，每個值是語料庫的一個軸。\n\n可以使用小數：2.5 會寫成 `_2p5dB`，因為\n檔名中的小數點會被當成副檔名的開頭。\n整數則保留原本的名稱，所以 `0` 仍是 `_0dB`。',
    'no rooms — e.g. 0.3, 0.6, 0.9':
        '無房間 — 例如 0.3, 0.6, 0.9',
    'Reverberation times in seconds. A fourth axis: every output the\nmode writes is written once per room, so the count multiplies by\nhowever many you give, in regular mode as in inc.\n\nThe room acts on the speech before the noise is mixed in, which\nis the order a microphone meets them — so the SNR is measured\nagainst the reverberant speech. The clean file stays the target,\nso a model trained on this is asked to undo both.':
        '以秒為單位的殘響時間。這是第四個軸：該模式寫出的每個輸出\n都會在每個房間各寫一次，所以輸出數量會乘上你給的數量，\nregular 與 inc 模式都一樣。\n\n房間作用在混入雜訊之前的語音上，這正是麥克風\n接收到它們的順序 — 所以 SNR 是相對於含殘響的語音量測的。\n乾淨檔案仍是目標，所以用這個訓練的模型要同時去除兩者。',
    'Direct-to-reverberant ratio — distance, in a readable unit.\n+10 and above is a close microphone; 0 is a metre or two;\nnegative is the far end of a hall.':
        '直達聲與殘響比 — 以容易理解的單位表示距離。\n+10 以上是近距離麥克風；0 是一兩公尺外；\n負值是音樂廳的遠端。',
    'What the mixtures are written as.\n\nPCM_16 is the usual choice and clips anything past full scale —\nkudio says how many files and how far over, and they are listed\nunder the result.\n\nFLOAT keeps values past 1.0 instead of clipping them, which is\nwhat you want when a loud talker at a low SNR would otherwise\nlose its peaks. PCM_24 still clips, with a finer step.':
        '混合音的寫出格式。\n\nPCM_16 是常見的選擇，會把超過滿刻度的部分削掉 —\nkudio 會說明有幾個檔案、超出多少，並列在結果下方。\n\nFLOAT 會保留超過 1.0 的值而不削波，當大聲的說話者\n在低 SNR 下會失去峰值時，這正是你要的。\nPCM_24 仍會削波，只是步階更細。',
    'Send every mixture down a link — the third kind of degradation,\nand the one that is neither additive nor convolutive.\n\ntelephone: 300–3400 Hz at 8 kHz through G.711\nvoip: G.711 with 5% of packets lost in runs of 4, held\nmu_law / a_law: the companding without the band-limiting\n\nApplied to the mixture, noise and all, because a wire carries\nwhatever reached the microphone. Not an axis: it is constant\nfor the run and is recorded in manifest.json, not in the names.':
        '讓每個混合音都經過一條傳輸鏈路 — 第三種劣化，\n既不是加成性也不是摺積性的。\n\ntelephone：8 kHz 下 300–3400 Hz，經過 G.711\nvoip：G.711，5% 的封包以每串 4 個遺失並保持\nmu_law / a_law：只有壓擴，不做頻帶限制\n\n套用在混合音上，連同雜訊一起，因為線路傳送的是\n麥克風收到的一切。它不是一個軸：在一次執行中固定不變，\n記錄在 manifest.json 中，而不在檔名裡。',
    'also write reverberant targets (TARGETS/)':
        '同時寫出殘響目標音（TARGETS/）',
    'Write the reverberant-but-clean signal beside each mixture.\n\nThe clean file is the dry target, so a model trained on it is\nasked to undo the room as well as the noise. This is the same\nspeech with the room left on, for training that should remove\nthe noise and leave the room — a different and easier problem.\n\nNeeds rt60: with no room the clean file already is that signal.':
        '在每個混合音旁寫出含殘響但乾淨的訊號。\n\n乾淨檔案是乾聲目標，所以用它訓練的模型要同時去除\n房間與雜訊。這則是保留房間的同一段語音，用於只去除\n雜訊而保留房間的訓練 — 一個不同且較簡單的問題。\n\n需要 rt60：沒有房間時，乾淨檔案本身就是這個訊號。',
    'regular: one output per clean file\ninc: every clean × noise × SNR combination':
        'regular：每個乾淨檔案輸出一份\ninc：每一種 乾淨 × 雜訊 × SNR 的組合',
    'also copy the clean files (is_add_clean)':
        '同時複製乾淨檔案（is_add_clean）',
    'delete everything in out_path first (overwrite)':
        '先刪除 out_path 裡的所有東西（overwrite）',
    "syn(overwrite=True): if out_path holds anything at all, the whole\nfolder is deleted before the run, files that have nothing to do\nwith the corpus included. One folder holds one run, and the\nmanifest beside it describes every file in it.\n\nOff, a folder that is not empty is left as it is and nothing is\nwritten. kudio will not empty a drive's root, or a folder that\nholds the working directory, your home folder or an input.":
        'syn(overwrite=True)：只要 out_path 裡有任何東西，執行前整個\n資料夾都會被刪除，與語料庫無關的檔案也一樣。一個資料夾\n只裝一次執行，旁邊的 manifest 描述的就是裡面的每一個檔案。\n\n取消勾選時，不是空的資料夾會原封不動，什麼都不寫。\nkudio 不會清空磁碟根目錄，也不會清空包含工作目錄、\n你的家目錄或任何輸入檔的資料夾。',
    'Synthesizing …':
        '合成中…',
    '  ·  manifest.json beside them':
        '  ·  manifest.json 在旁邊',
    '  ·  down a {} link':
        '  ·  經過 {} 鏈路',
    '  ·  {} reverberant target(s) in TARGETS/':
        '  ·  {} 個殘響目標音在 TARGETS/',
    '  ·  {} clipped (worst peak {})':
        '  ·  {} 個削波（最大峰值 {}）',
    '  ·  seed {}':
        '  ·  seed 為 {}',
    '{} file(s) written to {}{}':
        '已將 {} 個檔案寫入 {}{}',
    'Synthesis failed — {}':
        '合成失敗 — {}',
    'ValueError: No wave files found in clean path: {}':
        'ValueError: 乾淨語音的路徑裡找不到任何 WAV 檔：{}',
    'ValueError: No wave files found in noise path: {}':
        'ValueError: 雜訊的路徑裡找不到任何 WAV 檔：{}',
    'SynthesisError: refusing to empty {} before synthesising: {}. Point out_path= at a folder of its own.':
        'SynthesisError: 合成前不會清空 {}：{}。請把 out_path= 指到一個專用的資料夾。',
    'it is the root of a filesystem':
        '那是檔案系統的根目錄',
    'it holds the working directory':
        '目前的工作目錄在它裡面',
    'it holds the home directory':
        '使用者的家目錄在它裡面',
    'it holds the input {}':
        '輸入檔 {} 在它裡面',
    '{} is not a usable SNR':
        '{} 不是可用的 SNR',
    'Set a seed to make the mixture reproducible — the same seed gives the same noise offsets, rooms and lost packets. Which noise and SNR each clean file gets follows the file order, not the seed. Left at None, a seed is drawn and the result names it.':
        '設定 seed 讓混合音可以重現 — 相同的 seed 會得到相同的雜訊偏移、房間與遺失的封包。每個乾淨檔案配到哪種雜訊與 SNR，依檔案的順序決定，與 seed 無關。保持 None 時會抽一個 seed，結果會寫出是哪一個。',
    'Synthesizing…':
        '合成中…',
    'Reverberant targets need rt60 — with no room the clean file already is that signal.':
        '殘響目標音需要 rt60 — 沒有房間時，乾淨檔案本身就是那個訊號。',
    'A synthesis job is already running.':
        '已有合成工作在執行中。',
    "{} of {} file(s) went past full scale and were clipped as {} (worst peak {}, +{} dBFS). Lower the clean level, raise the SNR, or write subtype='FLOAT' to keep them.":
        "{} / {} 個檔案超過滿刻度，以 {} 寫出時被削波（最大峰值 {}，+{} dBFS）。請降低乾淨音訊的音量、提高 SNR，或改寫成 subtype='FLOAT' 以保留它們。",
    'Synthesis complete — {} file(s), but {} were asked for: {} output(s) shared a name and overwrote each other. Give the clashing files distinct names, or keep mkdir_parents on so the folder layout separates them.':
        '合成完成 — {} 個檔案，但要求的是 {} 個：有 {} 個輸出同名而互相覆寫。請給衝突的檔案不同的名稱，或保持 mkdir_parents 開啟，讓資料夾結構把它們分開。',
    'Synthesis complete — {} file(s).':
        '合成完成 — {} 個檔案。',
    'Synthesis complete — {} file(s) from seed {}; the same seed writes the same corpus again.':
        '合成完成 — {} 個檔案，seed 為 {}；相同的 seed 會再寫出相同的語料庫。',
    'Synthesis complete — {} file(s), and {} warning(s) from kudio, listed under the form.':
        '合成完成 — {} 個檔案，另有 {} 個 kudio 的警告，列在表單下方。',
    '{} is not empty, so nothing was synthesised. Pass overwrite=True to replace it, or point out_path= somewhere else.':
        '{} 不是空的，所以什麼都沒有合成。傳入 overwrite=True 以清空它，或把 out_path= 指到別的地方。',
    '{} output(s) share a name with another and will overwrite it, e.g. {}':
        '有 {} 個輸出與另一個同名，會覆寫它，例如 {}',
    'Synthesizer skipped {} input(s) that are not existing .wav files, e.g. {}':
        'Synthesizer 略過了 {} 個不是既有 .wav 檔的輸入，例如 {}',
    'reverberation times must be positive, got {}':
        '殘響時間必須為正值，收到的是 {}',
    'Bad SNR list — {}':
        'SNR 清單有誤 — {}',
    'Bad rt60 list — {}':
        'rt60 清單有誤 — {}',
    'Select a valid {} folder.':
        '請選擇有效的 {} 資料夾。',
    '{} has changed on disk since it was opened, so the script stops rather than edit another file; point it at a copy of the original':
        '{} 在開啟之後已在磁碟上變更，所以腳本會停止而不去編輯另一個檔案；請指向原始檔案的副本',
    'Loaded {} — {}s @ {} Hz{}':
        '已載入 {} — {} 秒 @ {} Hz{}',
    'Undo: {}':
        '復原：{}',
    'Redo: {}':
        '重做：{}',
    # what undo and redo call the window's own edits; an effect goes by the name it has in
    # its panel
    'cut':
        '剪下',
    'delete':
        '刪除',
    'paste':
        '貼上',
    'crop':
        '裁切',
    'revert to original':
        '還原為原始音訊',
    'Reverted to the original audio. Undo brings the edits back.':
        '已還原為原始音訊。按「復原」可以拿回剛才的編輯。',
    'This is the original audio already.':
        '現在就是原始音訊，沒有東西要還原。',
    'Nothing has changed since it was opened or last saved.':
        '開啟或上次存檔之後沒有改過，不用存。',
    'Saved {} · {} marker(s) in {}':
        '已儲存 {} · {} 個標記存在 {}',
    '{} · {} marker(s) in {}':
        '{} · {} 個標記存在 {}',
    'The markers are not saved: {}':
        '標記沒有存：{}',
    'Saved {} · The markers are not saved: {}':
        '已儲存 {} · 標記沒有存：{}',
    '{} · The markers are not saved: {}':
        '{} · 標記沒有存：{}',
    '{} cannot be read, and was left as it is. Save under Markers writes over it.':
        '{} 讀不了，所以沒有動它。要蓋掉它，按標記區的「儲存」。',
    'Not saved':
        '未存檔',
    'The clip as it is now is not in a file of this name. Ctrl+S saves it.':
        '目前的音訊還沒存進這個檔名的檔案，按 Ctrl+S 存檔。',
    ' (no crossfade — hard cut)':
        '（無交叉淡化 — 硬切）',
    ' ({} ms crossfade)':
        '（{} ms 交叉淡化）',
    ' · {} marker(s)':
        ' · {} 個標記',
    ' · {} channels mixed into one{}':
        ' · {} 個聲道混成 1 個{}',
    ' · without its markers: {} cannot be read':
        ' · 沒有載入標記：{} 讀不了',
    'Copied {}s':
        '已複製 {} 秒',
    'Cut {}s{}':
        '已剪下 {} 秒{}',
    'Deleted {}s{}':
        '已刪除 {} 秒{}',
    'Pasted {}s at {}s{}':
        '已在 {1} 秒處貼上 {0} 秒{2}',
    'Inserted {}s of silence{}':
        '已插入 {} 秒靜音{}',
    'Cropped to {}s':
        '已裁切為 {} 秒',
    'Saved {} marker(s) to {}':
        '已將 {} 個標記儲存到 {}',
    'Saved {}':
        '已儲存 {}',
    'Saved {}s to {}':
        '已將 {} 秒儲存到 {}',
    'is not the file these edits were made on: it has changed since. Point the script at a copy of the original, or delete this check to run the edits on it anyway.':
        '不是這些編輯所依據的檔案：它之後已被變更。請把腳本指向原始檔案的副本，或刪除這個檢查以照樣執行編輯。',
    "{} is gone, and the script reads the edits' starting point from it":
        '{} 已不存在，而腳本要從它讀取編輯的起點',
    '{} was saved over and now holds the edited audio, so the script would apply every edit a second time; it stops instead. Point it at a copy of the original':
        '{} 已被覆寫，現在存的是編輯後的音訊，所以腳本會把每個編輯再套用一次；因此它會停止。請指向原始檔案的副本',
    'nothing to save':
        '沒有可儲存的內容',
    'nothing selected':
        '沒有選取任何範圍',
    'nothing loaded':
        '沒有載入任何音訊',
    'this audio was recorded, not opened from a file, so SOURCE is a placeholder: point it at the take as it was recorded':
        '這段音訊是錄製的，不是從檔案開啟的，所以 SOURCE 只是佔位符：請把它指向錄製時的那段音訊',
    'step {} ({}) was not recorded as code':
        '第 {} 步（{}）沒有被記錄為程式碼',
    '{} cannot be read back — {}':
        '{} 無法讀回 — {}',
    'insert silence':
        '插入靜音',
    'the clipboard came from a recording, which the script cannot read back':
        '剪貼簿來自一段錄音，腳本無法讀回',
    'Levels':
        '音量',
    'true peak':
        'true peak',
    'nothing wrong with the recording itself':
        '錄音本身沒有問題',
    'nothing found in the mix; Check looks at each channel':
        '混成一個聲道後沒有找到問題，要逐聲道看，用「檢測」',
    '{} channels mixed into one':
        '{} 個聲道混成 1 個',
    'true peak {} dBTP — the waveform between the samples is at or above the usual -1 dBTP ceiling, so this can clip on conversion':
        'true peak {} dBTP — 樣本之間的波形達到或超過常見的 -1 dBTP 上限，因此在轉換時可能削波',
    '＋ At playhead':
        '＋ 在播放頭',
    '＋ Selection':
        '＋ 選取範圍',
    'Find speech':
        '尋找語音',
    'Rename':
        '重新命名',
    'Save':
        '儲存',
    'Write them beside the audio as clip.wav.labels.json, which is picked up automatically next time the file is opened.':
        '在音訊旁寫成 clip.wav.labels.json，下次開啟該檔案時會自動讀取。',
    'Export…':
        '匯出…',
    'Write a .txt Audacity label track, or a .json file elsewhere.':
        '寫成 .txt 的 Audacity 標籤軌，或另存為 .json 檔。',
    'Import…':
        '匯入…',
    'Marker at {}':
        '標記於 {}',
    'Marked {}':
        '已標記 {}',
    'Rename marker':
        '重新命名標記',
    'Markers cleared.':
        '已清除標記。',
    'Export markers':
        '匯出標記',
    'Import markers':
        '匯入標記',
    'Imported {} marker(s) from {}':
        '已從 {1} 匯入 {0} 個標記',
    'marker {}':
        '標記 {}',
    'Select a range first.':
        '請先選取一個範圍。',
    'This audio has no file to sit beside — use Export… instead.':
        '這段音訊沒有對應的檔案可以放在旁邊 — 請改用「匯出…」。',
    'Click to jump here, double-click to select the range':
        '點一下跳到這裡，雙擊選取範圍',
    'Click to jump here':
        '點一下跳到這裡',
    'vad failed — {}: {}':
        'vad 失敗 — {}: {}',
    'Could not save markers — {}: {}':
        '無法儲存標記 — {}: {}',
    'Import failed — {}: {}':
        '匯入失敗 — {}: {}',
    'speech {}':
        '語音 {}',
    'A / B  ·  edited':
        'A / B  ·  編輯版本',
    'A / B  ·  original':
        'A / B  ·  原始音訊',
    'Play from the cursor, or the selection (Space)':
        '從游標或選取範圍開始播放（Space）',
    'Selection only':
        '只播選取範圍',
    'Play just the highlighted range when there is a selection.':
        '有選取範圍時只播放反白的範圍。',
    'Loop':
        '循環',
    "Repeat what was last played (Ctrl+L).\nA panel's Preview always loops; this is for ordinary playback.":
        '重複上次播放的內容（Ctrl+L）。\n面板的預覽一律會循環；這是給一般播放用的。',
    'Hold the edit against the audio you started with (Ctrl+B).\nViews and playback follow; the tools keep working on the edit.':
        '把編輯版本與一開始的音訊對照（Ctrl+B）。\n視圖與播放會跟著切換；工具仍然作用在編輯版本上。',
    'Match loudness':
        '響度對齊',
    'Level the original to the edit (ITU-R BS.1770) before comparing.\nOf two versions of a clip the louder is preferred whatever its\nquality, so an unmatched A/B is partly a loudness test.':
        '比較前先把原始音訊的響度調到與編輯版本相同（ITU-R BS.1770）。\n同一段音訊的兩個版本中，較大聲的總是較受偏好，不論品質如何，\n所以沒有對齊響度的 A/B 有一部分其實是在比響度。',
    'Milliseconds blended at each cut, paste and insert.\n0 is a hard cut, at the cost of a click where two pieces meet.\nEvery edit says in the status bar how much it applied.':
        '每次剪下、貼上與插入時混合的毫秒數。\n0 為硬切，代價是兩段接合處會出現喀聲。\n每次編輯都會在狀態列說明套用了多少。',
    'Gain':
        '增益',
    'Splice xf':
        '接合淡化',
    'Short-term loudness (EBU Tech 3341) over the waveform, on its own LUFS\naxis. The integrated figure in the Levels box is one number for the whole\nclip; this is where it moved.':
        '在波形上以獨立的 LUFS 軸顯示短期響度（EBU Tech 3341）。\nLevels 區塊中的整合數值是整段音訊的一個數字；\n這條曲線顯示它在哪裡變動。',
    'Frequency':
        '頻率',
    'Loudness over time':
        '響度隨時間變化',
    'Log frequency axis':
        '對數頻率軸',
    'Output folder':
        '輸出資料夾',
    '{} cannot be written to: the save starts in the home folder. Settings → Output folder sets where every save starts.':
        '{} 無法寫入：存檔改從家目錄開始。在「設定 → 輸出資料夾」可以指定每次存檔開始的位置。',
    'Where every save dialog starts: exports, images, scripts and the plugins\' files. Empty, it is the folder last saved to.':
        '每個存檔對話框開始的位置：匯出、圖片、腳本和外掛的檔案。留空時是上次存檔的資料夾。',
    'Last saved to':
        '上次存檔處',
    '{} is not a folder':
        '{} 不是資料夾',
    'Open &folder…':
        '開啟資料夾(&F)…',
    'Open a folder of audio':
        '開啟音訊資料夾',
    'No audio in {}.':
        '{} 裡沒有音訊。',
    'No audio in {} and {} more.':
        '{} 和另外 {} 個裡沒有音訊。',
    # the header of an exported analysis image
    'colour: {}, {} to {} {}; time in seconds':
        '色階：{}，{} 到 {} {}；時間單位為秒',
    'colour: {}, {} to {}; time in seconds':
        '色階：{}，{} 到 {}；時間單位為秒',
    'time in seconds':
        '時間單位為秒',
    'Analysis':
        '分析',
    'Selection':
        '選取範圍',
    'MFCC coefficient':
        'MFCC 係數',
    'Mel band':
        'Mel 頻帶',
    'The clip is shorter than the {} s short-term window (EBU Tech 3341), so there is no curve to draw.':
        '音訊短於 {} 秒的短期視窗（EBU Tech 3341），所以沒有曲線可畫。',
    '{} s selected':
        '已選取 {} 秒',
    'peak':
        '峰值',
    'loudness':
        '響度',
    'range':
        '範圍',
    'bandwidth':
        '頻寬',
    'start':
        '起點',
    'end':
        '終點',
    'Inspect':
        '分析',
    'Waveform':
        '波形',
    'Select all':
        '全選',
    'Cancel':
        '取消',
    'Ready.':
        '就緒。',
    'n/a':
        '不適用',
    'silence':
        '靜音',
    'Open a recording to begin':
        '先開啟一段錄音',
    'Drop audio files here, or open them from disk.':
        '把音訊檔拖進來，或從磁碟開啟。',
    'Open audio…':
        '開啟音訊…',
    'Opened files appear here.':
        '開過的檔案會列在這裡。',
    'Drag to widen the list; double-click for the default width':
        '拖拉可以加寬清單；雙擊回到預設寬度',
    'No markers. A sidecar file next to the audio is read when it opens.':
        '沒有標記。開檔時會一併讀取音訊旁的標記檔。',
    'Open audio files (Ctrl+O)':
        '開啟音訊檔（Ctrl+O）',
    'Undo (Ctrl+Z)':
        '復原（Ctrl+Z）',
    'Keep the selection':
        '只留選取',
    'Crop to selection (Ctrl+T)':
        '裁切至選取範圍（Ctrl+T）',
    'Delete the selection':
        '刪除選取',
    'Delete (Del)':
        '刪除（Del）',
    'From the check, {} of {}: {}':
        '從檢測過來，第 {} 支，共 {} 支：{}',
    'Back to the check':
        '回到檢測',
    'To check a whole folder of recordings, go to {}.':
        '要檢查一整個資料夾的錄音，到 {} 那一頁。',
    'Zoom to selection (Ctrl+E)':
        '縮放至選取範圍（Ctrl+E）',
    'Zoom out to whole clip (Ctrl+F)':
        '縮小至整段音訊（Ctrl+F）',
    'Remove from the list':
        '從清單移除',
    'Path of an audio file on this computer':
        '這台電腦上音訊檔的路徑',
    'Dropping files needs the KudioStudio window; use Open here.':
        '拖放檔案要在 KudioStudio 視窗裡才行，這裡請用「開啟」。',
    'Dropping files needs the KudioStudio window; choose the recordings with the button here.':
        '拖放檔案要在 KudioStudio 視窗裡才行，這裡請用按鈕選錄音。',
    'OK':
        '確定',
    'Close':
        '關閉',
    'Path':
        '路徑',
    'Save audio as (Ctrl+Shift+S)':
        '另存音訊（Ctrl+Shift+S）',
    'Checks a folder of recordings: which ones have a problem, and at what second.':
        '檢查一整個資料夾的錄音：哪幾支有問題，在第幾秒。',
    'Close the browser tab to leave; the server stops with Ctrl+C.':
        '要離開請關掉瀏覽器分頁；伺服器用 Ctrl+C 停止。',
    'kudio.vad — mark every span that contains speech':
        'kudio.vad — 把每一段含有語音的範圍標記起來',
    'Find events…':
        '尋找事件…',
    "Mark every span where one band stands out over the clip's median level":
        '把某個頻段比整段中位數位準突出的每一段都標記起來',
    'Find events':
        '尋找事件',
    'From':
        '從',
    'To (0 is Nyquist)':
        '到（0 表示奈奎斯特頻率）',
    'Above the median by':
        '比中位數高出',
    'Find':
        '尋找',
    'No event stands {} dB over the median in {}.':
        '在 {1} 沒有比中位數高 {0} dB 的事件。',
    '{} event(s) {} dB over the median in {}.':
        '在 {2} 有 {0} 個比中位數高 {1} dB 的事件。',
    '{}–{} Hz':
        '{}–{} Hz',
    'the whole band':
        '整個頻段',
    '{} Hz and up':
        '{} Hz 以上',
    'Not searched — {}.':
        '沒有搜尋 — {}。',
    'the band runs from low to high, got {} to {} Hz':
        '頻段要由低到高，收到的是 {} 到 {} Hz',
    'kudio.vad — {} span(s), {}s of speech ({}%)':
        'kudio.vad — {} 段，共 {} 秒語音（{}%）',
    'kudio.vad — {} span(s), {}s of speech ({}%), judged on 100-4000 Hz':
        'kudio.vad — {} 段，共 {} 秒語音（{}%），以 100–4000 Hz 判斷',
    'Rendering a preview…':
        '正在產生試聽…',
    'silent':
        '無聲',
    # kudio's own sentences, which the window shows as they come: the
    # report's findings, the alignment, a room's measurement, DNSMOS and a
    # pitch track.
    # tests/test_i18n.py makes each one from the installed kudio, so a
    # rewording there fails a test here instead of showing English.
    '{} samples are not finite (NaN or inf) — the clip is corrupt, not quiet, and every measurement here is meaningless. Repair it or drop it from the set':
        '有 {} 個樣本不是有限值（NaN 或 inf）— 這段音訊是壞的，不是安靜，這裡的每一項量測都沒有意義。請修好它，或把它從資料集中拿掉',
    'the clip is digital silence':
        '這段音訊是數位靜音',
    '{} samples clipped ({}% of the clip) — the recording was already too hot; no processing gets that back':
        '有 {} 個樣本削波（佔整段的 {}%）— 錄音時就已經太大聲，任何處理都救不回來',
    'peaks at {} dBFS, past full scale — it will clip the moment it is written to an integer format':
        '峰值 {} dBFS，超過滿刻度 — 一寫成整數格式就會削波',
    'peaks at {} dBFS, right against the ceiling — one more gain stage will clip it':
        '峰值 {} dBFS，緊貼上限 — 再多一級增益就會削波',
    'peaks at only {} dBFS — very quiet, so the usable bit depth is small':
        '峰值只有 {} dBFS — 非常小聲，能用到的位元深度很少',
    'DC offset of {} — the waveform is not centred on zero, which wastes headroom':
        'DC 偏移 {} — 波形沒有以零為中心，浪費了動態餘裕',
    'content stops at {} Hz although the file claims {} Hz — it was very likely {}, and the extra rate is empty':
        '內容到 {} Hz 就沒了，檔案卻標示 {} Hz — 很可能是{}，多出來的取樣率是空的',
    'upsampled from {} Hz':
        '從 {} Hz 升頻而來',
    'band-limited to about {} Hz':
        '被限頻在約 {} Hz',
    '{}% of the clip is silence':
        '整段有 {}% 是靜音',
    'estimated SNR around {} dB — the noise floor is close to the content':
        '估計 SNR 約 {} dB — 底噪很接近內容',
    # kudio's findings on the band limit, judged by its edge, and on the
    # sample grid
    'content stops at {} Hz, although a {} Hz file holds up to {} Hz — it was very likely {}, and the band above is empty':
        '內容到 {} Hz 就沒了，但 {} Hz 的檔案可以裝到 {} Hz — 很可能是{}，上面那段是空的',
    'upsampled from {} Hz (a codec that cuts there looks the same)':
        '從 {} Hz 升頻而來（在那裡截頻的編解碼器看起來也一樣）',
    'upsampled from {} or {} Hz (a codec that cuts there looks the same)':
        '從 {} 或 {} Hz 升頻而來（在那裡截頻的編解碼器看起來也一樣）',
    'upsampled from a lower rate, or passed through a codec or a filter that cuts there':
        '從較低的取樣率升頻而來，或經過在那裡截頻的編解碼器或濾波器',
    'the band above {} Hz mirrors the band under it — the file was very likely upsampled from {} Hz by linear interpolation, and that band holds nothing the original did not':
        '{} Hz 以上的頻帶是下方頻帶的鏡像 — 檔案很可能是從 {} Hz 用線性內插升頻而來，那段頻帶裡沒有原本沒有的東西',
    'every sample sits on a grid of {} bits — coarser than 16-bit audio, from a low-resolution converter or gain raised after the audio was quantised':
        '每個樣本都落在 {} 位元的格點上 — 比 16 位元音訊粗，來自低解析度的轉換器，或量化之後才調大增益',
    'estimated SNR around {} dB — noise close to the content gives that, and so does a steady sound such as hum or a running machine, whose loud and quiet frames hardly differ; the estimate cannot tell the two apart':
        '估計 SNR 約 {} dB — 雜訊很接近內容會這樣，穩定的聲音也會，像嗡聲或運轉中的機器，它們大聲和小聲的音框幾乎沒有差別；這個估計值分不出是哪一種',
    '{}, correlation {}':
        '{}，相關係數 {}',
    '{}, correlation {}, polarity inverted':
        '{}，相關係數 {}，極性相反',
    'already aligned':
        '已經對齊',
    'lags by {} samples ({} ms)':
        '落後 {} 個樣本（{} ms）',
    'lags by {} sample ({} ms)':
        '落後 {} 個樣本（{} ms）',
    'leads by {} samples ({} ms)':
        '超前 {} 個樣本（{} ms）',
    'leads by {} sample ({} ms)':
        '超前 {} 個樣本（{} ms）',
    'no usable decay (fit {}) — the tail never falls 35 dB, so there is nothing to extrapolate':
        '沒有可用的衰減（fit {}）— 殘響尾巴從來沒有衰減到 35 dB，沒有東西可以外推',
    'T30 {} s ({})  ·  C50 {} dB  ·  DRR {} dB  ·  fit {}  — but EDT and T30 disagree, so this may not be an impulse response':
        'T30 {} s（{}）  ·  C50 {} dB  ·  DRR {} dB  ·  fit {}  — 但 EDT 與 T30 不一致，這可能不是脈衝響應',
    'T30 {} s ({})  ·  C50 {} dB  ·  DRR {} dB  ·  fit {}  — but the decay is not straight, so read it with care':
        'T30 {} s（{}）  ·  C50 {} dB  ·  DRR {} dB  ·  fit {}  — 但衰減不是一條直線，讀的時候要小心',
    'T30 {} s ({})  ·  C50 {} dB  ·  DRR {} dB  ·  fit {}':
        'T30 {} s（{}）  ·  C50 {} dB  ·  DRR {} dB  ·  fit {}',
    'no EDT: the direct sound alone falls 10 dB':
        '沒有 EDT：光是直達聲就衰減了 10 dB',
    'median {} Hz  ·  {}-{} Hz ({} semitones)  ·  {} voiced':
        '中位數 {} Hz  ·  {}-{} Hz（{} 個半音）  ·  {} 的幀為有聲',
    'no voiced frames in {} ({}-{} Hz)':
        '{} 幀當中找不到有聲的幀（{}-{} Hz）',
    'SIG {} · BAK {} · OVRL {}  ({} window(s))':
        'SIG {} · BAK {} · OVRL {}（{} 個視窗）',
    'clean (OVRL {})':
        '乾淨（OVRL {}）',
    'usable (OVRL {})':
        '可用（OVRL {}）',
    'poor (OVRL {})':
        '差（OVRL {}）',
    'bad (OVRL {})':
        '很差（OVRL {}）',
    '{} — the background is cleaner than the speech, which is what over-aggressive denoising looks like':
        '{} — 背景比語音還乾淨，這正是降噪下手太重的樣子',
    '{} — the speech survived but the background is still intrusive':
        '{} — 語音保住了，但背景仍然干擾',
    'Settings':
        '設定',
    'Interface':
        '介面',
    'Size':
        '大小',
    'Font':
        '字型',
    'Numbers font':
        '數字字型',
    'Default':
        '預設',
    'Editing':
        '編輯',
    'Undo steps':
        '復原步數',
    'Saving':
        '存檔',
    'Bit depth':
        '位元深度',
    'As the source':
        '跟來源檔一樣',
    '16-bit PCM':
        '16 位元 PCM',
    '24-bit PCM':
        '24 位元 PCM',
    '32-bit float':
        '32 位元浮點',
    'Spectrogram':
        '頻譜圖',
    'Colours':
        '色彩',
    'Start and questions':
        '啟動與詢問',
    'Open the last file at start':
        '啟動時開啟上次的檔案',
    'Ask before unsaved audio is replaced':
        '取代未存檔的音訊前先詢問',
    'Restore defaults':
        '還原預設值',
    'Ctrl+= and Ctrl+- step through the sizes; Ctrl+0 is 100%. A window too small for the size shows as much of it as fits.':
        'Ctrl+= 與 Ctrl+- 逐級調整大小；Ctrl+0 回到 100%。視窗太小、放不下所選的大小時，會放大到放得下為止。',
    "Any installed font; empty is the window's own.":
        '任何已安裝的字型；留空則用視窗原本的字型。',
    'For figures and times; one with digits of even width keeps columns lined up.':
        '用於數字與時間；數字等寬的字型能讓欄位對齊。',
    'The fade at every cut, paste and inserted silence; 0 is a hard cut.':
        '每次剪下、貼上與插入靜音時接合處的淡化；0 是直接切。',
    'Each step holds a copy of the clip: an hour of 48 kHz mono is 690 MB.':
        '每一步都保留一份音訊副本：一小時 48 kHz 單聲道是 690 MB。',
    'What Save As writes. As the source, it is what the file had that was opened; a recording made here and an MP3 become 16-bit. FLAC holds at most 24-bit.':
        '存檔寫出的格式。「跟來源檔一樣」是開啟的那個檔原本的位元深度；在這裡錄的和 MP3 寫成 16 位元。FLAC 最多 24 位元。',
    'inferno, magma, viridis and cividis are even in lightness from end to end; gray prints.':
        'inferno、magma、viridis 和 cividis 從頭到尾亮度變化均勻；gray 適合列印。',
    'Only when the window is started with no file named.':
        '只在啟動時沒有指定檔案的情況下。',
    'Off, opening a file, recording, starting another check or quitting goes ahead without a question. Edits and recordings not saved are lost, and so is what a check has found and no file holds.':
        '關閉後，開啟檔案、錄音、開始新的檢查或結束程式時不再詢問。還沒存檔的編輯和錄音就沒了，正在跑的檢查找到的、跑完還沒存的結果也是。',
    'Not changed — {}.':
        '沒有變更 — {}。',
    'Settings restored to their defaults.':
        '設定已還原為預設值。',
    'FLAC holds no floating point, so {} was written as 24-bit.':
        'FLAC 不能存浮點，所以 {} 寫成了 24 位元。',
    'FLAC holds at most 24 bits, so {} was written as 24-bit.':
        'FLAC 最多存 24 位元，所以 {} 寫成了 24 位元。',
    'Claude':
        'Claude',
    'Ask about this recording':
        '問問這段錄音',
    'Sent':
        '送出的數據',
    'Ask Claude':
        '問 Claude',
    "Only the figures below go, with your key, to Anthropic's API: no audio, no file name. Claude reads them and says what they mean.":
        '只有下面這些數字會用你的金鑰送到 Anthropic 的 API，不含音訊和檔名。Claude 讀了這些數字，說明它們代表什麼。',
    'Answer':
        '回答',
    'Needs fixing':
        '需要處理',
    'Worth knowing':
        '值得留意',
    'Fine':
        '沒問題',
    'No API key yet. Add yours in File → Settings… (Ctrl+,); it stays on this computer.':
        '還沒有 API 金鑰。到「檔案 → 設定…」（Ctrl+,）加上你的金鑰；金鑰只存在這台電腦上。',
    'automatic':
        '自動',
    'key':
        '金鑰',
    'The audio has changed since this answer.':
        '這個回答之後，音訊已經改過了。',
    'about':
        '約',
    'answered by':
        '回答的模型：',
    'tokens in':
        '個 token 輸入',
    'tokens out':
        '個 token 輸出',
    'Duration':
        '長度',
    'Sample rate':
        '取樣率',
    'Channels':
        '聲道數',
    'Edited since opened':
        '開啟後有編輯',
    'True peak':
        'True peak',
    'RMS':
        'RMS',
    'Loudness':
        '響度',
    'Loudness range':
        '響度範圍',
    'Non-finite samples':
        '非有限值樣本',
    'kudio found':
        'kudio 發現',
    'yes':
        '是',
    'no':
        '否',
    'API key':
        'API 金鑰',
    "Your own key from the Claude Console. It is kept in the system's credential store, not in KudioStudio's settings file.":
        '你自己在 Claude Console 建立的金鑰。它存在系統的認證管理員裡，不在 KudioStudio 的設定檔中。',
    'Save the key':
        '儲存金鑰',
    'Test':
        '測試',
    'Lists the models the key can use; it costs nothing.':
        '列出這把金鑰能用的模型，不花任何費用。',
    'Checking the key …':
        '正在檢查金鑰…',
    'Remove the key':
        '移除金鑰',
    'Get a key…':
        '取得金鑰…',
    'Automatic':
        '自動',
    'Model':
        '模型',
    'Automatic is the model this version of KudioStudio recommends, and moves on with it. Test lists the others the key can use.':
        '「自動」是這一版 KudioStudio 推薦的模型，會隨版本更新。按「測試」可以列出這把金鑰能用的其他模型。',
    "Key saved in the system's credential store:":
        '金鑰已存在系統的認證管理員：',
    'Key from the ANTHROPIC_API_KEY variable.':
        '使用 ANTHROPIC_API_KEY 環境變數裡的金鑰。',
    'No key yet. Paste yours and save it, or set ANTHROPIC_API_KEY.':
        '還沒有金鑰。貼上你的金鑰並儲存，或設定 ANTHROPIC_API_KEY。',
    'Asking Claude needs the anthropic package: pip install "anthropic>=2,<3" keyring':
        '要問 Claude 需要 anthropic 套件：pip install "anthropic>=2,<3" keyring',
    'No API key yet. Add yours in File → Settings…':
        '還沒有 API 金鑰。到「檔案 → 設定…」加上你的金鑰。',
    'Asking Claude …':
        '正在問 Claude…',
    '{} is not available any more; Settings is back on automatic.':
        '{} 已經停用；設定已改回自動。',
    'Claude answered: {} tokens in, {} out{}.':
        'Claude 回答了：輸入 {} 個 token，輸出 {} 個{}。',
    ', about ${}':
        '，約 ${}',
    'The Claude Console opens in your browser: {}':
        '在瀏覽器開啟 Claude Console：{}',
    'That does not look like an API key; one starts with sk-ant-.':
        '這看起來不像 API 金鑰；金鑰的開頭是 sk-ant-。',
    'The key could not be saved: this system has no credential store KudioStudio can use. Set ANTHROPIC_API_KEY instead.':
        '金鑰沒有存成功：這個系統沒有 KudioStudio 能用的認證管理員。請改用 ANTHROPIC_API_KEY 環境變數。',
    "Key saved in the system's credential store.":
        '金鑰已存進系統的認證管理員。',
    'Key removed.':
        '金鑰已移除。',
    'The key works: {} models can answer here.':
        '金鑰可以使用：有 {} 個模型能回答。',
    'The API key was refused, or there is none. Add one in File → Settings…':
        'API 金鑰被拒絕，或是沒有金鑰。請到「檔案 → 設定…」加上金鑰。',
    'This key may not use {}.':
        '這把金鑰不能使用 {}。',
    '{} is not available any more.':
        '{} 已經停用。',
    'The account behind this key has no credit left.':
        '這把金鑰的帳戶已經沒有額度了。',
    'Too many requests for now; try again in {} s.':
        '目前請求太多，請 {} 秒後再試。',
    'Too many requests for now; try again shortly.':
        '目前請求太多，請稍後再試。',
    'No connection to the Anthropic API.':
        '連不上 Anthropic API。',
    'The Anthropic API could not answer (HTTP {}); try again later.':
        'Anthropic API 無法回應（HTTP {}），請稍後再試。',
    'Asking Claude failed — {}: {}':
        '問 Claude 失敗 — {}：{}',
    'Claude declined to answer ({}).':
        'Claude 拒絕回答（{}）。',
    'The answer ran past its length limit and was cut off.':
        '回答超過長度上限，被截斷了。',
    'The answer could not be read.':
        '無法讀取回答。',
    'no reason given':
        '沒有說明原因',
    'Open {}':
        '開啟「{}」',
    'Stop':
        '停止',
    'Play from here':
        '從這裡播放',
    'Play the selection':
        '播放選取範圍',
    'Move the playhead here':
        '播放頭移到這裡',
    'Paste here':
        '貼上到這裡',
    'Insert silence here…':
        '在這裡插入靜音…',
    'Add a marker here':
        '在這裡加標記',
    'Mark the selection':
        '把選取範圍設成標記',
    'Reset the frequency range':
        '重設頻率範圍',
    'Finer frequency detail (n_fft {})':
        '頻率更精細（n_fft {}）',
    'Finer time detail (n_fft {})':
        '時間更精細（n_fft {}）',
    'Copy {}':
        '複製 {}',
    'Copied {}':
        '已複製 {}',
    'Look':
        '外觀',
    'Light':
        '淺色',
    'Dark':
        '深色',
    'Text colour':
        '文字顏色',
    'Standard':
        '標準',
    'Bright':
        '明亮',
    'Warm':
        '暖色',
    'High contrast':
        '高對比',
    'Bright stands out more than Standard, Warm is for the evening, and High contrast stands out most. Warnings keep their red and passes their green.':
        '「明亮」比「標準」清楚，「暖色」適合晚上，「高對比」最清楚。警告的紅色與通過的綠色維持不變。',
    'As code':
        '程式寫法',
    'Paste over the selection':
        '貼上並取代選取範圍',
    'Size {} needs a larger window; this one has room for {}.':
        '大小 {} 需要更大的視窗，這個視窗目前只放得下 {}。',
    'Passed':
        '通過',
    'Cannot tell':
        '看不出來',
    'Worth a look':
        '要看一下',
    'Not usable':
        '不能用',
    'Not checked':
        '沒檢查',
    'Each recording':
        '每一支錄音',
    'Between files':
        '檔案和檔案之間',
    'Against a list':
        '和清單對照',
    'Needs at least two files.':
        '至少要有兩個檔案。',
    'Choose the SHA256 list first.':
        '請先選 SHA256 清單。',
    'Not read this time':
        '這次讀不到',
    'Could not be read on this computer just now: {}.':
        '這台電腦這次讀不到：{}。',
    # the two with a command at the end go by a template of their own: the one for the
    # reason alone is longer than the one above, and is tried first
    'Could not be read on this computer just now: {}. Such a file is decoded with audioread and ffmpeg, and audioread is not installed. Install it with: {}.':
        '這台電腦這次讀不到：{}。這種檔案要靠 audioread 和 ffmpeg 解開，這裡沒有裝 audioread，安裝指令是 {}。',
    'Sample rate out of range':
        '取樣率超出範圍',
    'Its sample rate is {} Hz. Only files from 1,000 to 2,000,000 Hz can be checked here, so the sound was not checked.':
        '取樣率是 {} Hz，這裡只能檢查 1,000 到 2,000,000 Hz 的檔，所以沒有檢查聲音。',
    'Will not open':
        '打不開',
    'Would not open: {}.':
        '打不開：{}。',
    'Would not open: {}. Such a file is decoded with audioread and ffmpeg, and audioread is not installed. Install it with: {}.':
        '打不開：{}。這種檔案要靠 audioread 和 ffmpeg 解開，這裡沒有裝 audioread，安裝指令是 {}。',
    'Damaged part-way':
        '讀到一半就壞了',
    'Reads as far as {}, and is damaged there.':
        '讀到 {} 就壞了，後面讀不下去。',
    'Too large to read':
        '太大，讀不進來',
    'There was not enough memory to read it.':
        '記憶體不夠，讀不進來。',
    'Nothing in it':
        '沒有內容',
    'Shorter than it says':
        '比記錄的長度短',
    'Ends at {}, although it is marked as {} long.':
        '只到 {}，檔案自己記的長度是 {}。',
    'Longer than it says':
        '比記錄的長度長',
    'It is marked as {} long. About {} more follows, and was not looked at.':
        '檔案自己記的長度是 {}，後面大約還有 {} 沒有檢查。',
    'Does not say how long it is':
        '沒有記下長度',
    'It does not say how long it is, as after a power cut. {} was read here; another program may find nothing in it.':
        '檔案沒有記下自己的長度，像是錄到一半斷電。這裡讀到 {}，別的程式可能會當成空的。',
    'Not what its name says':
        '內容和副檔名不同',
    'Its name ends in {}, and it holds {}.':
        '副檔名是 {}，內容是 {}。',
    'Only ffmpeg could read it':
        '只有 ffmpeg 讀得到',
    'It is no regular {} file. Only what ffmpeg could read of it was checked.':
        '這不是正常的 {} 檔，只檢查了 ffmpeg 讀得出來的部分。',
    'Silent throughout':
        '整支沒有聲音',
    'No sound at all: every sample is zero.':
        '整支都沒有聲音，樣本全是 0。',
    'Stuck throughout':
        '整支停在同一個值',
    'Nothing was recorded: the value never changes.':
        '沒有錄到東西，數值從頭到尾都沒有變。',
    'soundfile does not recognise the format, and it could not be decoded either: the file is damaged, cut short or holds no audio':
        '檔案壞了、沒有錄完，或裡面不是聲音',
    'soundfile does not support the encoding, and it could not be decoded either: the file is damaged, cut short or holds no audio':
        '檔案壞了、沒有錄完，或裡面不是聲音',
    '{}. Such a file is decoded with audioread and ffmpeg, and audioread is not installed. Install it with: {}':
        '{}。這種檔案要靠 audioread 和 ffmpeg 解開，這裡沒有裝 audioread，安裝指令是 {}',
    '{}. Such a file is decoded with ffmpeg, and audioread found none: install ffmpeg and put it on the PATH':
        '{}。這種檔案要靠 ffmpeg 解開，這裡找不到，請安裝 ffmpeg 並加進 PATH',
    'soundfile does not recognise the format':
        'soundfile 認不出這個格式',
    'soundfile does not support the encoding':
        'soundfile 不支援這種編碼',
    'it is not a valid {} file ({})':
        '這不是正常的 {} 檔，{}',
    'format not recognised':
        '認不出格式',
    'it is not a valid {} file: {}':
        '這不是正常的 {} 檔，{}',
    'Format not recognised.':
        '認不出格式。',
    'soundfile found no MP3 frame in it':
        '裡面找不到 MP3 的資料',
    'the reason is not clear':
        '原因不明',
    'it is damaged, or stored in a way not read here':
        '檔案壞了，或存成這裡讀不了的格式',
    'no such file':
        '找不到檔案',
    'no samples came out of it':
        '一個樣本都讀不出來',
    'Permission denied':
        '沒有權限，或正被別的程式使用',
    'No such file or directory':
        '找不到檔案',
    'There are no samples in the file.':
        '檔案裡一個樣本都沒有。',
    'Damaged samples':
        '樣本損壞',
    'Samples that are not numbers (NaN or infinite): {}.':
        '有 {} 個樣本不是數字（NaN 或無限大）。',
    'Not run: {}':
        '沒有做：{}',
    '1 check not run':
        '1 項沒有做',
    '{} checks not run':
        '{} 項沒有做',
    'This check ended in an error.':
        '這項檢查出錯了，沒有結果。',
    'There was not enough memory for this.':
        '記憶體不夠，這一步沒有做完。',
    'There was not enough memory for this check.':
        '記憶體不夠，這項檢查沒有做完。',
    'Not run, because some samples are not numbers.':
        '有些樣本不是數字，所以沒有做這項檢查。',
    'Not run, because no sound could be read from the file.':
        '這支檔讀不到聲音，所以沒有做這項檢查。',
    'Stopped before this was done: {}.':
        '還沒做「{}」就停了。',
    'Stopped before these were done: {}, {} and {}.':
        '還沒做「{}」、「{}」和「{}」就停了。',
    'Something found, but stopped before these were done: {}, {} and {}.':
        '有找到東西，但還沒做「{}」、「{}」和「{}」就停了。',
    'Nothing found, but stopped before these were done: {}, {} and {}.':
        '沒有找到東西，但還沒做「{}」、「{}」和「{}」就停了。',
    'Stopped before these were done: {} and {}.':
        '還沒做「{}」和「{}」就停了。',
    'Something found, but stopped before this was done: {}.':
        '有找到東西，但還沒做「{}」就停了。',
    'Something found, but stopped before these were done: {} and {}.':
        '有找到東西，但還沒做「{}」和「{}」就停了。',
    'Nothing found, but stopped before this was done: {}.':
        '沒有找到東西，但還沒做「{}」就停了。',
    'Nothing found, but stopped before these were done: {} and {}.':
        '沒有找到東西，但還沒做「{}」和「{}」就停了。',
    'Level and quality':
        '音量和音質',
    'Too quiet, clipped (flattened at full scale), clipped and then turned down, two channels that cancel, the high band missing, too few bits, mostly silence, a waveform off centre. One that was clipped, turned down and then resampled or saved as an MP3 is not found. One recording in both channels is only a note.':
        '太小聲、破音（削波）、破音之後才調小聲、兩個聲道互相抵銷、高頻被切掉、位元數不夠、大部分是靜音、波形偏一邊。破音之後又調小聲，再換取樣率或存成 MP3 的看不出來。兩個聲道是同一份的話只是附註。',
    'Samples flattened at full scale: {}, {}% of all.':
        '削波：有 {} 個樣本頂到滿刻度被壓平，占全部的 {}%。',
    'Clipped, then turned down':
        '削平之後才調小聲',
    'Tops cut off flat under full scale: {}, at {} dBFS, as when a clipped recording is turned down.':
        '滿刻度以下有 {} 處波峰被削平，停在 {} dBFS，破音之後調小聲就會這樣。',
    'Too quiet to tell whether it was turned down':
        '太小聲，看不出有沒有削平再調小聲',
    'Too quiet to tell whether it was clipped and then turned down.':
        '太小聲，看不出是不是削平之後才調小聲。',
    'Too few levels to tell whether it was turned down':
        '位元數太少，看不出有沒有削平再調小聲',
    'The samples have too few levels, as in 8 bits, to tell whether it was clipped and then turned down.':
        '樣本的格子太粗（像 8 位元），看不出是不是削平之後才調小聲。',
    'One recording in both channels':
        '兩個聲道是同一份',
    'One recording in both channels. The second against the first: {} dB, {} samples (+ is later).':
        '兩個聲道是同一份。第二聲道和第一聲道比：音量 {} dB，時間 {} 個樣本（+ 是比較晚）。',
    'One recording in both channels, one upside down':
        '兩個聲道是同一份，其中一個上下顛倒',
    'One recording in both channels, the second upside down. Against the first: {} dB, {} samples (+ is later).':
        '兩個聲道是同一份，第二聲道上下顛倒。和第一聲道比：音量 {} dB，時間 {} 個樣本（+ 是比較晚）。',
    'Too quiet to compare the two channels':
        '太小聲，兩個聲道沒得比',
    'Too quiet to tell whether both channels have one recording.':
        '太小聲，看不出兩個聲道是不是同一份。',
    'Too short to compare the two channels':
        '太短，兩個聲道沒得比',
    'Too short to tell whether both channels have one recording.':
        '太短，看不出兩個聲道是不是同一份。',
    'The two channels were not compared':
        '兩個聲道沒有比',
    'The two channels were not compared: the file could not be read a second time.':
        '兩個聲道沒有比：檔案後來讀不到。',
    'Quiet but for a few moments':
        '只有一小段有聲音',
    'Very quiet but for a few moments: the rest is at {} dBFS or less.':
        '除了很短的時間，其他都很小聲，音量在 {} dBFS 以下。',
    'The two channels cancel':
        '兩個聲道互相抵銷',
    'The two channels are each other upside down: mixed to one, hardly anything is left.':
        '兩個聲道的波形上下顛倒，混成單聲道會幾乎沒有聲音。',
    'High band left out by the format':
        '壓縮時切掉的高頻',
    'Nothing above {} Hz, as an MP3, OGG or M4A leaves it out to save space.':
        '{} Hz 以上沒有聲音，MP3、OGG 和 M4A 存檔時本來就會切掉。',
    'Over full scale':
        '超過滿刻度',
    'Goes {} dB over full scale, and clips once it is saved in 16 or 24 bits.':
        '超過滿刻度 {} dB，存成 16 或 24 位元就會削波。',
    'Right under full scale':
        '緊貼滿刻度',
    'The loudest sample is at {} dBFS, right under full scale.':
        '最大聲的地方是 {} dBFS，緊貼著滿刻度。',
    'Very quiet':
        '很小聲',
    'Very quiet: the loudest sample is at {} dBFS.':
        '很小聲：最大聲的地方只有 {} dBFS。',
    'Off centre':
        '波形偏離中心',
    'The waveform is off centre by {}% of full scale.':
        '波形偏離中心，偏了滿刻度的 {}%。',
    'High band missing':
        '高頻被切掉',
    'Nothing above {} Hz, where {} Hz would fit.':
        '{} Hz 以上是空的，這個取樣率可以錄到 {} Hz。',
    'High band made up':
        '高頻是假的',
    'Above {} Hz there is only a mirror image of what is under it.':
        '{} Hz 以上只是下面那一段的鏡像。',
    'Too few bits':
        '位元數不夠',
    'The samples use only {} bits.':
        '樣本實際只用到 {} 位元。',
    'Mostly silence':
        '大部分是靜音',
    '{}% of it is silence.':
        '有 {}% 是靜音。',
    'Loud and quiet alike':
        '大小聲差不多',
    'The loud and the quiet moments are only {} dB apart: a lot of noise, or a steady sound.':
        '大聲和小聲的地方只差 {} dB：雜音很多，或本來就是持續的聲音。',
    'Samples in a row that clip':
        '連續幾個樣本算削波',
    'Every channel in full (slower)':
        '每個聲道都細看（較慢）',
    'The band, the bits, the pauses and the noise of each channel too, and not of the loudest alone.':
        '頻寬、位元數、靜音和雜音也每個聲道各看一次，不只看最大聲的那個。',
    'Only {} samples, too few to tell whether the high band is there.':
        '只有 {} 個樣本，太短，看不出高頻有沒有被切掉。',
    'Dropouts and silent channels':
        '斷掉、沒聲音的聲道',
    'A stretch where every sample is the same (silence left on purpose counts too), or a channel that is dead, far too quiet or gone before the end. Gaps shorter than the setting are not listed: a recorder can lose as little as 10 ms, so set it lower to find those. Up to 2 s of blank where the file begins or ends is only a note. Pauses that are nothing but zeros, as after noise reduction, are one note, and a gap that falls into such a pause is counted with them. An MP3 or OGG lets the sound run into a gap, so a short one is missed there. A hole filled with a copy of the sound before it is not found, nor one in a file that was saved with dither afterwards.':
        '有一段完全沒有聲音（刻意留的靜音也會算），或某個聲道沒有聲音、特別小聲、錄到一半就沒了。比設定短的空白不會列。錄音時掉一小段可能只有 10 毫秒，要抓就把設定調小。開頭和結尾 2 秒以內的空白只附註。降噪過的錄音，停頓本來就全是 0，只記一條附註；剛好斷在這種停頓裡的也算在那一條，不會列成要看一下。MP3 和 OGG 會把旁邊的聲音帶進空白裡，短的空白看不出來。用前面的聲音補起來的洞找不到，斷掉之後又加過抖動（dither）再存檔的也找不到。',
    'Gap':
        '空白',
    'Nothing for {} s: every sample there is zero.':
        '有 {} 秒完全沒有聲音，樣本全是 0。',
    'Stuck':
        '卡住',
    'Stuck for {} s: the value never changes there.':
        '卡住 {} 秒，那一段的數值完全沒有變。',
    'Short blank at the start or end':
        '開頭或結尾有一小段空白',
    'Long blank at the start or end':
        '開頭或結尾空了很久',
    'Blank for {} s, where the file begins or ends.':
        '檔案的開頭或結尾有 {} 秒是空白。',
    'Blank pauses':
        '空白的停頓',
    'Pauses that are blank, as after noise reduction or in 8 bits: {}. The longest is {} s long, at {}.':
        '有 {} 個停頓完全空白，降噪過或 8 位元的錄音會這樣。最長的有 {} 秒，在 {}。',
    'Goes quiet before the end':
        '錄到一半就沒聲音',
    'From {} on there is hardly anything: {} dB under what was before.':
        '從 {} 到結尾幾乎沒有聲音，比前面小 {} dB。',
    'Dead channel':
        '聲道沒有聲音',
    'Nothing in this channel: the value never changes.':
        '這個聲道沒有聲音，數值從頭到尾都沒有變。',
    'Channel far too quiet':
        '聲道特別小聲',
    'This channel is {} dB quieter than the rest.':
        '這個聲道比其他聲道小聲 {} dB。',
    'Too quiet to tell':
        '太安靜，看不出來',
    'Too quiet to tell whether anything dropped out. Places: {}.':
        '太安靜，有 {} 個地方分不出有沒有斷掉。',
    'Shortest gap':
        '最短的空白',
    'A microphone always hisses, so a value that stays put this long usually means that no samples arrived.':
        '麥克風一定有底噪，樣本這麼久都不變，通常是沒有收到聲音。',
    'Quieter than the rest by':
        '比其他聲道小聲',
    'How far under the median of the other channels a channel has to be. There is no standard to go by; 40 dB is where I started.':
        '要比其他聲道的中位數低多少才算。這沒有標準可以查，40 dB 是我先定的。',
    'Recording format':
        '錄音格式',
    'Channels, sample rate, sample format and length, against what you fill in. An OGG that was cut short does not show it anywhere else: fill in the shortest length.':
        '聲道數、取樣率、樣本格式、長度，和你填的比。剪斷的 OGG 在別的地方看不出來，要填「長度最短」才抓得到。',
    'Channels: {}, not {}.':
        '有 {} 個聲道，不是 {} 個。',
    'Is at {} Hz, not {} Hz.':
        '取樣率是 {} Hz，不是 {} Hz。',
    'Sample format':
        '樣本格式',
    'Is stored as {}, not as {}.':
        '存成 {}，不是 {}。',
    'Too short':
        '太短',
    'Is {} s long, shorter than {} s.':
        '長 {} 秒，不到 {} 秒。',
    'Too long':
        '太長',
    'Is {} s long, longer than {} s.':
        '長 {} 秒，超過 {} 秒。',
    'any':
        '不限',
    '8-bit':
        '8 位元',
    '16-bit':
        '16 位元',
    '24-bit':
        '24 位元',
    '32-bit':
        '32 位元',
    'Shortest length':
        '長度最短',
    'Longest length':
        '長度最長',
    '64-bit float':
        '64 位元浮點',
    'mu-law':
        'μ-law',
    'Steady tones and hum':
        '固定頻率的雜音',
    'Mains hum, whines and whistles. Only a note, since a machine or an instrument is meant to have them. A tone has to go on for 3 seconds, or all through a shorter file, or a voice would be one too. The columns Lines and Comb have every line that stands out, so there can be numbers in them and no note.':
        '電源哼聲、嗡嗡聲、嘯叫。只附註，因為機器和樂器本來就會有。一個音要持續 3 秒以上，不到 3 秒的檔要從頭到尾都有，不然人聲也會算進來。表格的「窄頻線」和「梳狀」兩欄是全部突出的線，所以可能有數字而沒有附註。',
    'Hum':
        '哼聲',
    'Steady tones: {}, all multiples of {} Hz.':
        '有 {} 個固定的音，都是 {} Hz 的倍數。',
    'Steady tones':
        '固定的音',
    'Steady tones: {}, the clearest at {} Hz.':
        '有 {} 個固定的音，最明顯的在 {} Hz。',
    'Possible speech':
        '可能有人講話',
    'Picks out recordings to listen to. Knocks, and a machine that cycles, can pass for speech. Whispers are missed, and so are voices under a louder background. A long file is judged in pieces of up to a minute: a little talk that falls across two of them can be missed, and so can voices that fill one without a pause.':
        '只是線索，要自己聽過。敲擊聲和一下開一下關的機器也會像人聲。耳語抓不到，被背景的聲音蓋過去的人聲也抓不到。長的檔切成一分鐘以內的小段來看，幾句話剛好跨在兩段的交界，或人聲從頭到尾佔滿一段、完全沒有停頓時，可能報不到。',
    'Someone may be talking: {}% of that stretch sounds like speech, against {}% for a steady sound with the same spectrum.':
        '可能有人講話：這一段有 {}% 像人聲，同樣頻譜的持續聲音只有 {}%。',
    'Silero VAD is not installed.':
        '這台電腦沒有裝 Silero VAD。',
    'Too short to tell':
        '太短，看不出來',
    'Too short to tell whether anyone talks.':
        '太短，看不出有沒有人講話。',
    'Judged by':
        '用什麼判斷',
    'Do neighbouring files join':
        '前後檔接不接得起來',
    'For one recording cut into files. Two that follow each other are compared when their names differ only by the last number or, in names with a time, by the time. Takes recorded one at a time do not join. A pass is no proof: with 9 ms gone at 16 kHz it shows in fewer than three of ten seams in speech, and in none in white noise. A whole file that is missing in between shows no better, and a number that is left out is not told.':
        '一次錄音切成很多檔時用。前後相鄰、檔名只差最後一個數字的，才會拿來比；檔名裡有時間的，只能差時間。一支一支分開錄的本來就接不起來。通過不代表沒有掉東西：取樣率 16 kHz 的檔少了 9 毫秒，語音裡看得出來的不到三成，白噪音完全看不出來。中間少了一整支也一樣，檔名跳號不會提醒。',
    'Does not carry on':
        '接不起來',
    'Does not carry on from the end of {}.':
        '和 {} 的結尾接不起來。',
    'Begins with a repeat':
        '開頭重複',
    'Begins with samples that {} ended on.':
        '開頭的樣本，{} 的結尾已經有了。',
    'Nothing to hold it against':
        '前一個檔沒辦法比',
    'Comes after {}, which could not be used, so there was nothing to compare.':
        '前一個檔 {} 有問題，沒辦法比。',
    'At another rate':
        '取樣率不同',
    'Comes after {}, which is at another sample rate.':
        '前一個檔 {} 的取樣率不同，沒辦法比。',
    'Nothing to go by':
        '沒有線索',
    'Too short or too quiet to tell whether it carries on from {}.':
        '太短或太安靜，看不出和 {} 接不接得起來。',
    'Nothing to compare':
        '沒得比',
    'Nothing was compared: no two files that follow each other in one folder have names that differ only by the last number or a time.':
        '什麼都沒比：同一個資料夾裡前後相鄰的檔，名字沒有只差最後一個數字或時間的。',
    'Nothing to compare it with: no file before or after it in the same folder has a name that differs only by the last number or a time.':
        '沒得比：同一個資料夾裡，前後沒有檔名只差最後一個數字或時間的檔。',
    'Unlike the other files':
        '和整批不一樣',
    'For a folder that should sound alike. The loudness and the shape of the spectrum of every file are held against the median of all the files, and so are the noise and the SNR when they are measured. What is far from it is a note. The figures are those of the other checks: Level and quality has the loudness and the spectrum, and Background noise the noise and the SNR. It takes at least 10 files. It does not hear a room, and misses some when 30% of the files or more are wrong. The limits were set on short English sentences read in a studio, so with other recordings listen before you decide.':
        '給應該聽起來都差不多的一批檔用。拿每支檔的響度和頻譜形狀，和整批的中位數比，有量底噪和訊噪比的話也一起比，差很多的列成附註。數字來自其他勾選的檢測：響度和頻譜是「音量和音質」量的，底噪和訊噪比是「背景噪音」量的。至少要 10 支檔。殘響聽不出來，三成以上的檔都不對的時候會漏。門檻是用錄音室裡的英文短句定的，別的錄音要自己聽過再決定。',
    'Louder than the others':
        '比其他檔大聲',
    '{} dB louder than the median of the files, at {} LUFS.':
        '比整批的中位數大聲 {} dB，是 {} LUFS。',
    'Quieter than the others':
        '比其他檔小聲',
    '{} dB quieter than the median of the files, at {} LUFS.':
        '比整批的中位數小聲 {} dB，是 {} LUFS。',
    'Much quieter than the others':
        '比其他檔小聲很多',
    'At least {} dB quieter than the median of the files, and under {} LUFS.':
        '比整批的中位數至少小聲 {} dB，不到 {} LUFS。',
    'Noisier than the others':
        '比其他檔吵',
    '{} dB more noise than the median of the files, at {} dBFS.':
        '底噪比整批的中位數高 {} dB，是 {} dBFS。',
    'Less noise than the others':
        '噪音比其他檔少',
    '{} dB less noise than the median of the files, at {} dBFS.':
        '底噪比整批的中位數低 {} dB，是 {} dBFS。',
    'A lower SNR than the others':
        '訊噪比低於其他檔',
    'The SNR is {} dB under the median of the files, at {} dB.':
        '訊噪比低於整批的中位數 {} dB，是 {} dB。',
    'A higher SNR than the others':
        '訊噪比高於其他檔',
    'The SNR is {} dB over the median of the files, at {} dB.':
        '訊噪比高於整批的中位數 {} dB，是 {} dB。',
    'Another spectrum than the others':
        '頻譜和其他檔不一樣',
    'The shape of the spectrum is {} dB from the median of the files. It differs most at {} Hz, by {} dB.':
        '頻譜形狀和整批的中位數差 {} dB，差最多的是 {} Hz 附近，{} dB。',
    'Loudness not compared':
        '響度沒有比',
    'The loudness was not compared: this file has none, as when it is very short.':
        '響度沒有比：這支檔量不到，例如太短。',
    'Noise not compared':
        '底噪沒有比',
    'The noise was not compared: there is no figure of it for this file.':
        '底噪沒有比：這支檔沒有這個數字。',
    'SNR not compared':
        '訊噪比沒有比',
    'The SNR was not compared: there is no figure of it for this file.':
        '訊噪比沒有比：這支檔沒有這個數字。',
    'Spectrum not compared':
        '頻譜沒有比',
    'The spectrum was not compared: this file has none, as when it is very short.':
        '頻譜沒有比：這支檔量不到，例如太短。',
    'Spectrum not compared, at a lower rate':
        '頻譜沒有比，取樣率比較低',
    'The spectrum was not compared: most of the files have a higher sample rate.':
        '頻譜沒有比：大部分的檔取樣率比這支高。',
    'Loudness of all the files':
        '整批的響度',
    'Loudness: the median of {} files is {} LUFS. Unlike the others: {}.':
        '響度：{} 支檔的中位數是 {} LUFS，差很多的有 {} 支。',
    'Noise of all the files':
        '整批的底噪',
    'Noise: the median of {} files is {} dBFS. Unlike the others: {}.':
        '底噪：{} 支檔的中位數是 {} dBFS，差很多的有 {} 支。',
    'SNR of all the files':
        '整批的訊噪比',
    'SNR: the median of {} files is {} dB. Unlike the others: {}.':
        '訊噪比：{} 支檔的中位數是 {} dB，差很多的有 {} 支。',
    'Spectrum of all the files':
        '整批的頻譜',
    'Spectrum: {} files compared. Unlike the others: {}.':
        '頻譜：比了 {} 支檔，差很多的有 {} 支。',
    'The loudness was not compared: that takes {} files that have one, and there are {} here.':
        '響度沒有比：至少要 {} 支檔量得到，這次只有 {} 支。',
    'The noise was not compared: that takes {} files with a figure of it, and there are {} here.':
        '底噪沒有比：至少要 {} 支檔有這個數字，這次只有 {} 支。',
    'The SNR was not compared: that takes {} files that have one, and there are {} here.':
        '訊噪比沒有比：至少要 {} 支檔有這個數字，這次只有 {} 支。',
    'The spectrum was not compared: that takes {} files that have one, and there are {} here.':
        '頻譜沒有比：至少要 {} 支檔量得到，這次只有 {} 支。',
    'Nothing compared':
        '都沒有比',
    'Nothing was compared: that takes at least {} files whose sound can be read, and there are {} here.':
        '都沒有比：至少要 {} 支讀得到聲音的檔，這次只有 {} 支。',
    'Loudness and spectrum not compared':
        '響度和頻譜沒有比',
    'The loudness and the spectrum were not compared: they are figures of Level and quality, which was not ticked.':
        '響度和頻譜沒有比：這兩個數字是「音量和音質」量的，這次沒有勾。',
    'Repeated passages':
        '重複的片段',
    'What is there twice: a file that is a copy of another, or a passage that is also in another file or comes back in the same one, because it was pasted in or written again. A copy of a whole file is found however short it is, and a passage when it is at least as long as set here. A copy that was made louder or quieter, resampled, or saved as MP3 is not found, nor a passage that repeats in only some of the channels. In a recording so quiet that most samples are zero, passages are missed.':
        '找出現兩次的東西：整支檔和別支一模一樣，或是有一段在別支檔裡也有、在同一支裡又出現一次，像是貼進去的，或是同一段寫了兩次。整支一樣的不管多短都找得到；裡面的一段，至少要有這裡設定的長度才找得到。調過音量、換過取樣率、存成 MP3 的複製找不到，只有一部分聲道重複的也找不到。錄音小聲到大部分樣本都是 0 的時候，裡面的一段會漏掉。',
    'Shortest passage':
        '最短的片段',
    'A copy of a whole file is found however short it is.':
        '整支一樣的檔，不管多短都找得到。',
    'Copy of another file':
        '整支和別的檔一樣',
    'The same as {}, sample for sample.':
        '整支和 {} 一模一樣。',
    'Also in another file':
        '別的檔裡也有',
    'The {} s from {} on are also in {}, from {} on.':
        '有 {} 秒（從 {} 起）在 {} 裡也有，那邊從 {} 起。',
    'Twice in the file':
        '同一支裡重複',
    'The {} s from {} on are the same as those from {} on.':
        '有 {} 秒（從 {} 起）和 {} 起的那一段一樣。',
    'Only compared as a whole: {} samples are too few to look for a passage in.':
        '只有 {} 個樣本，太短，只比了整支是不是一樣。',
    'Not at this sample rate':
        '取樣率不合',
    'Only compared as a whole: at {} Hz, passages of {} s cannot be looked for.':
        '取樣率是 {} Hz，沒辦法找 {} 秒的片段，只比了整支是不是一樣。',
    'Changed or gone':
        '變過或不見了',
    'Has changed or gone since it was read, so no passage was looked for in it.':
        '讀過之後變過或不見了，沒有找裡面的片段。',
    'Too long to look through':
        '太長，沒找裡面的片段',
    'Too long, so it was only compared as a whole. A WAV or FLAC of any length is looked through if its header has the right length.':
        '太長，只比了整支是不是一樣。WAV 和 FLAC 只要檔頭的長度寫對，不管多長都會找裡面的片段。',
    'Changed since the list':
        '檔案有沒有變過',
    'Every file against a list of SHA256 sums made earlier, by KudioStudio or sha256sum.':
        '和之前存的 SHA256 清單比，KudioStudio 或 sha256sum 存的都可以。',
    'Changed':
        '變過了',
    "Not what it was: its SHA256 is not the list's.":
        '內容變過了，SHA256 和清單裡的不一樣。',
    'Not in the list':
        '清單裡沒有',
    'Is not in the list.':
        '清單裡沒有這個檔。',
    'Several of that name':
        '有好幾個同名的檔',
    '{} files here are called {}, and the list does not tell which is which, so this one may have changed.':
        '這裡有 {} 個檔叫 {}，清單分不出是哪一個，所以看不出這個檔有沒有變過。',
    'In the list and not here':
        '清單裡有，這裡沒有',
    'May have changed':
        '可能變過',
    'The list has this name with another SHA256: the file may have changed, or be another one of that name.':
        '清單裡有這個檔名，但 SHA256 不同：可能變過，也可能是另一支同名的檔。',
    '{} is in the list and not here.':
        '清單裡有 {}，這裡找不到。',
    'Under another name in the list':
        '在清單裡是別的名字',
    'The same as {} in the list, under another name or in another folder.':
        '和清單裡的 {} 內容相同，名字或位置不同。',
    'In the list and not chosen':
        '清單裡有，這次沒選',
    'In the list and here, but not chosen: {}.':
        '清單裡另外有 {} 個檔還在，只是這次沒有選。',
    'Lines not understood':
        '看不懂的行',
    'Lines with a SHA256 that are not understood: {}.':
        '清單裡有 {} 行寫了 SHA256，但看不懂是哪個檔。',
    'SHA256 list':
        'SHA256 清單',
    'The SHA256 list':
        'SHA256 清單',
    'no list chosen':
        '還沒選清單',
    'Fill in at least one of these first.':
        '請先至少填一項。',
    'The SHA256 list could not be opened.':
        'SHA256 清單打不開。',
    'No line with a SHA256 in that list is understood.':
        '那份清單裡有 SHA256，但看不懂是哪個檔的。',
    'The SHA256 list cannot be read as text.':
        '那份 SHA256 清單讀不出文字。',
    'There is no SHA256 sum in that list.':
        '那份清單裡沒有 SHA256。',
    "kudio's rules":
        'kudio 的規則',
    'Silero VAD':
        'Silero VAD',
    'kudio goes by rules, a short frame at a time. Silero VAD is a trained model, and slower.':
        'kudio 照規則一小段一小段判斷；Silero VAD 是訓練過的模型，比較慢。',

    # the page of the checks
    'Choose the recordings first.':
        '先選錄音。',
    'Tick at least one check first.':
        '至少先勾一項檢測。',
    "Stopped before this file's turn.":
        '停止的時候還沒輪到這個檔。',
    'None of the chosen checks applies to this file.':
        '勾選的檢測都不適用這個檔。',
    '{} files are not looked at.':
        '不檢查 {} 檔。',
    'Not found: moved or renamed, perhaps, or on a drive that is not connected.':
        '找不到，可能移走或改名了，或是那個磁碟沒有接上。',
    'This folder would not open, so nothing in it was checked.':
        '這個資料夾打不開，裡面的檔都沒有檢查。',
    'No recordings were found here.':
        '這裡沒有找到錄音檔。',
    'Files that are not in the list, because the run was stopped before their turn: {}.':
        '有 {} 個檔在停止的時候還沒輪到，不在清單裡。',
    'All that were checked':
        '檢查過的全部',
    'Anything found, or not clear':
        '有問題或看不出來',
    'The file itself':
        '檔案本身',
    '{} more like it, not listed one by one.':
        '還有 {} 個一樣的，沒有一個一個列出來。',
    'The file is not there any more: moved or renamed, perhaps.':
        '找不到這個檔，可能移走或改名了。',
    'It could not be read: no permission, or another program has it open.':
        '沒辦法讀這個檔：沒有權限，或別的程式正在用它。',
    'The file is only {} s long now and does not get this far.':
        '這個檔現在只有 {} 秒，沒有這個位置了。',
    'There was not enough memory to read this stretch.':
        '記憶體不夠，讀不了這一段。',
    'It could not be read.':
        '讀不到這個檔。',
    'Figures of every file, and of each folder (CSV)':
        '每個檔和每個資料夾的數值（CSV）',
    'Everything that was found (CSV)':
        '找到的每一個問題（CSV）',
    'SHA256 list, to see later whether a file has changed':
        'SHA256 清單，以後可以查檔案有沒有變過',
    'Saving the results …':
        '正在儲存檢查結果 …',
    'Stopped before it was saved.':
        '還沒存完就停止了，什麼都沒有存。',
    'No permission to write in that folder.':
        '沒有權限寫進那個資料夾。',
    'It could not be saved in that folder.':
        '沒辦法存進那個資料夾。',
    'This is no saved set of checks.':
        '這不是存下來的檢測組合。',
    'This set of checks is from a newer KudioStudio.':
        '這份檢測組合是比較新的 KudioStudio 存的。',
    'The file could not be opened.':
        '這個檔打不開。',
    'It could not be saved there.':
        '沒辦法存在那裡。',
    'There is no check called {} here, so it was left out.':
        '這一版沒有叫 {} 的檢測，這一項略過。',
    '{} works another way now than when this set was saved, so it can find other things.':
        '「{}」的算法在存了這份組合之後改過，找到的可能不一樣。',
    '{} has no setting called {} here, so it was left out.':
        '「{}」沒有叫 {} 的設定，這一項略過。',
    '{}: {} cannot be {} here, so it is {}.':
        '「{}」的「{}」不能是 {}，改用 {}。',
    'What was set for {} is not understood, so it was left out.':
        '看不懂 {} 算什麼，這一項略過。',
    '{} cannot be saved here, so it was left out.':
        '這一版沒辦法存 {}，這一項略過。',
    '{} has to be one of {}':
        '{} 要從這幾個裡選：{}',
    'Edit one file':
        '單檔編輯',
    'Stop the recording first: it would pick up what is played on that page.':
        '請先停止錄音，不然那一頁播的聲音會錄進去。',
    'Save the results…':
        '存成檔案…',
    'Check a lot of recordings':
        '檢查一批錄音',
    'Which files have something wrong, and at what second: click a line and hear it. The files are only read.':
        '哪幾支有問題、在第幾秒，點一下就聽得到。只會讀取，不會改到任何錄音。',
    'No recordings chosen yet':
        '還沒選錄音',
    'Choose a folder, or drop one on the window. The folders inside it are checked too.':
        '選一個資料夾，或把資料夾拖進視窗。裡面的子資料夾也會檢查。',
    'Choose a folder…':
        '選資料夾…',
    'Choose another…':
        '換一個…',
    'Something else…':
        '其他…',
    'A folder…':
        '資料夾…',
    'The Files list':
        '檔案清單',
    'The open file':
        '開著的檔案',
    'Type a path or a pattern…':
        '輸入路徑或萬用字元…',
    'A folder of recordings to check':
        '選要檢查的資料夾',
    'Check these recordings':
        '檢查這些錄音',
    'Choose':
        '選擇',
    'A folder, a file, or a pattern: D:\\rec\\*_s1.wav':
        '資料夾、檔案或萬用字元，例如 D:\\rec\\*_s1.wav',
    'Listing the files…':
        '正在列檔…',
    'Listing the files: {} so far':
        '正在列檔，目前 {} 個',
    'There are no recordings in it.':
        '裡面沒有錄音檔。',
    '1 recording':
        '1 支錄音',
    '{} recordings':
        '{} 支錄音',
    '{} of sound':
        '共 {}',
    '1 second':
        '1 秒',
    '{} seconds':
        '{} 秒',
    '{} min':
        '{} 分鐘',
    '{} h {} min':
        '{} 小時 {} 分鐘',
    'with the folders inside':
        '含子資料夾',
    'As it is on disk: what has not been saved is not in it.':
        '檢查的是硬碟上的檔，還沒存的編輯不算在內。',
    '{} more will not be checked: {}':
        '另外有 {} 個 {} 檔不會檢查',
    'Not found, of what was chosen: {}':
        '選的裡面有 {} 個找不到',
    'Folders that would not open: {}':
        '有 {} 個資料夾打不開',
    'Nothing to check in: {}':
        '有 {} 個來源裡沒有錄音檔',
    'Left out: {}. The window could not tell where it is on disk, so choose it with the button here.':
        '少了 {}：視窗查不出它在磁碟上的哪裡，請用這裡的按鈕選。',
    'Left out: {} and {} more. The window could not tell where they are on disk, so choose them with the button here.':
        '少了 {} 和另外 {} 個：視窗查不出它們在磁碟上的哪裡，請用這裡的按鈕選。',
    'Open the files without checking':
        '不檢查，直接放進單檔編輯',
    'Checks: {} chosen':
        '檢測：已選 {} 項',
    'Click one to see what it finds, what it misses, and its settings.':
        '點一項，右邊是它找什麼、抓不到什麼，和可以調的設定。',
    'Click a check on the left. What it finds, what it misses and its settings come here.':
        '點左邊的一項檢測，這裡會寫它找什麼、抓不到什麼，和可以調的設定。',
    'Show less':
        '收起',
    'Open a set…':
        '載入組合…',
    'Save the set…':
        '存組合…',
    'Sets of checks (*.json)':
        '檢測組合 (*.json)',
    'Save this set of checks':
        '儲存這份檢測組合',
    'Open a set of checks':
        '載入檢測組合',
    'Saved as {}.':
        '已存成 {}。',
    '{} is open.':
        '已載入 {}。',
    'Settings for {}':
        '{}的設定',
    'Save the paths in the set too':
        '組合裡也存路徑',
    'The folder that was chosen, and where the SHA256 list is. Those often have your own name in them.':
        '選的資料夾，和 SHA256 清單的位置。路徑裡常常有你的名字。',
    'Whether it opens, breaks off, or has no sound at all. This is always looked at.':
        '打不打得開、有沒有斷掉、是不是完全沒有聲音。這一項一定會看。',
    'Slower':
        '較慢',
    'Ticked and set as they were last time.':
        '檢測和設定照上次的填好了。',
    'Back to the defaults':
        '回到預設',
    'Checking {}':
        '正在檢查 {}',
    'So far {}':
        '已經過了 {}',
    'About {} to go':
        '大概還要 {}',
    'Found so far':
        '目前找到',
    '{} not usable':
        '{} 支不能用',
    '{} worth a look':
        '{} 支要看一下',
    'Not the final count.':
        '還不是最後的數字。',
    'Not the final count. The checks between files ({}) run last, and can add to it.':
        '還不是最後的數字。檔案和檔案之間的檢測（{}）排在最後才跑，跑完可能會再多。',
    'What has been checked is kept. The files whose turn had not come are listed as not checked.':
        '做完的會留著。沒輪到的檔會列在「沒檢查」，一支一行。',
    '1 check: {}.':
        '1 項檢測：{}。',
    '{} checks: {}.':
        '{} 項檢測：{}。',
    'Saved in {} at the end.':
        '跑完存進 {}。',
    'Nothing is saved at the end; the results are looked at here.':
        '跑完不存檔，結果在畫面上看。',
    'Heard':
        '聽過',
    'Seen':
        '看過',
    '{} gone through, {} to go':
        '看過 {} 支，還有 {} 支',
    'All {} gone through':
        '{} 支都看過了',
    'What each of these makes of the file':
        '找到這些的時候，檔案算什麼',
    'The results go by it at once, with nothing to run again.':
        '改了結果馬上跟著變，不用重跑。',
    'Files to save: {}':
        '存成檔案：{} 種',
    'Files to save: none, only look at it here':
        '存成檔案：不存，只在畫面上看',
    'In {}, once all of it is checked':
        '全部檢查完就存進 {}',
    'They can be saved afterwards too, with nothing to run again.':
        '檢查完再存也可以，不用重跑。',
    'The folder to save in':
        '存到哪個資料夾',
    'no folder chosen':
        '還沒選資料夾',
    'To check the list with sha256sum -c or a program like it, save it in the folder of the recordings and run it there: the names in it are relative to that folder.':
        '要用 sha256sum -c 這類程式核對，就把清單存在錄音的資料夾裡，並在那裡執行。檔名是相對路徑，從那個資料夾算起。',
    'Choose the folder to save in first.':
        '請先選要存到哪個資料夾。',
    'Start checking':
        '開始檢查',
    'Back to the results':
        '回到結果',
    'The files are only read. Nothing in them is changed.':
        '只會讀取，不會改到任何錄音。',
    'the results are saved as well':
        '結果會存成檔案',
    'nothing saved, only looked at here':
        '結果只在畫面上看',
    'File {} of {}':
        '第 {} 支，共 {} 支',
    '; ':
        '，',
    ', ':
        '、',
    '{} passed':
        '{} 支通過',
    '{} not clear':
        '{} 支看不出來',
    '{} not checked':
        '{} 個沒檢查',
    '1 file checked':
        '檢查了 1 支',
    '{} files checked':
        '檢查了 {} 支',
    '1 check':
        '1 項檢測',
    '{} checks':
        '{} 項檢測',
    'took {}':
        '花了 {}',
    'Stopped, so the files that were ticked were not saved.':
        '停止了，勾選的檔沒有存。',
    'Stopped before the first file, so there are no results.':
        '第一支檔還沒檢查就停止了，沒有結果。',
    'Stopped before the first file, so there are no results and nothing was saved.':
        '第一支檔還沒檢查就停止了，沒有結果，也沒有存檔。',
    'stopped before the end':
        '中途停止',
    'stopped before the end, not finished: {}':
        '中途停止，沒做完：{}',
    'Saved in {}: {}.':
        '已存進 {}：{}。',
    'The names in it start from {}.':
        '裡面的檔名從 {} 算起。',
    'What was found':
        '檢查結果',
    '1 file could not be read when it was checked, so it is not in the SHA256 list: {}.':
        '有 1 支在檢查的時候讀不到，所以不在 SHA256 清單裡：{}。',
    '{} files could not be read when they were checked, so they are not in the SHA256 list: {}.':
        '有 {} 支在檢查的時候讀不到，所以不在 SHA256 清單裡：{}。',
    '1 file could not be read just now, so it is not in the SHA256 list: {}.':
        '有 1 支現在讀不到，所以不在 SHA256 清單裡：{}。',
    '{} files could not be read just now, so they are not in the SHA256 list: {}.':
        '有 {} 支現在讀不到，所以不在 SHA256 清單裡：{}。',
    '1 file has changed since it was checked: {}.':
        '有 1 支在檢查之後改過：{}。',
    '{} files have changed since they were checked: {}.':
        '有 {} 支在檢查之後改過：{}。',
    '1 file is not where it was any more: {}.':
        '有 1 支現在找不到：{}。',
    '{} files are not where they were any more: {}.':
        '有 {} 支現在找不到：{}。',
    '{} and {} more':
        '{}，還有 {} 支',
    'What is saved is what was found when they were checked.':
        '存下來的是檢查那時候的結果。',
    'What is saved is what was found when they were checked. The SHA256 list leaves them out.':
        '存下來的是檢查那時候的結果，SHA256 清單裡沒有這幾支。',
    'Check another folder…':
        '檢查另一個資料夾…',
    'Change the checks':
        '改檢測',
    'Save the results':
        '儲存檢查結果',
    'Not about any one file':
        '不屬於某一個檔',
    'There is nothing to play here.':
        '這一列沒有聲音可以播。',
    "Can't play":
        '不能播',
    'each with its reason':
        '每一個都寫了原因',
    '↑ ↓ the line above and below; Space plays and stops':
        '↑ ↓ 換上一列、下一列，空白鍵播放和停止',
    'Click a heading to sort by it, and again to turn the order round. Click a line to look at it and to hear it, as in the list.':
        '點欄位標題就依那一欄排序，再點一次順序反過來。點一列和在清單上點一樣。',
    'In a file with more than one channel, measured on the average of the channels: {}.':
        '不只一個聲道的檔，這是各聲道平均後的數值：{}。',
    'In a file with more than one channel, these are of the average of the channels: {}. Clipped and Flat tops count every channel.':
        '不只一個聲道的檔，這幾欄是各聲道平均後的數值：{}。「削波」和「平頂」每個聲道都看，加在一起算。',
    'Each channel on a line of its own':
        '各聲道分開列',
    'What was measured on the average alone is blank. With Every channel in full ticked there is more of each.':
        '只看各聲道平均的數值，聲道那幾列是空的。檢測時勾「每個聲道都細看」，每個聲道會多幾個數值。',
    '1 more place':
        '另外 1 處',
    '{} more places':
        '另外 {} 處',
    '{} more in this file, which are only counted':
        '這個檔還有 {} 處，只算了數量',
    'List':
        '清單',
    'Table':
        '數值表格',
    'What was measured in each file, a line for each. A click on a heading sorts by it, and a second click turns the order round.':
        '每支檔量到的數值，一支一列。點欄位標題就依那一欄排序，再點一次順序反過來。',
    'No file is long enough for a spectrum.':
        '沒有夠長、可以算頻譜的檔。',
    'This needs the check called Level and quality.':
        '要勾「音量和音質」這項檢測才有。',
    'None of the checks that ran measures anything to draw.':
        '這次勾的檢測沒有可以畫的數值。',
    'Click a file to look at it and to hear it. Shaded: a gap, where at least a whole take and two seconds are missing. Ringed: a file with something found in it.':
        '點一支檔，看它的圖、聽它的聲音。陰影：空檔，至少少了一整支檔而且超過兩秒。加框：有發現的檔。',
    'Whole file':
        '整支',
    'First 60 s':
        '開頭 60 秒',
    'This file has changed since it was checked. What is shown and played is the file as it is now.':
        '這個檔在檢查之後改過。下面看到、聽到的是它現在的樣子。',
    'Click a line to look at its place in the file and to hear it.':
        '點一列，看那個位置的圖，聽那一段聲音。',
    'Details':
        '詳細',
    'There is nothing to play through on this computer right now, so ▶ makes no sound. The picture is still there to look at.':
        '這台電腦現在沒有播放裝置，按 ▶ 不會有聲音。圖照常可以看。',
    'It would not play. Check the speakers or headphones and press ▶ again.':
        '播不出來。檢查喇叭或耳機，再按一次 ▶。',
    'Press ▶ to play.':
        '按 ▶ 播放。',
    'All channels averaged':
        '各聲道平均',
    'Left channel':
        '左聲道',
    'Right channel':
        '右聲道',
    'Channel {}':
        '第 {} 聲道',
    'The channel that is shown and played':
        '要看、要聽的聲道',
    'Hear the other file':
        '聽另一個檔',
    'Back to the first file':
        '回到原本的檔',
    'From {} s before it':
        '從前 {} 秒開始播',
    'Only the first 60 s':
        '只播開頭 60 秒',
    '◀ Previous':
        '◀ 上一個',
    'Next ▶':
        '下一個 ▶',
    'The line above (↑)':
        '上一列（↑）',
    'The line below (↓)':
        '下一列（↓）',
    'Edit this file':
        '到單檔編輯',
    'Open the file for editing, with this place selected':
        '開這個檔來編輯，並選好這個位置',
    'Play or stop (Space)':
        '播放或停止（空白鍵）',
    'All files (*.*)':
        '所有檔案 (*.*)',
    'Audio files (*.wav;*.flac;*.ogg;*.mp3;*.aiff;*.aif)':
        '音訊檔 (*.wav;*.flac;*.ogg;*.mp3;*.aiff;*.aif)',
    'Audio (*.wav;*.flac;*.mp3;*.ogg;*.aiff;*.aif)':
        '音訊檔 (*.wav;*.flac;*.mp3;*.ogg;*.aiff;*.aif)',
    'FLAC (*.flac)':
        'FLAC 檔 (*.flac)',
    'AIFF (*.aiff;*.aif)':
        'AIFF 檔 (*.aiff;*.aif)',
    'Manifest (*.json)':
        'Manifest (*.json)',
    'JSON (*.json)':
        'JSON 檔 (*.json)',
    'CSV (*.csv)':
        'CSV 檔 (*.csv)',
    'Audacity labels (*.txt)':
        'Audacity 標籤 (*.txt)',
    'Labels (*.txt;*.tsv;*.json)':
        '標記檔 (*.txt;*.tsv;*.json)',
    'Background noise':
        '背景噪音',
    'How far the voice is over what is left in the pauses. It is for recordings of talk: in one of a machine or a steady sound nothing stands out, and it says that it cannot tell. A room that echoes counts as noise, and people who talk in the background count as voice. Noise that gets much louder part of the way through can be missed, and so can noise in only one of several channels, since it goes by their average.':
        '看講話比停頓時剩下的聲音大多少。這一項是給有人講話的錄音用的：錄機器或持續的聲音，沒有東西比背景突出，會寫看不出來。回音大的房間會算成噪音，旁邊的人講話會算成人聲。錄到一半才變得很大聲的噪音可能漏掉；看的是各聲道的平均，所以好幾個聲道裡只有一個吵也可能漏掉。',
    'Voice over the background by less than':
        '講話比背景大不到',
    'At 12 dB, about half of the recordings with noise 10 dB under the voice are told as noisy, and hardly any with noise 15 dB under it.':
        '設 12 dB 時，噪音比講話小 10 dB 的錄音，大約一半會寫噪音偏大，小 15 dB 的幾乎不會。',
    'Noisy':
        '噪音偏大',
    'Noisy: the voice is about {} dB over the background, or less.':
        '噪音偏大：講話只比背景大 {} dB 左右，也可能更少。',
    'Noisy, mostly low':
        '噪音偏大，主要是低頻',
    'Noisy, and most of it is under 300 Hz: the voice is about {} dB over the background, or less.':
        '噪音偏大，主要在 300 Hz 以下：講話只比背景大 {} dB 左右，也可能更少。',
    'Cannot tell how noisy':
        '看不出噪音大不大',
    'No clear voice over the background, which is at {} dBFS: nobody may be talking, or the noise covers it.':
        '聽不出清楚的講話，背景在 {} dBFS：可能本來就沒人講話，也可能被噪音蓋過。',
    'No pause to measure the noise in':
        '沒有停頓，量不到背景',
    'Too short, without a pause, or with pauses that are all zeros, so the background cannot be measured, and the quiet moments are hardly quieter than the rest.':
        '太短、中間沒有停頓，或是停頓全是 0，所以量不到背景，而且安靜的時候也沒有小聲多少。',
    'Noise':
        '底噪',
    'Voice over the background not measured':
        '沒有量到講話比背景大多少',
    'How far the voice is over the background was not measured: {}. All of it together is {} dB over its quiet moments, so it does not count as noisy.':
        '沒有量到講話比背景大多少：{}。整支檔比它安靜的時候大 {} dB，所以沒有算成噪音偏大。',
    'the recording is too short':
        '錄音太短',
    'there is no pause in it':
        '中間沒有停頓',
    'the pauses are all zeros':
        '停頓全是 0',
    'no clear voice was made out':
        '聽不出清楚的講話',
    'Changes part of the way through':
        '中途變化',
    'Where the background gets louder or quieter and stays that way: the gain was turned, another microphone was used, a fan came on. It needs 40 seconds or more. In a meeting about half of the changes of the gain by 6 dB are missed, and so are slow ones, and those that are taken back within two minutes. A change in only one of several channels can be missed too, since it goes by their average. Not every change is a fault.':
        '找背景從哪裡開始變大或變小，而且之後都維持那樣：調了增益、換了麥克風、冷氣開了。檔案要 40 秒以上。開會的錄音裡，增益調了 6 dB 的大約漏掉一半；慢慢變的，和兩分鐘內又變回來的，也找不到。看的是各聲道的平均，只有其中一個聲道變了可能漏掉。有變化不一定是錄壞了。',
    'Background gets louder':
        '背景變大聲',
    'From {} on, the background is {} dB louder.':
        '從 {} 起，背景大了 {} dB。',
    'Background gets quieter':
        '背景變小聲',
    'From {} on, the background is {} dB quieter.':
        '從 {} 起，背景小了 {} dB。',
    'Voice at another level':
        '講話音量變了',
    'From {} on, the voice is at {} dBFS. Before that it is at {} dBFS.':
        '從 {} 起，講話在 {} dBFS，之前在 {} dBFS。',
    'Quiet moments at another level':
        '安靜的時候音量變了',
    'From {} on, the quiet moments are at another level.':
        '從 {} 起，安靜的時候音量不一樣了。',
    'Too short to look for a change':
        '太短，沒有檢查變化',
    'Less than 40 s of sound, too short to look for a change.':
        '有聲音的部分不到 40 秒，太短，沒有檢查中途變化。',
    'SHA256 lists (*.sha256;*.txt)':
        'SHA256 清單 (*.sha256;*.txt)',
}
