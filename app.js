let allExhibitions = [];
let calendarInstance = null;

const CATEGORY_STYLES = {
  "輔具": { bannerClass: "banner-assistive", icon: "🦽" },
  "長照": { bannerClass: "banner-longterm", icon: "🏡" },
  "遠距醫療": { bannerClass: "banner-telehealth", icon: "📡" },
  "智慧醫療": { bannerClass: "banner-smart", icon: "🧬" }
};

document.addEventListener("DOMContentLoaded", async () => {
  await loadData();
  populateDropdowns();
  renderAll();
  setupEventListeners();
});

async function loadData() {
  try {
    const res = await fetch(`data/exhibitions.json?t=${Date.now()}`);
    const rawData = await res.json();

    const currentYear = new Date().getFullYear();
    const validYears = [currentYear - 1, currentYear, currentYear + 1];

    allExhibitions = rawData.filter(item => {
      const itemYear = Number(item.year) || new Date(item.start_date).getFullYear();
      return validYears.includes(itemYear);
    });

    allExhibitions.sort((a, b) => new Date(a.start_date) - new Date(b.start_date));

    const lastModified = res.headers.get("Last-Modified");
    document.getElementById("last-updated").textContent = lastModified
      ? new Date(lastModified).toLocaleString("zh-TW", { hour12: false })
      : new Date().toLocaleDateString("zh-TW");
  } catch (err) {
    console.error("讀取展覽資料失敗:", err);
  }
}

function populateDropdowns() {
  const countrySelect = document.getElementById("country-filter");
  const yearSelect = document.getElementById("year-filter");
  const calJumpYear = document.getElementById("cal-jump-year");
  const calJumpMonth = document.getElementById("cal-jump-month");

  const countries = [...new Set(allExhibitions.map(e => e.country).filter(Boolean))].sort((a, b) =>
    a.localeCompare(b, "zh-Hant")
  );

  countries.forEach(c => {
    const opt = document.createElement("option");
    opt.value = c;
    opt.textContent = c;
    countrySelect.appendChild(opt);
  });

  const now = new Date();
  const currentYear = now.getFullYear();
  const currentMonthStr = String(now.getMonth() + 1).padStart(2, "0");

  const yearOptions = [
    { year: currentYear - 1, label: `${currentYear - 1} 年（去年）` },
    { year: currentYear, label: `${currentYear} 年（今年）` },
    { year: currentYear + 1, label: `${currentYear + 1} 年（明年）` }
  ];

  yearOptions.forEach(yObj => {
    const opt = document.createElement("option");
    opt.value = yObj.year;
    opt.textContent = yObj.label;
    yearSelect.appendChild(opt);

    const calOpt = document.createElement("option");
    calOpt.value = yObj.year;
    calOpt.textContent = `${yObj.year} 年`;
    if (yObj.year === currentYear) calOpt.selected = true;
    calJumpYear.appendChild(calOpt);
  });

  calJumpMonth.value = currentMonthStr;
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
      (item.city && item.city.toLowerCase().includes(keyword)) ||
      (item.venue && item.venue.toLowerCase().includes(keyword)) ||
      (item.country && item.country.toLowerCase().includes(keyword));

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
    container.innerHTML = `<p style="color:#64748b; grid-column: 1/-1; text-align:center; padding:48px; background:#fff; border-radius:16px;">找不到符合目前篩選條件的展覽，請嘗試調整關鍵字或清除篩選。</p>`;
    return;
  }

  const currentYear = new Date().getFullYear();

  data.forEach(item => {
    const styleInfo = CATEGORY_STYLES[item.category] || CATEGORY_STYLES["智慧醫療"];
    let yearTagText = `${item.year}`;
    if (Number(item.year) === currentYear - 1) yearTagText = `${item.year} 歷年回顧`;
    if (Number(item.year) === currentYear) yearTagText = `${item.year} 當年度`;
    if (Number(item.year) === currentYear + 1) yearTagText = `${item.year} 預告`;

    const card = document.createElement("article");
    card.className = "expo-card";
    card.innerHTML = `
      <div class="card-banner ${styleInfo.bannerClass}">
        <span class="cat-tag">${item.category}</span>
        <span class="banner-icon">${styleInfo.icon}</span>
      </div>
      <div class="card-body">
        <div>
          <div class="country-row">
            <span class="country-tag">📍 ${item.country}・${item.city}</span>
            <span class="year-badge">${yearTagText}</span>
          </div>
          <h2 class="expo-title">${item.title_zh}</h2>
          <div class="expo-orig">${item.title_orig && item.title_orig !== item.title_zh ? item.title_orig : ""}</div>
          <ul class="expo-meta">
            <li><span>📅 展期：</span>${item.start_date} ～ ${item.end_date}</li>
            <li><span>🏛️ 場館：</span>${item.venue}</li>
          </ul>
        </div>
        <a href="${item.url}" target="_blank" rel="noopener noreferrer" class="official-btn">前往官方網站 ↗</a>
      </div>
    `;
    container.appendChild(card);
  });
}

