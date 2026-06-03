"""单个苹果 CMS V10 采集站客户端。所有响应均经 safety 清洗，原始数据不落盘。"""
import json
import logging
import requests

from .safety import clean_vod_item

log = logging.getLogger(__name__)

_DEFAULT_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/124.0 Safari/537.36"
)
# 单次响应硬上限，避免被异常大数据拖累或喂给 json 解析器
_MAX_RESPONSE_BYTES = 5 * 1024 * 1024  # 5 MB


class CmsSource:
    def __init__(self, name: str, base_url: str, timeout: float = 5.0,
                 proxy: str | None = None):
        self.name = name
        self.base_url = base_url
        self.timeout = timeout
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": _DEFAULT_UA,
            "Accept": "application/json,text/plain,*/*",
            "Accept-Language": "zh-CN,zh;q=0.9",
        })
        if proxy:
            self.session.proxies = {"http": proxy, "https": proxy}

    def _get_json(self, params: dict):
        """流式读取响应，限制最大大小，不落盘；只返回已解析的 JSON。"""
        try:
            with self.session.get(self.base_url, params=params,
                                  timeout=self.timeout, stream=True) as r:
                r.raise_for_status()
                buf = bytearray()
                for chunk in r.iter_content(8192):
                    if not chunk:
                        continue
                    buf.extend(chunk)
                    if len(buf) > _MAX_RESPONSE_BYTES:
                        log.warning("[%s] 响应超过上限 %d 字节，丢弃",
                                    self.name, _MAX_RESPONSE_BYTES)
                        return None
                if not buf:
                    return None
                return json.loads(buf.decode("utf-8", "replace"))
        except Exception as e:
            log.warning("[%s] 请求失败: %s", self.name, e)
            return None

    def search(self, keyword: str, page: int = 1) -> list:
        data = self._get_json({"ac": "videolist", "wd": keyword, "pg": page})
        if not data or data.get("code") != 1:
            return []
        cleaned = []
        for it in (data.get("list") or []):
            ci = clean_vod_item(it)
            if ci:
                cleaned.append(ci)
        return cleaned

    def detail(self, vod_id):
        # 大多数苹果 CMS 站只支持 ac=videolist+ids 取详情；ac=detail 经常 404。
        for params in (
            {"ac": "videolist", "ids": vod_id},
            {"ac": "detail", "ids": vod_id},
        ):
            data = self._get_json(params)
            if not data or data.get("code") != 1:
                continue
            lst = data.get("list") or []
            if not lst:
                continue
            return clean_vod_item(lst[0])
        return None
