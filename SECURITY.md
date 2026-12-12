# Security Policy & Architecture Notes

## Security Model

**Flit** (formerly Antigravity Quick Chat) is a local-first Windows desktop utility. It talks to AI engines only through their official, documented interfaces and keeps your data on this machine:

1. **Zero Listening Network Ports**
   - The UI is bundled into a single static HTML file (`app/ui/index.html`) and loaded directly inside Windows Edge WebView2 via `pywebview`.
   - No local HTTP server or TCP port is opened on `localhost` or any network interface.

2. **Official Engine Interfaces Only**
   - Antigravity: the `agy` CLI's headless streaming mode (`agy --input-format stream-json --output-format stream-json`) and `agy usage --json`.
   - Claude Code: `claude -p` with stream-json; Codex: `codex exec --json --ephemeral`.
   - Claude API and Gemini API: the official HTTPS APIs with your own key.
   - Flit does not inspect another program's memory, extract cookies or tokens, or call undocumented endpoints. Every engine process is started without a console window and never through a shell.

3. **Markdown XSS Hardening**
   - Raw HTML blocks and inline HTML returned inside LLM responses are escaped (`html` and `image` renderers hardened in `src/utils/markdown.ts`), preventing untrusted translated text from executing JavaScript inside the WebView2 bridge.
   - Only `http:` and `https:` links are permitted, and link labels are rendered through the same escaping renderer.
   - Clicking a link never navigates the WebView: it goes through the host's `open_url`, which accepts only `http(s)` and opens the system browser.
   - A Content-Security-Policy in the page blocks external scripts, frames, forms and plugins, and with
     `connect-src 'none'` the page cannot open any network connection (fetch, WebSocket, beacon) even if a
     script were injected. Calls to the host go through WebView2's message channel, which a CSP does not
     govern. Only the `pnpm dev` server relaxes this, for hot reload.

4. **API Key Handling (Optional)**
   - No API key is required when you use a signed-in CLI (Antigravity, Claude Code or Codex).
   - Gemini and Anthropic API keys are stored in `%LOCALAPPDATA%\Flit\settings.json`, encrypted with Windows
     DPAPI (current user scope, `dpapi:` prefix). Only your Windows account on this machine can decrypt them;
     a plaintext key from an older version is encrypted on the next save.
   - Keys are never sent to the WebView UI (Settings only learns whether a key is set) and never written to a log.
   - The Gemini key is sent in the `x-goog-api-key` header, never in a URL.
   - Never commit `settings.json` or any personal logs to version control.

5. **Selected Text Is Untrusted Input**
   - Text you select on a web page can contain instructions aimed at the model. The agy CLI runs in
     `--mode plan`, which denies shell commands; Claude Code is limited to the Read tool and Codex to a
     read-only sandbox.
   - Read-only is not "sees nothing": Claude Code can read any file your account can. For text from an
     untrusted page, prefer another engine, and do not open unfamiliar links in a reply.

5a. **Clipboard**
   - Alt+E sends Ctrl+C to the other program, so the selection is copied the same way as your own Ctrl+C,
     and Flit then puts your previous clipboard text back.
   - Flit's own transport writes (pasting a reply back, putting your previous text back, a paste the
     target window refused) carry `ExcludeClipboardContentFromMonitorProcessing`,
     `CanIncludeInClipboardHistory = 0` and `CanUploadToCloudClipboard = 0`: they stay out of clipboard
     history (Win+V), the cloud clipboard and clipboard managers. The 複製 buttons are an ordinary copy.

6. **External Plugins**
   - Python plugins in the `plugins` folder run in a separate `python -I` process with a timeout, and only
     after you trust the file in Settings → 斜線工具與擴充. Trust is tied to the file's SHA-256: editing the
     file requires trusting it again. An untrusted file is never imported, not even to read its name.
     A trusted plugin still runs with your full user rights; it is not sandboxed.

7. **Conversation History**
   - When 保存對話紀錄 is on (default), each finished question/answer is appended to
     `%LOCALAPPDATA%\Flit\history\YYYY-MM.jsonl` on this machine only. Attachments are recorded by file
     name, never by content. Turns older than the retention period (default 30 days) are deleted at
     startup and every few hours, and the folder is capped at 100 MB (oldest turns go first, also with
     永久保留). Settings can turn recording off or delete everything.
   - The app log (`flit.log`) rotates at 1 MB with 2 backups; `launcher.log` at 200 KB with 1 backup;
     `crash.log` (native crash dumps) is cleared at startup once it passes 1 MB.
   - The log records each chat turn's model, timings, reply length and, on failure, the error message.
     It never records prompts, replies or selected text. When another window takes focus it records
     that window's program and class, never its title.

8. **Window Switcher (Alt+W)**
   - Window titles are read only when the switcher opens, shown in the Flit window, and never logged or
     written to disk. Usage statistics (`switcher_stats.json`) keep executable names only.
   - Switching, pasting into or moving a window acts only on a window from the last list that still exists;
     Flit never retries with elevated rights when Windows blocks it (for example, an administrator window).

9. **Temporary Data Hygiene**
   - Pasted screenshots are saved to a local scratch folder and automatically removed on `/clear` or shutdown.
   - Temporary `agy` CLI sessions are automatically cleaned with `agy conversations clean --yes <id>` when cleared or reclaimed after idle timeout.

10. **Installation**
    - `install.ps1` needs no administrator rights. It writes only under your user profile: the program
      (`%LOCALAPPDATA%\Programs\Flit`), your data (`%LOCALAPPDATA%\Flit`), a Start Menu shortcut and, unless
      `-NoAutoStart` is given, a script in your Startup folder. `uninstall.ps1` removes all of these and keeps
      your data unless you pass `-RemoveData`.

## Reporting a Vulnerability

If you discover a security issue, please open a private security advisory on GitHub or contact the repository maintainer before public disclosure.
