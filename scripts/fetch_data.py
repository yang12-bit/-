import json
import os
import re
import hashlib
from datetime import datetime, timedelta
import requests
from bs4 import BeautifulSoup
from deep_translator import GoogleTranslator

DATA_FILE = "data/exhibitions.json"

CATEGORY_KEYWORDS = {
    "輔具": ["assistive", "rehabilitation", "disability", "wheelchair", "prosthetics", "rehacare", "atlife", "h.c.r", "輔具", "復健", "福祉"],
    "長照": ["elderly", "aging", "ageing", "senior", "long-term care", "nursing", "home care", "caretex", "cares expo", "長照", "銀髮", "照顧", "高齡"],
    "遠距醫療": ["telemedicine", "telehealth", "remote patient", "connected health", "virtual care", "hlth", "ata nexus", "遠距醫療", "遠距照護"],
    "智慧醫療": ["smart health", "digital health", "medical", "medtech", "ai health", "hospital", "medica", "himss", "kimes", "智慧醫療", "醫療科技", "生技醫療"]
}

COUNTRY_MAP = {
    "taiwan": ("台灣", "台北"),
    "taipei": ("台灣", "台北"),
    "kaohsiung": ("台灣", "高雄"),
    "japan": ("日本", "東京"),
    "tokyo": ("日本", "東京"),
    "osaka": ("日本", "大阪"),
    "germany": ("德國", "杜塞道夫"),
    "dusseldorf": ("德國", "杜塞道夫"),
    "munich": ("德國", "慕尼黑"),
    "berlin": ("德國", "柏林"),
    "usa": ("美國", "依官網公告"),
    "united states": ("美國", "依官網公告"),
    "las vegas": ("美國", "拉斯維加斯"),
    "orlando": ("美國", "奧蘭多"),
    "chicago": ("美國", "芝加哥"),
    "boston": ("美國", "波士頓"),
    "korea": ("韓國", "首爾"),
    "seoul": ("韓國", "首爾"),
    "singapore": ("新加坡", "新加坡"),
    "uae": ("阿聯酋", "杜拜"),
    "dubai": ("阿聯酋", "杜拜"),
    "uk": ("英國", "倫敦"),
    "london": ("英國", "倫敦"),
    "netherlands": ("荷蘭", "阿姆斯特丹"),
    "amsterdam": ("荷蘭", "阿姆斯特丹"),
    "switzerland": ("瑞士", "日內瓦"),
    "france": ("法國", "巴黎"),
    "paris": ("法國", "巴黎"),
    "thailand": ("泰國", "曼谷"),
    "bangkok": ("泰國", "曼谷"),
    "malaysia": ("馬來西亞", "吉隆坡"),
    "vietnam": ("越南", "胡志明市"),
    "india": ("印度", "新德里"),
    "australia": ("澳洲", "雪梨"),
    "canada": ("加拿大", "多倫多"),
    "spain": ("西班牙", "巴塞隆納"),
    "italy": ("義大利", "米蘭")
}

translator = GoogleTranslator(source="auto", target="zh-TW")


def load_existing():
    if os.path.exists(DATA_FILE):
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return []


def generate_dedup_key(title_orig, year, country):
    clean_title = re.sub(r"[^a-zA-Z0-9\u4e00-\u9fff]", "", title_orig).lower()
    raw = f"{clean_title}_{year}_{country}"
    return hashlib.md5(raw.encode("utf-8")).hexdigest()


def classify_exhibition(text):
    text_lower = text.lower()
    for category, keywords in CATEGORY_KEYWORDS.items():
        if any(kw in text_lower for kw in keywords):
            return category
    return "智慧醫療"


def detect_country_and_city(text):
    text_lower = text.lower()
    for key, (country, city) in COUNTRY_MAP.items():
        if re.search(rf"\b{re.escape(key)}\b", text_lower):
            return country, city
    return "國際跨國", "依官網公告"


