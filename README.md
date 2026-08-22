# videohub — 影视聚合搜索 & 在线播放

> **多站并发聚合 · 去重合并 · 浏览器原生 HLS 播放 · 脏数据多层清洗**

聚合多个公开影视资源采集站（苹果 CMS V10 协议）的 Flask Web 应用，浏览器内直接播放 m3u8。详细设计见[设计方案](./设计方案.md)。

---

## ✨ 核心特性

- 🔍 **多采集站并发搜索 + 去重**：一次搜索聚合多个资源站结果并合并去重。
- 🎬 **多线路 + 选集播放**：同一影片多线路切换，按集播放。
- 📺 **HLS m3u8 浏览器原生播放**：基于 hls.js，无需本地播放器。
- 🛡️ **脏数据多层清洗**：字段白名单、URL scheme 白名单、HTML 标签剥离、响应大小硬上限，避免第三方采集站的广告链接与脏数据进入应用流程。
- 📋 **下载到本地**：规划中（后续）。

---

## 🚀 快速开始

```bash
pip install -r requirements.txt
python app.py
```

浏览器打开 <http://127.0.0.1:5000>，例如搜「仙逆」「黑袍纠察队」。

---

## 📂 项目结构

```text
videohub/
├── app.py            # Flask 入口 + 路由
├── config.py         # 资源站列表（SOURCES）
├── core/
│   ├── sources.py    # 单站 CMS 客户端（流式读取 + 大小上限）
│   ├── aggregator.py # 并发聚合
│   ├── parser.py     # vod_play_url 解析
│   └── safety.py     # 字段白名单 / URL 白名单 / HTML 剥离
├── templates/        # HTML
├── static/           # CSS / JS
└── docs/architecture/ # 动态系统架构图
```

---

## 🛠️ 技术栈

- Python + Flask
- hls.js（浏览器 HLS 播放）

---

## ⚠️ 安全防护

由于程序会从多个第三方影视采集站抓取 JSON（其中可能夹杂广告链接、HTML 简介、非常规字段），代码内部已经做了一层清洗：

| 防护点 | 实现位置 |
|---|---|
| 字段白名单 | `core/safety.py` `clean_vod_item` |
| URL scheme 白名单 | `core/safety.py` `safe_url`（仅 http/https） |
| HTML 标签剥离 | `core/safety.py` `strip_html` |
| 响应大小硬上限 5 MB | `core/sources.py` 流式读取 + bytearray |
| 不写中间 JSON 文件 | 全程内存处理 |
| 关闭 debug reloader | `app.py` `use_reloader=False` |
| 安全响应头 | `X-Content-Type-Options` / `X-Frame-Options` / `Referrer-Policy` |
| 参数长度限制 | `app.py` 入口处截断 `q`/`source`/`vod_id` |

如果 Windows Defender / 第三方杀软仍对项目目录有误报（典型原因是采集站返回的 m3u8 / 推广 URL 命中启发式规则），可以把项目目录加入扫描排除项：**Windows 安全中心 → 病毒和威胁防护 → 排除项 → 添加文件夹**。

---

## 📝 备注

- 仅供个人学习与本地使用；接口为各采集站公开 JSON 接口。
- 若某采集站失效或新增，编辑 `config.py` 的 `SOURCES` 即可。

---

## 🏗️ 动态系统架构图

![Videohub 动态系统架构图](docs/architecture/dynamic-archify-architecture.gif)

- [打开交互式动态架构图](docs/architecture/dynamic-archify-architecture.html)
- [查看架构源数据](docs/architecture/dynamic-archify-architecture.json)
