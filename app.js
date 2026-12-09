let allExhibitions = [];
let calendarInstance = null;

document.addEventListener("DOMContentLoaded", async () => {
  await loadData();
  populateDropdowns();
  renderAll();
  setupEventListeners();
});

async function loadData() {
  try {
    // 加入時間戳避免瀏覽器快取舊 JSON
    const res = await fetch(`data/exhibitions.json?t=${Date.now()}`);
    allExhibitions = await res.json();
    // 依開始日期由近到遠排序
    allExhibitions.sort((a, b) => new Date(a.start_date) - new Date(b.start_date));

    const lastModified = res.headers.get("Last-Modified");
    document.getElementById("last-updated").textContent = lastModified
      ? new Date(lastModified).toLocaleDateString("zh-TW")
      : new Date().toLocaleDateString("zh-TW");
  } catch (err) {
    console.error("讀取展覽資料失敗:", err);
  }
}

function populateDropdowns() {
  const countrySelect = document.getElementById("country-filter");
  const yearSelect = document.getElementById("year-filter");

  const countries = [...new Set(allExhibitions.map(e => e.country))].sort();
  const years = [...new Set(allExhibitions.map(e => e.year))].sort((a, b) => a - b);

  countries.forEach(c => {
    const opt = document.createElement("option");
    opt.value = c;
    opt.textContent = c;
    countrySelect.appendChild(opt);
  });

  years.forEach(y => {
    const opt = document.createElement("option");
    opt.value = y;
    opt.textContent = `${y} 年`;
    yearSelect.appendChild(opt);
  });
}

function getFilteredData() {
  const keyword = document.getElementById("search-input").value.trim().toLowerCase();
  const category = document.getElementById("category-filter").value;
  const country = document.getElementById("country-filter").value;
  const year = document.getElementById("year-filter").value;

  return allExhibitions.filter(item => {
    const matchCat = category === "ALL" || item.category === category;
    const matchCountry = country === "ALL" || item.country === country;
    const matchYear = year === "ALL" || String(item.year) === year;
    const matchKeyword =
      !keyword ||
      item.title_zh.toLowerCase().includes(keyword) ||
      (item.title_orig && item.title_orig.toLowerCase().includes(keyword)) ||
      item.city.toLowerCase().includes(keyword) ||
      item.venue.toLowerCase().includes(keyword) ||
      item.country.toLowerCase().includes(keyword);

    return matchCat && matchCountry && matchYear && matchKeyword;
  });
}

function renderAll() {
  const filtered = getFilteredData();
  document.getElementById("count-num").textContent = filtered.length;
  renderCards(filtered);
  renderCalendar(filtered);
}

function renderCards(data) {
  const container = document.getElementById("list-view");
  container.innerHTML = "";

  if (data.length === 0) {
    container.innerHTML = `<p style="color:#94a3b8; grid-column: 1/-1; text-align:center; padding:40px;">找不到符合篩選條件的展覽。</p>`;
    return;
  }

  data.forEach(item => {
    const card = document.createElement("article");
    card.className = "expo-card";
    card.innerHTML = `
      <div>
        <div class="card-top">
          <span class="cat-tag">${item.category}</span>
          <span class="country-tag">📍 ${item.country}・${item.city}</span>
        </div>
        <h2 class="expo-title">${item.title_zh}</h2>
        <div class="expo-orig">${item.title_orig !== item.title_zh ? item.title_orig : ""}</div>
        <ul class="expo-meta">
          <li><span>日期：</span>${item.start_date} ~ ${item.end_date}</li>
          <li><span>場館：</span>${item.venue}</li>
        </ul>
      </div>
      <a href="${item.url}" target="_blank" rel="noopener noreferrer" class="official-btn">前往官方網站 ↗</a>
    `;
    container.appendChild(card);
  });
}

function renderCalendar(data) {
  const calendarEl = document.getElementById("calendar");
  const events = data.map(item => {
    // FullCalendar 的 end 日期為排他性，加一天以完整顯示結束日
    const endObj = new Date(item.end_date);
    endObj.setDate(endObj.getDate() + 1);
    const inclusiveEnd = endObj.toISOString().split("T")[0];

    return {
      title: `[${item.category}] ${item.title_zh} (${item.country})`,
      start: item.start_date,
      end: inclusiveEnd,
      url: item.url
    };
  });

  if (calendarInstance) {
    calendarInstance.destroy();
  }

  calendarInstance = new FullCalendar.Calendar(calendarEl, {
    initialView: "dayGridMonth",
    locale: "zh-tw",
    height: "auto",
    headerToolbar: {
      left: "prev,next today",
      center: "title",
      right: "dayGridMonth,listYear"
    },
    buttonText: {
      today: "今天",
      month: "月曆",
      listYear: "年度總覽"
    },
    events: events,
    eventClick: function (info) {
      info.jsEvent.preventDefault();
      if (info.event.url) {
        window.open(info.event.url, "_blank");
      }
    }
  });

  calendarInstance.render();
}

function setupEventListeners() {
  ["search-input", "category-filter", "country-filter", "year-filter"].forEach(id => {
    document.getElementById(id).addEventListener("input", renderAll);
    document.getElementById(id).addEventListener("change", renderAll);
  });

  const btnList = document.getElementById("btn-list-view");
  const btnCal = document.getElementById("btn-calendar-view");
  const listView = document.getElementById("list-view");
  const calView = document.getElementById("calendar-view");

  btnList.addEventListener("click", () => {
    btnList.classList.add("active");
    btnCal.classList.remove("active");
    listView.classList.remove("hidden");
    calView.classList.add("hidden");
  });

  btnCal.addEventListener("click", () => {
    btnCal.classList.add("active");
    btnList.classList.remove("active");
    calView.classList.remove("hidden");
    listView.classList.add("hidden");
    if (calendarInstance) calendarInstance.updateSize();
  });
}
