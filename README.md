<p align="center">
  <img src="assets/logo.svg" width="88" height="88" alt="Antigravity Quick Chat Logo" />
</p>

<h1 align="center">Antigravity Quick Chat</h1>

<p align="center">
  <strong>極簡現代化的 Windows 全域熱鍵懸浮 AI 聊天與翻譯小工具</strong><br/>
  零本機 Port ・ 不佔用 Antigravity 側邊欄 Conversations ・ 12 套暗 / 亮風格 ・ 微軟神經網路語音朗讀
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Platform-Windows%2010%2F11-0078D6?style=flat-square&logo=windows" alt="Windows" />
  <img src="https://img.shields.io/badge/Frontend-Vue%203%20%2B%20TypeScript-42B883?style=flat-square&logo=vuedotjs" alt="Vue 3" />
  <img src="https://img.shields.io/badge/Runtime-Python%203.12%20%2B%20WebView2-3776AB?style=flat-square&logo=python" alt="Python" />
  <img src="https://img.shields.io/badge/License-MIT-f472b6?style=flat-square" alt="MIT License" />
</p>

---

## 操作示範 Demo

https://github.com/user-attachments/assets/8b413848-5377-438e-aa3b-a9b62bac728a

<p align="center"><sub>🔊 1080p / 60fps，含中文旁白與配樂（請開啟聲音）・ 動畫原始碼：<a href="docs/video/intro.html">docs/video/intro.html</a>（HTML 動態排版，<code>build_audio.py</code> 產生配音配樂、<code>render.py</code> 輸出影片）</sub></p>

<details>
<summary>無聲動畫版（自動播放）</summary>
<p align="center">
  <img src="docs/demo.webp" alt="Antigravity Quick Chat 產品介紹動畫" width="800" />
</p>
</details>

> 按下 **`Alt + Space`** 隨時喚出懸浮小窗；在任何軟體反白文字按 **`Alt + E`** 喚出浮動動作列，一鍵翻譯 / 潤飾——**輸入框裡原地替換，網頁或聊天訊息則直接在懸浮窗顯示結果**。輸入 **`/`** 開啟指令面板，快捷網址與 15 種離線小工具不耗額度。用完按 **`Esc`** 瞬間收起、**`/clear`** 一鍵清空，完全不會在 Antigravity App 側邊欄堆滿臨時對話紀錄。

---

## 核心特色 Highlights

- **全域熱鍵秒開秒收**：預設 `Alt + Space` 喚出 / 隱藏、`Alt + E` 在任何軟體反白或對焦文字框喚出浮動動作列（支援**自訂鍵盤錄製熱鍵**）。多螢幕環境下視窗會出現在**滑鼠所在的螢幕**，反白快選也會留在原本操作的螢幕。
- **反白浮動動作列（`Alt + E`）**：
  - 在游標 / 文字框旁彈出迷你工具列，按 **`1` ~ `9`** 或點擊執行動作；內建**翻譯**（自動判斷：中文翻英文、其他語言翻成繁體中文）、中文潤飾、商務英文潤飾、整理重點、解釋 / 除錯，也可「自訂…」臨時下指令。
  - **自動判斷選取位置**：在可編輯的輸入框內直接**原地替換**原文；選取的是網頁、文件或聊天泡泡等唯讀文字時，結果改顯示在**懸浮窗卡片**中，可一鍵**複製**或**貼上**，不會誤貼到別處。
  - 未框選文字時自動擷取游標到輸入框開頭的內容；動作可在設定中自由新增、**拖曳排序**（對應數字鍵）與刪除，並分別指定「原地替換」或「在主視窗顯示」。
  - 三種觸發模式可切換：**浮動工具列**（預設）、**視窗內動作列**（喚出主視窗並顯示反白預覽與 `1`~`9` 快速鈕），或**直接自動翻譯**（不挑動作，反白後直接送進翻譯分頁）。
- **`/` 指令面板：快捷網址＋離線工具**：
  - **快捷網址**：輸入 `/g 關鍵字`、`/gh`、`/jira 123` 等關鍵字直接開啟搜尋或內部系統，支援 `{q}` / `{raw}` 網址樣板與正規表示式自動偵測（例如貼上單號自動建議開啟）。
  - **15 種零額度離線工具**：`/calc` 計算機、`/ts` 時間戳、`/jwt` 解碼、`/json` 美化轉 TypeScript、`/b64`、`/url`、`/color`、`/case`、`/uuid`、`/hash`、`/uni`、`/pass`、`/count` 等，全程在本機運算、不發出任何網路請求，貼上 JWT / JSON 也會自動辨識；不需要的工具可在「工具與擴充」中個別停用。
  - **擴充外掛（Slash Plugins）**：可在設定中以 GUI 建立 Prompt / 文字片段外掛，或把 `.py` / `.json` 外掛放進外掛資料夾自動載入。