def extract_exhibition_date(text, valid_years):
    now = datetime.now()
    year_pattern = "|".join(str(y) for y in valid_years)
    year_match = re.search(rf"\b({year_pattern})\b", text)
    target_year = int(year_match.group(1)) if year_match else now.year

    months = {
        "jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6,
        "jul": 7, "aug": 8, "sep": 9, "oct": 10, "nov": 11, "dec": 12
    }
    target_month = None
    for m_str, m_num in months.items():
        if re.search(rf"\b{m_str}[a-z]*\b", text.lower()):
            target_month = m_num
            break

    if target_month:
        start_dt = datetime(target_year, target_month, 15)
    else:
        if target_year == now.year:
            start_dt = now + timedelta(days=30)
            if start_dt.year > now.year:
                start_dt = datetime(now.year, 12, 20)
        else:
            start_dt = datetime(target_year, 6, 15)

    end_dt = start_dt + timedelta(days=3)
    return start_dt.strftime("%Y-%m-%d"), end_dt.strftime("%Y-%m-%d"), target_year


def translate_to_zh(text):
    if re.search(r"[\u4e00-\u9fff]{3,}", text):
        return text
    try:
        translated = translator.translate(text)
        return f"{translated} ({text})" if translated else text
    except Exception as e:
        print(f"翻譯失敗 ({text}): {e}")
        return text


def fetch_global_exhibitions(valid_years):
    prev_year, curr_year, next_year = valid_years
    year_query = f"{prev_year}+OR+{curr_year}+OR+{next_year}"

    queries = [
        f"assistive+technology+rehabilitation+expo+{year_query}",
        f"elderly+care+aging+long+term+care+exhibition+{year_query}",
        f"telehealth+telemedicine+summit+expo+{year_query}",
        f"smart+healthcare+medtech+medical+expo+{year_query}",
        f"台灣+輔具+長照+遠距醫療+智慧醫療+展覽+{year_query}"
    ]

    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
    scraped = []

    for q in queries:
        url = f"https://news.google.com/rss/search?q={q}&hl=en-US&gl=US&ceid=US:en"
        try:
            resp = requests.get(url, headers=headers, timeout=15)
            soup = BeautifulSoup(resp.content, "xml")
            for item in soup.find_all("item")[:10]:
                raw_title = item.title.text.split(" - ")[0].strip()
                link = item.link.text.strip()

                if not any(w in raw_title.lower() for w in ["expo", "exhibition", "fair", "congress", "summit", "conference", "展", "博覽會"]):
                    continue

                category = classify_exhibition(raw_title)
                country, city = detect_country_and_city(raw_title)
                start_date, end_date, year = extract_exhibition_date(raw_title, valid_years)

                if year not in valid_years:
                    continue

                title_zh = translate_to_zh(raw_title)

                scraped.append({
                    "id": hashlib.md5(f"{raw_title}_{year}".encode("utf-8")).hexdigest()[:12],
                    "title_zh": title_zh,
                    "title_orig": raw_title,
                    "category": category,
                    "country": country,
                    "city": city,
                    "venue": "詳見官方網站公告",
                    "start_date": start_date,
                    "end_date": end_date,
                    "year": year,
                    "url": link
                })
        except Exception as e:
            print(f"抓取來源失敗 ({q}): {e}")

    return scraped


def main():
    current_year = datetime.now().year
    valid_years = [current_year - 1, current_year, current_year + 1]
    print(f"目前自動維護年份範圍：{valid_years}（上一年、今年、明年）")

    existing_data = load_existing()
    seen_keys = set()
    kept_exhibitions = []
    removed_old_years = 0

    for item in existing_data:
        item_year = int(item.get("year") or item.get("start_date", "0000")[:4])
        if item_year not in valid_years:
            removed_old_years += 1
            continue

        key = generate_dedup_key(item.get("title_orig", item["title_zh"]), item_year, item["country"])
        if key not in seen_keys:
            seen_keys.add(key)
            kept_exhibitions.append(item)

    new_items = fetch_global_exhibitions(valid_years)
    added_count = 0
    for item in new_items:
        key = generate_dedup_key(item["title_orig"], item["year"], item["country"])
        if key not in seen_keys:
            seen_keys.add(key)
            kept_exhibitions.append(item)
            added_count += 1

    kept_exhibitions.sort(key=lambda x: x["start_date"])
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(kept_exhibitions, f, ensure_ascii=False, indent=2)

    print(f"同步完成！淘汰超齡年份 {removed_old_years} 筆，新增 {added_count} 筆，目前共 {len(kept_exhibitions)} 筆。")


if __name__ == "__main__":
    main()
