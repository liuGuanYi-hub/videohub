"""Flask 入口。

路由:
  GET /                            首页 (搜索 + 番剧榜 + 美剧榜)
  GET /api/search?q=...            聚合搜索 JSON
  GET /api/list?cat=jp_anime|us_drama   分类最新更新 JSON (服务端缓存)
  GET /api/detail?source=&vod_id=  详情 + 线路 + 选集 JSON
  GET /play?source=&vod_id=&line=&ep=  播放页 HTML

安全策略:
  - 所有抓取响应经 core/safety.py 清洗 (字段白名单 + URL scheme 校验 + HTML 剥离).
  - 原始外部响应不写入磁盘.
  - 关闭 debug reloader 避免 watchdog 写临时文件.
  - 响应注入 X-Content-Type-Options / X-Frame-Options / Referrer-Policy.
"""
import logging

from flask import Flask, abort, jsonify, render_template, request

from config import (BLOCK_NAME_KEYWORDS, BLOCK_TYPE_KEYWORDS, CATEGORIES,
                    LIST_CACHE_TTL, PROXY, REQUEST_TIMEOUT,
                    SEARCH_TIMEOUT_TOTAL, SOURCES)
from core.aggregator import Aggregator
from core.parser import parse_play

logging.basicConfig(level=logging.INFO,
                    format="%(asctime)s %(levelname)s %(name)s: %(message)s")

app = Flask(__name__)
agg = Aggregator(SOURCES, timeout=REQUEST_TIMEOUT, proxy=PROXY,
                 block_type_keywords=BLOCK_TYPE_KEYWORDS,
                 block_name_keywords=BLOCK_NAME_KEYWORDS)


@app.after_request
def _security_headers(resp):
    resp.headers.setdefault("X-Content-Type-Options", "nosniff")
    resp.headers.setdefault("X-Frame-Options", "DENY")
    resp.headers.setdefault("Referrer-Policy", "no-referrer")
    return resp


def _strip_internal(it):
    return {k: v for k, v in it.items()
            if k not in ("vod_play_from", "vod_play_url", "vod_content")}


@app.route("/")
def index():
    cats = [{"key": k, "title": v["title"]} for k, v in CATEGORIES.items()]
    return render_template("index.html", categories=cats)


@app.route("/api/search")
def api_search():
    q = (request.args.get("q") or "").strip()
    if not q:
        return jsonify({"items": [], "count": 0})
    if len(q) > 64:
        q = q[:64]
    items = agg.search(q, total_timeout=SEARCH_TIMEOUT_TOTAL)
    slim = [_strip_internal(it) for it in items]
    return jsonify({"items": slim, "count": len(slim)})


@app.route("/api/list")
def api_list():
    cat = (request.args.get("cat") or "").strip()
    conf = CATEGORIES.get(cat)
    if not conf:
        return jsonify({"error": "未知分类", "available": list(CATEGORIES.keys())}), 400
    items = agg.list_by_category(cat, conf, ttl=LIST_CACHE_TTL,
                                 total_timeout=SEARCH_TIMEOUT_TOTAL)
    slim = [_strip_internal(it) for it in items]
    return jsonify({"items": slim, "count": len(slim),
                    "title": conf.get("title")})


@app.route("/api/detail")
def api_detail():
    source = (request.args.get("source") or "").strip()[:32]
    vod_id = (request.args.get("vod_id") or "").strip()[:32]
    if not source or not vod_id:
        return jsonify({"error": "source 与 vod_id 必填"}), 400
    raw = agg.detail(source, vod_id)
    if not raw:
        return jsonify({"error": "未找到详情或采集站无响应"}), 404
    lines = parse_play(raw.get("vod_play_from") or "",
                       raw.get("vod_play_url") or "")
    return jsonify({
        "vod_name":    raw.get("vod_name"),
        "vod_pic":     raw.get("vod_pic"),
        "vod_remarks": raw.get("vod_remarks"),
        "vod_year":    raw.get("vod_year"),
        "type_name":   raw.get("type_name"),
        "vod_area":    raw.get("vod_area"),
        "vod_content": raw.get("vod_content"),
        "lines":       lines,
    })


@app.route("/play")
def play():
    source = (request.args.get("source") or "").strip()[:32]
    vod_id = (request.args.get("vod_id") or "").strip()[:32]
    try:
        line = int(request.args.get("line") or 0)
        ep = int(request.args.get("ep") or 0)
    except ValueError:
        line, ep = 0, 0
    line = max(0, min(line, 99))
    ep = max(0, min(ep, 9999))
    if not source or not vod_id:
        abort(400)
    return render_template("play.html",
                           source=source, vod_id=vod_id, line=line, ep=ep)


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False, use_reloader=False)
