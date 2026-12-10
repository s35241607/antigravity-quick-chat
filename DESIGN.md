# DESIGN.md — Antigravity Quick Chat Design System & UX Guidelines

This document defines the visual language, interaction standards, and layout invariants for **Antigravity Quick Chat** (both the WebView2 Vue UI and native WinForms overlays). Every new view, modal, card, or native overlay MUST follow these rules so the product feels cohesive across all 18 themes and all zoom levels.

---

## 1. Product Philosophy

Antigravity Quick Chat is a **keyboard-first Windows floating productivity launcher** (`Alt+Space` / `Alt+E`) modeled after calm, high-density desktop tools:

- **Zero-friction invocation**: Instant popup, immediate composer focus, full keyboard operability (`↑/↓`, `Tab`, `Enter`, `1–9`, `Esc`).
- **Calm, glanceable hierarchy**: Dark/light surface elevation + subtle specular highlights (`--specular`) + restrained accent color (`--skin-accent`). Avoid loud gradients, bloated headers, or nested scrolling sidebars.
- **Local-first honesty**: Zero-quota local utilities (URL shortcuts, calculators, JWT/JSON/Timestamp/Base64/Hash converters) respond in milliseconds, never send data over the network, and are clearly distinguished with a subtle local badge (`本地零額度` / `--success`).

---

## 2. Color & Theme Architecture (18 Skins)

All themes live in `sidecars/quick-chat/ui_src/src/styles/main.css` (9 Dark + 9 Light) and MUST stay synchronized across three places whenever a skin is added or updated:

1. `sidecars/quick-chat/ui_src/src/styles/main.css` (`[data-theme='<id>']`)
2. `sidecars/quick-chat/ui_src/src/types.ts` (`ThemeSkin` & `THEME_SKINS`)
3. `sidecars/quick-chat/storage.py` (`DARK_SKINS` / `LIGHT_SKINS`) & `sidecars/quick-chat/selection_tooltip.py` (`SKIN_PALETTES`)

### Semantic Tokens Only
**Never hardcode hex colors inside Vue components** (except user-selectable preset badge palettes). Always consume semantic tokens:

| Layer / Role | Token | Usage |
|---|---|---|
| Window canvas | `--bg-root` | App shell, settings left nav rail |
| Primary card / bar | `--bg-surface` | Topbar, action bar, assistant card, modal surface |
| Interactive control | `--bg-elevated` | Inputs, chips, toggle rows, nested result rows |
| Floating popover | `--bg-popover` | Model picker, theme menu, `/` command palette, toast |
| Hover / Active | `--bg-hover`, `--bg-active` | Row hover and active selection states |
| Borders | `--border-subtle`, `--border-strong` | Default hairlines vs focused/hovered emphasis |
| Typography | `--text-primary`, `--text-secondary`, `--text-muted` | Primary copy, labels/descriptions, metadata/hints |
| Accent | `--skin-accent`, `--skin-accent-soft`, `--skin-accent-fg` | Active tabs, keycaps, primary CTA, focus ring |
| Status | `--success`, `--warning`, `--danger`, `--danger-soft` | Quota health, JWT validity, destructive actions |
| Specular edge | `--specular` | Top inner highlight on elevated surfaces |

Native Win32 surfaces (`app.py`, `selection_tooltip.py`) must call `apply_window_chrome(hwnd, dark=...)` so Windows 11 rounded corners (`DWMWCP_ROUND`) and border color match the active theme.

---

## 3. Typography, Spacing & Scale

