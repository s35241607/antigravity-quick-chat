"""Render docs/video/intro.html into docs/demo.mp4 (60 fps + soundtrack) and docs/demo.webp (README).

Usage (from the repo root):
    # 1. narration + music + timeline.js (only needed when the script/timing changes)
    uv run --no-project --with edge-tts --with numpy --with imageio-ffmpeg docs/video/build_audio.py
    # 2. frames -> video
    uv run --no-project --with playwright --with imageio-ffmpeg docs/video/render.py
    # preview single frames
    uv run --no-project --with playwright docs/video/render.py --stills 1.5 8 13

The page exposes render(t); every frame is drawn deterministically and screenshotted
in the Edge browser that ships with Windows.
"""
from __future__ import annotations

import argparse
import shutil
import subprocess
import tempfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
DOCS = HERE.parent
FPS = 60
SCALE = 1.5  # 1280x720 CSS px -> 1920x1080 frames
WORKERS = 4


def open_page(p):
    browser = p.chromium.launch(channel="msedge")
    page = browser.new_page(viewport={"width": 1280, "height": 720}, device_scale_factor=SCALE)
    page.goto((HERE / "intro.html").as_uri() + "?capture")
    page.evaluate("document.fonts.ready")
    page.wait_for_timeout(300)
    return browser, page


def duration() -> float:
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        browser, page = open_page(p)
        d = page.evaluate("DURATION")
        browser.close()
    return d


def render_range(args: tuple[str, int, int]) -> int:
    from playwright.sync_api import sync_playwright

    out_dir, start, stop = args
    with sync_playwright() as p:
        browser, page = open_page(p)
        for i in range(start, stop):
            page.evaluate(f"render({i / FPS})")
            page.screenshot(path=str(Path(out_dir) / f"f{i:05d}.png"))
        browser.close()
    return stop - start


def stills(times: list[float], out_dir: Path) -> None:
    from playwright.sync_api import sync_playwright

    out_dir.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        browser, page = open_page(p)
        for t in times:
            page.evaluate(f"render({t})")
            page.screenshot(path=str(out_dir / f"still_{t:05.2f}.png"))
        browser.close()


def ffmpeg() -> str:
    import imageio_ffmpeg

    return imageio_ffmpeg.get_ffmpeg_exe()


def encode_mp4(frame_dir: Path, out: Path) -> None:
    audio = HERE / "soundtrack.wav"
    cmd = [ffmpeg(), "-y", "-loglevel", "error", "-framerate", str(FPS), "-i", str(frame_dir / "f%05d.png")]
    if audio.exists():
        cmd += ["-i", str(audio), "-c:a", "aac", "-b:a", "192k", "-shortest"]
    cmd += ["-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20", "-preset", "slow", "-movflags", "+faststart", str(out)]
    subprocess.run(cmd, check=True)


def encode_webp(frame_dir: Path, out: Path, fps: int, width: int, quality: int) -> None:
    subprocess.run(
        [ffmpeg(), "-y", "-loglevel", "error", "-framerate", str(FPS), "-i", str(frame_dir / "f%05d.png"),
         "-vf", f"fps={fps},scale={width}:-1:flags=lanczos", "-c:v", "libwebp_anim", "-quality", str(quality),
         "-compression_level", "5", "-loop", "0", str(out)],
        check=True,
    )


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--stills", nargs="*", type=float)
    ap.add_argument("--stills-dir", default=str(Path(tempfile.gettempdir()) / "flit-intro-stills"))
    ap.add_argument("--webp-fps", type=int, default=60)
    ap.add_argument("--webp-width", type=int, default=1280)
    ap.add_argument("--webp-quality", type=int, default=70)
    args = ap.parse_args()

    if args.stills:
        stills(args.stills, Path(args.stills_dir))
        print("stills ->", args.stills_dir)
        return

    tmp = Path(tempfile.mkdtemp(prefix="flit-intro-"))
    try:
        n = int(round(duration() * FPS))
        chunk = -(-n // WORKERS)
        jobs = [(str(tmp), s, min(s + chunk, n)) for s in range(0, n, chunk)]
        with ProcessPoolExecutor(WORKERS) as ex:
            done = sum(ex.map(render_range, jobs))
        print(f"rendered {done} frames @ {FPS} fps")
        encode_mp4(tmp, DOCS / "demo.mp4")
        encode_webp(tmp, DOCS / "demo.webp", args.webp_fps, args.webp_width, args.webp_quality)
        for f in ("demo.mp4", "demo.webp"):
            print(f, f"{(DOCS / f).stat().st_size / 1e6:.2f} MB")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
