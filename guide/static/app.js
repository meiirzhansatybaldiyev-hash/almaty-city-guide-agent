// Almaty City Guide — web app (PWA). No build step, no framework.
"use strict";

// ---------- texts (RU / KZ / EN) ----------
const T = {
  ru: {
    title: "Гид по Алматы", subtitle: "Один день в городе: погода, часы работы, маршрут и бюджет",
    presets: "Быстрый старт", what: "Что хотите?", date: "Дата", from: "С", to: "До", budget: "Бюджет",
    interests: "Интересы", transport: "Транспорт", here: "Я сейчас здесь",
    fromCentre: "Старт из центра (Панфиловский парк)", fromHere: "Старт от вас",
    locFail: "Не удалось определить место, старт из центра",
    critic: "Второе мнение: агент-критик проверит план, гид его доработает (дольше и ≈ в 2 раза дороже)",
    code: "Код доступа", go: "Составить план", saved: "Сохранённые планы",
    showMap: "Показать карту", hideMap: "Скрыть карту", noBudget: "без лимита",
    scooterOff: "Сейчас не сезон самокатов (обычно апрель–октябрь): агент их не предложит.",
    estimate: "Цены — оценки, проверяйте перед поездкой.",
    thinking: "Агент работает…", checks: "проверки", total: "Итого ≈", totalNote: "оценка, включая дорогу",
    start: "старт", min: "мин", source: "источник", route: "Маршрут", taxi: "Такси", gis: "2GIS",
    replace: "Заменить", replaceAsk: "Чем заменить «{name}»? Например: «кафе с пловом» или «что-то в горах»",
    share: "Поделиться", telegram: "Telegram", copy: "Скопировать ссылку", copied: "Ссылка скопирована",
    save: "Сохранить", savedOk: "Сохранено", newPlan: "Новый план", calls: "Вызовы инструментов",
    turns: "ходов", error: "Ошибка", sunset: "закат", rain: "осадки", avg: "средняя за месяц",
    criticTitle: "Агент-критик", revised: "план исправлен по замечаниям", approved: "одобрено",
    keptFirst: "исправление не прошло проверки, оставлен исходный план", major: "важно", minor: "мелочь",
    shared: "Это план по ссылке. Можно составить свой.",
    steps: {
      get_weather: "Смотрю погоду", search_places: "Ищу места", check_open: "Проверяю часы работы",
      travel: "Считаю дорогу", submit_itinerary: "Проверяю план (9 правил)", fix: "Исправляю ошибки в плане",
      critic: "Агент-критик проверяет план", submit_review: "Критик ставит оценку", revise: "Гид дорабатывает план",
    },
  },
  kk: {
    title: "Алматы гиді", subtitle: "Қаладағы бір күн: ауа райы, жұмыс уақыты, бағыт және бюджет",
    presets: "Жылдам бастау", what: "Не қалайсыз?", date: "Күні", from: "Басы", to: "Соңы", budget: "Бюджет",
    interests: "Қызығушылықтар", transport: "Көлік", here: "Мен осындамын",
    fromCentre: "Орталықтан бастау (Панфилов саябағы)", fromHere: "Сізден бастау",
    locFail: "Орынды анықтау мүмкін болмады, орталықтан бастаймыз",
    critic: "Екінші пікір: сыншы-агент жоспарды тексереді, гид оны жетілдіреді (ұзағырақ, ≈ 2 есе қымбат)",
    code: "Кіру коды", go: "Жоспар құру", saved: "Сақталған жоспарлар",
    showMap: "Картаны көрсету", hideMap: "Картаны жасыру", noBudget: "шектеусіз",
    scooterOff: "Қазір самокат маусымы емес (әдетте сәуір–қазан): агент оларды ұсынбайды.",
    estimate: "Бағалар — болжам, сапар алдында тексеріңіз.",
    thinking: "Агент жұмыс істеп жатыр…", checks: "тексеру", total: "Барлығы ≈", totalNote: "болжам, жолды қоса",
    start: "бастау", min: "мин", source: "дереккөз", route: "Бағыт", taxi: "Такси", gis: "2GIS",
    replace: "Ауыстыру", replaceAsk: "«{name}» орнына не керек? Мысалы: «палау бар кафе» немесе «таудағы бір орын»",
    share: "Бөлісу", telegram: "Telegram", copy: "Сілтемені көшіру", copied: "Сілтеме көшірілді",
    save: "Сақтау", savedOk: "Сақталды", newPlan: "Жаңа жоспар", calls: "Құралдарды шақыру",
    turns: "қадам", error: "Қате", sunset: "күн батуы", rain: "жауын", avg: "айлық орташа",
    criticTitle: "Сыншы-агент", revised: "жоспар ескертулер бойынша түзетілді", approved: "мақұлданды",
    keptFirst: "түзету тексеруден өтпеді, бастапқы жоспар қалды", major: "маңызды", minor: "ұсақ",
    shared: "Бұл сілтеме бойынша жоспар. Өз жоспарыңызды құра аласыз.",
    steps: {
      get_weather: "Ауа райын қараймын", search_places: "Орындарды іздеймін", check_open: "Жұмыс уақытын тексеремін",
      travel: "Жолды есептеймін", submit_itinerary: "Жоспарды тексеремін (9 ереже)", fix: "Жоспардағы қателерді түзетемін",
      critic: "Сыншы-агент жоспарды тексеруде", submit_review: "Сыншы баға қояды", revise: "Гид жоспарды жетілдіруде",
    },
  },
  en: {
    title: "Almaty City Guide", subtitle: "One day in the city: weather, opening hours, route and budget",
    presets: "Quick start", what: "What would you like?", date: "Date", from: "From", to: "To", budget: "Budget",
    interests: "Interests", transport: "Transport", here: "I'm here now",
    fromCentre: "Start in the centre (Panfilov Park)", fromHere: "Start from you",
    locFail: "Could not get your location, starting in the centre",
    critic: "Second opinion: a critic agent reviews the plan and the guide improves it (slower, ≈ 2× the cost)",
    code: "Access code", go: "Plan my day", saved: "Saved plans",
    showMap: "Show map", hideMap: "Hide map", noBudget: "no limit",
    scooterOff: "Not scooter season now (usually April–October): the agent will not suggest them.",
    estimate: "Prices are estimates, check before you go.",
    thinking: "The agent is working…", checks: "checks", total: "Total ≈", totalNote: "estimate incl. travel",
    start: "start", min: "min", source: "source", route: "Route", taxi: "Taxi", gis: "2GIS",
    replace: "Replace", replaceAsk: "Replace “{name}” with what? E.g. “a plov café” or “something in the mountains”",
    share: "Share", telegram: "Telegram", copy: "Copy link", copied: "Link copied",
    save: "Save", savedOk: "Saved", newPlan: "New plan", calls: "Tool calls",
    turns: "turns", error: "Error", sunset: "sunset", rain: "rain", avg: "monthly average",
    criticTitle: "Critic agent", revised: "plan revised after the review", approved: "approved",
    keptFirst: "the revision failed the checks, the first plan was kept", major: "major", minor: "minor",
    shared: "This plan came from a link. You can make your own.",
    steps: {
      get_weather: "Checking the weather", search_places: "Looking for places", check_open: "Checking opening hours",
      travel: "Working out travel", submit_itinerary: "Checking the plan (9 rules)", fix: "Fixing problems in the plan",
      critic: "The critic agent reviews the plan", submit_review: "The critic gives a score", revise: "The guide improves the plan",
    },
  },
};
const INTERESTS = {
  museums: ["музеи", "мұражайлар", "museums"], history: ["история", "тарих", "history"],
  art: ["искусство", "өнер", "art"], nature: ["природа", "табиғат", "nature"], mountains: ["горы", "таулар", "mountains"],
  food: ["еда", "тамақ", "food"], shopping: ["шопинг", "сауда", "shopping"], kids: ["для детей", "балаларға", "for kids"],
  culture: ["культура", "мәдениет", "culture"],
};
const MODES = {
  walk: ["пешком", "жаяу", "walk", "🚶"], bus: ["автобус", "автобус", "bus", "🚌"], metro: ["метро", "метро", "metro", "🚇"],
  scooter: ["самокат", "самокат", "scooter", "🛴"], car: ["своя машина", "өз көлігім", "own car", "🚗"],
  taxi: ["такси", "такси", "taxi", "🚕"],
};
const PRESETS = [
  { key: "museums", ru: "Музеи и плов", kk: "Мұражай және палау", en: "Museums & plov",
    text: { ru: "Хочу спокойный день: пара музеев и хороший обед с казахской кухней.",
            kk: "Тыныш күн өткізгім келеді: бірнеше мұражай және қазақ асханасында түскі ас.",
            en: "A calm day: a couple of museums and a good Kazakh lunch." },
    interests: ["museums", "food"], start: "10:00", end: "18:00", budget: 20000 },
  { key: "mountains", ru: "Горы на весь день", kk: "Таулар, бүкіл күн", en: "Mountains all day",
    text: { ru: "Хочу весь день провести в горах: Медеу, Шымбулак, виды и обед.",
            kk: "Күні бойы тауда болғым келеді: Медеу, Шымбұлақ, көрініс және түскі ас.",
            en: "A full day in the mountains: Medeu, Shymbulak, views and lunch." },
    interests: ["mountains", "nature", "food"], start: "09:00", end: "18:00", budget: 40000 },
  { key: "evening", ru: "Вечер в центре", kk: "Орталықтағы кеш", en: "Evening downtown",
    text: { ru: "Вечер в центре: прогулка, ужин и вид на огни города.",
            kk: "Орталықтағы кеш: серуен, кешкі ас және қала шамдарына көрініс.",
            en: "An evening downtown: a walk, dinner and a view of the city lights." },
    interests: ["culture", "food"], start: "17:00", end: "22:00", budget: 25000 },
  { key: "kids", ru: "С детьми", kk: "Балалармен", en: "With kids",
    text: { ru: "День с детьми 6 и 9 лет: чтобы было интересно и не слишком много ходить.",
            kk: "6 және 9 жастағы балалармен бір күн: қызықты және көп жүрмейтіндей.",
            en: "A day with kids aged 6 and 9: fun, without too much walking." },
    interests: ["kids", "food"], start: "10:00", end: "18:00", budget: 30000 },
];
const DEFAULT_MODES = ["walk", "bus", "metro", "taxi"];
const LI = { ru: 0, kk: 1, en: 2 };
const BACKUP = {
  backupExample: ["Открыть пример для «Плана Б»", "«Б жоспары» мысалын ашу", "Open the Plan B example"],
  backupTitle: ["План Б", "Б жоспары", "Plan B"],
  backupStop: ["Остановка", "Аялдама", "Stop"],
  backupReason: ["Причина", "Себеп", "Reason"],
  closed: ["Место закрылось", "Орын жабық", "The place is closed"],
  rain: ["Нужно место в помещении", "Ғимарат ішіндегі орын керек", "Find somewhere indoors"],
  budget: ["Нужно снизить расходы", "Шығынды азайту керек", "Reduce spending"],
  backupGo: ["Подобрать замену", "Баламасын табу", "Find a replacement"],
  backupThinking: ["Codex подбирает замену…", "Codex балама іздеуде…", "Codex is choosing a replacement…"],
  no_options: ["Подходящей замены в каталоге нет.", "Каталогта лайықты балама жоқ.", "No suitable replacement in the catalogue."],
  backupError: ["Codex не смог выбрать замену.", "Codex балама таңдай алмады.", "Codex could not choose a replacement."],
  codex_auth: ["Проверьте ключ OpenAI или вход в Codex CLI.", "OpenAI кілтін немесе Codex CLI кіруін тексеріңіз.", "Check your OpenAI key or Codex CLI sign-in."],
  codex_missing: ["Установите Codex CLI или настройте ключ OpenAI.", "Codex CLI орнатыңыз немесе OpenAI кілтін баптаңыз.", "Install Codex CLI or configure an OpenAI key."],
  codex_read_only: ["У Codex нет доступа на запись в служебную папку.", "Codex қызметтік қалтаға жаза алмайды.", "Codex cannot write to its runtime directory."],
  codex_rate: ["Проверьте лимит запросов OpenAI.", "OpenAI сұрау шегін тексеріңіз.", "Check your OpenAI quota."],
  codex_timeout: ["Codex не ответил вовремя.", "Codex уақытында жауап бермеді.", "Codex did not respond in time."],
  backupVisit: ["Визит", "Бару", "Visit"],
  backupSavings: ["Экономия", "Үнем", "Savings"],
  backupBefore: ["До замены", "Балама орынға дейін", "To the replacement"],
  backupAfter: ["До следующей остановки", "Келесі аялдамаға дейін", "To the next stop"],
  backupHours: ["Часы по каталогу", "Каталогтағы жұмыс уақыты", "Catalogue hours"],
};

