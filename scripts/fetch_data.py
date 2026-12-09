import json
import os
import re
import hashlib
from datetime import datetime
import requests
from bs4 import BeautifulSoup
from deep_translator import GoogleTranslator

DATA_FILE = "data/exhibitions.json"

# 關鍵字對應四大分類
CATEGORY_KEYWORDS = {
    "輔具": ["assistive", "rehabilitation", "disability", "wheelchair", "prosthetics", "輔具", "復健", "福祉"],
    "長照": ["elderly", "aging", "senior", "long-term care", "nursing", "home care", "長照", "銀髮", "照顧"],
    "遠距醫療": ["telemedicine", "telehealth", "remote patient", "connected health", "遠距醫療", "遠距照護"],
    "智慧醫療": ["smart health", "digital health", "medical", "medtech", "ai health", "hospital", "智慧醫療", "醫療科技", "生技醫療"]
}

translator = GoogleTranslator(source="auto", target="zh-TW")

def load_existing():
    if os.path.exists(DATA_FILE):
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return []

def generate_dedup_key(title_orig, start_date, country):
    """建立去重指紋：去除標點與空白後轉小寫，結合年份與國家"""
    clean_title = re.sub(r"[^a-zA-Z0-9\u4e00-\u9fff]", "", title_orig).lower()
    year = start_date[:4] if start_date else ""
    raw = f"{clean_title}_{year}_{country}"
    return hashlib.md5(raw.encode("utf-8")).hexdigest()

def classify_exhibition(text):
    text_lower = text.lower()
    for category, keywords in CATEGORY_KEYWORDS.items():
        if any(kw in text_lower for kw in keywords):
            return category
    return "智慧醫療"

def translate_to_zh(text):
    # 若已包含大量中文字元則不重複翻譯
    if re.search(r"[\u4e00-\u9fff]{3,}", text):
        return text
    try:
        translated = translator.translate(text)
        return f"{translated} ({text})" if translated else text
    except Exception as e:
        print(f"翻譯失敗 ({text}): {e}")
        return text

def fetch_international_expos():
    """
    從公開展會聚合來源抓取醫療/長照/輔具展會資訊。
    可依需求擴充更多 RSS 或官方展會列表網址。
    """
    scraped = []
    # 範例：透過 Google News / 公開展會 RSS 檢索最新國際醫療輔具展公告
    rss_queries = [
        "medical+expo+exhibition+2026+2027",
        "assistive+technology+rehabilitation+exhibition",
        "telehealth+smart+healthcare+expo"
    ]
    headers = {"User-Agent": "Mozilla/5.0"}

    for q in rss_queries:
        url = f"https://news.google.com/rss/search?q={q}&hl=en-US&gl=US&ceid=US:en"
        try:
            resp = requests.get(url, headers=headers, timeout=15)
            soup = BeautifulSoup(resp.content, "xml")
            for item in soup.find_all("item")[:5]:
                title = item.title.text.split(" - ")[0].strip()
                link = item.link.text.strip()
                pub_date = item.pubDate.text if item.pubDate else ""
                
                # 僅保留明確包含展覽字眼的項目
                if not any(w in title.lower() for w in ["expo", "exhibition", "fair", "congress", "summit"]):
                    continue

                category = classify_exhibition(title)
                title_zh = translate_to_zh(title)

                scraped.append({
                    "id": hashlib.md5(link.encode()).hexdigest()[:10],
                    "title_zh": title_zh,
                    "title_orig": title,
                    "category": category,
                    "country": "國際",
                    "city": "依官網公告",
                    "venue": "詳見官方網站",
                    "start_date": datetime.now().strftime("%Y-%m-%d"),
                    "end_date": datetime.now().strftime("%Y-%m-%d"),
                    "year": datetime.now().year,
                    "url": link
                })
        except Exception as e:
            print(f"抓取來源失敗 ({q}): {e}")

    return scraped

def main():
    existing_data = load_existing()
    seen_keys = set()
    merged = []

    # 1. 先載入既有資料並建立去重索引
    for item in existing_data:
        key = generate_dedup_key(item.get("title_orig", item["title_zh"]), item["start_date"], item["country"])
        if key not in seen_keys:
            seen_keys.add(key)
            merged.append(item)

    # 2. 抓取新資料並過濾重複項
    new_items = fetch_international_expos()
    added_count = 0
    for item in new_items:
        key = generate_dedup_key(item["title_orig"], item["start_date"], item["country"])
        if key not in seen_keys:
            seen_keys.add(key)
            merged.append(item)
            added_count += 1

    # 3. 依日期排序並存回 JSON
    merged.sort(key=lambda x: x["start_date"])
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(merged, f, ensure_ascii=False, indent=2)

    print(f"同步完成！新增 {added_count} 筆不重複展覽，總計 {len(merged)} 筆。")

if __name__ == "__main__":
    main()
