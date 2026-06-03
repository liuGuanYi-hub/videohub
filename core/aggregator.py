"""并发查所有采集站；缓存完整 item；提供「按分类拉最新更新」用于主页。

排行榜实现说明:
  - 苹果 CMS V10 的「最新列表」需要 ?ac=videolist&t=<type_id>，但每家站
    type_id 不统一，且像量子干脆不支持空 wd 列表查询。
  - 现实可行方案: 用一组分类相关关键词并发 search，按 type_name / vod_area
    过滤再按 vod_time 倒序，输出"拼凑出来的最新榜"。
"""
import logging
import time
from concurrent.futures import ThreadPoolExecutor, as_completed, TimeoutError as FutTimeout

from .sources import CmsSource

log = logging.getLogger(__name__)

_DETAIL_CACHE_MAX = 1000


class Aggregator:
    def __init__(self, source_configs: list, timeout: float = 5.0,
                 proxy: str | None = None,
                 block_type_keywords: list | None = None,
                 block_name_keywords: list | None = None):
        self.sources = {
            c["name"]: CmsSource(c["name"], c["base_url"],
                                 timeout=timeout, proxy=proxy)
            for c in source_configs
        }
        self._block_types = tuple(block_type_keywords or [])
        self._block_names = tuple(block_name_keywords or [])
        # (source_name, vod_id) -> 完整清洗后的 item
        self._detail_cache: dict[tuple, dict] = {}
        # cat_key -> (expire_ts, items)
        self._cat_cache: dict[str, tuple[float, list]] = {}

    def _is_blocked(self, item: dict) -> bool:
        if self._block_types:
            tn = item.get("type_name") or ""
            if any(k and k in tn for k in self._block_types):
                return True
        if self._block_names:
            nm = item.get("vod_name") or ""
            if any(k and k in nm for k in self._block_names):
                return True
        return False

    # ---------------- 缓存 ----------------
    def _remember(self, source_name: str, item: dict):
        vid = str(item.get("vod_id") or "").strip()
        if not vid:
            return
        if len(self._detail_cache) > _DETAIL_CACHE_MAX:
            for k in list(self._detail_cache.keys())[:_DETAIL_CACHE_MAX // 2]:
                self._detail_cache.pop(k, None)
        self._detail_cache[(source_name, vid)] = item

    # ---------------- 搜索 ----------------
    def search(self, keyword: str, total_timeout: float = 8.0) -> list:
        keyword = (keyword or "").strip()
        if not keyword:
            return []
        return self._gather_keywords([keyword], total_timeout=total_timeout)

    def _gather_keywords(self, keywords: list, total_timeout: float = 10.0,
                         per_kw_filter=None) -> list:
        """并发查所有源 × 所有关键词；合并去重；可选每条记录的过滤函数。"""
        merged: dict[tuple, dict] = {}
        tasks = []
        with ThreadPoolExecutor(max_workers=max(4, len(self.sources) * 2)) as ex:
            for kw in keywords:
                for sname, s in self.sources.items():
                    tasks.append((sname, kw, ex.submit(s.search, kw)))
            try:
                for sname, kw, fut in tasks:
                    try:
                        items = fut.result(timeout=total_timeout) or []
                    except Exception as e:
                        log.debug("[%s] kw=%s 搜索异常: %s", sname, kw, e)
                        continue
                    for item in items:
                        name = (item.get("vod_name") or "").strip()
                        if not name:
                            continue
                        if self._is_blocked(item):
                            continue
                        if per_kw_filter and not per_kw_filter(item):
                            continue
                        self._remember(sname, item)
                        key = (name, str(item.get("vod_year") or "").strip())
                        entry = merged.get(key)
                        if entry is None:
                            entry = {
                                "vod_name":    name,
                                "vod_year":    item.get("vod_year"),
                                "type_name":   item.get("type_name"),
                                "vod_area":    item.get("vod_area"),
                                "vod_pic":     item.get("vod_pic"),
                                "vod_remarks": item.get("vod_remarks"),
                                "vod_time":    item.get("vod_time") or 0,
                                "sources":     [],
                            }
                            merged[key] = entry
                        else:
                            # 取更新更近的
                            if (item.get("vod_time") or 0) > (entry.get("vod_time") or 0):
                                entry["vod_time"] = item.get("vod_time") or 0
                                entry["vod_remarks"] = item.get("vod_remarks") or entry["vod_remarks"]
                        # 避免相同 source+id 重复
                        sid = (sname, str(item.get("vod_id") or ""))
                        if not any(s["source"] == sid[0] and str(s["vod_id"]) == sid[1]
                                   for s in entry["sources"]):
                            entry["sources"].append({
                                "source":      sname,
                                "vod_id":      item.get("vod_id"),
                                "vod_remarks": item.get("vod_remarks"),
                            })
            except FutTimeout:
                log.warning("整体超时，已收集部分结果")
        # 排序: 源数多优先、然后更新时间近的
        return sorted(merged.values(),
                      key=lambda x: (-len(x["sources"]),
                                     -(x.get("vod_time") or 0),
                                     x["vod_name"]))

    # ---------------- 排行榜 ----------------
    def list_by_category(self, cat_key: str, cat_conf: dict,
                         ttl: float = 600.0, total_timeout: float = 10.0) -> list:
        """根据分类配置 (keywords/type_hints/area_hints/limit) 拼凑最新更新。"""
        now = time.time()
        cached = self._cat_cache.get(cat_key)
        if cached and cached[0] > now:
            return cached[1]

        type_hints = cat_conf.get("type_hints") or []
        area_hints = cat_conf.get("area_hints") or []
        limit = int(cat_conf.get("limit") or 30)

        def _match(item):
            tn = item.get("type_name") or ""
            ar = item.get("vod_area") or ""
            ok_type = (not type_hints) or any(h in tn for h in type_hints)
            ok_area = (not area_hints) or any(h in ar for h in area_hints)
            # type_hints 命中即收 (area 没填也常见); 没 type 命中再看 area
            return ok_type or ok_area

        items = self._gather_keywords(
            cat_conf.get("keywords") or [],
            total_timeout=total_timeout,
            per_kw_filter=_match,
        )
        # 按更新时间倒序;无 vod_time 的排后面
        items.sort(key=lambda x: (-(x.get("vod_time") or 0), x["vod_name"]))
        items = items[:limit]
        self._cat_cache[cat_key] = (now + ttl, items)
        return items

    # ---------------- 详情 ----------------
    def detail(self, source_name: str, vod_id):
        vid = str(vod_id or "").strip()
        cached = self._detail_cache.get((source_name, vid))
        if cached:
            return cached
        s = self.sources.get(source_name)
        if not s:
            return None
        item = s.detail(vid)
        if item:
            self._remember(source_name, item)
        return item
