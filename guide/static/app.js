// Almaty City Guide — web app (PWA). No build step, no framework.
"use strict";

// An old page from a cache with this newer script: load the current page once instead of breaking.
// APP_VERSION must equal <meta name="app-version"> in index.html (and the ?v= of the links there).
const APP_VERSION = "20";
if (document.querySelector('meta[name="app-version"]')?.content !== APP_VERSION) {
  if (!sessionStorage.freshTry) {
    sessionStorage.freshTry = "1";
    location.replace("/?fresh=" + Date.now() + location.hash);
  }
  throw new Error("Old cached page, reloading the current one.");
}
sessionStorage.removeItem("freshTry");

// ---------- texts (RU / KZ / EN) ----------
const T = {
  ru: {
    title: "Гид по Алматы", subtitle: "Один день в городе: погода, часы работы, маршрут и бюджет",
    heroTitle: "Один день в Алматы — маршрут за минуту", heroSub: "Опишите свой день. Агент проверит погоду, часы работы, дорогу и бюджет.",
    more: "Ещё настройки", inMountains: "в горах", edit: "Изменить", mapBtn: "Карта", stops: { one: "место", few: "места", many: "мест", other: "места" }, modesN: "видов транспорта",
    presets: "Быстрый старт", what: "Что хотите?", date: "Дата", from: "С", to: "До", budget: "Бюджет",
    interests: "Интересы", transport: "Транспорт", here: "Я сейчас здесь",
    fromCentre: "Старт из центра (Панфиловский парк)", fromHere: "Старт от вас",
    locFail: "Не удалось определить место, старт из центра", geoBlocked: "Доступ к местоположению запрещён для сайта. Разрешите его в настройках браузера (значок слева от адреса) и нажмите 📍",
    pick: "На карте", pickHint: "Нажмите на карту, где начинается день", accuracy: "точность ±{m} м", dragHint: "метку можно перетащить", sumHere: "📍 от вас", sumPoint: "📍 с выбранной точки", sumCentre: "📍 из центра", sumOff: "📍 из центра (геолокация запрещена)",
    farAway: "Вы далеко от Алматы ({km} км), старт из центра", locating: "Уточняю место…", fromPoint: "Старт с выбранной точки",
    critic: "Второе мнение: агент-критик проверит план, гид его доработает (дольше и ≈ в 2 раза дороже)",
    code: "Код доступа", go: "Составить план", saved: "Сохранённые планы", clearHistory: "Очистить", clearAsk: "Удалить все сохранённые планы ({n})? Это нельзя отменить.",
    showMap: "Показать карту", hideMap: "Скрыть карту", noBudget: "без лимита",
    scooterOff: "Сейчас не сезон самокатов (обычно апрель–октябрь): агент их не предложит.",
    estimate: "Цены — оценки, проверяйте перед поездкой.",
    thinking: "Агент работает…", checks: "проверки", total: "Итого ≈", totalNote: "оценка, включая дорогу",
    start: "старт", min: "мин", source: "источник", route: "Маршрут", taxi: "Такси", gis: "2GIS", gisLeg: "маршрут в 2GIS", gisDay: "Весь день в 2GIS",
    swap: "Похожее", swapHint: "Сразу заменить на похожее место рядом (без ИИ, лимит не тратит)", swapped: "Заменено на похожее место рядом, план перепроверен", noSwap: "Похожих мест рядом больше нет",
    replace: "Заменить", replaceAsk: "Чем заменить «{name}»? Например: «кафе с пловом» или «что-то в горах»",
    share: "Поделиться", telegram: "Telegram", copy: "Скопировать ссылку", copied: "Ссылка скопирована",
    save: "Сохранить", savedOk: "Сохранено", newPlan: "Новый план", calls: "Вызовы инструментов",
    turns: "ходов", error: "Ошибка", sunset: "закат", rain: "осадки", avg: "средняя за месяц",
    criticTitle: "Агент-критик", revised: "план исправлен по замечаниям", approved: "одобрено",
    keptFirst: "исправление не прошло проверки, оставлен исходный план", criticFailed: "Критик не успел ответить (лимит или время ожидания модели). Показан план гида, он прошёл все проверки.", major: "важно", minor: "мелочь",
    shared: "Это план по ссылке. Можно составить свой.",
    demoBtn: "Показать готовый пример", retry: "Повторить", retrying: "Сервер не ответил, пробую ещё раз…", waking: "Сервер просыпается (бесплатный хостинг засыпает без посетителей), это до минуты…", netError: "Связь с сервером прервалась: сервер перезапускался или пропал интернет. Попробуйте ещё раз.", demoNote: "Пример: план составлен агентом заранее, на {date}. Сейчас живой агент недоступен — попробуйте позже.",
    shiftDay: "Сдвинуть день", earlier: "◀ на час раньше", later: "на час позже ▶", shifted: "День сдвинут, часы работы перепроверены",
    calendar: "В календарь",
    steps: {
      cached: "Такой план уже составлялся — беру готовый", backup: "Лимит основной модели исчерпан, переключаюсь на {model}",
      get_weather: "Смотрю погоду", search_places: "Ищу места", check_open: "Проверяю часы работы",
      travel: "Считаю дорогу", submit_itinerary: "Проверяю план (9 правил)", fix: "Исправляю ошибки в плане",
      critic: "Агент-критик проверяет план", submit_review: "Критик ставит оценку", revise: "Гид дорабатывает план",
    },
  },
  kk: {
    title: "Алматы гиді", subtitle: "Қаладағы бір күн: ауа райы, жұмыс уақыты, бағыт және бюджет",
    heroTitle: "Алматыда бір күн — бір минутта маршрут", heroSub: "Күніңізді сипаттаңыз. Агент ауа райын, жұмыс уақытын, жолды және бюджетті тексереді.",
    more: "Қосымша баптаулар", inMountains: "тауда", edit: "Өзгерту", mapBtn: "Карта", stops: "орын", modesN: "көлік түрі",
    presets: "Жылдам бастау", what: "Не қалайсыз?", date: "Күні", from: "Басы", to: "Соңы", budget: "Бюджет",
    interests: "Қызығушылықтар", transport: "Көлік", here: "Мен осындамын",
    fromCentre: "Орталықтан бастау (Панфилов саябағы)", fromHere: "Сізден бастау",
    locFail: "Орынды анықтау мүмкін болмады, орталықтан бастаймыз", geoBlocked: "Сайтқа орналасқан жерге рұқсат жоқ. Браузер баптауларында рұқсат беріп (мекенжайдың сол жағындағы белгі), 📍 басыңыз",
    pick: "Картадан", pickHint: "Күн басталатын жерді картадан басыңыз", accuracy: "дәлдігі ±{m} м", dragHint: "белгіні жылжытуға болады", sumHere: "📍 сізден", sumPoint: "📍 таңдалған нүктеден", sumCentre: "📍 орталықтан", sumOff: "📍 орталықтан (геолокацияға тыйым)",
    farAway: "Сіз Алматыдан алыссыз ({km} км), орталықтан бастаймыз", locating: "Орынды нақтылап жатырмын…", fromPoint: "Таңдалған нүктеден бастау",
    critic: "Екінші пікір: сыншы-агент жоспарды тексереді, гид оны жетілдіреді (ұзағырақ, ≈ 2 есе қымбат)",
    code: "Кіру коды", go: "Жоспар құру", saved: "Сақталған жоспарлар", clearHistory: "Тазалау", clearAsk: "Барлық сақталған жоспарларды ({n}) жою керек пе? Мұны қайтару мүмкін емес.",
    showMap: "Картаны көрсету", hideMap: "Картаны жасыру", noBudget: "шектеусіз",
    scooterOff: "Қазір самокат маусымы емес (әдетте сәуір–қазан): агент оларды ұсынбайды.",
    estimate: "Бағалар — болжам, сапар алдында тексеріңіз.",
    thinking: "Агент жұмыс істеп жатыр…", checks: "тексеру", total: "Барлығы ≈", totalNote: "болжам, жолды қоса",
    start: "бастау", min: "мин", source: "дереккөз", route: "Бағыт", taxi: "Такси", gis: "2GIS", gisLeg: "2GIS-те бағыт", gisDay: "Бүкіл күн 2GIS-те",
    swap: "Ұқсас", swapHint: "Жақын жердегі ұқсас орынға бірден ауыстыру (ЖИ-сіз)", swapped: "Жақын жердегі ұқсас орынға ауыстырылды, жоспар қайта тексерілді", noSwap: "Жақын жерде ұқсас орын қалмады",
    replace: "Ауыстыру", replaceAsk: "«{name}» орнына не керек? Мысалы: «палау бар кафе» немесе «таудағы бір орын»",
    share: "Бөлісу", telegram: "Telegram", copy: "Сілтемені көшіру", copied: "Сілтеме көшірілді",
    save: "Сақтау", savedOk: "Сақталды", newPlan: "Жаңа жоспар", calls: "Құралдарды шақыру",
    turns: "қадам", error: "Қате", sunset: "күн батуы", rain: "жауын", avg: "айлық орташа",
    criticTitle: "Сыншы-агент", revised: "жоспар ескертулер бойынша түзетілді", approved: "мақұлданды",
    keptFirst: "түзету тексеруден өтпеді, бастапқы жоспар қалды", criticFailed: "Сыншы жауап бере алмады (модель лимиті немесе күту уақыты). Гидтің жоспары көрсетілген, ол барлық тексеруден өтті.", major: "маңызды", minor: "ұсақ",
    shared: "Бұл сілтеме бойынша жоспар. Өз жоспарыңызды құра аласыз.",
    demoBtn: "Дайын мысалды көрсету", retry: "Қайталау", retrying: "Сервер жауап бермеді, қайта көріп жатырмын…", waking: "Сервер оянып жатыр (тегін хостинг келушісіз ұйықтайды), бір минутқа дейін…", netError: "Сервермен байланыс үзілді: сервер қайта іске қосылды немесе интернет жоқ. Қайта көріңіз.", demoNote: "Мысал: жоспарды агент алдын ала, {date} күнге құрған. Қазір агент қолжетімсіз — кейінірек көріңіз.",
    shiftDay: "Күнді жылжыту", earlier: "◀ бір сағат ерте", later: "бір сағат кеш ▶", shifted: "Күн жылжытылды, жұмыс уақыты қайта тексерілді",
    calendar: "Күнтізбеге",
    steps: {
      cached: "Мұндай жоспар бұрын құрылған — дайынын аламын", backup: "Негізгі модельдің лимиті бітті, {model} моделіне ауысамын",
      get_weather: "Ауа райын қараймын", search_places: "Орындарды іздеймін", check_open: "Жұмыс уақытын тексеремін",
      travel: "Жолды есептеймін", submit_itinerary: "Жоспарды тексеремін (9 ереже)", fix: "Жоспардағы қателерді түзетемін",
      critic: "Сыншы-агент жоспарды тексеруде", submit_review: "Сыншы баға қояды", revise: "Гид жоспарды жетілдіруде",
    },
  },
  en: {
    title: "Almaty City Guide", subtitle: "One day in the city: weather, opening hours, route and budget",
    heroTitle: "One day in Almaty — a route in a minute", heroSub: "Describe your day. The agent checks the weather, opening hours, travel and budget.",
    more: "More settings", inMountains: "mountains", edit: "Edit", mapBtn: "Map", stops: { one: "place", other: "places" }, modesN: "transport modes",
    presets: "Quick start", what: "What would you like?", date: "Date", from: "From", to: "To", budget: "Budget",
    interests: "Interests", transport: "Transport", here: "I'm here now",
    fromCentre: "Start in the centre (Panfilov Park)", fromHere: "Start from you",
    locFail: "Could not get your location, starting in the centre", geoBlocked: "Location is blocked for this site. Allow it in the browser settings (the icon left of the address) and press 📍",
    pick: "On the map", pickHint: "Tap the map where your day starts", accuracy: "accuracy ±{m} m", dragHint: "you can drag the pin", sumHere: "📍 from you", sumPoint: "📍 from the chosen point", sumCentre: "📍 from the centre", sumOff: "📍 from the centre (location blocked)",
    farAway: "You are far from Almaty ({km} km), starting in the centre", locating: "Finding you…", fromPoint: "Start from the chosen point",
    critic: "Second opinion: a critic agent reviews the plan and the guide improves it (slower, ≈ 2× the cost)",
    code: "Access code", go: "Plan my day", saved: "Saved plans", clearHistory: "Clear", clearAsk: "Delete all saved plans ({n})? This cannot be undone.",
    showMap: "Show map", hideMap: "Hide map", noBudget: "no limit",
    scooterOff: "Not scooter season now (usually April–October): the agent will not suggest them.",
    estimate: "Prices are estimates, check before you go.",
    thinking: "The agent is working…", checks: "checks", total: "Total ≈", totalNote: "estimate incl. travel",
    start: "start", min: "min", source: "source", route: "Route", taxi: "Taxi", gis: "2GIS", gisLeg: "route in 2GIS", gisDay: "Whole day in 2GIS",
    swap: "Similar", swapHint: "Instantly swap for a similar place nearby (no AI call)", swapped: "Swapped for a similar place nearby, plan re-checked", noSwap: "No more similar places nearby",
    replace: "Replace", replaceAsk: "Replace “{name}” with what? E.g. “a plov café” or “something in the mountains”",
    share: "Share", telegram: "Telegram", copy: "Copy link", copied: "Link copied",
    save: "Save", savedOk: "Saved", newPlan: "New plan", calls: "Tool calls",
    turns: "turns", error: "Error", sunset: "sunset", rain: "rain", avg: "monthly average",
    criticTitle: "Critic agent", revised: "plan revised after the review", approved: "approved",
    keptFirst: "the revision failed the checks, the first plan was kept", criticFailed: "The critic could not answer (model limit or timeout). Showing the guide's plan, which passed all checks.", major: "major", minor: "minor",
    shared: "This plan came from a link. You can make your own.",
    demoBtn: "Show a ready example", retry: "Try again", retrying: "The server did not answer, trying again…", waking: "The server is waking up (free hosting sleeps without visitors), up to a minute…", netError: "The connection to the server was lost: the server was restarting or the internet dropped. Please try again.", demoNote: "Example: the agent made this plan in advance, for {date}. The live agent is not available right now — try later.",
    shiftDay: "Shift the day", earlier: "◀ an hour earlier", later: "an hour later ▶", shifted: "Day shifted, opening hours re-checked",
    calendar: "Add to calendar",
    steps: {
      cached: "This plan was made before — using it", backup: "Main model's quota is used up, switching to {model}",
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
  sport: ["спорт", "спорт", "sport"], universities: ["вузы", "университеттер", "universities"],
};
const MODES = {
  walk: ["пешком", "жаяу", "walk", "🚶"], bus: ["автобус", "автобус", "bus", "🚌"], metro: ["метро", "метро", "metro", "🚇"],
  scooter: ["самокат", "самокат", "scooter", "🛴"], car: ["своя машина", "өз көлігім", "own car", "🚗"],
  taxi: ["такси", "такси", "taxi", "🚕"],
};
const PRESETS = [
  { key: "museums", em: "🏛", hint: { ru: "история и казахская кухня", kk: "тарих және қазақ асханасы", en: "history and Kazakh food" }, ru: "Музеи и плов", kk: "Мұражай және палау", en: "Museums & plov",
    text: { ru: "Хочу спокойный день: пара музеев и хороший обед с казахской кухней.",
            kk: "Тыныш күн өткізгім келеді: бірнеше мұражай және қазақ асханасында түскі ас.",
            en: "A calm day: a couple of museums and a good Kazakh lunch." },
    interests: ["museums", "food"], start: "10:00", end: "18:00", budget: 20000 },
  { key: "mountains", em: "🏔", hint: { ru: "Медеу, Шымбулак, виды", kk: "Медеу, Шымбұлақ, көріністер", en: "Medeu, Shymbulak, views" }, ru: "Горы на весь день", kk: "Таулар, бүкіл күн", en: "Mountains all day",
    text: { ru: "Хочу весь день провести в горах: Медеу, Шымбулак, виды и обед.",
            kk: "Күні бойы тауда болғым келеді: Медеу, Шымбұлақ, көрініс және түскі ас.",
            en: "A full day in the mountains: Medeu, Shymbulak, views and lunch." },
    interests: ["mountains", "nature", "food"], start: "09:00", end: "18:00", budget: 40000 },
  { key: "evening", em: "🌆", hint: { ru: "прогулка, ужин, огни города", kk: "серуен, кешкі ас, қала шамдары", en: "a walk, dinner, city lights" }, ru: "Вечер в центре", kk: "Орталықтағы кеш", en: "Evening downtown",
    text: { ru: "Вечер в центре: прогулка, ужин и вид на огни города.",
            kk: "Орталықтағы кеш: серуен, кешкі ас және қала шамдарына көрініс.",
            en: "An evening downtown: a walk, dinner and a view of the city lights." },
    interests: ["culture", "food"], start: "17:00", end: "22:00", budget: 25000 },
  { key: "kids", em: "🧸", hint: { ru: "интересно и без долгой ходьбы", kk: "қызықты әрі көп жүрмей", en: "fun, not much walking" }, ru: "С детьми", kk: "Балалармен", en: "With kids",
    text: { ru: "День с детьми 6 и 9 лет: чтобы было интересно и не слишком много ходить.",
            kk: "6 және 9 жастағы балалармен бір күн: қызықты және көп жүрмейтіндей.",
            en: "A day with kids aged 6 and 9: fun, without too much walking." },
    interests: ["kids", "food"], start: "10:00", end: "18:00", budget: 30000 },
];
const DEFAULT_MODES = ["walk", "bus", "metro", "taxi"];
const LI = { ru: 0, kk: 1, en: 2 };

// ---------- state ----------
let lang = localStorage.lang || "ru";
let geoOff = false;           // the browser or the user blocked geolocation for this site
let start = null;            // {lat, lon, acc?} from geolocation or picked on the map
let picking = false;         // next map click sets the start
let lastRequest = null;      // TripRequest sent last time
let current = null;          // {request, result} on screen
let lastPreset = null;  // key of the quick-start button used last (picks the demo plan)
let swapSkip = {};  // stop index → place ids already swapped away, so each click gives a new place
const $ = (s, el = document) => el.querySelector(s);
const t = k => T[lang][k] ?? T.ru[k] ?? k;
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
  $("#presets").innerHTML = PRESETS.map((p, i) => `<button type="button" class="preset-card${p.key === lastPreset ? " on" : ""}" data-i="${i}">
    <span class="em">${p.em}</span><span><b>${esc(p[lang])}</b><small>${esc(p.hint[lang])}</small></span></button>`).join("");
  $("#legend").innerHTML = Object.entries(MODES).map(([k, v]) =>
    `<span><span class="dot" style="background:var(--m-${k})"></span> ${v[LI[lang]]}</span>`).join("");
  scooterHint();
  moreSum();
}

// one line under "More settings": what is chosen without opening it
// "3 места", "5 мест", "1 place": a T entry may be a word or {one, few, many, other} by Intl.PluralRules
function plural(n, key) {
  const forms = T[lang][key];
  if (typeof forms === "string") return forms;
  const rule = new Intl.PluralRules({ ru: "ru", kk: "kk", en: "en" }[lang] || "en").select(n);
  return forms[rule] ?? forms.other;
}

function moreSum() {
  const v = Number(f.budget_kzt.value);
  const ints = [...document.querySelectorAll("#interests input:checked")].map(i => INTERESTS[i.value][LI[lang]]);
  const modes = [...document.querySelectorAll("#transport input:checked")].map(i => MODES[i.value][3]);
  // the start point is shown here too: the place hint itself is inside the folded "More settings"
  // GPS fixes say "from you"; a point picked or dragged on the map, or one from a saved plan, does not
  const where = start ? t(start.src === "fromHere" ? "sumHere" : "sumPoint") + (start.acc ? " ±" + start.acc + (lang === "en" ? " m" : " м") : "")
    : t(geoOff ? "sumOff" : "sumCentre");
  $("#moreSum").textContent = [v ? kzt(v) : t("noBudget"), ints.join(", "), modes.join(""), where]
    .filter(Boolean).join(" · ");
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
  $("#locHint").textContent = start ? t(start.src || "fromPoint") : t("fromCentre");
  if (!f.text.value || PRESETS.some(p => Object.values(p.text).includes(f.text.value))) {
    f.text.value = (PRESETS.find(p => Object.values(p.text).includes(f.text.value)) || PRESETS[0]).text[lang];
  }
  buildChips();
  budgetOut();
  renderHistory();
  if (current) render(current.result, current.request);
}

function budgetOut() {
  const v = Number(f.budget_kzt.value);
  $("#budgetOut").textContent = v ? kzt(v) : t("noBudget");
}

function usePreset(p) {
  lastPreset = p.key;
  document.querySelectorAll(".preset-card").forEach((b, i) => b.classList.toggle("on", PRESETS[i] === p));
  f.text.value = p.text[lang];
  f.start_time.value = p.start; f.end_time.value = p.end;
  f.budget_kzt.value = p.budget; budgetOut();
  document.querySelectorAll("#interests input").forEach(i => { i.checked = p.interests.includes(i.value); });
  moreSum();
  f.scrollIntoView({ behavior: "smooth", block: "start" });
  $("#go").focus({ preventScroll: true });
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

// ---------- start point: precise geolocation, or a point picked / dragged on the map ----------
const startLayer = L.layerGroup().addTo(map);
const CENTRE = [43.2587, 76.9535];
const MAX_KM = 40;     // farther than this from the centre: not in Almaty
const GOOD_M = 30;     // stop waiting once the fix is this precise
const WAIT_MS = 8000;  // or after this long, keep the best fix seen

function drawStart() {
  moreSum();  // every change of the start point passes here
  startLayer.clearLayers();
  if (!start) return;
  if (start.acc) L.circle([start.lat, start.lon], { radius: start.acc, color: "#2f6fd6", weight: 1, fillOpacity: .08 }).addTo(startLayer);
  const m = L.marker([start.lat, start.lon], { draggable: true,
    icon: L.divIcon({ className: "", html: '<div class="start-marker"></div>', iconSize: [16, 16] }) })
    .bindTooltip(t("dragHint")).addTo(startLayer);
  m.on("dragend", () => { const p = m.getLatLng(); locateRun++; setStart(p.lat, p.lng, null, "fromPoint"); });
}

function setStart(lat, lon, acc, label) {
  const km = Math.round(map.distance(CENTRE, [lat, lon]) / 1000);
  if (km > MAX_KM) {
    start = null; drawStart();
    $("#locHint").textContent = t("farAway").replace("{km}", km);
    return;
  }
  start = { lat: +lat.toFixed(5), lon: +lon.toFixed(5), acc: acc ? Math.round(acc) : null, src: label };
  geoOff = false;
  $("#locHint").textContent = t(label) + (start.acc ? " · " + t("accuracy").replace("{m}", start.acc) : "") + " · " + t("dragHint");
  drawStart();
  if (!current) map.setView([start.lat, start.lon], start.acc && start.acc > 500 ? 13 : 15);
}

// The first GPS fix is often coarse (Wi-Fi / cell); watch for a few seconds and keep the best one.
// auto = on page open. It asks on every visit; only a site the browser blocks is not asked (it can't be)
let locateRun = 0;  // a newer locate or a point picked by hand makes an older locate's result stale
function locate(auto = false) {
  if (!navigator.geolocation) { if (!auto) $("#locHint").textContent = t("locFail"); return; }
  const run = ++locateRun;
  $("#locHint").textContent = t("locating");
  let best = null, id = null, done = false;
  const finish = err => {
    if (done) return;
    done = true; navigator.geolocation.clearWatch(id); clearTimeout(timer);
    if (err?.code === 1) geoOff = true;  // PERMISSION_DENIED
    if (run !== locateRun) return;
    if (best) setStart(best.latitude, best.longitude, best.accuracy, "fromHere");
    else if (!start) { drawStart(); $("#locHint").textContent = t(err?.code === 1 ? "geoBlocked" : "locFail"); }
  };
  const timer = setTimeout(finish, WAIT_MS);
  id = navigator.geolocation.watchPosition(pos => {
    if (!best || pos.coords.accuracy < best.accuracy) best = pos.coords;
    $("#locHint").textContent = t("locating") + " " + t("accuracy").replace("{m}", Math.round(best.accuracy));
    if (best.accuracy <= GOOD_M) finish();
  }, err => finish(err), { enableHighAccuracy: true, maximumAge: 0, timeout: WAIT_MS });
}

// On page open: ask for the location on every visit, unless the page is a shared plan or the
// browser blocks geolocation for this site (then no prompt can be shown; the page says how to allow it).
async function autoLocate() {
  if (!navigator.geolocation || !isSecureContext || location.hash.length > 1) return;
  const blocked = () => { geoOff = true; $("#locHint").textContent = t("geoBlocked"); moreSum(); };  // say why, not just "centre"
  localStorage.removeItem("geoDenied");  // an older version remembered a "no" and stopped asking
  try {
    const p = await navigator.permissions?.query({ name: "geolocation" });
    if (p?.state === "denied") return blocked();
  } catch { /* old Safari: no permissions API, just try */ }
  locate(true);
}

function drawMap(it, places) {
  layer.clearLayers(); markers = [];
  const pts = [];
  drawStart();
  let prev = start ? [start.lat, start.lon] : null;
  it.stops.forEach((s, i) => {
    const p = places?.[i];
    if (!p) { markers.push(null); return; }
    const ll = [p.lat, p.lon];
    const m = L.marker(ll, { icon: L.divIcon({ className: "", html: `<div class="num-marker">${i + 1}</div>`, iconSize: [28, 28], iconAnchor: [14, 14] }) })
      .bindTooltip(`${i + 1}. ${esc(s.name)}`).addTo(layer);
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

// ---------- 2GIS routes ----------
// URL format checked by hand on 2gis.kz (Dec 2026): /directions/tab/<tab>/points/lon,lat|lon,lat|…
// "car" accepts stopovers (whole day); "bus" (public transport, incl. metro) and "pedestrian" use 2 points.
const GIS_TAB = { walk: "pedestrian", scooter: "pedestrian", bus: "bus", metro: "bus", car: "car", taxi: "car" };
function gisRoute(points, mode) {
  const pts = points.filter(Boolean).map(p => `${p.lon},${p.lat}`).join("|");
  return `https://2gis.kz/almaty/directions/tab/${GIS_TAB[mode] || "car"}/points/${encodeURIComponent(pts)}`;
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
const MOUNTAIN_LAT = 43.185;  // same line as geo.in_mountains on the server
function weatherChips(w, places) {
  if (!w) return "";
  const out = [];
  const m = w.mountains, hills = (places || []).some(p => p && p.lat < MOUNTAIN_LAT);
  if (w.kind === "forecast") out.push(`🌡 ${Math.round(w.min_temp_c)}…${Math.round(w.max_temp_c)}°`);
  else if (w.max_temp_c != null) out.push(`🌡 ≈${w.max_temp_c}° (${t("avg")})`);
  if (w.rain_probability_max != null) out.push(`☂ ${t("rain")} ${w.rain_probability_max}%`);
  if (m && hills) out.push(`🏔 ${t("inMountains")} ${Math.round(m.min_temp_c)}…${Math.round(m.max_temp_c)}°, ☂ ${m.rain_probability_max}%`);
  if (w.sunset) out.push(`🌇 ${t("sunset")} ${w.sunset}`);
  const tip = [w.source, w.note].filter(Boolean).join(" · ");
  return `<div class="weather" title="${esc(tip)}">${out.map(x => `<span>${esc(x)}</span>`).join("")}</div>`;
}

function reviewHtml(data) {
  const rv = data.review;
  if (!rv) return data.critic_error
    ? `<div class="review"><h3>${t("criticTitle")}</h3><p style="margin:0">${t("criticFailed")}</p></div>` : "";
  const verdict = data.revised ? t("revised") : rv.verdict === "approve" ? t("approved") : t("keptFirst");
  const issues = (rv.issues || []).map(i =>
    `<li><b>${i.severity === "major" ? t("major") : t("minor")}</b>: ${esc(i.problem)} → ${esc(i.suggestion)}</li>`).join("");
  return `<div class="review"><h3>${t("criticTitle")}: ${esc(rv.score)}/10 · ${verdict}</h3>
    <p style="margin:0">${esc(rv.summary)}</p>${issues ? "<ul>" + issues + "</ul>" : ""}</div>`;
}

function dayRoute(data) {
  const pts = [start, ...(data.places || [])].filter(Boolean);
  if (pts.length < 2) return "";
  return `<div class="actions day-route"><a href="${gisRoute(pts, "car")}" target="_blank" rel="noopener">🗺 ${t("gisDay")}</a></div>`;
}

// A plan can come from a shared link (#z=/#p=) that anyone can write by hand. Texts are escaped
// with esc() where they are shown; here numbers, coordinates and links are forced to safe values,
// because they go into HTML and href without esc().
// null and "" stay empty: Number(null) is 0, which would put the start point at (0, 0)
const num = v => (v == null || v === "" || !Number.isFinite(+v) ? null : +v);
const safeUrl = u => (/^https?:\/\//i.test(String(u ?? "")) ? String(u) : "");
function cleanPlan(data) {
  const it = data.itinerary || (data.itinerary = { stops: [] });
  it.stops = Array.isArray(it.stops) ? it.stops : [];
  for (const s of it.stops) {
    if (!Object.hasOwn(MODES, s.travel_mode)) s.travel_mode = "start";
    for (const k of ["travel_min", "travel_cost_kzt", "est_cost_kzt"]) s[k] = num(s[k]) ?? 0;
    s.source_url = safeUrl(s.source_url);
  }
  it.total_cost_kzt = num(it.total_cost_kzt);
  if (data.report) data.report.computed_cost_kzt = num(data.report.computed_cost_kzt);
  data.places = (Array.isArray(data.places) ? data.places : []).map(p =>
    p && num(p.lat) != null && num(p.lon) != null ? { ...p, lat: +p.lat, lon: +p.lon } : null);
  data.turns = num(data.turns);
  if (data.trace && !Array.isArray(data.trace)) data.trace = null;
  return data;
}

function render(data, request, fromLink = false, note = "") {
  cleanPlan(data);
  current = { result: data, request };
  swapSkip = {};
  document.body.classList.add("has-plan");
  $("#bottomBar").classList.remove("hidden");
  const it = data.itinerary, rep = data.report || {};
  const el = $("#result");
  el.classList.remove("hidden");
  $("#mapToggle").classList.remove("hidden");
  $("#mapWrap").classList.remove("collapsed");  // on a phone the map sits above the plan
  $("#mapToggle").textContent = t("hideMap");
  const stops = it.stops.map((s, i) => {
    const p = data.places?.[i];
    const mode = MODES[s.travel_mode];
    const leg = i === 0 || !mode ? "" :
      `<div class="leg${s.travel_mode === "walk" ? " walk" : ""}" style="--c:var(--m-${s.travel_mode})">
        <span class="mode-ic">${mode[3]}</span><span class="rail"></span><span>${mode[LI[lang]]} · ${s.travel_min} ${t("min")}${s.travel_cost_kzt ? " · ≈" + kzt(s.travel_cost_kzt) : ""}
        ${p && data.places?.[i - 1] ? `· <a class="leg-link" href="${gisRoute([data.places[i - 1], p], s.travel_mode)}" target="_blank" rel="noopener">${t("gisLeg")}</a>` : ""}</span></div>`;
    return `${leg}
      <div class="stop" data-i="${i}">
        <div class="time"><b>${esc(s.arrive)}</b><span>${esc(s.leave)}</span></div>
        <div class="node"><div class="n">${i + 1}</div></div>
        <div class="body">
          <h3>${esc(s.name)}</h3>
          ${s.est_cost_kzt ? `<div class="t">≈ ${kzt(s.est_cost_kzt)}</div>` : ""}
          <p>${esc(s.why)}</p>
          <div class="actions">
            ${links(s, p)}
            ${request ? `<button type="button" data-swap="${i}" title="${t("swapHint")}">🔀 ${t("swap")}</button>
              <button type="button" data-replace="${i}">🔄 ${t("replace")}</button>` : ""}
            ${s.source_url ? `<a href="${esc(s.source_url)}" target="_blank" rel="noopener">${t("source")}</a>` : ""}
          </div>
        </div>
      </div>`;
  }).join("");
  const msgs = (rep.errors || []).map(m => `<p class="msg err">✗ ${esc(m)}</p>`).join("") +
               (rep.warnings || []).map(m => `<p class="msg wrn">! ${esc(m)}</p>`).join("");
  el.innerHTML = `
    ${fromLink ? `<p class="hint">${t("shared")}</p>` : ""}
    ${note ? `<p class="msg wrn">${esc(note)}</p>` : ""}
    <div class="plan-head"><h2>${esc(it.title)}</h2>
      ${rep.score != null ? `<span class="score">${t("checks")}: ${Math.round(rep.score * 100)}%</span>` : ""}</div>
    ${it.stops.length ? `<div class="stats"><span>📍 <b>${it.stops.length}</b> ${plural(it.stops.length, "stops")}</span>
      <span>🕒 <b>${esc(it.stops[0].arrive)}–${esc(it.stops.at(-1).leave)}</b></span>
      <span>💰 <b>≈ ${kzt(rep.computed_cost_kzt ?? it.total_cost_kzt)}</b></span></div>` : ""}
    ${weatherChips(data.weather, data.places)}
    <p class="summary">${esc(it.summary)}</p>
    ${it.weather_note ? `<p class="hint">${esc(it.weather_note)}</p>` : ""}
    ${dayRoute(data)}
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
      <button type="button" class="btn ghost" id="icsBtn">📅 ${t("calendar")}</button>
    </div>
    ${request ? `<div class="shift"><span class="hint">${t("shiftDay")}:</span>
      <button type="button" class="btn ghost" data-shift="-60">${t("earlier")}</button>
      <button type="button" class="btn ghost" data-shift="60">${t("later")}</button></div>` : ""}
    ${data.trace ? `<details><summary>${t("calls")} (${data.trace.length}) · ${t("turns")}: ${data.turns}</summary>
      <pre>${esc(data.trace.map(x => `${x.is_error ? "✗" : "→"} ${x.tool}(${JSON.stringify(x.input)})`).join("\n"))}</pre></details>` : ""}`;
  el.querySelectorAll(".stop").forEach(s => s.addEventListener("click", e => {
    if (e.target.closest("a,button")) return;
    highlight(Number(s.dataset.i), false);
  }));
  el.querySelectorAll("[data-swap]").forEach(b => b.addEventListener("click", () => swapStop(Number(b.dataset.swap))));
  el.querySelectorAll("[data-replace]").forEach(b => b.addEventListener("click", () => replaceStop(Number(b.dataset.replace))));
  $("#shareBtn").onclick = () => share(false);
  $("#tgBtn").onclick = () => share(true);
  $("#saveBtn").onclick = e => { savePlan(); e.target.textContent = "★ " + t("savedOk"); };
  $("#icsBtn").onclick = () => downloadIcs(data, request);
  el.querySelectorAll("[data-shift]").forEach(b => b.addEventListener("click", () => shiftDay(Number(b.dataset.shift))));
  drawMap(it, data.places);
}

// ---------- agent run (streamed) ----------
function stepLabel(e) {
  const s = T[lang].steps;
  if (e.stage === "backup") return s.backup.replace("{model}", e.model);
  if (e.stage) return { critic: s.critic, revise: s.revise, fix: s.fix, cached: s.cached, critic_failed: t("criticTitle") + " ✗" }[e.stage] || e.stage;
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
                 submit_review: "🧐" }[e.tool] ||
               ({ critic: "🧐", fix: "🔧", cached: "⚡", backup: "🔁" }[e.stage] || "✍");
  const li = document.createElement("li");
  li.className = "now" + (e.agent === "critic" ? " critic" : "");
  li.innerHTML = `<span class="ic"><span class="spin"></span></span><span>${icon} ${esc(stepLabel(e))}</span>`;
  ol.appendChild(li);
}

// The free Render instance sleeps after 15 idle minutes; while it wakes, Render answers 502-504
// with its own HTML page instead of our JSON. Nothing reached the app (no model call), so wait and
// ask again, for up to WAKE_MS.
// A deploy swaps the server too: for a few seconds the request fails before it reaches anyone
// (a TypeError from fetch). That is also free to repeat, for up to RESTART_MS.
const WAKE_MS = 90000, RESTART_MS = 30000;
async function fetchAwake(url, opts) {
  const now = Date.now(), until = now + WAKE_MS, restartUntil = now + RESTART_MS;
  const before = $("#status").textContent;
  for (let waited = false; ; waited = true) {
    let r;
    try {
      r = await fetch(url, opts);
    } catch (err) {
      if (!(err instanceof TypeError) || Date.now() > restartUntil) throw err;
      $("#status").textContent = t("retrying");
      await new Promise(res => setTimeout(res, 3000));
      continue;
    }
    const ours = (r.headers.get("content-type") || "").includes("json");  // our API and NDJSON stream
    if (![502, 503, 504].includes(r.status) || ours || Date.now() > until) {
      if (waited) $("#status").textContent = before;
      return r;
    }
    $("#status").textContent = t("waking");
    await new Promise(res => setTimeout(res, 5000));
  }
}

async function run(body) {
  const btn = $("#go"), status = $("#status");
  btn.disabled = true; status.textContent = t("thinking");
  $("#progress").classList.remove("hidden");
  $("#progress ol").innerHTML = "";
  $("#result").classList.add("hidden");
  if (innerWidth <= 900) $("#progress").scrollIntoView({ behavior: "smooth" });
  const headers = { "Content-Type": "application/json" };
  if (f.code.value) { headers["X-Access-Code"] = f.code.value; localStorage.code = f.code.value; }
  try {
    const r = await fetchAwake("/api/plan/stream", { method: "POST", headers, body: JSON.stringify(body) });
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
    // fetch and stream reads fail with a TypeError ("Failed to fetch", "Load failed", "network error")
    const net = err instanceof TypeError;
    // a failed request before the server answered was already retried for 30 s in fetchAwake
    status.innerHTML = `${esc(t("error"))}: ${esc(net ? t("netError") : err.message)}
      ${net ? `<button type="button" class="btn ghost demo-btn" id="retryBtn">↻ ${esc(t("retry"))}</button>` : ""}
      <button type="button" class="btn ghost demo-btn" id="demoBtn">✨ ${esc(t("demoBtn"))}</button>`;
    $("#demoBtn").onclick = () => showDemo(body.request);
    if (net) $("#retryBtn").onclick = () => run(body);
    $("#progress li.now .ic")?.replaceChildren("✗");
  } finally { btn.disabled = false; }
}

// ---------- demo plans (made in advance by scripts/make_demo.py) ----------
async function showDemo(req) {
  const plans = await fetch("/api/demo").then(r => r.json()).catch(() => []);
  if (!plans.length) return;
  const overlap = p => (p.request.interests || []).filter(i => (req?.interests || []).includes(i)).length;
  const pick = plans.find(p => p.key === lastPreset) || [...plans].sort((a, b) => overlap(b) - overlap(a))[0];
  $("#progress").classList.add("hidden");
  $("#status").textContent = "";
  render(pick.result, pick.request, false, t("demoNote").replace("{date}", pick.request.date));
  if (innerWidth <= 900) $("#result").scrollIntoView({ behavior: "smooth" });
}

// ---------- shift the whole day (server re-checks hours, no LLM call) ----------
async function shiftDay(delta) {
  if (!current?.request) return;
  const r = await fetchAwake("/api/shift", { method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ request: current.request, itinerary: current.result.itinerary, minutes: delta }) });
  const d = await r.json();
  if (!r.ok) { $("#status").textContent = `${t("error")}: ${d.detail}`; return; }
  const { request, ...fresh } = d;
  render({ ...current.result, ...fresh, trace: current.result.trace, review: null }, request, false, t("shifted"));
}

// ---------- quick swap: a similar place nearby, chosen by the server (no LLM call) ----------
async function swapStop(i) {
  if (!current?.request) return;
  const it = current.result.itinerary, old = it.stops[i].place_id;
  const skip = swapSkip[i] = [...(swapSkip[i] || []), ...(old ? [old] : [])];
  const r = await fetchAwake("/api/swap", { method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ request: current.request, itinerary: it, stop_index: i + 1, skip }) });
  const d = await r.json();
  if (!r.ok) { $("#status").textContent = r.status === 404 ? t("noSwap") : `${t("error")}: ${d.detail}`; return; }
  const { request, ...fresh } = d;
  const keep = swapSkip;
  render({ ...current.result, ...fresh, trace: current.result.trace, review: null }, request, false, t("swapped"));
  swapSkip = keep;
}

// ---------- calendar (.ics) ----------
function downloadIcs(data, request) {
  const day = (request?.date || new Date().toISOString().slice(0, 10)).replaceAll("-", "");
  // Almaty is UTC+5 all year: write times in UTC so every calendar app places them right
  const utc = hhmm => {
    const [h, m] = hhmm.split(":").map(Number);
    const d = new Date(Date.UTC(+day.slice(0, 4), +day.slice(4, 6) - 1, +day.slice(6), h - 5, m));
    return d.toISOString().replace(/[-:]/g, "").slice(0, 15) + "Z";
  };
  const txt = x => String(x || "").replace(/\\/g, "\\\\").replace(/([,;])/g, "\\$1").replace(/\n/g, "\\n");
  const now = new Date().toISOString().replace(/[-:]/g, "").slice(0, 15) + "Z";
  const events = data.itinerary.stops.map((s, i) => {
    const p = data.places?.[i];
    return ["BEGIN:VEVENT", `UID:${day}-${i}-${Math.random().toString(36).slice(2)}@almaty-guide`, `DTSTAMP:${now}`,
      `DTSTART:${utc(s.arrive)}`, `DTEND:${utc(s.leave)}`, `SUMMARY:${txt(s.name)}`,
      `DESCRIPTION:${txt(s.why + (p ? `\n2GIS: https://2gis.kz/almaty/search/${encodeURIComponent(s.name)}?m=${p.lon}%2C${p.lat}%2F17` : ""))}`,
      `LOCATION:${txt(s.name)}`, ...(p ? [`GEO:${p.lat};${p.lon}`] : []), "END:VEVENT"].join("\r\n");
  });
  const ics = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Almaty City Guide//RU", "CALSCALE:GREGORIAN",
               ...events, "END:VCALENDAR"].join("\r\n") + "\r\n";
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([ics], { type: "text/calendar;charset=utf-8" }));
  a.download = `almaty-${day}.ics`;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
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
  $(".history-list", box).innerHTML = all.map((x, i) =>
    `<button type="button" data-h="${i}">${esc(x.result.itinerary.title)}<br><small>${esc(x.request?.date || "")} · ${x.result.itinerary.stops.length} ⦁</small></button>`).join("");
  $("#clearHistory").onclick = () => {
    if (!confirm(t("clearAsk").replace("{n}", all.length))) return;
    localStorage.removeItem("plans");
    renderHistory();
  };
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
    start = num(q?.start_lat) != null && num(q?.start_lon) != null ? { lat: +q.start_lat, lon: +q.start_lon } : null;
    render(r, q, true);
  } catch (e) { console.warn("bad shared link", e); }
}

