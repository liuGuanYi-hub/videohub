"""苹果 CMS V10 播放地址解析。每集 URL 经 safety.safe_url 校验。

`vod_play_from` 用 `$$$` 分线路名（如 `youku$$$tencent`）。
`vod_play_url` 用 `$$$` 分线路，每个线路用 `#` 分集，每集 `集名$URL`。
"""
from .safety import clean_text, safe_url


def parse_play(vod_play_from: str, vod_play_url: str) -> list:
    """返回 [{"line": str, "episodes": [{"name": str, "url": str}, ...]}]。

    非 http/https URL 的集会被直接丢弃。
    """
    if not vod_play_url:
        return []
    line_names = (vod_play_from or "").split("$$$")
    line_urls = vod_play_url.split("$$$")

    result = []
    for idx, raw in enumerate(line_urls):
        if not raw:
            continue
        raw_name = line_names[idx] if idx < len(line_names) else ""
        line = clean_text(raw_name, 32) or f"线路{idx + 1}"
        episodes = []
        for ep in raw.split("#"):
            ep = ep.strip()
            if not ep or "$" not in ep:
                continue
            name, url = ep.split("$", 1)
            safe = safe_url(url)
            if not safe:
                continue
            episodes.append({
                "name": clean_text(name, 32) or f"第{len(episodes) + 1}集",
                "url": safe,
            })
        if episodes:
            result.append({"line": line, "episodes": episodes})
    return result