- **零本機 Port、免另開後端**：Vue 3 前端打包成單檔 HTML 直接嵌入 Windows 原生 Edge WebView2（`pywebview`），無 FastAPI / 無 TCP Port，待機 CPU 近乎 0%。
- **沿用 Antigravity 帳號額度 ＋ 即時額度監控**：透過官方 `agy` CLI 常駐串流（`stream-json`）並內建背景預熱快取，頂部直接顯示 **5 小時額度**與**每週額度**剩餘比例（也支援選填 Gemini API Key 啟用 0.5 秒極速純聊模式）。
- **翻譯專屬互動卡片 ＋ 微軟自然語音（TTS）**：
  - 查**單字 / 片語**時每個譯詞獨立成列，各自具備 **🔊 自然人聲朗讀**、**`0.75x` 慢速發音**與 **📋 獨立複製**，支援單字查詢自動發音。
  - 翻**整段句子**時譯文與「補充說明」分離，一鍵複製純淨整段譯文不混入多餘雜訊，或按 **「貼回原視窗」**（`Ctrl + Shift + V`）直接貼回剛才操作的軟體。
- **多主題角色切換（Presets）**：內建 **翻譯**、**閒聊**、**程式快問**，`Ctrl + 1~9` 秒切，並可在設定自由新增、編輯各自專屬的 System Prompt、向量圖示與模型。
- **12 套精選暗色 / 亮色風格（點擊即時預覽）**：午夜藍調、夜櫻微醺、賽博龐克、抹茶靜謐、焦糖拿鐵、深海極光、春櫻粉白、北歐純白、奶霜燕麥、晴空薄荷、薰衣草霧、日落暖橘，同步聯動 Windows 11 原生圓角與邊框色。
- **介面縮放 70%–150%**：頂部縮放鈕、`Ctrl + +` / `Ctrl + -` / `Ctrl + 0` 或 `Ctrl + 滾輪` 即時縮放，視窗大小可選擇等比跟著縮放，高 DPI 螢幕也清晰。
- **支援 `Ctrl + V` 貼上截圖提問**：直接貼上報錯截圖或英文圖片辨識翻譯，清空時自動刪除暫存圖檔。
- **自動收合與資源回收**：取消置頂時點視窗外自動隱藏（Hide on Blur），並會忽略背景 `agy` 啟動時終端機視窗閃現等誤觸，不會莫名收起；背景閒置超過設定時間自動回收 `agy` 程序並清理暫存對話，重新喚出時自動預熱。
- **企業網路友善**：語音朗讀自動套用 `HTTPS_PROXY` / `HTTP_PROXY` 並信任 Windows 根憑證，公司 Proxy 環境也能正常發音。

---

## 介面截圖 Gallery

| `Alt + E` 反白浮動動作列 | 唯讀文字直接顯示懸浮結果卡片 |
| :---: | :---: |
| <img src="docs/screenshot-selection-toolbar.png" alt="Selection Action Toolbar" width="420" /> | <img src="docs/screenshot-selection-result.png" alt="Selection Result Card" width="420" /> |

| 單字翻譯卡片（夜櫻微醺） | 整段翻譯＋朗讀與貼回原視窗（春櫻粉白） |
| :---: | :---: |
| <img src="docs/screenshot-translate-word.png" alt="Word Translation Card" width="420" /> | <img src="docs/screenshot-translate-sentence.png" alt="Sentence Translation Card" width="420" /> |

| `/` 指令面板：快捷網址＋離線工具（抹茶靜謐） | `/json` 本機零額度轉換卡片（焦糖拿鐵） |
| :---: | :---: |
| <img src="docs/screenshot-slash-palette.png" alt="Slash Command Palette" width="420" /> | <img src="docs/screenshot-local-tool.png" alt="Local JSON Tool Card" width="420" /> |

| 程式快問＋語法高亮（賽博龐克） | 即時模型額度監控（深海極光） |
| :---: | :---: |
| <img src="docs/screenshot-cyberpunk-code.png" alt="Cyberpunk Code Q&A" width="420" /> | <img src="docs/screenshot-quota.png" alt="Model Quota Popover" width="420" /> |

| 反白動作設定：拖曳排序與執行方式（北歐純白） | 介面縮放與 12 套風格即時預覽（午夜藍調） |
| :---: | :---: |
| <img src="docs/screenshot-selection-actions.png" alt="Selection Action Settings" width="420" /> | <img src="docs/screenshot-themes.png" alt="Appearance and Themes" width="420" /> |

| 熱鍵錄製與視窗行為設定（奶霜燕麥） |
| :---: |
| <img src="docs/screenshot-settings.png" alt="Hotkey Recorder and Settings" width="420" /> |

---

## 快速安裝 Quick Install (Windows 10 / 11)