// ---------- state ----------
let lang = localStorage.lang || "ru";
let start = null;            // {lat, lon} from geolocation
let lastRequest = null;      // TripRequest sent last time
let current = null;          // {request, result} on screen
const $ = (s, el = document) => el.querySelector(s);
const t = k => T[lang][k] ?? T.ru[k] ?? BACKUP[k]?.[LI[lang]] ?? k;
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const kzt = n => Math.round(n || 0).toLocaleString("ru-RU") + " ₸";
const f = $("#f");

// ---------- form ----------
function buildChips() {
  const checkedI = [...document.querySelectorAll("#interests input:checked")].map(i => i.value);
  const checkedM = [...document.querySelectorAll("#transport input:checked")].map(i => i.value);
  const ints = checkedI.length || $("#interests").childElementCount ? checkedI : ["museums", "food"];
  const modes = $("#transport").childElementCount ? checkedM : DEFAULT_MODES;
  $("#interests").innerHTML = Object.entries(INTERESTS).map(([k, v]) =>
    `<label class="chip"><input type="checkbox" value="${k}" ${ints.includes(k) ? "checked" : ""}>${v[LI[lang]]}</label>`).join("");
  $("#transport").innerHTML = Object.entries(MODES).map(([k, v]) =>
    `<label class="chip"><input type="checkbox" value="${k}" ${modes.includes(k) ? "checked" : ""}>
      <span class="dot" style="background:var(--m-${k})"></span>${v[3]} ${v[LI[lang]]}</label>`).join("");
  $("#presets").innerHTML = PRESETS.map((p, i) => `<button type="button" class="chip preset" data-i="${i}">${esc(p[lang])}</button>`).join("");
  $("#legend").innerHTML = Object.entries(MODES).map(([k, v]) =>
    `<span><span class="dot" style="background:var(--m-${k})"></span> ${v[LI[lang]]}</span>`).join("");
  scooterHint();
}