### Fonts
- **Display**: `--font-display` (`Segoe UI Variable Display`, `Noto Sans TC`, `Segoe UI`, sans-serif)
- **Body**: `--font-sans` (`Segoe UI Variable Text`, `Noto Sans TC`, `Segoe UI`, sans-serif) — base `14px`, line-height `1.68`
- **Monospace**: `--font-mono` (`JetBrainsMono NF`, `Cascadia Code`, `Consolas`, monospace) — keycaps, URLs, timestamps, JSON, code, percentages
- **Native WinForms GDI+ (`selection_tooltip.py`)**: Always construct fonts with `GraphicsUnit.Pixel` scaled by `(dpi / 96.0) * (uiZoom / 100.0)`, resolving installed families in the exact same order as `main.css` (`Noto Sans TC` Regular → `Segoe UI Variable Text` → `Segoe UI` → `Microsoft JhengHei UI`; `JetBrainsMono NF` → `Cascadia Code` → `Consolas` for monospace keycaps) and rendering with `TextRenderingHint.AntiAlias` (smooth grayscale antialiasing matching Chromium's `-webkit-font-smoothing: antialiased`, avoiding ClearType RGB color fringing on dark surfaces). Never use `Point` units alongside pixel-scaled layout math.

### Border Radius Scale
- **Modals / Lightbox**: `13px–14px`
- **Cards / Composer / Popovers**: `9px–12px`
- **Buttons / Chips / Inputs**: `7px–8px`
- **Keycaps / Badges / Mini icons**: `4px–6px`
- **Status pills / Switches / Toasts**: `999px`

### Control Heights & Alignment
- Topbar: `46px` · Bottom Action Bar: `34px`
- Standard interactive button / tab / chip: `27px–29px`
- Compact inline action (`複製` / `開啟` / `展開`): `22px–26px`
- **Horizontal Alignment Invariant**: `.chat-canvas` horizontal padding (`14px`) MUST match `.composer-area` (`14px`), and `.messages-list` / `.empty-state` MUST span `width: 100%; max-width: 100%` so cards align cleanly with the composer at any window width.

---

## 4. Layout & Zoom Safety Invariants (`70%` – `150%`)

UI zoom is applied via `document.documentElement.style.zoom`, optionally paired with Win32 centered window scaling (`scaleWindowWithZoom`). Every UI component MUST uphold these invariants:

1. **No Vertical CJK Stacking on Badges / Pills / Buttons**:
   - Every tag, badge, pill, chip, tab, and button label MUST specify `white-space: nowrap; flex-shrink: 0;` (e.g., `.rec-tag`, `.preset-tab`, `.entity-chip`, `.token-pill`, `.nav-item`).
   - Icons inside flex headers/buttons MUST specify `flex-shrink: 0;`.
2. **No `vh` Max-Heights Inside Zoomed Modals**:
   - Modals MUST live inside `position: fixed; inset: 0; padding: 14px;` and cap height with `max-height: 100%` (never `92vh`, which overflows at `125%–150%` zoom).
3. **Progressive Narrow-Width Degradation**:
   - Single-line bars (such as `.action-bar`) MUST enforce `white-space: nowrap; overflow: hidden;` and use `@container` + `@media` breakpoints to hide secondary hints before wrapping occurs.
   - Multi-column option grids (such as `.mode-grid`) MUST use `minmax(0, 1fr)` so equal cards never blow out horizontally.
4. **Keyboard-Navigable Lists**:
   - Popover lists (e.g., `/` Command Palette) MUST auto-scroll the active row into view using container `offsetTop` / `scrollTop` math (zoom-safe), and MUST guard mouse hover with pointer coordinate delta checks so stationary cursors never hijack keyboard navigation.

---

## 5. UX Patterns & Consistency Standards

### Settings Panel Pattern
- **Two-column layout**: Fixed left navigation rail (`152px`) + full-width right pane with a clear section title and 1-line plain-language subtitle.
- **No double-nested sidebars**: Manage collections (presets, web shortcuts, selection actions) via a horizontal selectable chip strip at the top of the right pane so forms always get full width.
- **Progressive disclosure**: Show only essential fields by default (e.g., Name, `/keyword`, URL template); tuck optional/technical fields (home URL, regex auto-pattern) into collapsible `進階選項` with 1-click preset chips.
- **Live preview & safe cancellation**: Theme, zoom, and URL templates preview live; cancelling Settings MUST revert previewed theme and zoom state back to saved values. Show an `尚有未儲存變更` dot in the footer whenever draft differs from saved settings.

### Keyboard & Layered Escape Hierarchy
- `Esc` dismisses strictly one layer at a time:
  1. Image Lightbox → 2. Dropdown Popover → 3. Settings Modal → 4. In-Window Selection Bar → 5. Hide Window.
- Core shortcuts must remain consistent across views:
  - `Alt+Space`: Toggle window
  - `Alt+E`: Trigger selection action (floating tooltip / in-window bar / direct translate)
  - `1–9`: Execute selection action immediately (both in floating tooltip and in-window bar when composer is empty)
  - `Ctrl + 1..9`: Switch preset tabs
  - `Ctrl + + / - / 0` & `Ctrl + Wheel`: Zoom in/out/reset
  - `Ctrl + Shift + C`: Copy latest reply · `Ctrl + Shift + V`: Paste back to previous window · `Ctrl + Shift + R`: Speak latest reply · `Ctrl + L`: Clear session

### Copywriting & Punctuation Rules (`zh-TW`)
- **禁止使用全形斜線 `／` (U+FF0F)**：所有介面文字、按鈕標籤、設定說明、指令描述與文件一律使用**半形斜線 `/`**（前後視語境加半形空白 ` / `，例如 `解釋 / 除錯`、`暗色 / 亮色`、`喚出 / 隱藏`）。
- Use concise, natural **Taiwanese Traditional Chinese (繁體中文)** with clear action verbs (`測試開啟`、`貼回原視窗`、`儲存套用`).
- Keep card titles short enough to stay on **one single line** (3–6 Chinese characters for mode cards and floating tooltip buttons).
- Avoid exposing raw developer jargon in primary labels; explain placeholders inline via clickable helper pills (e.g., `+ {q} 搜尋詞`, `+ {raw} 原文`).
- **Interactive Range Sliders**: Never resize the native window or mutate root CSS `zoom` on every `@input` drag tick (which shifts the slider under the cursor and causes flicker). Update only the numeric readout during `@input`, and apply zoom/window resize once on `@change` (mouse/keyboard commit).
