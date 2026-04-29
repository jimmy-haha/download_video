"""Douyin (抖音) video extractor.

Extracts video info from the mobile share page's embedded _ROUTER_DATA,
which does not require authentication cookies.
"""

import json
import re

import requests

_VIDEO_ID_RE = re.compile(r'/video/(\d+)')
_ROUTER_DATA_RE = re.compile(
    r'window\._ROUTER_DATA\s*=\s*(\{.+?\})\s*</script>', re.DOTALL
)

_MOBILE_UA = (
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) "
    "AppleWebKit/605.1.15 (KHTML, like Gecko) "
    "Version/17.0 Mobile/15E148 Safari/604.1"
)

_HEADERS = {
    "User-Agent": _MOBILE_UA,
    "Referer": "https://www.douyin.com/",
}


def is_douyin_url(url: str) -> bool:
    return bool(re.search(r'douyin\.com|iesdouyin\.com', url))


def _get_page_html(url: str) -> str:
    resp = requests.get(url, headers=_HEADERS, allow_redirects=True, timeout=15)
    resp.raise_for_status()
    return resp.text


def _extract_router_data(html: str) -> dict:
    m = _ROUTER_DATA_RE.search(html)
    if not m:
        raise ValueError("无法解析抖音页面数据")
    raw = m.group(1).replace("\\u002F", "/")
    return json.loads(raw)


def _find_item(data: dict) -> dict:
    """Dig into _ROUTER_DATA to find the video item."""
    loader = data.get("loaderData", {})
    for val in loader.values():
        if not isinstance(val, dict):
            continue
        res = val.get("videoInfoRes")
        if isinstance(res, dict):
            items = res.get("item_list", [])
            if items:
                return items[0]
    raise ValueError("无法从页面中提取视频信息")


def parse_douyin(url: str) -> dict:
    """Parse a Douyin video URL and return metadata + download URLs."""
    html = _get_page_html(url)
    data = _extract_router_data(html)
    item = _find_item(data)

    video = item.get("video", {})
    play_addr = video.get("play_addr", {})
    author = item.get("author", {})

    url_list = play_addr.get("url_list", [])
    main_url = url_list[0] if url_list else ""

    cover = video.get("cover", {}).get("url_list", [])
    thumbnail = cover[0] if cover else ""

    duration_ms = video.get("duration", 0)

    video_id = ""
    m = _VIDEO_ID_RE.search(url)
    if not m:
        m = _VIDEO_ID_RE.search(item.get("share_url", ""))
    if m:
        video_id = m.group(1)

    formats = []
    bit_rate = video.get("bit_rate") or []
    for br in bit_rate:
        pa = br.get("play_addr", {})
        h = pa.get("height", 0)
        br_urls = pa.get("url_list", [])
        if h and br_urls:
            formats.append({
                "format_id": br_urls[0],
                "resolution": f"{h}p",
                "ext": "mp4",
                "filesize": pa.get("data_size"),
            })

    if not formats and main_url:
        h = play_addr.get("height")
        label = f"{h}p" if h else "最佳画质"
        formats.append({
            "format_id": main_url,
            "resolution": label,
            "ext": "mp4",
            "filesize": play_addr.get("data_size"),
        })

    formats.sort(
        key=lambda x: int(x["resolution"].replace("p", ""))
        if x["resolution"] != "最佳画质"
        else 9999,
        reverse=True,
    )

    return {
        "title": item.get("desc", "抖音视频"),
        "thumbnail": thumbnail,
        "duration": duration_ms // 1000 if duration_ms else None,
        "uploader": author.get("nickname", ""),
        "webpage_url": f"https://www.douyin.com/video/{video_id}" if video_id else url,
        "formats": formats,
        "_douyin": True,
    }


def download_douyin(download_url: str, output_path: str, progress_callback=None):
    """Download a Douyin video by its direct URL."""
    resp = requests.get(download_url, headers=_HEADERS, stream=True, timeout=60)
    resp.raise_for_status()

    total = int(resp.headers.get("Content-Length", 0))
    downloaded = 0

    with open(output_path, "wb") as f:
        for chunk in resp.iter_content(chunk_size=1024 * 64):
            f.write(chunk)
            downloaded += len(chunk)
            if progress_callback and total > 0:
                progress_callback(downloaded / total * 100)

    if progress_callback:
        progress_callback(100)
