import os
import re
import uuid
import threading
from pathlib import Path

import yt_dlp

import douyin as douyin_ext

DOWNLOAD_DIR = Path(__file__).parent / "downloads"
DOWNLOAD_DIR.mkdir(exist_ok=True)

COOKIES_FILE = Path(__file__).parent / "cookies.txt"

_tasks: dict[str, dict] = {}
_lock = threading.Lock()


def _base_opts(proxy: str | None = None) -> dict:
    """Build common yt-dlp options with cookie and proxy support."""
    opts: dict = {
        "quiet": True,
        "no_warnings": True,
    }
    if COOKIES_FILE.exists():
        opts["cookiefile"] = str(COOKIES_FILE)
    if proxy:
        opts["proxy"] = proxy
    return opts


def get_task(task_id: str) -> dict | None:
    with _lock:
        return _tasks.get(task_id)


def _set_task(task_id: str, data: dict):
    with _lock:
        _tasks[task_id] = data


def _update_task(task_id: str, **kwargs):
    with _lock:
        if task_id in _tasks:
            _tasks[task_id].update(kwargs)


_URL_RE = re.compile(r'https?://[^\s<>"\']+')


def extract_url(text: str) -> str:
    """Extract the first HTTP(S) URL from share text like Douyin/Kuaishou messages."""
    text = text.strip()
    if re.match(r'^https?://', text):
        return text
    urls = _URL_RE.findall(text)
    if urls:
        return urls[0].rstrip('/')
    return text


def parse_video(url: str, proxy: str | None = None) -> dict:
    """Extract video metadata without downloading."""
    url = extract_url(url)

    if douyin_ext.is_douyin_url(url):
        return douyin_ext.parse_douyin(url)

    ydl_opts = _base_opts(proxy)
    ydl_opts["extract_flat"] = False

    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(url, download=False)

    formats = []
    if info.get("formats"):
        seen = set()
        for f in info["formats"]:
            if not f.get("vcodec") or f["vcodec"] == "none":
                continue
            height = f.get("height")
            if not height or height in seen:
                continue
            seen.add(height)
            formats.append({
                "format_id": f["format_id"],
                "resolution": f"{height}p",
                "ext": f.get("ext", "mp4"),
                "filesize": f.get("filesize") or f.get("filesize_approx"),
            })
        formats.sort(key=lambda x: int(x["resolution"].replace("p", "")), reverse=True)

    if not formats:
        formats.append({
            "format_id": "best",
            "resolution": "最佳画质",
            "ext": info.get("ext", "mp4"),
            "filesize": info.get("filesize") or info.get("filesize_approx"),
        })

    return {
        "title": info.get("title", "未知标题"),
        "thumbnail": info.get("thumbnail", ""),
        "duration": info.get("duration"),
        "uploader": info.get("uploader", ""),
        "webpage_url": info.get("webpage_url", url),
        "formats": formats,
    }


def start_download(
    url: str,
    format_id: str = "best",
    proxy: str | None = None,
) -> str:
    """Start an async download task. Returns task_id."""
    url = extract_url(url)
    task_id = uuid.uuid4().hex[:12]
    _set_task(task_id, {
        "status": "downloading",
        "progress": 0,
        "filename": None,
        "error": None,
    })

    thread = threading.Thread(
        target=_download_worker,
        args=(task_id, url, format_id, proxy),
        daemon=True,
    )
    thread.start()
    return task_id


def _download_worker(
    task_id: str,
    url: str,
    format_id: str,
    proxy: str | None,
):
    try:
        if douyin_ext.is_douyin_url(url):
            _download_douyin(task_id, url, format_id)
        else:
            _download_generic(task_id, url, format_id, proxy)
    except Exception as e:
        _update_task(task_id, status="error", error=str(e))


def _download_douyin(task_id: str, url: str, download_url: str):
    """Download a Douyin video using its direct URL."""
    safe_name = re.sub(r'[^\w\-.]', '_', task_id)
    output_path = str(DOWNLOAD_DIR / f"{safe_name}_douyin.mp4")

    if not download_url or download_url == "best":
        info = douyin_ext.parse_douyin(url)
        if info["formats"]:
            download_url = info["formats"][0]["format_id"]
        else:
            raise ValueError("无法获取抖音视频下载地址")

    def on_progress(pct):
        _update_task(task_id, progress=round(pct, 1))

    douyin_ext.download_douyin(download_url, output_path, progress_callback=on_progress)
    _update_task(
        task_id,
        status="completed",
        progress=100,
        filename=os.path.basename(output_path),
    )


def _download_generic(
    task_id: str,
    url: str,
    format_id: str,
    proxy: str | None,
):
    output_template = str(DOWNLOAD_DIR / f"{task_id}_%(title).80s.%(ext)s")

    stream_index = [0]
    stream_count = [2]

    def progress_hook(d):
        if d["status"] == "downloading":
            total = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
            downloaded = d.get("downloaded_bytes", 0)
            if total > 0:
                stream_pct = downloaded / total * 100
            else:
                stream_pct = 0
            base = stream_index[0] * 100 / stream_count[0]
            overall = base + stream_pct / stream_count[0]
            _update_task(task_id, progress=round(min(overall, 99), 1))
        elif d["status"] == "finished":
            stream_index[0] += 1
            pct = stream_index[0] * 100 / stream_count[0]
            _update_task(task_id, progress=round(min(pct, 99), 1))

    ydl_opts = _base_opts(proxy)
    ydl_opts.update({
        "outtmpl": output_template,
        "progress_hooks": [progress_hook],
        "merge_output_format": "mp4",
    })

    if format_id and format_id != "best":
        ydl_opts["format"] = f"{format_id}+bestaudio/best"
    else:
        ydl_opts["format"] = "bestvideo+bestaudio/best"

    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(url, download=True)
        filename = ydl.prepare_filename(info)
        base, _ = os.path.splitext(filename)
        final_path = base + ".mp4"
        if not os.path.exists(final_path):
            final_path = filename
        _update_task(
            task_id,
            status="completed",
            progress=100,
            filename=os.path.basename(final_path),
        )