function scooterHint() {
  const m = new Date(f.date.value || Date.now()).getMonth() + 1;
  const on = $("#transport input[value=scooter]")?.checked;
  $("#transportHint").textContent = on && (m < 4 || m > 10) ? t("scooterOff") : "";
}

function applyLang() {
  document.documentElement.lang = lang === "kk" ? "kk" : lang;
  $("#lang").value = lang;
  document.querySelectorAll("[data-i18n]").forEach(el => { el.textContent = t(el.dataset.i18n); });
  $("#locHint").textContent = start ? t("fromHere") : t("fromCentre");
  if (!f.text.value || PRESETS.some(p => Object.values(p.text).includes(f.text.value))) {
    f.text.value = (PRESETS.find(p => Object.values(p.text).includes(f.text.value)) || PRESETS[0]).text[lang];
  }
  buildChips();
  budgetOut();
  renderHistory();
  if (current) render(current.result, current.request, current.fromLink, current.backupDefaults);
}

function budgetOut() {
  const v = Number(f.budget_kzt.value);
  $("#budgetOut").textContent = v ? kzt(v) : t("noBudget");
}

function usePreset(p) {
  f.text.value = p.text[lang];
  f.start_time.value = p.start; f.end_time.value = p.end;
  f.budget_kzt.value = p.budget; budgetOut();
  document.querySelectorAll("#interests input").forEach(i => { i.checked = p.interests.includes(i.value); });
}

