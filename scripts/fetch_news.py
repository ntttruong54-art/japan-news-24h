#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Japan News 24h — Automated Japanese News Aggregator & JSON API Builder.

Thu thập tin tức tiếng Nhật mới nhất từ RSS/JSON chính thức của các cơ quan báo chí
uy tín tại Nhật Bản:
  - NHKニュース (NHK News Web JSON chính thức)
  - Yahoo!ニュース (Yahoo! Japan News RSS đa chuyên mục)
  - TBS NEWS DIG (RSS chính thức)
  - FNNプライムオンライン (Fuji News Network RSS chính thức)
  - 東洋経済オンライン (Toyo Keizai RSS kinh tế)
  - ITmedia NEWS (RSS công nghệ - AI)
  - 朝日新聞デジタル (Asahi Shimbun RSS)

Xuất ra `public/data/news.json` chuẩn hóa theo giờ Nhật Bản (JST, UTC+9),
lọc trùng thông minh, giữ 60–100 bài mới nhất, kèm ảnh độ phân giải cao (tự fallback).
"""

from __future__ import annotations

import concurrent.futures
import email.utils
import hashlib
import html
import json
import os
import re
import ssl
import sys
import unicodedata
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

try:
    import certifi

    SSL_CONTEXT = ssl.create_default_context(cafile=certifi.where())
except Exception:
    SSL_CONTEXT = ssl.create_default_context()

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUTPUT_JSON_PATH = os.path.join(PROJECT_ROOT, "public", "data", "news.json")

JST = timezone(timedelta(hours=9))
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)

MAX_ARTICLES = 90          # Giữ tối đa 90 bài mới nhất (trong khoảng 60–100 bài)
MAX_AGE_HOURS = 96         # Loại bỏ bài quá 4 ngày khi gộp lịch sử
HOT_WINDOW_HOURS = 3.0     # Bài trong vòng 3 tiếng hoặc thuộc Top Picks -> is_hot = True
MAX_HOT_ITEMS = 18         # Giới hạn hợp lý lượng tin gắn cờ HOT

CATEGORIES = {
    "seiji": {"vi": "Chính trị", "jp": "政治", "fallback": "/images/fallbacks/seiji.svg"},
    "shakai": {"vi": "Xã hội", "jp": "社会", "fallback": "/images/fallbacks/shakai.svg"},
    "keizai": {"vi": "Kinh tế", "jp": "経済", "fallback": "/images/fallbacks/keizai.svg"},
    "kokusai": {"vi": "Quốc tế", "jp": "国際", "fallback": "/images/fallbacks/kokusai.svg"},
    "tech": {"vi": "Công nghệ", "jp": "科学・IT", "fallback": "/images/fallbacks/tech.svg"},
    "sports": {"vi": "Thể thao", "jp": "スポーツ", "fallback": "/images/fallbacks/sports.svg"},
    "culture": {"vi": "Văn hóa", "jp": "暮らし・文化", "fallback": "/images/fallbacks/culture.svg"},
}

NHK_CATE_MAP = {
    "1": "shakai",
    "2": "culture",
    "3": "tech",
    "4": "seiji",
    "5": "keizai",
    "6": "kokusai",
    "7": "sports",
    "8": "shakai",
}

RSS_FEEDS = [
    # Yahoo! Japan News (curated multi-category)
    {
        "type": "rss",
        "source": "Yahoo!ニュース",
        "source_id": "yahoo",
        "category": "auto",
        "is_top_pick": True,
        "limit": 8,
        "url": "https://news.yahoo.co.jp/rss/topics/top-picks.xml",
    },
    {
        "type": "rss",
        "source": "Yahoo!ニュース",
        "source_id": "yahoo",
        "category": "shakai",
        "is_top_pick": False,
        "limit": 8,
        "url": "https://news.yahoo.co.jp/rss/topics/domestic.xml",
    },
    {
        "type": "rss",
        "source": "Yahoo!ニュース",
        "source_id": "yahoo",
        "category": "kokusai",
        "is_top_pick": False,
        "limit": 8,
        "url": "https://news.yahoo.co.jp/rss/topics/world.xml",
    },
    {
        "type": "rss",
        "source": "Yahoo!ニュース",
        "source_id": "yahoo",
        "category": "keizai",
        "is_top_pick": False,
        "limit": 8,
        "url": "https://news.yahoo.co.jp/rss/topics/business.xml",
    },
    {
        "type": "rss",
        "source": "Yahoo!ニュース",
        "source_id": "yahoo",
        "category": "tech",
        "is_top_pick": False,
        "limit": 6,
        "url": "https://news.yahoo.co.jp/rss/topics/it.xml",
    },
    {
        "type": "rss",
        "source": "Yahoo!ニュース",
        "source_id": "yahoo",
        "category": "sports",
        "is_top_pick": False,
        "limit": 6,
        "url": "https://news.yahoo.co.jp/rss/topics/sports.xml",
    },
    {
        "type": "rss",
        "source": "Yahoo!ニュース",
        "source_id": "yahoo",
        "category": "culture",
        "is_top_pick": False,
        "limit": 6,
        "url": "https://news.yahoo.co.jp/rss/topics/entertainment.xml",
    },
    # NHK News Web (live JSON feed)
    {
        "type": "nhk_json",
        "source": "NHKニュース",
        "source_id": "nhk",
        "category": "auto",
        "is_top_pick": True,
        "limit": 20,
        "url": "https://www3.nhk.or.jp/news/json16/new_001.json",
    },
    # TBS NEWS DIG
    {
        "type": "rss",
        "source": "TBS NEWS DIG",
        "source_id": "tbs",
        "category": "auto",
        "is_top_pick": False,
        "limit": 22,
        "url": "https://newsdig.tbs.co.jp/list/feed/rss",
    },
    # FNNプライムオンライン (Fuji News Network)
    {
        "type": "rss",
        "source": "FNNプライムオンライン",
        "source_id": "fnn",
        "category": "auto",
        "is_top_pick": False,
        "limit": 22,
        "url": "https://www.fnn.jp/list/feed/rss",
    },
    # 東洋経済オンライン (Economy & Business)
    {
        "type": "rss",
        "source": "東洋経済オンライン",
        "source_id": "toyokeizai",
        "category": "keizai",
        "is_top_pick": False,
        "limit": 10,
        "url": "https://toyokeizai.net/list/feed/rss",
    },
    # ITmedia NEWS (Tech & AI)
    {
        "type": "rss",
        "source": "ITmedia NEWS",
        "source_id": "itmedia",
        "category": "tech",
        "is_top_pick": False,
        "limit": 10,
        "url": "https://rss.itmedia.co.jp/rss/2.0/news_bursts.xml",
    },
    # 朝日新聞デジタル (Asahi Shimbun)
    {
        "type": "rss",
        "source": "朝日新聞デジタル",
        "source_id": "asahi",
        "category": "auto",
        "is_top_pick": False,
        "limit": 12,
        "url": "https://www.asahi.com/rss/asahi/newsheadlines.rdf",
    },
]

BAD_IMAGE_PATTERNS = (
    "noimage",
    "no_image",
    "default_ogp",
    "common/images/ogp",
    "ogp_default",
    "logo_ogp",
    "blank.gif",
    "1x1",
)

# Từ khóa tiếng Nhật phân loại chuyên mục tự động cho các nguồn tổng hợp
CATEGORY_KEYWORDS = {
    "seiji": [
        "首相", "内閣", "国会", "衆院", "参院", "自民", "立憲", "公明", "維新", "国民民主",
        "選挙", "知事", "市長", "大臣", "政府", "法案", "与党", "野党", "政権", "防衛省",
        "外務省", "総務省", "外交", "首脳", "閣議", "予算案", "政治",
    ],
    "keizai": [
        "日銀", "円相場", "円安", "円高", "株価", "日経平均", "利上げ", "金利", "インフレ",
        "物価", "景気", "企業", "決算", "業績", "賃上げ", "春闘", "住宅ローン", "経済",
        "輸出", "輸入", "GDP", "投資", "半導体", "自動車", "トヨタ", "銀行", "上場", "買収",
        "値上げ", "値下げ", "税金", "減税", "増税", "商社", "市場",
    ],
    "kokusai": [
        "米国", "アメリカ", "トランプ", "バイデン", "プーチン", "大統領", "戦争", "戦場",
        "中国", "北京", "韓国", "ソウル", "北朝鮮", "ロシア", "ウクライナ", "欧州", "EU",
        "イスラエル", "ガザ", "イラン", "台湾", "国連", "NATO", "英", "仏", "独", "豪",
        "インド", "ミサイル", "停戦", "海外", "国際", "ICBM", "シリア", "中東", "香港",
        "ASEAN", "米軍", "ブルームバーグ",
    ],
    "tech": [
        "AI", "生成AI", "OpenAI", "Anthropic", "Google", "Apple", "Microsoft", "Meta",
        "サイバー", "宇宙", "JAXA", "ロケット", "スマホ", "iPhone", "アプリ", "ソフト",
        "クラウド", "量子", "ロボット", "科学", "研究", "ノーベル", "IT", "通信", "データセンター",
        "セキュリティ", "アルゴリズム", "半導体", "ネット広告",
    ],
    "sports": [
        "プロ野球", "MLB", "大谷", "サッカー", "J1", "Jリーグ", "日本代表", "ワールドカップ",
        "フィギュア", "相撲", "大相撲", "テニス", "ゴルフ", "バスケ", "NBA", "ラグビー",
        "バレー", "卓球", "バドミントン", "五輪", "オリンピック", "マラソン", "駅伝",
        "優勝", "決勝", "選手権", "連勝", "移籍", "監督", "選手", "空手", "ボクシング",
    ],
    "culture": [
        "映画", "ドラマ", "アニメ", "漫画", "音楽", "紅白", "芸能", "俳優", "女優", "歌手",
        "タレント", "アイドル", "観光", "グルメ", "料理", "温泉", "神社", "寺", "展覧会",
        "美術館", "クリスマス", "イルミネーション", "ファッション", "本", "小説", "通夜",
        "暮らし", "紅葉", "桜", "旅行", "ホテル",
    ],
}


def fetch_bytes(url: str, timeout: float = 8.0, max_bytes: int | None = None) -> bytes:
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept-Language": "ja,en-US;q=0.8,en;q=0.5",
        },
    )
    with urllib.request.urlopen(req, context=SSL_CONTEXT, timeout=timeout) as resp:
        if max_bytes is not None:
            return resp.read(max_bytes)
        return resp.read()


def clean_text(raw: str) -> str:
    if not raw:
        return ""
    s = re.sub(r"<script[\s\S]*?</script>", " ", raw, flags=re.I)
    s = re.sub(r"<style[\s\S]*?</style>", " ", s, flags=re.I)
    s = re.sub(r"<[^>]+>", " ", s)
    s = html.unescape(s)
    s = unicodedata.normalize("NFKC", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def canonicalize_url(url: str) -> str:
    if not url:
        return ""
    p = urlparse(url.strip())
    # Xóa các tham số theo dõi UTM/RSS để khử trùng URL chính xác
    drop_keys = {"source", "utm_source", "utm_medium", "utm_campaign", "utm_content", "ref", "from"}
    qs = [(k, v) for k, v in parse_qsl(p.query, keep_blank_values=False) if k.lower() not in drop_keys]
    return urlunparse((p.scheme, p.netloc, p.path, "", urlencode(qs), ""))


def parse_to_jst(date_str: str, fallback_dt: datetime) -> datetime:
    if not date_str:
        return fallback_dt
    s = date_str.strip()
    # 1. Thử định dạng RFC 2822 (RSS pubDate)
    try:
        dt = email.utils.parsedate_to_datetime(s)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=JST)
        return dt.astimezone(JST)
    except Exception:
        pass
    # 2. Thử định dạng ISO 8601 (RDF dc:date / Atom)
    try:
        iso = s.replace("Z", "+00:00")
        dt = datetime.fromisoformat(iso)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=JST)
        return dt.astimezone(JST)
    except Exception:
        return fallback_dt


def classify_category(title: str, summary: str, raw_tags: str, default_cat: str) -> str:
    if default_cat and default_cat != "auto":
        # Với Yahoo Domestic, tách riêng các bài về chính trị Nhật Bản sang `seiji`
        if default_cat == "shakai":
            text_check = f"{title} {raw_tags}"
            if sum(1 for kw in CATEGORY_KEYWORDS["seiji"] if kw in text_check) >= 1:
                return "seiji"
        return default_cat

    # Ưu tiên thẻ <category> có sẵn trong RSS (ví dụ FNN)
    tag_text = raw_tags or ""
    if "政治" in tag_text:
        return "seiji"
    if "経済" in tag_text or "ビジネス" in tag_text:
        return "keizai"
    if "国際" in tag_text or "海外" in tag_text:
        return "kokusai"
    if "スポーツ" in tag_text:
        return "sports"
    if "エンタメ" in tag_text or "暮らし" in tag_text or "ライフ" in tag_text:
        return "culture"
    if "IT" in tag_text or "科学" in tag_text or "テック" in tag_text:
        return "tech"

    haystack = f"{title} {title} {summary[:140]}"
    best_cat = "shakai"
    best_score = 0
    for cat, kws in CATEGORY_KEYWORDS.items():
        score = sum(1 for kw in kws if kw in haystack)
        if score > best_score:
            best_score = score
            best_cat = cat
    return best_cat


def is_valid_image_url(url: str) -> bool:
    if not url:
        return False
    u = url.strip()
    if not (u.startswith("https://") or u.startswith("http://")):
        return False
    low = u.lower()
    if any(bad in low for bad in BAD_IMAGE_PATTERNS):
        return False
    return True


def upgrade_image_url(url: str) -> str:
    """Chuẩn hóa và nâng cấp URL ảnh thumbnail lên độ phân giải cao."""
    if not url:
        return ""
    u = html.unescape(url.strip())
    # Khắc phục lỗi lặp tên miền trong thẻ og:image của một số trang báo Nhật (VD: https://hosthttps://host/...)
    if u.count("https://") > 1:
        u = "https://" + u.rsplit("https://", 1)[1]
    elif u.count("http://") > 1:
        u = "http://" + u.rsplit("http://", 1)[1]
    if u.startswith("//"):
        u = "https:" + u
    # FNN CDN: 256wm -> 1200w HD
    if "fnn.ismcdn.jp/mwimgs/" in u:
        u = re.sub(r"/\d+wm/", "/1200/", u)
    # TBS CDN: nâng cấp kích thước nếu là thumbnail nhỏ
    if "newsdig.ismcdn.jp/mwimgs/" in u:
        u = re.sub(r"/\d+wm/", "/1200w/", u)
    return u


def extract_first_img_from_html(snippet: str) -> str:
    if not snippet:
        return ""
    m = re.search(r'<img[^>]+src=["\']([^"\']+)["\']', snippet, flags=re.I)
    if m:
        cand = upgrade_image_url(m.group(1))
        if is_valid_image_url(cand):
            return cand
    return ""


def make_article_id(source_id: str, link: str, title: str) -> str:
    seed = f"{canonicalize_url(link)}|{title.strip()}"
    digest = hashlib.sha1(seed.encode("utf-8")).hexdigest()[:10]
    return f"{source_id}-{digest}"


def title_fingerprint(title: str) -> str:
    """Tạo dấu vân tay tiêu đề để lọc bài trùng giữa nhiều báo/nguồn RSS."""
    t = unicodedata.normalize("NFKC", title or "").lower()
    # Bỏ các tiền tố kiểu 【速報】, 【地震】...
    t = re.sub(r"【[^】]{1,16}】", "", t)
    t = re.sub(r"[\s　・、。,.!！?？「」『』()（）\[\]\"'‘’“”:：\-―—/]+", "", t)
    return t[:26]


def fetch_nhk_json_feed(cfg: dict, now_jst: datetime) -> list[dict]:
    items_out = []
    try:
        raw = fetch_bytes(cfg["url"], timeout=8.0)
        payload = json.loads(raw.decode("utf-8", errors="ignore"))
        raw_items = payload.get("channel", {}).get("item", [])[: cfg["limit"]]
        for idx, it in enumerate(raw_items):
            title = clean_text(it.get("title", ""))
            link = (it.get("link") or "").strip()
            if not title or not link:
                continue
            if link.startswith("/"):
                link = "https://www3.nhk.or.jp" + link
            pub_dt = parse_to_jst(it.get("pubDate", ""), now_jst)
            cate_code = str(it.get("cate") or "1")
            cat = NHK_CATE_MAP.get(cate_code, "shakai")
            cat = classify_category(title, "", "", cat if cate_code != "8" else "auto")

            thumb = upgrade_image_url(it.get("imgPath") or "")
            if thumb and thumb.startswith("/"):
                thumb = "https://www3.nhk.or.jp" + thumb
            if not is_valid_image_url(thumb):
                thumb = ""

            items_out.append(
                {
                    "id": make_article_id(cfg["source_id"], link, title),
                    "title": title,
                    "summary": "",
                    "link": canonicalize_url(link),
                    "source": cfg["source"],
                    "source_id": cfg["source_id"],
                    "category": cat,
                    "published_dt": pub_dt,
                    "thumbnail": thumb,
                    "prefer_og_upgrade": True,
                    "is_top_pick": idx < 4 or "速報" in title,
                }
            )
    except Exception as exc:
        print(f"[WARN] Lỗi đọc NHK JSON ({cfg['url']}): {exc}", file=sys.stderr)
    return items_out


def fetch_rss_feed(cfg: dict, now_jst: datetime) -> list[dict]:
    items_out = []
    try:
        raw = fetch_bytes(cfg["url"], timeout=8.0)
        root = ET.fromstring(raw)
        xml_items = root.findall(".//item")
        if not xml_items:
            xml_items = root.findall(".//{http://purl.org/rss/1.0/}item")

        def get_text(node, tag_names: list[str]) -> str:
            for tg in tag_names:
                el = node.find(tg)
                if el is not None and el.text:
                    return el.text.strip()
            return ""

        for idx, node in enumerate(xml_items[: cfg["limit"]]):
            title = clean_text(get_text(node, ["title", "{http://purl.org/rss/1.0/}title"]))
            link = get_text(node, ["link", "{http://purl.org/rss/1.0/}link"])
            if not title or not link:
                continue

            pub_raw = get_text(
                node,
                [
                    "pubDate",
                    "{http://purl.org/dc/elements/1.1/}date",
                    "updated",
                    "{http://www.w3.org/2005/Atom}updated",
                ],
            )
            pub_dt = parse_to_jst(pub_raw, now_jst)

            desc_raw = get_text(
                node,
                [
                    "description",
                    "{http://purl.org/rss/1.0/}description",
                    "{http://purl.org/rss/1.0/modules/content/}encoded",
                ],
            )
            encoded_raw = get_text(node, ["{http://purl.org/rss/1.0/modules/content/}encoded"])
            summary = clean_text(desc_raw)
            if len(summary) < 35 and encoded_raw:
                summary = clean_text(encoded_raw)
            if len(summary) > 220:
                summary = summary[:217].rstrip(" 、。,.　") + "…"
            # Dọn dấu ngoặc mở bị cắt dở ở cuối tóm tắt (VD: "...です。【各")
            summary = re.sub(r"【[^】]*$", "", summary).strip()

            raw_cats = " ".join(
                (c.text or "").strip()
                for c in node.findall("category") + node.findall("{http://purl.org/dc/elements/1.1/}subject")
                if c.text
            )
            cat = classify_category(title, summary, raw_cats, cfg["category"])

            # Tìm ảnh trực tiếp trong XML (enclosure / media / inline img)
            thumb = ""
            enc = node.find("enclosure")
            if enc is not None and enc.attrib.get("url"):
                cand = upgrade_image_url(enc.attrib["url"])
                if is_valid_image_url(cand):
                    thumb = cand
            if not thumb:
                for mtag in (
                    "{http://search.yahoo.com/mrss/}thumbnail",
                    "{http://search.yahoo.com/mrss/}content",
                    "image",
                ):
                    mel = node.find(mtag)
                    if mel is not None:
                        cand = upgrade_image_url(mel.attrib.get("url") or (mel.text or ""))
                        if is_valid_image_url(cand):
                            thumb = cand
                            break
            if not thumb:
                thumb = extract_first_img_from_html(desc_raw) or extract_first_img_from_html(encoded_raw)

            items_out.append(
                {
                    "id": make_article_id(cfg["source_id"], link, title),
                    "title": title,
                    "summary": summary if summary != title else "",
                    "link": canonicalize_url(link),
                    "source": cfg["source"],
                    "source_id": cfg["source_id"],
                    "category": cat,
                    "published_dt": pub_dt,
                    "thumbnail": thumb,
                    "prefer_og_upgrade": not bool(thumb),
                    "is_top_pick": bool(cfg.get("is_top_pick")) and idx < 6,
                }
            )
    except Exception as exc:
        print(f"[WARN] Lỗi đọc RSS ({cfg['source']} - {cfg['url']}): {exc}", file=sys.stderr)
    return items_out


def fetch_og_metadata(url: str) -> tuple[str, str]:
    """Tải nhanh 64KB đầu trang bài báo để trích xuất og:image độ phân giải cao và meta description."""
    try:
        raw = fetch_bytes(url, timeout=4.5, max_bytes=70000)
        page = raw.decode("utf-8", errors="ignore")

        og_img = ""
        for pat in (
            r'<meta[^>]+property=["\']og:image["\'][^>]+content=["\']([^"\']+)["\']',
            r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+property=["\']og:image["\']',
            r'<meta[^>]+name=["\']twitter:image["\'][^>]+content=["\']([^"\']+)["\']',
        ):
            m = re.search(pat, page, flags=re.I)
            if m:
                cand = upgrade_image_url(m.group(1))
                if is_valid_image_url(cand):
                    og_img = cand
                    break

        og_desc = ""
        for pat in (
            r'<meta[^>]+property=["\']og:description["\'][^>]+content=["\']([^"\']+)["\']',
            r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+property=["\']og:description["\']',
            r'<meta[^>]+name=["\']description["\'][^>]+content=["\']([^"\']+)["\']',
            r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+name=["\']description["\']',
        ):
            m = re.search(pat, page, flags=re.I)
            if m:
                cand_d = clean_text(m.group(1))
                if len(cand_d) >= 24:
                    og_desc = cand_d
                    break

        return og_img, og_desc
    except Exception:
        return "", ""


def load_existing_cache() -> dict[str, dict]:
    """Đọc dữ liệu cũ trong public/data/news.json để tái sử dụng ảnh/tóm tắt đã trích xuất và tránh gọi lại mạng dư thừa."""
    if not os.path.exists(OUTPUT_JSON_PATH):
        return {}
    try:
        with open(OUTPUT_JSON_PATH, "r", encoding="utf-8") as f:
            old = json.load(f)
        by_id = {}
        for a in old.get("articles") or []:
            if a.get("id"):
                by_id[a["id"]] = a
        return by_id
    except Exception:
        return {}


def main() -> int:
    now_jst = datetime.now(JST)
    print(f"=== JAPAN NEWS 24H SCRAPER ({now_jst.strftime('%Y-%m-%d %H:%M:%S JST')}) ===", flush=True)

    existing_by_id = load_existing_cache()

    # 1. Thu thập song song toàn bộ nguồn RSS/JSON
    raw_collected: list[dict] = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=10) as pool:
        futures = []
        for cfg in RSS_FEEDS:
            fn = fetch_nhk_json_feed if cfg["type"] == "nhk_json" else fetch_rss_feed
            futures.append(pool.submit(fn, cfg, now_jst))
        for fut in concurrent.futures.as_completed(futures):
            try:
                raw_collected.extend(fut.result())
            except Exception as exc:
                print(f"[WARN] Feed worker lỗi: {exc}", file=sys.stderr)

    print(f" -> Đã thu thập {len(raw_collected)} bản ghi thô từ {len(RSS_FEEDS)} kênh RSS/JSON.", flush=True)

    if not raw_collected and existing_by_id:
        print("[WARN] Không lấy được tin mới nào do lỗi mạng tạm thời — giữ nguyên news.json cũ.", file=sys.stderr)
        return 0

    # 2. Lọc trùng bài theo ID, URL chuẩn hóa và dấu vân tay tiêu đề
    #    Ưu tiên giữ bản ghi có ảnh sẵn hoặc thuộc Top Picks / NHK / TBS / FNN
    raw_collected.sort(
        key=lambda x: (
            1 if x.get("is_top_pick") else 0,
            1 if x.get("thumbnail") else 0,
            x["published_dt"].timestamp(),
        ),
        reverse=True,
    )

    deduped: list[dict] = []
    seen_ids: set[str] = set()
    seen_links: set[str] = set()
    seen_fps: set[str] = set()

    cutoff_dt = now_jst - timedelta(hours=MAX_AGE_HOURS)

    for item in raw_collected:
        aid = item["id"]
        link = item["link"]
        fp = title_fingerprint(item["title"])

        if aid in seen_ids or link in seen_links or (len(fp) >= 12 and fp in seen_fps):
            continue

        # Bỏ qua các bài cũ hơn 4 ngày nếu có feed lưu trữ quá cũ
        if item["published_dt"] < cutoff_dt:
            continue

        # Tái sử dụng thumbnail & summary chất lượng cao từ cache cũ nếu bài đã từng được quét
        cached = existing_by_id.get(aid)
        if cached:
            if cached.get("thumbnail", "").startswith("http") and not item.get("thumbnail"):
                item["thumbnail"] = cached["thumbnail"]
                item["prefer_og_upgrade"] = False
            if cached.get("summary") and len(cached["summary"]) > len(item.get("summary", "")):
                item["summary"] = cached["summary"]

        seen_ids.add(aid)
        seen_links.add(link)
        if len(fp) >= 12:
            seen_fps.add(fp)
        deduped.append(item)

    # Nếu các bài mới tinh ít hơn 65 bài, bổ sung từ bài cũ vẫn còn tươi (< 72h) trong cache
    if len(deduped) < 75 and existing_by_id:
        old_cutoff = now_jst - timedelta(hours=72)
        for old_a in existing_by_id.values():
            if len(deduped) >= MAX_ARTICLES:
                break
            aid = old_a.get("id", "")
            link = canonicalize_url(old_a.get("link", ""))
            fp = title_fingerprint(old_a.get("title", ""))
            if not aid or aid in seen_ids or link in seen_links or (len(fp) >= 12 and fp in seen_fps):
                continue
            pub_dt = parse_to_jst(old_a.get("published_at", ""), old_cutoff - timedelta(hours=1))
            if pub_dt < old_cutoff:
                continue
            seen_ids.add(aid)
            seen_links.add(link)
            if len(fp) >= 12:
                seen_fps.add(fp)
            deduped.append(
                {
                    "id": aid,
                    "title": old_a.get("title", ""),
                    "summary": old_a.get("summary", ""),
                    "link": link,
                    "source": old_a.get("source", ""),
                    "source_id": old_a.get("source_id", "news"),
                    "category": old_a.get("category", "shakai"),
                    "published_dt": pub_dt,
                    "thumbnail": old_a.get("thumbnail", ""),
                    "prefer_og_upgrade": False,
                    "is_top_pick": False,
                }
            )

    # Sắp xếp mới nhất lên đầu và cắt gọn còn MAX_ARTICLES (60–100 bài)
    deduped.sort(key=lambda x: x["published_dt"].timestamp(), reverse=True)
    deduped = deduped[:MAX_ARTICLES]

    # 3. Bổ sung song song ảnh độ phân giải cao (og:image) & tóm tắt cho các bài còn thiếu
    need_enrich = [
        it
        for it in deduped
        if (it.get("prefer_og_upgrade") or not it.get("thumbnail") or len(it.get("summary") or "") < 30)
        and it.get("source_id") != "asahi"  # Asahi thường giới hạn tường lửa khi crawl HTML trang chi tiết
    ]
    print(f" -> Đang trích xuất ảnh HD (og:image) & tóm tắt cho {len(need_enrich)} bài viết...", flush=True)

    def _enrich_worker(item: dict) -> None:
        og_img, og_desc = fetch_og_metadata(item["link"])
        if og_img:
            item["thumbnail"] = og_img
        if og_desc and len(og_desc) > len(item.get("summary") or ""):
            if og_desc != item["title"]:
                item["summary"] = og_desc[:220].rstrip(" 、。,.　") + ("…" if len(og_desc) > 220 else "")

    with concurrent.futures.ThreadPoolExecutor(max_workers=14) as pool:
        list(pool.map(_enrich_worker, need_enrich))

    # 4. Chuẩn hóa schema đầu ra + gắn cờ `is_hot` + fallback ảnh an toàn
    hot_count = 0
    articles_final = []
    source_counts: dict[str, int] = {}
    cat_counts: dict[str, int] = {k: 0 for k in CATEGORIES}

    for idx, it in enumerate(deduped):
        cat = it["category"] if it["category"] in CATEGORIES else "shakai"
        cat_info = CATEGORIES[cat]

        thumb = upgrade_image_url(it.get("thumbnail") or "")
        has_real_image = bool(thumb and thumb.startswith("http"))
        if not has_real_image:
            thumb = cat_info["fallback"]

        summary = re.sub(r"【[^】]*$", "", (it.get("summary") or "").strip()).strip()
        if not summary:
            summary = f"{it['source']}による最新ニュースです。記事の詳細は元記事リンクから全文をご覧いただけます。"

        age_hours = (now_jst - it["published_dt"]).total_seconds() / 3600.0
        is_breaking_title = any(k in it["title"] for k in ("速報", "地震", "緊急", "警報", "発表"))
        is_hot = False
        if hot_count < MAX_HOT_ITEMS:
            if idx < 6 or it.get("is_top_pick") or is_breaking_title or (age_hours <= HOT_WINDOW_HOURS and has_real_image):
                is_hot = True
                hot_count += 1

        pub_iso = it["published_dt"].isoformat(timespec="seconds")
        pub_jst_display = it["published_dt"].strftime("%Y/%m/%d %H:%M JST")

        source_counts[it["source"]] = source_counts.get(it["source"], 0) + 1
        cat_counts[cat] = cat_counts.get(cat, 0) + 1

        articles_final.append(
            {
                "id": it["id"],
                "title": it["title"],
                "summary": summary,
                "link": it["link"],
                "source": it["source"],
                "source_id": it["source_id"],
                "category": cat,
                "category_vi": cat_info["vi"],
                "category_jp": cat_info["jp"],
                "published_at": pub_iso,
                "published_jst": pub_jst_display,
                "thumbnail": thumb,
                "has_real_thumbnail": has_real_image,
                "is_hot": is_hot,
            }
        )

    real_img_total = sum(1 for a in articles_final if a["has_real_thumbnail"])

    output_payload = {
        "site": "Japan News 24h",
        "timezone": "Asia/Tokyo (JST, UTC+9)",
        "last_updated": now_jst.isoformat(timespec="seconds"),
        "last_updated_jst": now_jst.strftime("%Y/%m/%d %H:%M (JST)"),
        "last_updated_hhmm": now_jst.strftime("%H:%M"),
        "total": len(articles_final),
        "hot_count": hot_count,
        "real_thumbnail_count": real_img_total,
        "categories": [
            {
                "id": cid,
                "vi": meta["vi"],
                "jp": meta["jp"],
                "count": cat_counts.get(cid, 0),
            }
            for cid, meta in CATEGORIES.items()
        ],
        "sources": [
            {"name": sname, "count": scount}
            for sname, scount in sorted(source_counts.items(), key=lambda kv: kv[1], reverse=True)
        ],
        "articles": articles_final,
    }

    os.makedirs(os.path.dirname(OUTPUT_JSON_PATH), exist_ok=True)
    with open(OUTPUT_JSON_PATH, "w", encoding="utf-8") as f:
        json.dump(output_payload, f, ensure_ascii=False, indent=2)
        f.write("\n")

    print(
        f"[OK] Đã xuất {len(articles_final)} bài viết ({real_img_total} ảnh thật HD, {hot_count} tin HOT) -> {OUTPUT_JSON_PATH}",
        flush=True,
    )
    print(" -> Thống kê nguồn:", json.dumps(source_counts, ensure_ascii=False), flush=True)
    print(" -> Thống kê chuyên mục:", json.dumps(cat_counts, ensure_ascii=False), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
