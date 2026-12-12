# DESIGN.md — Flit Design System & UX Guidelines

This document defines the visual language, interaction standards, and layout invariants for **Flit** (both the WebView2 Vue UI and native WinForms overlays). Every new view, modal, card, or native overlay MUST follow these rules so the product feels cohesive across all 18 themes and all zoom levels.

---

## 1. Product Philosophy

Flit is a **keyboard-first Windows floating productivity launcher** (`Alt+Space` / `Alt+E` / `Alt+W`) modeled after calm, high-density desktop tools:

- **Zero-friction invocation**: Instant popup, immediate composer focus, full keyboard operability (`↑/↓`, `Tab`, `Enter`, `1–9`, `Esc`).
- **Calm, glanceable hierarchy**: Dark/light surface elevation + subtle specular highlights (`--specular`) + restrained accent color (`--skin-accent`). Avoid loud gradients, bloated headers, or nested scrolling sidebars.
- **Local-first honesty**: Zero-quota local utilities (URL shortcuts, calculators, JWT/JSON/Timestamp/Base64/Hash converters) respond in milliseconds, never send data over the network, and are clearly distinguished with a subtle local badge (`本地零額度` / `--success`).

---

## 2. Color & Theme Architecture (18 Skins)

All themes live in `app/ui_src/src/styles/main.css` (9 Dark + 9 Light) and MUST stay synchronized across three places whenever a skin is added or updated:

1. `app/ui_src/src/styles/main.css` (`[data-theme='<id>']`)
2. `app/ui_src/src/types.ts` (`ThemeSkin` & `THEME_SKINS`)
3. `app/storage.py` (`DARK_SKINS` / `LIGHT_SKINS`) & `app/selection_tooltip.py` (`SKIN_PALETTES`)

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

Native Win32 surfaces (`app.py`, `selection_tooltip.py`) must call `apply_window_chrome(hwnd, dark=...)` so Windows 11 rounded corners (`DWMWCP_ROUND`) and border color match the active theme. With glass on (section 6), the same dark flag picks the acrylic tint.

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
- **Live preview & safe cancellation**: Theme, zoom, motion level, ambience, glass and URL templates preview live; cancelling Settings MUST revert every previewed value back to the saved one. Show an `尚有未儲存變更` dot in the footer whenever draft differs from saved settings.
- **Say why an option is inert**: an option that cannot take effect right now (ambience below full motion, glass on Windows 10, either in the contrast theme) stays clickable, turns `.muted`, and its description states the reason instead of the usual text.
- **Show, don't describe**: an option whose effect is visual gets a thumbnail, like the theme cards: the motion levels (`settings/MotionPreview.vue`), ambience (the real `ThemeAmbience` in `preview` mode) and glass (`settings/GlassPreview.vue`). Thumbnails are still frames and play only while hovered or keyboard-focused (a `移到卡片上預覽` hint says so); descriptions stay one short line of what the user will see.

### Keyboard & Layered Escape Hierarchy
- `Esc` dismisses strictly one layer at a time:
  1. Image Lightbox → 2. Overlay or Popover (shortcut help, theme menu, history) → 3. Settings Modal → 4. Window Switcher (back to the chat, draft restored) → 5. In-Window Selection Bar → 6. Hide Window (full screen exits first).
- Core shortcuts must remain consistent across views:
  - `Alt+Space`: Toggle window
  - `Alt+E`: Trigger selection action (floating tooltip / in-window bar / direct translate)
  - `Alt+W` (or `/w` in the composer): Type to switch windows; pressing it again moves the selection down, like `Alt+Tab`. In the list: `Enter` switch · `Ctrl+Enter` switch and paste the latest reply · `Shift+Enter` bring the window to this monitor · `Alt+1..9` pick directly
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

---

## 6. Motion, Ambience & Glass

Effects must stay calm and cost nothing while Flit is hidden or idle.

### Motion
- **Tokens** (`main.css` `:root`): `--ease-out`, `--ease-spring`, `--dur-fast` (`120ms`), `--dur-base` (`180ms`), `--dur-slow` (`320ms`). Use them instead of ad-hoc timings.
- **Levels**: the `motionLevel` setting is `full` / `reduced` / `off`. `App.vue` writes the effective level to `<html data-motion>`; `resolveMotion()` (`utils/motion.ts`) lowers `full` to `reduced` when Windows animation effects are off (`prefers-reduced-motion`) and in the `contrast` theme.
  - Decorative effects are written only under `html[data-motion='full']`. `reduced` keeps plain fades; `off` drops transitions and one-shot animations.
  - Progress indicators (spinners, stop ring, busy pulse, streaming cursor) run at every level.
