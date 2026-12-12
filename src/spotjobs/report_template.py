"""report.html の雛形。外部リソースは読まない。__DATA__ に JSON、__GENERATED__ に生成日時が入る。"""

TEMPLATE = r"""<!doctype html>
<html lang="ja">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>スポットバイト案件レポート</title>
<style>
:root{--bg:#f6f5f2;--fg:#222;--muted:#6b6b6b;--card:#fff;--line:#dedbd3;--accent:#2f6f6a;--ok:#2e7d4f;--ng:#9a4a3a;--okbg:#e2f1e8;--ngbg:#f4e3df;--hl:#eef4f3}
@media (prefers-color-scheme:dark){:root{--bg:#1c1d1f;--fg:#e6e6e3;--muted:#9a9a96;--card:#26282b;--line:#3a3d41;--accent:#6fb5ae;--ok:#7fcf9c;--ng:#e0907e;--okbg:#22372c;--ngbg:#3d2924;--hl:#2d3436}}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--fg);font:14px/1.5 system-ui,-apple-system,"Hiragino Sans","Yu Gothic UI","Noto Sans JP",sans-serif}
header{padding:12px 16px;border-bottom:1px solid var(--line);background:var(--card)}
h1{font-size:18px;margin:0 0 4px}
.stats{display:flex;flex-wrap:wrap;gap:4px 18px;color:var(--muted)}
.stats b{color:var(--fg)}
nav{display:flex;gap:4px;padding:8px 16px 0}
nav button{border:1px solid var(--line);border-bottom:none;background:var(--bg);color:var(--fg);padding:6px 14px;border-radius:6px 6px 0 0;cursor:pointer;font:inherit}
nav button[aria-selected=true]{background:var(--card);color:var(--accent);font-weight:600}
main{padding:0 16px 16px}
.panel{background:var(--card);border:1px solid var(--line);padding:10px}
.filters{display:flex;flex-wrap:wrap;gap:8px 16px;align-items:center;margin-bottom:8px}
.filters input[type=search],.filters select{font:inherit;padding:3px 6px;background:var(--bg);color:var(--fg);border:1px solid var(--line);border-radius:4px}
.count{color:var(--muted);margin-left:auto}
.scroll{overflow:auto;max-height:75vh;border:1px solid var(--line)}
table{border-collapse:collapse;width:100%;white-space:nowrap}
th,td{padding:5px 8px;border-bottom:1px solid var(--line);text-align:left;vertical-align:top}
th{position:sticky;top:0;background:var(--card);cursor:pointer;user-select:none;z-index:1;box-shadow:0 1px 0 var(--line)}
td.num,th.num{text-align:right}
tbody tr.job{cursor:pointer}
tbody tr.job:hover{background:var(--hl)}
tr.detail td{white-space:normal;background:var(--hl)}
tr.detail h4{margin:6px 0 2px;font-size:13px}
tr.detail ul{margin:0;padding-left:20px}
.badge{display:inline-block;padding:0 8px;border-radius:10px;font-size:12px}
.badge.ok{background:var(--okbg);color:var(--ok)}
.badge.ng{background:var(--ngbg);color:var(--ng)}
.wrap{white-space:normal;min-width:12em;max-width:28em}
a{color:var(--accent)}
.empty{padding:16px;color:var(--muted)}
.cards,.sortbar{display:none}
.card{border:1px solid var(--line);border-radius:8px;background:var(--card);padding:10px 12px;margin:0 0 8px}
.card.job{cursor:pointer}
.card.job:active{background:var(--hl)}
.card .big{display:flex;flex-wrap:wrap;align-items:baseline;gap:2px 12px;font-size:18px;font-weight:600}
.card .big .badge{font-size:13px;font-weight:400;padding:1px 10px}
.card .fac{margin:4px 0 0;font-size:15px}
.card .small{margin:6px 0 0;font-size:12px;color:var(--muted);display:flex;flex-wrap:wrap;gap:2px 12px}
.card .small a{font-size:14px;padding:6px 0}
.card .more{margin:8px 0 0;padding-top:6px;border-top:1px solid var(--line);font-size:13px}
.card .more h4{margin:6px 0 2px;font-size:13px}
.card .more ul{margin:0;padding-left:20px}
@media (max-width:700px){
main{padding:0 8px 16px}
nav{padding:8px 8px 0}
nav button{padding:10px 14px;min-height:44px}
.panel{padding:8px;border:none;background:transparent}
.scroll{display:none;max-height:none}
.cards{display:block}
.sortbar{display:flex;gap:8px;margin-bottom:8px}
.sortbar select,.sortbar button{font:inherit;min-height:44px;padding:6px 10px;background:var(--card);color:var(--fg);border:1px solid var(--line);border-radius:6px}
.sortbar select{flex:1}
.filters{flex-direction:column;align-items:stretch;gap:6px}
.filters label{display:flex;align-items:center;gap:8px;min-height:44px}
.filters label select{flex:1}
.filters input[type=checkbox]{width:22px;height:22px}
.filters input[type=search],.filters select{min-height:44px;font-size:16px;padding:6px 10px;border-radius:6px}
.count{margin-left:0}
}
</style>
</head>
<body>
<header>
<h1>スポットバイト案件レポート</h1>
<div class="stats" id="stats"></div>
</header>
<nav role="tablist">
<button role="tab" id="tab-jobs" aria-selected="true">案件一覧</button>
<button role="tab" id="tab-plan" aria-selected="false">勤務プラン</button>
</nav>
<main>
<section class="panel" id="panel-jobs">
<div class="filters">
<label><input type="checkbox" id="f-passed" checked> 通過のみ</label>
<label><input type="checkbox" id="f-future" checked> 今日以降のみ</label>
<label>サイト <select id="f-site"><option value="">すべて</option></select></label>
<input type="search" id="f-q" placeholder="施設・地域・業務・診療科・理由">
<span class="count" id="count"></span>
</div>
<div class="sortbar" id="s-jobs"></div>
<div class="scroll"><table id="t-jobs"><thead></thead><tbody></tbody></table></div>
<div class="cards" id="c-jobs"></div>
</section>
<section class="panel" id="panel-plan" hidden>
<div class="sortbar" id="s-plan"></div>
<div class="scroll"><table id="t-plan"><thead></thead><tbody></tbody></table></div>
<div class="cards" id="c-plan"></div>
</section>
</main>
<script type="application/json" id="data">__DATA__</script>
<script>
"use strict";
var D = JSON.parse(document.getElementById("data").textContent);
var WT = {day: "日勤", night_duty: "当直", home_call: "宅直"};
function yen(v){return v == null ? "" : "¥" + Math.round(v).toLocaleString("ja-JP");}
function el(tag, text, cls){var e = document.createElement(tag); if (text != null) e.textContent = text; if (cls) e.className = cls; return e;}
function join(a){return (a || []).join("、");}
function range(s, e){return s || e ? (s || "") + "–" + (e || "") : "";}

var stats = document.getElementById("stats");
function stat(label, value){var s = el("span"); s.appendChild(document.createTextNode(label + " ")); s.appendChild(el("b", value)); stats.appendChild(s);}
var P = D.plan || {};
var nShifts = (P.days || []).reduce(function(n, d){return n + d.shifts.length;}, 0);
stat("生成", D.generated_at);
stat("案件", D.jobs.length + " 件 / 通過 " + D.jobs.filter(function(j){return j.passed;}).length + " 件");
stat("プラン合計", yen(P.total_pay || 0));
stat("勤務数", nShifts + " 件");
stat("新規施設", (P.new_facility_count || 0) + " 件");

// 列定義: key, ラベル, 型(num/str), 値, 描画
var JOB_COLS = [
 {k: "passed", l: "判定", v: function(j){return j.passed ? 1 : 0;}, num: 1, r: function(j){return el("span", j.passed ? "通過" : "除外", "badge " + (j.passed ? "ok" : "ng"));}},
 {k: "score", l: "スコア", v: function(j){return j.score;}, num: 1, r: function(j){return j.score == null ? "" : String(j.score);}},
 {k: "date", l: "日付", v: function(j){return j.date;}},
 {k: "time", l: "時間", v: function(j){return j.start;}, r: function(j){return range(j.start, j.end);}},
 {k: "wt", l: "勤務形態", v: function(j){return WT[j.work_type] || j.work_type;}},
 {k: "hourly", l: "時給", v: function(j){return j.hourly_pay;}, num: 1, r: function(j){return yen(j.hourly_pay);}},
 {k: "daily", l: "日給", v: function(j){return j.daily_pay;}, num: 1, r: function(j){return yen(j.daily_pay);}},
 {k: "eff", l: "実質時給", v: function(j){return j.effective_hourly;}, num: 1, r: function(j){return yen(j.effective_hourly);}},
 {k: "fac", l: "施設", v: function(j){return j.facility;}},
 {k: "area", l: "地域", v: function(j){return j.area;}},
 {k: "spec", l: "診療科", v: function(j){return join(j.specialties);}, cls: "wrap"},
 {k: "duty", l: "業務", v: function(j){return join(j.duties);}, cls: "wrap"},
 {k: "site", l: "サイト", v: function(j){return j.site;}},
 {k: "reasons", l: "理由", v: function(j){return j.reasons.map(function(r){return r.detail;}).join("; ");}, cls: "wrap"},
 {k: "link", l: "リンク", nosort: 1, r: function(j){return link(j.url);}}
];
var PLAN_COLS = [
 {k: "date", l: "日付", v: function(s){return s.date;}},
 {k: "time", l: "時間", v: function(s){return s.start;}, r: function(s){return range(s.start, s.end) + (s.overnight ? "（翌日まで）" : "");}},
 {k: "facility", l: "施設", v: function(s){return s.facility;}},
 {k: "city", l: "区市", v: function(s){return s.city;}},
 {k: "wt", l: "勤務形態", v: function(s){return WT[s.work_type] || s.work_type;}},
 {k: "pay", l: "給与", v: function(s){return s.pay;}, num: 1, r: function(s){return yen(s.pay);}},
 {k: "preferred", l: "優先業務", v: function(s){return s.preferred ? 1 : 0;}, r: function(s){return s.preferred ? "○" : "";}},
 {k: "new", l: "新規施設", v: function(s){return s.new_facility ? 1 : 0;}, r: function(s){return s.new_facility ? "○" : "";}},
 {k: "link", l: "リンク", nosort: 1, r: function(s){return link(s.url);}}
];
function link(url){
  var a = el("a", "開く");
  if (/^https?:\/\//i.test(url || "")) a.href = url;
  a.target = "_blank"; a.rel = "noopener noreferrer";
  a.addEventListener("click", function(e){e.stopPropagation();});
  return a;
}
function empty(v){return v == null || v === "";}
function sorter(cols, state){
  var c = cols.filter(function(x){return x.k === state.key;})[0];
  return function(a, b){
    var x = c.v(a), y = c.v(b), ex = empty(x), ey = empty(y);
    if (ex || ey) return ex === ey ? 0 : ex ? 1 : -1;
    var r = c.num ? x - y : (x < y ? -1 : x > y ? 1 : 0);
    return state.dir * r;
  };
}
function sortbar(bar, cols, state, redraw){
  bar.textContent = "";
  var s = el("select"); s.setAttribute("aria-label", "並べ替え");
  cols.forEach(function(c){
    if (c.nosort) return;
    var o = el("option", c.l); o.value = c.k; if (c.k === state.key) o.selected = true; s.appendChild(o);
  });
  s.addEventListener("change", function(){state.key = s.value; redraw();});
  var b = el("button", state.dir > 0 ? "昇順 ▲" : "降順 ▼"); b.type = "button";
  b.addEventListener("click", function(){state.dir = -state.dir; redraw();});
  bar.appendChild(s); bar.appendChild(b);
}
function head(table, cols, state, redraw){
  var tr = el("tr");
  cols.forEach(function(c){
    var th = el("th", c.l + (state.key === c.k ? (state.dir > 0 ? " ▲" : " ▼") : ""), c.num ? "num" : "");
    if (!c.nosort) th.addEventListener("click", function(){
      if (state.key === c.k) state.dir = -state.dir; else {state.key = c.k; state.dir = 1;}
      redraw();
    });
    tr.appendChild(th);
  });
  var h = table.tHead; h.textContent = ""; h.appendChild(tr);
  sortbar(document.getElementById(table.id.replace("t-", "s-")), cols, state, redraw);
}
function line(cls, items){
  var d = el("div", null, cls);
  items.forEach(function(x){if (!empty(x)) d.appendChild(el("span", x));});
  return d;
}
function cell(c, row){
  var td = el("td", null, (c.num ? "num " : "") + (c.cls || ""));
  var r = c.r ? c.r(row) : c.v(row);
  if (r == null) r = "";
  if (typeof r === "object") td.appendChild(r); else td.textContent = r;
  return td;
}

function jobCard(j){
  var c = el("div", null, "card job");
  var big = el("div", null, "big");
  big.appendChild(el("span", j.date || "日付不明"));
  big.appendChild(el("span", range(j.start, j.end)));
  big.appendChild(el("span", j.passed ? "通過" : "除外", "badge " + (j.passed ? "ok" : "ng")));
  if (j.effective_hourly != null) big.appendChild(el("span", "実質 " + yen(j.effective_hourly) + "/h"));
  if (j.daily_pay != null) big.appendChild(el("span", "日給 " + yen(j.daily_pay)));
  c.appendChild(big);
  c.appendChild(el("div", [j.facility, j.area].filter(function(x){return !empty(x);}).join(" / "), "fac"));
  var sm = line("small", [WT[j.work_type] || j.work_type, join(j.specialties), join(j.duties), j.site,
    j.reasons.map(function(r){return r.detail;}).join("; ")]);
  sm.appendChild(link(j.url));
  c.appendChild(sm);
  return c;
}
function planCard(s){
  var c = el("div", null, "card");
  var big = el("div", null, "big");
  big.appendChild(el("span", s.date));
  big.appendChild(el("span", range(s.start, s.end) + (s.overnight ? "（翌日まで）" : "")));
  if (s.pay != null) big.appendChild(el("span", yen(s.pay)));
  c.appendChild(big);
  c.appendChild(el("div", s.facility, "fac"));
  var sm = line("small", [s.city, WT[s.work_type] || s.work_type, s.preferred ? "優先業務" : "", s.new_facility ? "新規施設" : ""]);
  sm.appendChild(link(s.url));
  c.appendChild(sm);
  return c;
}

// 案件一覧
var jobState = {key: "date", dir: 1}, open = {};
var _n = new Date(); var today = _n.getFullYear() + "-" + String(_n.getMonth() + 1).padStart(2, "0") + "-" + String(_n.getDate()).padStart(2, "0");  // 開いた日の日付
var sel = document.getElementById("f-site");
Array.from(new Set(D.jobs.map(function(j){return j.site;}))).sort().forEach(function(s){
  var o = el("option", s); o.value = s; sel.appendChild(o);
});
function jobText(j){
  return [j.facility, j.area, join(j.duties), join(j.specialties), j.reasons.map(function(r){return r.detail;}).join(" ")].join("\n").toLowerCase();
}
function detail(j, n){
  var tr = el("tr", null, "detail"), td = el("td"); td.colSpan = n;
  fillDetail(td, j);
  tr.appendChild(td); return tr;
}
function fillDetail(td, j){
  td.appendChild(el("h4", "根拠（evidence）"));
  td.appendChild(el("div", j.evidence || "（なし）"));
  td.appendChild(el("h4", "理由"));
  var ul = el("ul");
  j.reasons.forEach(function(r){ul.appendChild(el("li", "[" + r.kind + "] " + (r.criterion || "") + "：" + (r.detail || "")));});
  if (!j.reasons.length) ul.appendChild(el("li", "（なし）"));
  td.appendChild(ul);
}
function drawJobs(){
  var t = document.getElementById("t-jobs");
  var onlyPassed = document.getElementById("f-passed").checked;
  var onlyFuture = document.getElementById("f-future").checked;
  var site = sel.value, q = document.getElementById("f-q").value.trim().toLowerCase();
  var rows = D.jobs.filter(function(j){
    if (onlyPassed && !j.passed) return false;
    if (onlyFuture && j.date && j.date < today) return false;
    if (site && j.site !== site) return false;
    return !q || jobText(j).indexOf(q) >= 0;
  }).sort(sorter(JOB_COLS, jobState));
  head(t, JOB_COLS, jobState, drawJobs);
  var body = t.tBodies[0]; body.textContent = "";
  rows.forEach(function(j){
    var tr = el("tr", null, "job");
    JOB_COLS.forEach(function(c){tr.appendChild(cell(c, j));});
    tr.addEventListener("click", function(){open[j.url] = !open[j.url]; drawJobs();});
    body.appendChild(tr);
    if (open[j.url]) body.appendChild(detail(j, JOB_COLS.length));
  });
  var cards = document.getElementById("c-jobs"); cards.textContent = "";
  rows.forEach(function(j){
    var c = jobCard(j);
    c.addEventListener("click", function(){open[j.url] = !open[j.url]; drawJobs();});
    if (open[j.url]) {var m = el("div", null, "more"); fillDetail(m, j); c.appendChild(m);}
    cards.appendChild(c);
  });
  document.getElementById("count").textContent = rows.length + " / " + D.jobs.length + " 件を表示";
}
["f-passed", "f-future", "f-site", "f-q"].forEach(function(id){
  document.getElementById(id).addEventListener(id === "f-q" ? "input" : "change", drawJobs);
});

// 勤務プラン
var planState = {key: "date", dir: 1};
var shifts = [];
(P.days || []).forEach(function(d){d.shifts.forEach(function(s){shifts.push(Object.assign({date: d.date}, s));});});
function drawPlan(){
  var t = document.getElementById("t-plan");
  head(t, PLAN_COLS, planState, drawPlan);
  var body = t.tBodies[0]; body.textContent = "";
  var cards = document.getElementById("c-plan"); cards.textContent = "";
  shifts.slice().sort(sorter(PLAN_COLS, planState)).forEach(function(s){
    var tr = el("tr");
    PLAN_COLS.forEach(function(c){tr.appendChild(cell(c, s));});
    body.appendChild(tr);
    cards.appendChild(planCard(s));
  });
  if (!shifts.length && !document.getElementById("plan-empty")) { var m = el("div", "勤務プランはありません。", "empty"); m.id = "plan-empty"; document.getElementById("panel-plan").appendChild(m); }
}

// タブ
function show(which){
  ["jobs", "plan"].forEach(function(n){
    document.getElementById("panel-" + n).hidden = n !== which;
    document.getElementById("tab-" + n).setAttribute("aria-selected", String(n === which));
  });
}
document.getElementById("tab-jobs").addEventListener("click", function(){show("jobs");});
document.getElementById("tab-plan").addEventListener("click", function(){show("plan");});
drawJobs(); drawPlan();
</script>
</body>
</html>
"""