function readRequest() {
  const budget = Number(f.budget_kzt.value);
  const modes = [...document.querySelectorAll("#transport input:checked")].map(i => i.value);
  return {
    text: f.text.value, date: f.date.value, start_time: f.start_time.value, end_time: f.end_time.value,
    budget_kzt: budget || null,
    interests: [...document.querySelectorAll("#interests input:checked")].map(i => i.value),
    transport: modes.length ? modes : ["walk"], lang,
    start_lat: start?.lat ?? null, start_lon: start?.lon ?? null,
  };
}

// ---------- map ----------
const map = L.map("map", { zoomControl: true }).setView([43.238, 76.945], 12);
// Standard OSM tiles (no key needed); the calm / dark look comes from a CSS filter on the tile pane.
L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
  attribution: '© <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>', maxZoom: 19,
}).addTo(map);
function setTiles() { /* theme switch is pure CSS, see .leaflet-tile-pane in app.css */ }
const layer = L.layerGroup().addTo(map);
let markers = [];
let bounds = null;  // last plan's bounds; re-applied when a hidden map is shown
// no animation: a zoom animation started while the map is hidden never ends and freezes the map
function fit() { map.invalidateSize(false); if (bounds) map.fitBounds(bounds, { padding: [36, 36], maxZoom: 15, animate: false }); }
const css = v => getComputedStyle(document.documentElement).getPropertyValue(v).trim();

function drawMap(it, places) {
  layer.clearLayers(); markers = [];
  const pts = [];
  if (start) {
    L.marker([start.lat, start.lon], { icon: L.divIcon({ className: "", html: '<div class="start-marker"></div>', iconSize: [16, 16] }) })
      .bindTooltip(t("fromHere")).addTo(layer);
  }
  let prev = start ? [start.lat, start.lon] : null;
  it.stops.forEach((s, i) => {
    const p = places?.[i];
    if (!p) { markers.push(null); return; }
    const ll = [p.lat, p.lon];
    const m = L.marker(ll, { icon: L.divIcon({ className: "", html: `<div class="num-marker">${i + 1}</div>`, iconSize: [28, 28], iconAnchor: [14, 14] }) })
      .bindTooltip(`${i + 1}. ${s.name}`).addTo(layer);
    m.on("click", () => highlight(i, true));
    markers.push(m);
    if (prev) {
      const mode = s.travel_mode === "start" ? "walk" : s.travel_mode;
      L.polyline([prev, ll], { color: css(`--m-${mode}`) || "#3f7d6e", weight: 4, opacity: .85,
                               dashArray: mode === "walk" ? "4 8" : null }).addTo(layer);
    }
    prev = ll; pts.push(ll);
  });
  if (start) pts.push([start.lat, start.lon]);
  bounds = pts.length ? pts : null;
  fit();
}

function highlight(i, scroll) {
  document.querySelectorAll(".stop").forEach((el, k) => el.classList.toggle("hot", k === i));
  markers.forEach((m, k) => m?.getElement()?.firstChild?.classList.toggle("hot", k === i));
  const m = markers[i];
  if (m) map.panTo(m.getLatLng());
  if (scroll) document.querySelector(`.stop[data-i="${i}"]`)?.scrollIntoView({ behavior: "smooth", block: "center" });
}