- **Cheap properties**: animate `transform` and `opacity`. The deliberate exceptions are the composer's conic border while generating (`@property --qc-angle`), the theme reveal's `clip-path` (one `460ms` view transition), and the width of the absolutely positioned tab indicator. Never animate `filter: blur()` or `backdrop-filter`; soft edges come from `radial-gradient`.
- **Nothing runs unseen**: infinite animations exist only while needed (generation, ambience). The host's will-hide hook sets `html[data-paused]` (WebView2 keeps the page "visible" after `Form.Hide()`), which pauses every animation, and parks the shell transparent (`data-enter='pre'`) so the next show fades in instead of flashing the last frame. The streaming text reveal runs a frame loop only while text is waiting.
- **Theme change**: a circle spreading from the last press (View Transitions) at full motion; an instant switch otherwise, while hidden, and whenever glass is enabled.
- **One opening for every popup** (`main.css`): dropdowns, popovers and menus use `<Transition name="qc-pop">` (`qc-pop-up` when they open upward): a `120ms` fade, plus at full motion a spring from `6px` off and `0.95` scale; they close in `120ms`. `--pop-origin` on the element moves the origin to the corner nearest the trigger (`ModelSelect` computes it). Panels whose rows vanish with their data (slash palette, window switcher, selection bar) use the mount-only `.qc-pop-in` / `.qc-pop-in-up`; modals use `.qc-fade-in` on the backdrop and `.qc-modal-in` on the card. A new popup reuses these instead of its own keyframes.
- **Inverting colours**: when a hover swaps a pair of colours (a number badge's fill and its digit), switch the text colour halfway through instead of blending both; blended, they meet in the middle and the digit vanishes.
- **Native selection toolbar** (`selection_tooltip.py`) follows the same level: `resolve_motion()` mirrors `resolveMotion()` (Windows animation effects via `SPI_GETCLIENTAREAANIMATION`, the `contrast` theme). Full: the window fades in (`120ms`) while moving `6px` out of the selection (`180ms`), the chips appear one after another like `SelectionActionBar.vue` (`60ms` lead, `24ms` apart), hover colours fade (`120ms`) and a confirmation toast fades out (`160ms`). Reduced: fades only. Off: instant. Hiding is always instant, so focus returns to the target app at once. Its frame timer runs only while something moves, and an opening's clocks start at the first frame that reaches the screen (showing and activating the window can take longer than the fade).

### Ambience (`ambientEffects`, off by default)
- `ThemeAmbience.vue` draws one layer behind the content (`pointer-events: none`, `contain: strict`), at full motion only, never in the `contrast` theme.
- One effect per theme family: aurora drift, falling sakura petals (both sakura themes), terminal scanlines with a slow sweep, cyberpunk scanlines with a rare neon flicker, twinkling stars (midnight, oled), and a slow glow breathe for the rest.
- While an effect is drawn the page carries `html[data-ambience]`, and the conversation lets it through: assistant cards at 40% `--bg-surface`, user bubbles at 55% `--bg-user-bubble`, code blocks at 65% of their own colours (the effect is faint, so anything denser hides it). The composer, popovers and modals stay opaque.
- Keep it faint: solid shapes (blobs, petals) at most `0.25` opacity, small points (stars) at most `0.45`; layers that reuse the theme's own faint `--skin-glow` may go to about `0.55`.
- Paused (`.idle`) whenever Flit is not the foreground window, by `data-paused` when hidden, and while Settings is open (the blurred modal backdrop would repaint every frame); the Appearance card plays the effect in its thumbnail instead, at a faster tempo, only while hovered or focused.

### Glass (`glassBackdrop`, off by default)
- Windows 11 22H2+ acrylic (`DWMSBT_TRANSIENTWINDOW`, the flyout material) behind the page. It shows only while the window is active; Windows draws a flat fallback colour otherwise.
- Only the window background lets it through: `#app` at 80% `--bg-root` (under the shell, so a parked shell still shows the tint) and the action bar at 86% `--bg-surface`. The preset header (`.hero-row`) is a 5% veil of `--text-primary` over that tint, so it reads as a frosted card. Cards, bubbles, the composer, popovers and modals stay opaque for legibility.
- Order: the page sets `html[data-glass]` only after the host reports glass active, and turning it off goes opaque before calling the host. Never a see-through page over an opaque window.
- Off in the `contrast` theme. While glass is on, WebView2 renders text with grayscale smoothing instead of ClearType; the setting's description says text edges get slightly softer (`文字邊緣略柔和`) and its tooltip names the cause.