// ---------- events ----------
f.addEventListener("submit", e => { e.preventDefault(); run({ request: readRequest(), critic: f.critic.checked }); });
f.budget_kzt.addEventListener("input", () => { budgetOut(); moreSum(); });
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
$("#here").addEventListener("click", () => locate());
$("#pick").addEventListener("click", () => {
  picking = true;
  $("#locHint").textContent = t("pickHint");
  $("#mapWrap").classList.remove("collapsed"); $("#mapToggle").classList.remove("hidden");
  $("#mapWrap").scrollIntoView({ behavior: "smooth", block: "center" });
  setTimeout(() => map.invalidateSize(false), 50);
  $("#map").classList.add("picking");
});
map.on("click", e => {
  if (!picking) return;
  picking = false; $("#map").classList.remove("picking");
  locateRun++;  // a point picked by hand wins over a locate still running
  setStart(e.latlng.lat, e.latlng.lng, null, "fromPoint");
});
f.addEventListener("change", moreSum);
$("#bottomBar").addEventListener("click", e => {
  const b = e.target.closest("[data-bar]");
  if (!b || !current) return;
  const act = b.dataset.bar;
  if (act === "edit") f.scrollIntoView({ behavior: "smooth", block: "start" });
  if (act === "map") {
    $("#mapWrap").classList.remove("collapsed"); $("#mapToggle").textContent = t("hideMap");
    $("#mapWrap").scrollIntoView({ behavior: "smooth", block: "start" }); setTimeout(fit, 50);
  }
  if (act === "ics") downloadIcs(current.result, current.request);
  if (act === "share") share(false);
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
autoLocate();

// Coming back to a tab left open: the free server may be asleep, so wake it now (a cheap request),
// not when the user presses "Plan my day".
let lastWake = Date.now();
document.addEventListener("visibilitychange", () => {
  if (document.visibilityState !== "visible" || Date.now() - lastWake < 10 * 60000) return;
  lastWake = Date.now();
  fetch("/api/config", { cache: "no-store" }).catch(() => {});
});
f.addEventListener("focusin", () => {  // starting to fill the form after a long pause
  if (Date.now() - lastWake < 10 * 60000) return;
  lastWake = Date.now();
  fetch("/api/config", { cache: "no-store" }).catch(() => {});
});
fetch("/api/config").then(r => r.json()).then(c => $("#codeRow").classList.toggle("hidden", !c.access_code)).catch(() => {});
if ("serviceWorker" in navigator) navigator.serviceWorker.register("/sw.js").catch(() => {});