// ---------- links for a stop ----------
function links(s, p) {
  if (!p) return "";
  const ll = `${p.lat},${p.lon}`;
  const rtt = { walk: "pd", scooter: "pd", bus: "mt", metro: "mt", car: "auto", taxi: "taxi", start: "auto" }[s.travel_mode] || "auto";
  return `
    <a href="https://2gis.kz/almaty/search/${encodeURIComponent(s.name)}?m=${p.lon}%2C${p.lat}%2F17" target="_blank" rel="noopener">🗺 ${t("gis")}</a>
    <a href="https://yandex.kz/maps/?rtext=~${ll}&rtt=${rtt}" target="_blank" rel="noopener">🧭 ${t("route")}</a>
    <a href="https://yandex.kz/maps/?rtext=~${ll}&rtt=taxi" target="_blank" rel="noopener">🚕 ${t("taxi")}</a>`;
}

// ---------- rendering ----------
function weatherChips(w) {
  if (!w) return "";
  const out = [];
  if (w.kind === "forecast") out.push(`🌡 ${Math.round(w.min_temp_c)}…${Math.round(w.max_temp_c)}°`);
  else if (w.max_temp_c != null) out.push(`🌡 ≈${w.max_temp_c}° (${t("avg")})`);
  if (w.rain_probability_max != null) out.push(`☂ ${t("rain")} ${w.rain_probability_max}%`);
  if (w.sunset) out.push(`🌇 ${t("sunset")} ${w.sunset}`);
  return `<div class="weather">${out.map(x => `<span>${esc(x)}</span>`).join("")}</div>`;
}

function reviewHtml(data) {
  const rv = data.review;
  if (!rv) return "";
  const verdict = data.revised ? t("revised") : rv.verdict === "approve" ? t("approved") : t("keptFirst");
  const issues = (rv.issues || []).map(i =>
    `<li><b>${i.severity === "major" ? t("major") : t("minor")}</b>: ${esc(i.problem)} → ${esc(i.suggestion)}</li>`).join("");
  return `<div class="review"><h3>${t("criticTitle")}: ${esc(rv.score)}/10 · ${verdict}</h3>
    <p style="margin:0">${esc(rv.summary)}</p>${issues ? "<ul>" + issues + "</ul>" : ""}</div>`;
}

function render(data, request, fromLink = false, backupDefaults = null) {
  current = { result: data, request, fromLink, backupDefaults };
  const it = data.itinerary, rep = data.report || {};
  const el = $("#result");
  el.classList.remove("hidden");
  $("#mapToggle").classList.remove("hidden");
  const stops = it.stops.map((s, i) => {
    const p = data.places?.[i];
    const mode = MODES[s.travel_mode];
    const leg = i === 0 || !mode ? "" :
      `<div class="leg"><span class="dot" style="background:var(--m-${s.travel_mode})"></span>
        ${mode[3]} ${mode[LI[lang]]} · ${s.travel_min} ${t("min")}${s.travel_cost_kzt ? " · ≈" + kzt(s.travel_cost_kzt) : ""}</div>`;
    return `${leg}
      <div class="stop" data-i="${i}">
        <div class="n">${i + 1}</div>
        <div>
          <div class="t">${esc(s.arrive)}–${esc(s.leave)}${s.est_cost_kzt ? " · ≈" + kzt(s.est_cost_kzt) : ""}</div>
          <h3>${esc(s.name)}</h3>
          <p>${esc(s.why)}</p>
          <div class="actions">
            ${links(s, p)}
            ${request ? `<button type="button" data-replace="${i}">🔄 ${t("replace")}</button>` : ""}
            ${s.source_url ? `<a href="${esc(s.source_url)}" target="_blank" rel="noopener">${t("source")}</a>` : ""}
          </div>
        </div>
      </div>`;
  }).join("");
  const msgs = (rep.errors || []).map(m => `<p class="msg err">✗ ${esc(m)}</p>`).join("") +
               (rep.warnings || []).map(m => `<p class="msg wrn">! ${esc(m)}</p>`).join("");
  el.innerHTML = `
    ${fromLink ? `<p class="hint">${t("shared")}</p>` : ""}
    <div class="plan-head"><h2>${esc(it.title)}</h2>
      ${rep.score != null ? `<span class="score">${t("checks")}: ${Math.round(rep.score * 100)}%</span>` : ""}</div>
    ${weatherChips(data.weather)}
    <p class="summary">${esc(it.summary)}</p>
    ${it.weather_note ? `<p class="hint">${esc(it.weather_note)}</p>` : ""}
    <div class="stops">${stops}</div>
    <p class="total"><b>${t("total")} ${kzt(rep.computed_cost_kzt ?? it.total_cost_kzt)}</b>
      <span class="hint"> · ${t("totalNote")}. ${t("estimate")}</span></p>
    ${msgs}
    ${reviewHtml(data)}
    ${it.tips?.length ? `<ul class="tips">${it.tips.map(x => `<li>${esc(x)}</li>`).join("")}</ul>` : ""}
    <div class="share">
      <button type="button" class="btn" id="shareBtn">↗ ${t("share")}</button>
      <button type="button" class="btn ghost" id="tgBtn">✈ ${t("telegram")}</button>
      <button type="button" class="btn ghost" id="saveBtn">☆ ${t("save")}</button>
    </div>
    ${data.trace ? `<details><summary>${t("calls")} (${data.trace.length}) · ${t("turns")}: ${data.turns}</summary>
      <pre>${esc(data.trace.map(x => `${x.is_error ? "✗" : "→"} ${x.tool}(${JSON.stringify(x.input)})`).join("\n"))}</pre></details>` : ""}`;
  el.querySelectorAll(".stop").forEach(s => s.addEventListener("click", e => {
    if (e.target.closest("a,button")) return;
    highlight(Number(s.dataset.i), false);
  }));
  el.querySelectorAll("[data-replace]").forEach(b => b.addEventListener("click", () => replaceStop(Number(b.dataset.replace))));
  $("#shareBtn").onclick = () => share(false);
  $("#tgBtn").onclick = () => share(true);
  $("#saveBtn").onclick = e => { savePlan(); e.target.textContent = "★ " + t("savedOk"); };
  if (request && it.stops.length) addBackup(el, it, request, backupDefaults);
  drawMap(it, data.places);
}

