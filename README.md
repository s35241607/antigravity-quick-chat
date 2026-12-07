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

https://github.com/user-attachments/assets/8829f216-6bac-4977-aac3-0c73806ff327

<p align="center"><sub>🔊 1080p / 60fps，含中文旁白與配樂（請開啟聲音）・ 動畫原始碼：<a href="docs/video/intro.html">docs/video/intro.html</a>（HTML 動態排版，<code>build_audio.py</code> 產生配音配樂、<code>render.py</code> 輸出影片）</sub></p>

<details>
<summary>無聲動畫版（自動播放）</summary>
<p align="center">
  <img src="docs/demo.webp" alt="Antigravity Quick Chat 產品介紹動畫" width="800" />
</p>
</details>

> 按下 **`Alt + Space`** 隨時喚出懸浮小窗，輸入問題或在文字框按 **`Alt + E`** 喚出浮動動作列一鍵翻譯 / 潤飾並原地替換，用完按 **`Esc`** 瞬間收起、**`/clear`** 一鍵清空，完全不會在 Antigravity App 側邊欄堆滿臨時對話紀錄。

---

## 核心特色 Highlights

- **全域熱鍵秒開秒收**：預設 `Alt + Space` 喚出 / 隱藏、`Alt + E` 在任何軟體反白或對焦文字框喚出浮動動作列（支援**自訂鍵盤錄製熱鍵**）。
- **零本機 Port、免另開後端**：Vue 3 前端打包成單檔 HTML 直接嵌入 Windows 原生 Edge WebView2（`pywebview`），無 FastAPI / 無 TCP Port，待機 CPU 近乎 0%。
- **沿用 Antigravity 帳號額度 ＋ 即時額度監控**：透過官方 `agy` CLI 常駐串流（`stream-json`）並內建背景預熱快取，頂部直接顯示 **5 小時額度**與**每週額度**剩餘比例（也支援選填 Gemini API Key 啟用 0.5 秒極速純聊模式）。
- **翻譯專屬互動卡片 ＋ 微軟自然語音（TTS）**：
  - 查**單字 / 片語**時每個譯詞獨立成列，各自具備 **🔊 自然人聲朗讀**、**`0.75x` 慢速發音**與 **📋 獨立複製**，支援單字查詢自動發音。
  - 翻**整段句子**時譯文與「補充說明」分離，一鍵複製純淨整段譯文不混入多餘雜訊。
- **多主題角色切換（Presets）**：內建 **翻譯**、**閒聊**、**程式快問**，`Ctrl + 1~9` 秒切，並可在設定自由新增、編輯各自專屬的 System Prompt、向量圖示與模型。
- **12 套精選暗色 / 亮色風格（點擊即時預覽）**：午夜藍調、夜櫻微醺、賽博龐克、抹茶靜謐、焦糖拿鐵、深海極光、春櫻粉白、北歐純白、奶霜燕麥、晴空薄荷、薰衣草霧、日落暖橘，同步聯動 Windows 11 原生圓角與邊框色。
- **支援 `Ctrl + V` 貼上截圖提問**：直接貼上報錯截圖或英文圖片辨識翻譯，清空時自動刪除暫存圖檔。
- **自動收合與資源回收**：取消置頂時點視窗外自動隱藏（Hide on Blur）；背景閒置超過設定時間自動回收 `agy` 程序並清理暫存對話。

---

## 介面截圖 Gallery

| 單字翻譯卡片（夜櫻微醺） | 整段翻譯＋語音朗讀（春櫻粉白） |
| :---: | :---: |
| <img src="docs/screenshot-translate-word.png" alt="Word Translation Card" width="420" /> | <img src="docs/screenshot-translate-sentence.png" alt="Sentence Translation Card" width="420" /> |

| 程式快問＋語法高亮（賽博龐克） | 即時模型額度監控（深海極光） |
| :---: | :---: |
| <img src="docs/screenshot-cyberpunk-code.png" alt="Cyberpunk Code Q&A" width="420" /> | <img src="docs/screenshot-quota.png" alt="Model Quota Popover" width="420" /> |

| 12 套暗 / 亮風格即時預覽（午夜藍調） | 自訂熱鍵錄製與偏好設定（奶霜燕麥） |
| :---: | :---: |
| <img src="docs/screenshot-themes.png" alt="12 Light and Dark Themes" width="420" /> | <img src="docs/screenshot-settings.png" alt="Hotkey Recorder and Settings" width="420" /> |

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
- 若想**不開 Antigravity 也開機常駐**，可在 Quick Chat 的 **「⚙️ 設定 → 熱鍵與速度」** 開啟 **「Windows 開機自動啟動」**。
- 也可隨時雙擊 `%USERPROFILE%\.gemini\config\plugins\quick-chat\sidecars\quick-chat\launch.cmd` 手動啟動。

---

## 快捷鍵一覽 Keyboard Shortcuts

| 快捷鍵 | 功能說明 |
| :--- | :--- |
| `Alt + Space` | 全域喚出 / 隱藏 Quick Chat（可在設定點擊錄製自訂） |
| `Alt + E` | 在任何軟體反白文字（或未框選直接讀游標到最前面）喚出浮動動作列（可在設定點擊錄製自訂或停用） |
| `Ctrl + 1` ~ `9` | 快速切換主題分頁（翻譯 / 閒聊 / 程式快問 / 自訂主題） |
| `Ctrl + Shift + C` | 複製最新一則主要譯文 / 回覆（可設定複製後自動隱藏） |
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
    ├── hotkey.py                # Win32 雙全域熱鍵、反白取字、DWM 圓角與開機自啟
    ├── tts_engine.py            # Microsoft Edge Neural TTS 語音合成與記憶體快取
    ├── storage.py               # 主題與設定持久化（存於本機 sidecar_data）
    ├── ui/index.html            # 預編譯單檔前端（零 Port 直接載入）
    └── ui_src/                  # Vue 3 + Vite + TypeScript 原始碼
```

---

## 安全性與隱私 Security & Privacy

詳細安全架構與防護說明請見 [SECURITY.md](SECURITY.md)：
- 全程僅呼叫官方公開的 `agy` Headless Mode（`stream-json`、`usage --json`、`conversations clean`），不繞過認證、不開本機網路 Port。
- Markdown 渲染強制跳脫原始 HTML 防止 XSS；選填之 Gemini API Key 透過 `x-goog-api-key` Header 傳送且僅存於本機使用者資料夾。

---

## License

Released under the [MIT License](LICENSE).
