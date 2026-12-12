# Security Policy & Architecture Notes

## Security Model

**Antigravity Quick Chat** is designed as a local-first Windows desktop utility that operates strictly through official, documented interfaces:

1. **Zero Listening Network Ports**
   - The UI is bundled into a single static HTML file (`ui/index.html`) and loaded directly inside Windows Edge WebView2 via `pywebview`.
   - No local HTTP server or TCP port is opened on `localhost` or any network interface.

2. **Sanctioned Antigravity CLI Integration**
   - Uses Google Antigravity's official headless streaming mode (`agy --input-format stream-json --output-format stream-json`) and `agy usage --json`.
   - Does not inspect internal memory, extract cookies/tokens, or call undocumented RPC endpoints.

3. **Markdown XSS Hardening**
   - Raw HTML blocks and inline HTML returned inside LLM responses are escaped (`html` and `image` renderers hardened in `src/utils/markdown.ts`), preventing untrusted translated text from executing JavaScript inside the WebView2 bridge.
   - Only `http:` and `https:` links are permitted, and link labels are rendered through the same escaping renderer.
   - Clicking a link never navigates the WebView: it goes through the host's `open_url`, which accepts only `http(s)` and opens the system browser.
   - A Content-Security-Policy in the page blocks external scripts, frames, forms and plugins.

4. **API Key Handling (Optional)**
   - By default, no API key is required (uses your signed-in Antigravity CLI quota).
   - Gemini and Anthropic API keys are stored in your local runtime data directory
     (`%USERPROFILE%\.gemini\antigravity\sidecar_data\quick-chat\quick-chat\data\settings.json`)
     encrypted with Windows DPAPI (current user scope, `dpapi:` prefix). Only your Windows account on this
     machine can decrypt them; a plaintext key from an older version is encrypted on the next save.
   - Keys are never sent to the WebView UI: Settings only learns whether a key is set.
   - The Gemini key is sent in the `x-goog-api-key` header, never in a URL.
   - Never commit `settings.json` or any personal logs to version control.

5. **Selected Text Is Untrusted Input**
   - Text you select on a web page can contain instructions aimed at the model. The agy CLI runs in
     `--mode plan`, which denies shell commands; Claude Code is limited to the Read tool and Codex to a
     read-only sandbox.

6. **External Plugins**
   - Python plugins in the `plugins` folder run in a separate `python -I` process with a timeout, and only
     after you trust the file in Settings → 工具與擴充. Trust is tied to the file's SHA-256: editing the
     file requires trusting it again. A trusted plugin still runs with your full user rights; it is not
     sandboxed.

7. **Conversation History**
   - When 保存對話紀錄 is on (default), each finished question/answer is appended to
     `...\quick-chat\data\history\YYYY-MM.jsonl` on this machine only. Attachments are recorded by file
     name, never by content. Turns older than the retention period (default 30 days) are deleted at
     startup and every few hours, and the folder is capped at 100 MB (oldest turns go first, also with
     永久保留). Settings can turn recording off or delete everything.
   - The app log rotates at 1 MB with 2 backups (about 3 MB at most).

8. **Temporary Data Hygiene**
   - Pasted screenshots are saved to a local scratch folder and automatically removed on `/clear` or shutdown.
   - Temporary `agy` CLI sessions are automatically cleaned with `agy conversations clean --yes <id>` when cleared or reclaimed after idle timeout.

## Reporting a Vulnerability

If you discover a security issue, please open a private security advisory on GitHub or contact the repository maintainer before public disclosure.
