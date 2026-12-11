import json
import os
import re
import hashlib
from datetime import datetime, timedelta
import requests
from bs4 import BeautifulSoup
from deep_translator import GoogleTranslator

DATA_FILE = "data/exhibitions.json"

# 四大分類關鍵字庫
CATEGORY_KEYWORDS = {
    "輔具": ["assistive", "rehabilitation", "disability", "wheelchair", "prosthetics", "rehacare", "輔具", "復健", "福祉"],
    "長照": ["elderly", "aging", "ageing", "senior", "long-term care", "nursing", "home care", "caretex", "長照", "銀髮", "照顧", "高齡"],
    "遠距醫療": ["telemedicine", "telehealth", "remote patient", "connected health", "virtual care", "遠距醫療", "遠距照護"],
    "智慧醫療": ["smart health", "digital health", "medical", "medtech", "ai health", "hospital", "medica", "himss", "智慧醫療", "醫療科技", "生技醫療"]
}

# 全球主要參展國家自動辨識對照表（支援自動新增任何國家）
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


def extract_future_date(text, current_year):
    """從標題或摘要中萃取未來年份與月份，避免寫入過期日期"""
    year_match = re.search(r"\b(202[6-9]|2030)\b", text)
    target_year = int(year_match.group(1)) if year_match else current_year

    months = {
        "jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6,
        "jul": 7, "aug": 8, "sep": 9, "oct": 10, "nov": 11, "dec": 12
    }
    target_month = None
    for m_str, m_num in months.items():
        if re.search(rf"\b{m_str}[a-z]*\b", text.lower()):
            target_month = m_num
            break

    now = datetime.now()
    if target_month:
        if target_year == now.year and target_month < now.month:
            target_year += 1
        start_dt = datetime(target_year, target_month, 15)
    else:
        # 若新聞未標明具體月份，排入未來 60 天內的預告檔期
        start_dt = now + timedelta(days=60)
        if year_match and int(year_match.group(1)) > now.year:
            start_dt = datetime(int(year_match.group(1)), 6, 15)

    end_dt = start_dt + timedelta(days=3)
    return start_dt.strftime("%Y-%m-%d"), end_dt.strftime("%Y-%m-%d"), start_dt.year


def translate_to_zh(text):
    if re.search(r"[\u4e00-\u9fff]{3,}", text):
        return text
    try:
        translated = translator.translate(text)
        return f"{translated} ({text})" if translated else text
    except Exception as e:
        print(f"翻譯失敗 ({text}): {e}")
        return text


def fetch_global_exhibitions():
    """針對四大領域與國內外年度展會自動檢索最新未過期公告"""
    now = datetime.now()
    next_year = now.year + 1

    queries = [
        f"assistive+technology+rehabilitation+expo+{now.year}+OR+{next_year}",
        f"elderly+care+aging+long+term+care+exhibition+{now.year}+OR+{next_year}",
        f"telehealth+telemedicine+summit+expo+{now.year}+OR+{next_year}",
        f"smart+healthcare+medtech+medical+expo+{now.year}+OR+{next_year}",
        f"台灣+輔具+長照+智慧醫療+展覽+{now.year}+OR+{next_year}"
    ]

    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
    scraped = []

    for q in queries:
        # 抓取近 30 天內發布的最新展會公告 (when:30d)
        url = f"https://news.google.com/rss/search?q={q}+when:30d&hl=en-US&gl=US&ceid=US:en"
        try:
            resp = requests.get(url, headers=headers, timeout=15)
            soup = BeautifulSoup(resp.content, "xml")
            for item in soup.find_all("item")[:8]:
                raw_title = item.title.text.split(" - ")[0].strip()
                link = item.link.text.strip()

                # 過濾掉非展覽類的新聞雜訊
                if not any(w in raw_title.lower() for w in ["expo", "exhibition", "fair", "congress", "summit", "conference", "展", "博覽會"]):
                    continue

                category = classify_exhibition(raw_title)
                country, city = detect_country_and_city(raw_title)
                start_date, end_date, year = extract_future_date(raw_title, now.year)
                title_zh = translate_to_zh(raw_title)

                scraped.append({
                    "id": hashlib.md5(raw_title.encode("utf-8")).hexdigest()[:12],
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
    today_str = datetime.now().strftime("%Y-%m-%d")
    existing_data = load_existing()

    seen_keys = set()
    valid_exhibitions = []
    removed_expired = 0

    # 1. 保留既有資料中「尚未過期」的展覽
    for item in existing_data:
        end_date = item.get("end_date") or item.get("start_date", "")
        if end_date < today_str:
            removed_expired += 1
            continue

        key = generate_dedup_key(item.get("title_orig", item["title_zh"]), item["year"], item["country"])
        if key not in seen_keys:
            seen_keys.add(key)
            valid_exhibitions.append(item)

    # 2. 自動抓取最新國內外展會並去除重複
    new_items = fetch_global_exhibitions()
    added_count = 0
    for item in new_items:
        if item["end_date"] < today_str:
            continue
        key = generate_dedup_key(item["title_orig"], item["year"], item["country"])
        if key not in seen_keys:
            seen_keys.add(key)
            valid_exhibitions.append(item)
            added_count += 1

    # 3. 依開始日期排序並寫回 JSON
    valid_exhibitions.sort(key=lambda x: x["start_date"])
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(valid_exhibitions, f, ensure_ascii=False, indent=2)

    print(f"更新完成！清除 {removed_expired} 筆過期展覽，新增 {added_count} 筆新展覽，目前共 {len(valid_exhibitions)} 筆。")


if __name__ == "__main__":
    main()