### 前置需求
1. 已安裝 **[Google Antigravity](https://antigravity.google)** 與最新版 **`agy` CLI**（建議 `v1.5.25+`，可執行 `agy update` 更新，並至少登入過一次 `agy`）。
2. 已安裝 **[`uv`](https://docs.astral.sh/uv/)**（用於自動建立輕量 Python 3.12 環境）。
   > 前端已預編譯為單檔 `sidecars/quick-chat/ui/index.html`，一般使用者**不需要安裝 Node.js 或 pnpm**。

### 一鍵安裝步驟

```powershell
# 1. 下載專案
git clone https://github.com/s35241607/antigravity-quick-chat.git
cd antigravity-quick-chat

# 2. 執行一鍵安裝腳本（自動部署為 Antigravity Plugin 並安裝 Python 依賴）
.\install.ps1 -LaunchNow
```

安裝完成後：
- 開啟 **Antigravity App** 即會透過 Sidecar 自動常駐背景並管理生命週期。
- 若想**不開 Antigravity 也開機常駐**，可在 Quick Chat 的 **「⚙️ 設定 → 熱鍵與效能」** 開啟 **「Windows 開機自動啟動」**。
- 也可隨時雙擊 `%USERPROFILE%\.gemini\config\plugins\quick-chat\sidecars\quick-chat\launch.cmd` 手動啟動。

---

## 快捷鍵一覽 Keyboard Shortcuts

| 快捷鍵 | 功能說明 |
| :--- | :--- |
| `Alt + Space` | 全域喚出 / 隱藏 Quick Chat（可在設定點擊錄製自訂） |
| `Alt + E` | 在任何軟體反白文字（或未框選直接讀游標到最前面）喚出浮動動作列（可在設定點擊錄製自訂或停用） |
| `1` ~ `9`（浮動動作列） | 執行對應的反白動作；`Esc` 關閉動作列或取消執行中的動作 |
| `/` | 開啟指令面板：快捷網址（如 `/g`、`/gh`）、離線工具（如 `/calc`、`/jwt`、`/json`）與擴充外掛 |
| `Ctrl + +` / `-` / `0` 或 `Ctrl + 滾輪` | 放大 / 縮小 / 重設介面縮放（70%–150%） |
| `Ctrl + 1` ~ `9` | 快速切換主題分頁（翻譯 / 閒聊 / 程式快問 / 自訂主題） |
| `Ctrl + Shift + C` | 複製最新一則主要譯文 / 回覆（可設定複製後自動隱藏） |
| `Ctrl + Shift + V` | 把最新一則譯文 / 回覆貼回剛才操作的視窗 |
| `Ctrl + Shift + R` | 朗讀（或停止朗讀）最新一則譯文 |
| `Ctrl + L` 或 `/clear` | 清空目前主題對話、重設上下文並自動刪除暫存紀錄 |
| `↑` / `↓` | 空白輸入框時叫回歷史提問 |
| `Ctrl + V` | 直接貼上剪貼簿截圖提問（也支援拖曳圖片進視窗） |
| `Esc` | 立即收起視窗（或關閉彈出選單） |

---

## 開發與自行編譯 Development

如果你想修改 Vue 3 前端介面（需要 Node.js 20+ 與 `pnpm`）：

```powershell
cd sidecars\quick-chat\ui_src
pnpm install
pnpm build   # 自動打包為單檔 ..\ui\index.html
```

專案結構：

```text
antigravity-quick-chat/
├── plugin.json                  # Antigravity Plugin 描述檔
├── install.ps1                  # Windows 一鍵部署與環境安裝腳本
├── assets/logo.svg              # Plugin 圖示
├── docs/                        # README 示範動畫與截圖
│   └── video/                   # 產品介紹動畫（intro.html）、配音配樂（build_audio.py）與輸出腳本（render.py）
└── sidecars/quick-chat/
    ├── sidecar.json             # Antigravity Sidecar 定義（相對路徑）
    ├── app.py                   # pywebview 懸浮視窗、系統匣與 JS Bridge
    ├── agy_bridge.py            # agy stream-json 常駐預熱、額度查詢、閒置回收與 API 快通道
    ├── hotkey.py                # Win32 雙全域熱鍵、反白取字、多螢幕定位、DWM 圓角與開機自啟
    ├── selection_tooltip.py     # 原生 WinForms 反白浮動動作列（原地替換 / 懸浮結果卡片）
    ├── plugin_loader.py         # 外部 .py / .json 擴充外掛載入
    ├── tts_engine.py            # Microsoft Edge Neural TTS 語音合成、記憶體快取與 Proxy 支援
    ├── storage.py               # 主題與設定持久化（存於本機 sidecar_data）
    ├── ui/index.html            # 預編譯單檔前端（零 Port 直接載入）
    └── ui_src/                  # Vue 3 + Vite + TypeScript 原始碼（含 / 指令面板與離線工具）
```

貢獻前請先閱讀 [AGENTS.md](AGENTS.md)（建置、同步與 Windows 平台注意事項）與 [DESIGN.md](DESIGN.md)（視覺設計規範）。

---

## 安全性與隱私 Security & Privacy

詳細安全架構與防護說明請見 [SECURITY.md](SECURITY.md)：
- 全程僅呼叫官方公開的 `agy` Headless Mode（`stream-json`、`usage --json`、`conversations clean`），不繞過認證、不開本機網路 Port。
- Markdown 渲染強制跳脫原始 HTML 防止 XSS；選填之 Gemini API Key 透過 `x-goog-api-key` Header 傳送且僅存於本機使用者資料夾。

---

## License

Released under the [MIT License](LICENSE).