function addBackup(el, itinerary, request, defaults) {
  el.insertAdjacentHTML("beforeend", `
    <form class="review backup" aria-labelledby="backup-title">
      <h3 id="backup-title">${t("backupTitle")}</h3>
      <div class="row">
        <label>${t("backupStop")}
          <select name="stop_index">${itinerary.stops.map((stop, i) =>
            `<option value="${i + 1}">${esc(stop.arrive)} · ${esc(stop.name)}</option>`).join("")}
          </select>
        </label>
        <label>${t("backupReason")}
          <select name="reason">${["closed", "rain", "budget"].map(reason =>
            `<option value="${reason}">${BACKUP[reason][LI[lang]]}</option>`).join("")}
          </select>
        </label>
      </div>
      <button class="btn" type="submit">${t("backupGo")}</button>
      <p class="hint" role="status"></p>
      <div aria-live="polite"></div>
    </form>`);
  const form = $(".backup", el);
  const { stop_index: stop, reason } = form.elements;
  const button = $("button", form), status = $("[role=status]", form), output = $("[aria-live]", form);
  stop.value = defaults?.stop_index ?? 1;
  reason.value = defaults?.reason ?? "closed";
  form.addEventListener("change", () => { status.textContent = ""; output.replaceChildren(); });
  form.addEventListener("submit", async e => {
    e.preventDefault();
    button.disabled = stop.disabled = reason.disabled = true;
    status.textContent = t("backupThinking");
    output.replaceChildren();
    try {
      const body = { request: { ...request, lang }, itinerary, stop_index: Number(stop.value), reason: reason.value };
      const response = await fetch("/api/backup", {
        method: "POST", headers: requestHeaders(), body: JSON.stringify(body),
      });
      const data = await response.json();
      if (!response.ok) throw new Error(typeof data.detail === "string" ? data.detail : response.statusText);
      if (data.status === "found") {
        output.innerHTML = backupHtml(data.replacement);
        status.textContent = "";
      } else {
        const key = data.status === "no_options" ? data.status : data.error;
        status.textContent = Object.hasOwn(BACKUP, key) ? t(key) : t("backupError");
      }
    } catch (error) {
      status.textContent = `${t("error")}: ${error.message}`;
    } finally { button.disabled = stop.disabled = reason.disabled = false; }
  });
}

function backupHtml(option) {
  const transfer = (label, leg) => leg
    ? `<p class="hint">${t(label)} · ${esc(MODES[leg.mode]?.[LI[lang]] ?? leg.mode)}
        ${esc(leg.minutes)} ${t("min")}${leg.est_cost_kzt ? " · ≈" + kzt(leg.est_cost_kzt) : ""}</p>`
    : "";
  const savings = option.est_savings_kzt > 0 ? ` · ${t("backupSavings")} ≈${kzt(option.est_savings_kzt)}` : "";
  return `<h3>${esc(option.arrive)}–${esc(option.leave)} · ${esc(option.name)}</h3>
    <p>${esc(option.why)}</p>
    <p>${t("backupVisit")} ≈${kzt(option.est_cost_kzt)} · ${t("total")} ${kzt(option.est_total_kzt)}${savings}</p>
    ${transfer("backupBefore", option.inbound)}
    ${transfer("backupAfter", option.outbound)}
    <p class="hint">${t("backupHours")} · ${esc(option.hours_on_trip_day)} ·
      <a href="${esc(option.source_url)}" target="_blank" rel="noopener">OpenStreetMap</a></p>
    <p class="hint">${t("estimate")}</p>`;
}

function requestHeaders() {
  const headers = { "Content-Type": "application/json" };
  if (f.code.value) { headers["X-Access-Code"] = f.code.value; localStorage.code = f.code.value; }
  return headers;
}

