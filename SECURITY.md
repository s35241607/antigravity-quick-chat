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

4. **API Key Handling (Optional Fast Mode)**
   - By default, no API key is required (uses your signed-in Antigravity CLI quota).
   - If you optionally configure a Gemini API Key, it is transmitted via the `x-goog-api-key` HTTP request header (never in URL query strings) and stored only in your local user-profile runtime data directory:
     `%USERPROFILE%\.gemini\antigravity\sidecar_data\quick-chat\quick-chat\data\settings.json`.
   - Never commit `settings.json` or any personal logs to version control.

5. **Temporary Data Hygiene**
   - Pasted screenshots are saved to a local scratch folder and automatically removed on `/clear` or shutdown.
   - Temporary `agy` CLI sessions are automatically cleaned with `agy conversations clean --yes <id>` when cleared or reclaimed after idle timeout.

## Reporting a Vulnerability

If you discover a security issue, please open a private security advisory on GitHub or contact the repository maintainer before public disclosure.
