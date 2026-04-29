import os
from pathlib import Path

from flask import Flask, render_template, request, jsonify, send_from_directory

import downloader

app = Flask(__name__)

PROXY = os.environ.get("VIDEO_PROXY", "")
COOKIES_FILE = Path(__file__).parent / "cookies.txt"


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/parse", methods=["POST"])
def api_parse():
    data = request.get_json(silent=True) or {}
    url = (data.get("url") or "").strip()
    if not url:
        return jsonify({"error": "请输入视频链接"}), 400

    try:
        info = downloader.parse_video(url, proxy=PROXY or None)
        return jsonify(info)
    except Exception as e:
        return jsonify({"error": f"解析失败: {e}"}), 400


@app.route("/api/download", methods=["POST"])
def api_download():
    data = request.get_json(silent=True) or {}
    url = (data.get("url") or "").strip()
    format_id = data.get("format_id", "best")
    if not url:
        return jsonify({"error": "请输入视频链接"}), 400

    task_id = downloader.start_download(url, format_id, proxy=PROXY or None)
    return jsonify({"task_id": task_id})


@app.route("/api/progress/<task_id>")
def api_progress(task_id):
    task = downloader.get_task(task_id)
    if not task:
        return jsonify({"error": "任务不存在"}), 404
    return jsonify(task)


@app.route("/api/file/<task_id>")
def api_file(task_id):
    task = downloader.get_task(task_id)
    if not task or task["status"] != "completed" or not task.get("filename"):
        return jsonify({"error": "文件尚未准备好"}), 404

    return send_from_directory(
        downloader.DOWNLOAD_DIR,
        task["filename"],
        as_attachment=True,
    )


@app.route("/api/cookies", methods=["GET"])
def api_cookies_get():
    if COOKIES_FILE.exists():
        return jsonify({"has_cookies": True, "content": COOKIES_FILE.read_text()})
    return jsonify({"has_cookies": False, "content": ""})


@app.route("/api/cookies", methods=["POST"])
def api_cookies_save():
    data = request.get_json(silent=True) or {}
    content = data.get("content", "").strip()
    if content:
        COOKIES_FILE.write_text(content + "\n")
        return jsonify({"ok": True, "message": "Cookie 已保存"})
    else:
        if COOKIES_FILE.exists():
            COOKIES_FILE.unlink()
        return jsonify({"ok": True, "message": "Cookie 已清除"})


if __name__ == "__main__":
    app.run(debug=True, host="0.0.0.0", port=5001)