async function openBackupExample() {
  const status = $("#status"), go = $("#go"), example = $("#backupExample");
  go.disabled = example.disabled = true;
  try {
    const response = await fetch("/api/backup/example");
    if (!response.ok) throw new Error(response.statusText);
    const data = await response.json();
    $("#progress").classList.add("hidden");
    render(data.plan, data.request, false, { stop_index: data.stop_index, reason: data.reason });
    status.textContent = "";
    if (innerWidth <= 900) $("#result").scrollIntoView({ behavior: "smooth" });
  } catch (error) {
    status.textContent = `${t("error")}: ${error.message}`;
  } finally { go.disabled = example.disabled = false; }
}

// ---------- agent run (streamed) ----------
function stepLabel(e) {
  const s = T[lang].steps;
  if (e.stage) return { critic: s.critic, revise: s.revise, fix: s.fix }[e.stage] || e.stage;
  let label = s[e.tool] || e.tool;
  const inp = e.input || {};
  if (e.tool === "search_places") {
    const what = [inp.keywords, ...(inp.categories || [])].filter(Boolean).join(", ");
    if (what) label += `: ${what}`;
  }
  if (e.tool === "submit_review" && inp.score != null) label += `: ${inp.score}/10`;
  return label;
}

function addStep(e) {
  const ol = $("#progress ol");
  ol.querySelectorAll("li.now").forEach(li => { li.classList.remove("now"); li.querySelector(".ic").textContent = "✓"; });
  const icon = { get_weather: "🌤", search_places: "🔎", check_open: "🕘", travel: "🧭", submit_itinerary: "📋",
                 submit_review: "🧐" }[e.tool] || (e.stage === "critic" ? "🧐" : e.stage === "fix" ? "🔧" : "✍");
  const li = document.createElement("li");
  li.className = "now" + (e.agent === "critic" ? " critic" : "");
  li.innerHTML = `<span class="ic"><span class="spin"></span></span><span>${icon} ${esc(stepLabel(e))}</span>`;
  ol.appendChild(li);
}

async function run(body) {
  const btn = $("#go"), example = $("#backupExample"), status = $("#status");
  btn.disabled = example.disabled = true; status.textContent = t("thinking");
  $("#progress").classList.remove("hidden");
  $("#progress ol").innerHTML = "";
  $("#result").classList.add("hidden");
  if (innerWidth <= 900) $("#progress").scrollIntoView({ behavior: "smooth" });
  try {
    const r = await fetch("/api/plan/stream", { method: "POST", headers: requestHeaders(), body: JSON.stringify(body) });
    if (!r.ok) {
      const d = await r.json().catch(() => ({}));
      throw new Error(d.detail || `${r.status} ${r.statusText}`);
    }
    const reader = r.body.getReader(), dec = new TextDecoder();
    let buf = "", result = null;
    for (;;) {
      const { value, done } = await reader.read();
      if (done) break;
      buf += dec.decode(value, { stream: true });
      let nl;
      while ((nl = buf.indexOf("\n")) >= 0) {
        const line = buf.slice(0, nl); buf = buf.slice(nl + 1);
        if (!line.trim()) continue;
        const ev = JSON.parse(line);
        if (ev.type === "step") addStep(ev);
        else if (ev.type === "error") throw new Error(ev.detail);
        else if (ev.type === "result") result = ev;
      }
    }
    if (!result) throw new Error("No plan");
    lastRequest = body.request;
    $("#progress").classList.add("hidden");
    render(result, body.request);
    savePlan(true);
    status.textContent = "";
    if (innerWidth <= 900) $("#result").scrollIntoView({ behavior: "smooth" });
  } catch (err) {
    status.textContent = `${t("error")}: ${err.message}`;
    $("#progress li.now .ic")?.replaceChildren("✗");
  } finally { btn.disabled = example.disabled = false; }
}

function replaceStop(i) {
  const s = current.result.itinerary.stops[i];
  const wish = prompt(t("replaceAsk").replace("{name}", s.name), "");
  if (wish === null) return;
  run({ request: { ...current.request, lang }, critic: false,
        edit: { itinerary: current.result.itinerary, stop_index: i + 1, wish } });
}

// ---------- saving & sharing ----------
function lite(data) {
  const w = data.weather ? { ...data.weather, hourly: undefined } : null;
  const rep = data.report ? { score: data.report.score, computed_cost_kzt: data.report.computed_cost_kzt,
                              errors: data.report.errors, warnings: data.report.warnings } : null;
  return { itinerary: data.itinerary, report: rep, weather: w, places: data.places, review: data.review, revised: data.revised };
}

function savePlan(auto = false) {
  if (!current) return;
  const all = JSON.parse(localStorage.plans || "[]");
  const key = current.result.itinerary.title + current.request?.date;
  const rest = all.filter(x => x.key !== key);
  rest.unshift({ key, ts: Date.now(), auto, request: current.request, result: lite(current.result) });
  localStorage.plans = JSON.stringify(rest.slice(0, 12));
  renderHistory();
}

