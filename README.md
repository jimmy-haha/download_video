# 视频下载器

本地运行的短视频下载网站，支持抖音、快手、视频号、YouTube、X（Twitter）、B站、TikTok、Instagram 等平台。

粘贴视频链接，点击下载即可。

## 快速开始

### 1. 安装依赖

```bash
# 建议先创建虚拟环境
python3 -m venv venv
source venv/bin/activate  # macOS/Linux
# venv\Scripts\activate   # Windows

pip install -r requirements.txt
```

### 2. 启动

```bash
python3 app.py
```

打开浏览器访问 http://localhost:5001

### 3. 使用

1. 复制视频链接（分享链接即可）
2. 粘贴到输入框，自动开始解析
3. 选择清晰度，点击"下载视频"
4. 下载完成后自动保存到电脑

## 代理配置（下载国外视频）

如果需要通过代理下载 YouTube、X 等国外视频，启动时设置环境变量：

```bash
# HTTP 代理
VIDEO_PROXY=http://127.0.0.1:7890 python app.py

# SOCKS5 代理
VIDEO_PROXY=socks5://127.0.0.1:7890 python app.py
```

## 支持平台

| 平台 | 链接格式 |
|------|---------|
| 抖音 | 分享链接 |
| 快手 | 分享链接 |
| 微信视频号 | 分享链接 |
| YouTube | 视频页面链接 |
| X (Twitter) | 推文链接 |
| B站 | 视频页面链接 |
| TikTok | 分享链接 |
| Instagram | 帖子链接 |

yt-dlp 支持上千个网站，以上仅列出常用平台。完整列表见 [yt-dlp 支持站点](https://github.com/yt-dlp/yt-dlp/blob/master/supportedsites.md)。

## 技术栈

- Python + Flask
- yt-dlp
- 原生 HTML/CSS/JS
