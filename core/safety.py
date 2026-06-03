"""抓取数据安全清洗层。

对所有从外部 CMS 采集站抓回的内容做：
  1. 字段白名单：只保留应用真正需要的字段，丢弃广告 / 推广 / 未知字段。
  2. URL scheme 校验：只接受 http/https；拒绝 javascript: / data: / file: 等。
  3. HTML 标签剥离：vod_content 简介不进 DOM 当 HTML 渲染。
  4. 控制字符 + 长度上限：防止异常字符或超长字符串污染前端。

清洗后的数据再交给 aggregator / parser / 前端使用。
原始响应不落盘，仅在内存按上限读取后丢弃。
"""
import re

_URL_SCHEME_OK = re.compile(r"^https?://", re.IGNORECASE)
_URL_BAD_SCHEMES = ("javascript:", "data:", "file:", "vbscript:", "blob:")
_HTML_TAG = re.compile(r"<[^>]+>")
_CTRL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")

MAX_URL_LEN = 2048
MAX_TEXT_LEN = 200
MAX_CONTENT_LEN = 2000
MAX_PLAY_URL_LEN = 200_000  # 多线路 + 多集合并后的字段


def safe_url(u) -> str:
    """合规返回 URL 自身（已 trim+截断），不合规返回空串。"""
    if not isinstance(u, str):
        return ""
    u = u.strip()
    if not u:
        return ""
    low = u.lower()
    if any(low.startswith(s) for s in _URL_BAD_SCHEMES):
        return ""
    if not _URL_SCHEME_OK.match(u):
        return ""
    return u[:MAX_URL_LEN]


def clean_text(s, max_len: int = MAX_TEXT_LEN) -> str:
    if not isinstance(s, str):
        return ""
    s = _CTRL.sub("", s).strip()
    return s[:max_len]


def strip_html(s, max_len: int = MAX_CONTENT_LEN) -> str:
    if not isinstance(s, str):
        return ""
    s = _HTML_TAG.sub("", s)
    s = _CTRL.sub("", s)
    return s.strip()[:max_len]


def clean_vod_item(item: dict):
    """对单条 vod 记录做字段白名单 + 清洗。返回 None 表示丢弃。"""
    if not isinstance(item, dict):
        return None
    name = clean_text(item.get("vod_name"))
    if not name:
        return None

    vod_id = item.get("vod_id")
    if isinstance(vod_id, (int, str)):
        vod_id_clean = str(vod_id)[:32]
    else:
        vod_id_clean = ""

    play_from = item.get("vod_play_from")
    play_url = item.get("vod_play_url")
    play_from_s = play_from[:1000] if isinstance(play_from, str) else ""
    play_url_s = play_url[:MAX_PLAY_URL_LEN] if isinstance(play_url, str) else ""

    raw_time = item.get("vod_time")
    if isinstance(raw_time, (int, float)):
        vod_time_n = int(raw_time)
    elif isinstance(raw_time, str) and raw_time.strip().isdigit():
        vod_time_n = int(raw_time.strip())
    else:
        vod_time_n = 0

    return {
        "vod_id":        vod_id_clean,
        "vod_name":      name,
        "vod_year":      clean_text(item.get("vod_year"), 16),
        "vod_remarks":   clean_text(item.get("vod_remarks"), 64),
        "type_name":     clean_text(item.get("type_name"), 32),
        "vod_area":      clean_text(item.get("vod_area"), 16),
        "vod_lang":      clean_text(item.get("vod_lang"), 16),
        "vod_time":      vod_time_n,
        "vod_pic":       safe_url(item.get("vod_pic")),
        "vod_content":   strip_html(item.get("vod_content")),
        "vod_play_from": play_from_s,
        "vod_play_url":  play_url_s,
    }