function renderHistory() {
  const all = JSON.parse(localStorage.plans || "[]");
  const box = $("#history");
  box.classList.toggle("hidden", !all.length);
  $("div", box).innerHTML = all.map((x, i) =>
    `<button type="button" data-h="${i}">${esc(x.result.itinerary.title)}<br><small>${esc(x.request?.date || "")} · ${x.result.itinerary.stops.length} ⦁</small></button>`).join("");
  box.querySelectorAll("[data-h]").forEach(b => b.onclick = () => {
    const x = all[Number(b.dataset.h)];
    start = x.request?.start_lat ? { lat: x.request.start_lat, lon: x.request.start_lon } : null;
    render(x.result, x.request);
    $("#result").scrollIntoView({ behavior: "smooth" });
  });
}

const b64 = bytes => btoa(Array.from(bytes, c => String.fromCharCode(c)).join("")).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
const unb64 = s => Uint8Array.from(atob(s.replace(/-/g, "+").replace(/_/g, "/")), c => c.charCodeAt(0));
async function pipe(bytes, stream) { return new Uint8Array(await new Response(new Blob([bytes]).stream().pipeThrough(stream)).arrayBuffer()); }

async function shareLink() {
  const json = new TextEncoder().encode(JSON.stringify({ q: current.request, r: lite(current.result) }));
  if ("CompressionStream" in window) return `${location.origin}/#z=${b64(await pipe(json, new CompressionStream("deflate-raw")))}`;
  return `${location.origin}/#p=${b64(json)}`;
}

async function share(telegram) {
  const url = await shareLink(), title = current.result.itinerary.title;
  if (telegram) { open(`https://t.me/share/url?url=${encodeURIComponent(url)}&text=${encodeURIComponent(title)}`, "_blank"); return; }
  if (navigator.share) { try { await navigator.share({ title, url }); return; } catch { /* cancelled */ } }
  await navigator.clipboard.writeText(url);
  $("#status").textContent = t("copied");
}

async function loadFromHash() {
  const m = location.hash.match(/^#([zp])=(.+)$/);
  if (!m) return;
  try {
    let bytes = unb64(m[2]);
    if (m[1] === "z") bytes = await pipe(bytes, new DecompressionStream("deflate-raw"));
    const { q, r } = JSON.parse(new TextDecoder().decode(bytes));
    start = q?.start_lat ? { lat: q.start_lat, lon: q.start_lon } : null;
    render(r, q, true);
  } catch (e) { console.warn("bad shared link", e); }
}

// ---------- events ----------
f.addEventListener("submit", e => { e.preventDefault(); run({ request: readRequest(), critic: f.critic.checked }); });
$("#backupExample").addEventListener("click", openBackupExample);
f.budget_kzt.addEventListener("input", budgetOut);
f.date.addEventListener("change", scooterHint);
$("#transport").addEventListener("change", scooterHint);
$("#presets").addEventListener("click", e => { const b = e.target.closest("[data-i]"); if (b) usePreset(PRESETS[b.dataset.i]); });
$("#lang").addEventListener("change", e => { lang = localStorage.lang = e.target.value; applyLang(); });
$("#theme").addEventListener("click", () => {
  const next = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
  document.documentElement.dataset.theme = localStorage.theme = next;
  setTiles();
  if (current) drawMap(current.result.itinerary, current.result.places);
});
$("#here").addEventListener("click", () => {
  if (!navigator.geolocation) { $("#locHint").textContent = t("locFail"); return; }
  $("#locHint").textContent = "…";
  navigator.geolocation.getCurrentPosition(
    pos => { start = { lat: +pos.coords.latitude.toFixed(5), lon: +pos.coords.longitude.toFixed(5) };
             $("#locHint").textContent = t("fromHere"); map.setView([start.lat, start.lon], 13); },
    () => { start = null; $("#locHint").textContent = t("locFail"); },
    { enableHighAccuracy: true, timeout: 10000 });
});
$("#mapToggle").addEventListener("click", () => {
  const wrap = $("#mapWrap");
  wrap.classList.toggle("collapsed");
  $("#mapToggle").textContent = wrap.classList.contains("collapsed") ? t("showMap") : t("hideMap");
  setTimeout(fit, 50);
});

// ---------- init ----------
const tomorrow = new Date(); tomorrow.setDate(tomorrow.getDate() + 1);
f.date.value = tomorrow.toLocaleDateString("sv-SE", { timeZone: "Asia/Almaty" });
if (localStorage.code) f.code.value = localStorage.code;
applyLang();
loadFromHash();
fetch("/api/config").then(r => r.json()).then(c => $("#codeRow").classList.toggle("hidden", !c.access_code)).catch(() => {});
if ("serviceWorker" in navigator) navigator.serviceWorker.register("/sw.js").catch(() => {});