function renderCalendar(data) {
  const calendarEl = document.getElementById("calendar");
  const events = data.map(item => {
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

  const jumpYear = document.getElementById("cal-jump-year").value;
  const jumpMonth = document.getElementById("cal-jump-month").value;
  const initialDateStr = jumpYear && jumpMonth ? `${jumpYear}-${jumpMonth}-01` : undefined;

  if (calendarInstance) {
    calendarInstance.destroy();
  }

  calendarInstance = new FullCalendar.Calendar(calendarEl, {
    initialView: "dayGridMonth",
    initialDate: initialDateStr,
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
    datesSet: function (info) {
      const midDate = new Date((info.start.getTime() + info.end.getTime()) / 2);
      const yStr = String(midDate.getFullYear());
      const mStr = String(midDate.getMonth() + 1).padStart(2, "0");
      const yearBox = document.getElementById("cal-jump-year");
      const monthBox = document.getElementById("cal-jump-month");
      if ([...yearBox.options].some(o => o.value === yStr)) {
        yearBox.value = yStr;
      }
      monthBox.value = mStr;
    },
    eventClick: function (info) {
      info.jsEvent.preventDefault();
      if (info.event.url) {
        window.open(info.event.url, "_blank");
      }
    }
  });

  calendarInstance.render();
}

function jumpCalendarToSelected() {
  if (!calendarInstance) return;
  const y = document.getElementById("cal-jump-year").value;
  const m = document.getElementById("cal-jump-month").value;
  calendarInstance.gotoDate(`${y}-${m}-01`);
}

function setupEventListeners() {
  ["search-input", "category-filter", "country-filter", "year-filter"].forEach(id => {
    document.getElementById(id).addEventListener("input", renderAll);
    document.getElementById(id).addEventListener("change", renderAll);
  });

  document.getElementById("cal-jump-year").addEventListener("change", jumpCalendarToSelected);
  document.getElementById("cal-jump-month").addEventListener("change", jumpCalendarToSelected);

  document.getElementById("cal-jump-today").addEventListener("click", () => {
    const now = new Date();
    document.getElementById("cal-jump-year").value = String(now.getFullYear());
    document.getElementById("cal-jump-month").value = String(now.getMonth() + 1).padStart(2, "0");
    if (calendarInstance) calendarInstance.today();
  });

  document.querySelectorAll(".pill").forEach(pill => {
    pill.addEventListener("click", () => {
      document.getElementById("category-filter").value = pill.dataset.cat;
      renderAll();
    });
  });

  document.getElementById("reset-btn").addEventListener("click", () => {
    document.getElementById("search-input").value = "";
    document.getElementById("category-filter").value = "ALL";
    document.getElementById("country-filter").value = "ALL";
    document.getElementById("year-filter").value = "ALL";
    renderAll();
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
