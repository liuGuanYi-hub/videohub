# 公开苹果 CMS V10 采集站列表
# 接口约定: GET {base_url}?ac=videolist&wd={kw}&pg={page}
#          GET {base_url}?ac=detail&ids={vod_id}
#
# 维护提示:
#   - 公开采集站随时可能失效/换域名，搜不到结果时优先怀疑这里。
#   - 中国大陆网络往往会拦截大量同类站的 TLS 握手 (SNI 阻断)，
#     表现为 SSLEOFError。这种情况下唯一办法是配代理 (见下方 PROXY)。
#   - 测试某个 API 是否可用:
#       curl "{base_url}?ac=videolist&wd=test"
#     正常应返回 JSON: {"code":1,...,"list":[...]}

# 已知活跃 + 大量虽然本机直连不通但通过代理可达的源
SOURCES = [
    {"name": "量子资源",  "base_url": "https://cj.lziapi.com/api.php/provider/vod/"},
    {"name": "黑木耳",   "base_url": "https://json.heimuer.xyz/api.php/provider/vod/"},
    {"name": "天涯资源",  "base_url": "https://tyyszy.com/api.php/provider/vod/"},
    {"name": "飞速资源",  "base_url": "https://www.feisuzyapi.com/api.php/provider/vod/"},
    {"name": "非凡资源",  "base_url": "https://cj.ffzyapi.com/api.php/provider/vod/"},
    {"name": "无尽资源",  "base_url": "https://api.wujinapi.me/api.php/provider/vod/"},
    {"name": "U酷",      "base_url": "https://api.ukuapi.com/api.php/provider/vod/"},
    {"name": "U酷88",    "base_url": "https://api.ukuapi88.com/api.php/provider/vod/"},
    {"name": "豆瓣",     "base_url": "https://dbzy.tv/api.php/provider/vod/"},
    {"name": "茅台",     "base_url": "https://caiji.maotaizy.cc/api.php/provider/vod/"},
    {"name": "暴风",     "base_url": "https://bfzyapi.com/api.php/provider/vod/"},
    {"name": "如意",     "base_url": "https://cj.rycjapi.com/api.php/provider/vod/"},
    {"name": "电影天堂", "base_url": "https://caiji.dyttzyapi.com/api.php/provider/vod/"},
    {"name": "百度",     "base_url": "https://api.apibdzy.com/api.php/provider/vod/"},
    {"name": "看看屋",   "base_url": "https://api.kkzy.cc/api.php/provider/vod/"},
    {"name": "斗罗",     "base_url": "https://dlzy.cc/api.php/provider/vod/"},
    {"name": "ikun",     "base_url": "https://ikunzyapi.com/api.php/provider/vod/"},
    {"name": "光速",     "base_url": "https://api.guangsuapi.com/api.php/provider/vod/"},
    {"name": "1080P",    "base_url": "https://api.1080zyku.com/inc/api.php/provider/vod/"},
    {"name": "ckzy",     "base_url": "https://ckzy.app/api.php/provider/vod/"},
]

# 可选代理 (强烈建议在中国大陆配上). 不设置则直连
#   PROXY = "http://127.0.0.1:7890"        # Clash/Mihomo 默认
#   PROXY = "socks5h://127.0.0.1:1080"     # SOCKS5
# 也可通过环境变量 CMS_PROXY 配置 (优先生效)
import os
PROXY = os.environ.get("CMS_PROXY") or "http://127.0.0.1:7897"

# 单次请求超时 (秒)
REQUEST_TIMEOUT = 6
# 聚合搜索整体超时 (秒)
SEARCH_TIMEOUT_TOTAL = 10

# 排行榜分类配置:
#   keywords: 用于搜索拼凑结果的关键词组 (量子等不支持空 wd, 只能搜)
#   type_hints: 命中后保留的 type_name / vod_area 关键字
#   limit: 主页展示条数
CATEGORIES = {
    "jp_anime": {
        "title":      "日本番剧",
        "keywords":   ["新番", "TV版", "BD", "日本动漫", "日韩动漫", "番剧", "OVA", "剧场版"],
        "type_hints": ["日漫", "日本动漫", "日韩动漫", "番剧"],
        "area_hints": ["日本"],
        "limit":      30,
    },
    "us_drama": {
        "title":      "欧美剧集",
        "keywords":   ["美剧", "欧美剧", "Season", "The ", "S01", "S02", "S03"],
        "type_hints": ["美剧", "欧美剧", "海外剧", "英美剧"],
        "area_hints": ["美国", "英国", "欧美", "加拿大"],
        "limit":      30,
    },
}
# 排行榜服务端缓存时长 (秒); 减少对采集站压力
LIST_CACHE_TTL = 600

# 内容黑名单: 命中即丢弃 (用于过滤 "电影解说" / "影视解说" / "速看" 等二创视频, 不是正片)
# type_name 包含其中任一关键字 -> 丢弃
BLOCK_TYPE_KEYWORDS = ["解说", "速看", "精剪", "盘点", "预告片", "花絮", "拆解"]
# vod_name 包含其中任一片段 -> 丢弃 (覆盖 [电影解说] [影视解说] 【解说】 [X分钟解说] 等命名)
BLOCK_NAME_KEYWORDS = [
    "[电影解说]", "[影视解说]", "[解说]", "【解说】", "【电影解说】",
    "解说版", "速看版", "[精剪]", "[漫剪]", "[剪辑]", "[盘点]",
    "[预告片]", "[预告]", "[花絮]", "[幕后]",
]
