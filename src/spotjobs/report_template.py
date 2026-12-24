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
#gear{font-size:20px;line-height:1;padding:4px 10px;background:var(--card);color:var(--fg);border:1px solid var(--line);border-radius:6px;cursor:pointer}
.hrow{display:flex;justify-content:space-between;align-items:center;gap:8px}
dialog#dlg-cond{position:fixed;inset:0 0 0 auto;margin:0;width:min(480px,100vw);height:100vh;max-width:none;max-height:none;border:none;border-left:1px solid var(--line);background:var(--card);color:var(--fg);padding:12px 16px;overflow:auto}
dialog#dlg-cond::backdrop{background:rgba(0,0,0,.4)}
.sec{font-size:15px;margin:4px 0 0}
.note{margin:2px 0 8px;color:var(--muted);font-size:12px}
.it{margin:0 0 8px;padding:8px 10px;border:1px solid var(--line);border-radius:6px;background:var(--bg)}
.it .kv{margin:2px 0 0 12px;color:var(--muted);word-break:break-all}
.it summary{cursor:pointer;margin-top:4px;min-height:36px;display:flex;align-items:center}
.it .ih{display:flex;flex-wrap:wrap;align-items:center;gap:4px 8px;margin-bottom:4px}
.chips{display:flex;flex-wrap:wrap;gap:4px}
.chip{display:inline-block;padding:0 8px;border-radius:10px;font-size:12px;background:var(--hl);border:1px solid var(--line);word-break:break-all}
.badge.req{background:var(--ngbg);color:var(--ng)}
.badge.bon{background:var(--hl);color:var(--accent);border:1px solid var(--accent)}
.w{color:var(--muted);font-size:12px}
dl.dl{display:grid;grid-template-columns:minmax(6em,max-content) 1fr;gap:3px 12px;margin:0}
dl.dl dt{color:var(--muted)}
dl.dl dd{margin:0;min-width:0}
dl.dl dl.dl{padding:2px 0 2px 8px;border-left:2px solid var(--line)}
.common{margin:4px 0 8px;display:flex;flex-wrap:wrap;align-items:center;gap:4px 8px}
.dhead{display:flex;justify-content:space-between;align-items:center;margin-bottom:8px}
.dhead button{font:inherit;padding:4px 10px;background:var(--card);color:var(--fg);border:1px solid var(--line);border-radius:6px;cursor:pointer}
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
.filters input[type=number],.filters input[type=text]{font:inherit;padding:3px 6px;background:var(--bg);color:var(--fg);border:1px solid var(--line);border-radius:4px}
.filters input[type=number]{width:7em}
.filters button{font:inherit;padding:3px 10px;background:var(--card);color:var(--fg);border:1px solid var(--line);border-radius:4px;cursor:pointer}
.adv{margin-bottom:8px;display:flex;flex-direction:column;gap:6px}
.adv details{border:1px solid var(--line);border-radius:4px;padding:4px 8px}
.adv summary{cursor:pointer}
.pref{margin:6px 0 2px;font-weight:600}
.prefg{border:1px solid var(--line);border-radius:4px;padding:2px 8px;margin:4px 0}
.prefg>summary{cursor:pointer;display:flex;flex-wrap:wrap;align-items:center;gap:4px 12px;font-weight:600}
.prefg .n{font-weight:400;color:var(--muted)}
.prefg .tg{font:inherit;padding:1px 8px;background:var(--card);color:var(--fg);border:1px solid var(--line);border-radius:4px;cursor:pointer}
.sumline{display:block;width:100%;text-align:left;font:inherit;padding:6px 10px;margin-bottom:8px;background:var(--hl);color:var(--fg);border:1px solid var(--line);border-radius:4px;cursor:pointer}
.sumline::before{content:"条件: ";color:var(--muted)}
.sumline::after{content:" ›";color:var(--accent)}
.cities{display:flex;flex-wrap:wrap;gap:2px 14px}
.cities label{display:flex;align-items:center;gap:4px}
.payrow{display:flex;flex-wrap:wrap;gap:4px 12px;align-items:center}
.payrow b{min-width:3em}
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
nav button{padding:10px 14px;min-height:44px;flex:1}
#gear,.dhead button{min-height:44px;min-width:44px}
dialog#dlg-cond{width:100vw;border-left:none}
dl.dl{grid-template-columns:1fr;gap:0}
dl.dl dt{margin-top:4px}
.sumline{min-height:44px}
.prefg .tg{min-height:36px;padding:4px 12px;font-size:14px}
.prefg>summary{min-height:44px}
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
.filters input[type=text],.filters input[type=number],.filters button,.adv input[type=number],.adv input[type=text],.adv button,.adv select{min-height:44px;font-size:16px;padding:6px 10px;border-radius:6px}
.adv summary{min-height:44px;display:flex;align-items:center}
.cities label,.payrow label{min-height:44px}
.adv input[type=checkbox]{width:22px;height:22px}
.adv input[type=number]{width:8em}
.count{margin-left:0}
}
</style>
</head>
<body>
<header>
<div class="hrow"><h1>スポットバイト案件レポート</h1><button type="button" id="gear" aria-label="巡回・足切りの条件">⚙</button></div>
<div class="stats" id="stats"></div>
</header>
<nav role="tablist">
<button role="tab" id="tab-jobs" aria-selected="true">案件一覧</button>
<button role="tab" id="tab-plan" aria-selected="false">勤務プラン</button>
<button role="tab" id="tab-filter" aria-selected="false">絞り込み</button>
</nav>
<main>
<section class="panel" id="panel-jobs">
<button type="button" class="sumline" id="sumline" aria-label="絞り込みを開く"></button>
<div class="filters">
<input type="search" id="f-q" placeholder="施設・地域・業務・診療科・理由">
<span class="count" id="count"></span>
</div>
<div class="sortbar" id="s-jobs"></div>
<div class="scroll"><table id="t-jobs"><thead></thead><tbody></tbody></table></div>
<div class="cards" id="c-jobs"></div>
</section>
<section class="panel" id="panel-filter" hidden>
<h2 class="sec">表示の絞り込み</h2>
<p class="note">この端末（ブラウザ）ごとに保存されます。</p>
<div class="filters">
<label><input type="checkbox" id="f-passed" checked> 通過のみ</label>
<label><input type="checkbox" id="f-future" checked> 今日以降のみ</label>
<label>サイト <select id="f-site"><option value="">すべて</option></select></label>
</div>
<div class="adv">
<details id="d-cities" open><summary id="d-cities-sum">区市</summary><div id="f-cities"></div></details>
<details id="d-pay" open><summary>金額（同じ形態の中ではどちらかを満たせば表示）</summary><div id="f-pay"></div></details>
<div class="filters">
<input type="text" id="v-name" placeholder="保存名" aria-label="保存名">
<button type="button" id="v-save">保存</button>
<select id="v-list" aria-label="保存した検索"><option value="">保存した検索</option></select>
<button type="button" id="v-del">削除</button>
<button type="button" id="v-reset">初期値に戻す</button>
<span id="v-msg" role="status"></span>
</div>
</div>
</section>
<dialog id="dlg-cond" aria-label="巡回・足切りの条件">
<div class="dhead"><b>巡回・足切りの条件（読み取り専用）</b><button type="button" id="dlg-close" aria-label="閉じる">✕</button></div>
<h2 class="sec">巡回の条件</h2>
<p class="note">変更は config/sites.json を編集します。</p>
<div id="ro-crawl"></div>
<h2 class="sec">足切りの条件</h2>
<p class="note">変更は config/criteria.json を編集します。</p>
<div id="ro-crit"></div>
</dialog>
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
// 絞り込みの状態と保存（localStorage は端末ごと。使えなくても表示は動く）
var CFG = D.config || {}, LAST_KEY = "spotjobs.report.last", SAVED_KEY = "spotjobs.report.saved";
var PAY_TYPES = ["day", "night_duty", "home_call"];
function lsGet(k){try {return JSON.parse(window.localStorage.getItem(k));} catch (e) {return null;}}
function lsSet(k, v){try {window.localStorage.setItem(k, JSON.stringify(v)); return true;} catch (e) {return false;}}
function edited(){document.getElementById("v-list").value = ""; drawJobs();}
function sumText(){
  var a = [];
  a.push(fs.passed ? "通過のみ" : "通過以外も");
  if (fs.future) a.push("今日以降");
  if (fs.site) a.push(fs.site);
  if (cityBoxes.length) a.push(fs.cities.length ? "区市 " + fs.cities.length + "/" + cityBoxes.length : "区市 すべて");
  PAY_TYPES.forEach(function(t){
    var f = fs.pay[t], b = [];
    if (f.h != null) b.push("時給≥" + f.h.toLocaleString("ja-JP"));
    if (f.t != null) b.push("総額≥" + f.t.toLocaleString("ja-JP"));
    if (b.length) a.push(WT[t] + " " + b.join("/"));
  });
  return a.join("・");
}
function cityKey(j){return (j.prefecture || "") + "/" + j.city;}
function numOrNull(v){if (v == null || v === "") return null; var n = Number(v); return isFinite(n) ? n : null;}
function defaultPay(){
  var p = {}, src = CFG.pay_filters || {};
  PAY_TYPES.forEach(function(t){var o = src[t] || {}; p[t] = {h: numOrNull(o.min_hourly), t: numOrNull(o.min_total)};});
  return p;
}
function defaultState(){return {passed: true, future: true, site: "", q: "", cities: [], pay: defaultPay()};}
function normState(o){
  var d = defaultState();
  if (!o || typeof o !== "object") return d;
  if (typeof o.passed === "boolean") d.passed = o.passed;
  if (typeof o.future === "boolean") d.future = o.future;
  if (typeof o.site === "string") d.site = o.site;
  if (typeof o.q === "string") d.q = o.q;
  if (Array.isArray(o.cities)) d.cities = o.cities.filter(function(c){return typeof c === "string";});
  if (o.pay && typeof o.pay === "object") PAY_TYPES.forEach(function(t){
    var x = o.pay[t]; if (x && typeof x === "object") d.pay[t] = {h: numOrNull(x.h), t: numOrNull(x.t)};
  });
  return d;
}
var fs = normState(lsGet(LAST_KEY));
var saved = (function(){
  var r = Object.create(null), s = lsGet(SAVED_KEY);
  if (s && typeof s === "object" && !Array.isArray(s)) Object.keys(s).forEach(function(k){
    if (Object.prototype.hasOwnProperty.call(s, k)) r[k] = s[k];
  });
  return r;
})();
var cityBoxes = [], prefAll = [], payInputs = {};
function cityList(){
  var m = {};
  D.jobs.forEach(function(j){
    if (empty(j.city)) return;
    var p = j.prefecture || "";
    m[p] = m[p] || {};
    m[p][j.city] = (m[p][j.city] || 0) + 1;
  });
  return m;
}
function buildFilters(){
  var box = document.getElementById("f-cities"), m = cityList();
  Object.keys(m).sort().forEach(function(p){
    var pl = p || "（都道府県不明）", total = 0;
    var g = el("details", null, "prefg"); g.open = true;
    var sm = el("summary"), cnt = el("span", "", "n"), tg = el("button", "すべて選択", "tg"); tg.type = "button";
    sm.appendChild(el("span", pl)); sm.appendChild(cnt); sm.appendChild(tg); g.appendChild(sm);
    var wrap = el("div", null, "cities"), mine = [];
    Object.keys(m[p]).sort().forEach(function(c){
      var cb = el("input"); cb.type = "checkbox"; cb.value = p + "/" + c; total += m[p][c];
      var l = el("label"); l.appendChild(cb); l.appendChild(document.createTextNode(c + "（" + m[p][c] + "）"));
      cb.addEventListener("change", function(){fs.cities = readCities(); edited();});
      wrap.appendChild(l); cityBoxes.push(cb); mine.push(cb);
    });
    tg.addEventListener("click", function(e){
      e.preventDefault(); e.stopPropagation();
      var on = !mine.every(function(cb){return cb.checked;});
      mine.forEach(function(cb){cb.checked = on;});
      fs.cities = readCities(); edited();
    });
    prefAll.push({tg: tg, cnt: cnt, boxes: mine, total: total});
    g.appendChild(wrap); box.appendChild(g);
  });
  if (!cityBoxes.length) box.appendChild(el("div", "区市の情報がある案件がありません。", "empty"));
  var pay = document.getElementById("f-pay");
  PAY_TYPES.forEach(function(t){
    var row = el("div", null, "payrow"); row.appendChild(el("b", WT[t]));
    var o = {};
    [["h", "実質時給 ≥", 1000], ["t", "総額 ≥", 5000]].forEach(function(f){
      var l = el("label"), i = el("input"); i.type = "number"; i.min = "0"; i.step = String(f[2]); i.inputMode = "numeric";
      l.appendChild(document.createTextNode(f[1] + " ")); l.appendChild(i); row.appendChild(l);
      i.addEventListener("input", function(){fs.pay[t][f[0]] = numOrNull(i.value); edited();});
      o[f[0]] = i;
    });
    payInputs[t] = o; pay.appendChild(row);
  });
}
function readCities(){return cityBoxes.filter(function(cb){return cb.checked;}).map(function(cb){return cb.value;});}
function applyState(){
  document.getElementById("f-passed").checked = fs.passed;
  document.getElementById("f-future").checked = fs.future;
  var known = Array.from(sel.options).some(function(o){return o.value === fs.site;});
  sel.value = known ? fs.site : ""; fs.site = sel.value;
  document.getElementById("f-q").value = fs.q;
  var have = cityBoxes.map(function(cb){return cb.value;});
  fs.cities = fs.cities.filter(function(c){return have.indexOf(c) >= 0;});
  cityBoxes.forEach(function(cb){cb.checked = fs.cities.indexOf(cb.value) >= 0;});
  PAY_TYPES.forEach(function(t){
    ["h", "t"].forEach(function(k){var v = fs.pay[t][k]; payInputs[t][k].value = v == null ? "" : String(v);});
  });
}
function syncPrefAll(){
  prefAll.forEach(function(p){
    var n = p.boxes.filter(function(cb){return cb.checked;}).length;
    p.tg.textContent = n === p.boxes.length ? "すべて解除" : "すべて選択";
    p.cnt.textContent = n + " / " + p.boxes.length + " 区市・" + p.total + " 件";
  });
  var n = fs.cities.length;
  document.getElementById("d-cities-sum").textContent = "区市" + (n ? "（" + n + " 件選択中）" : "（すべて）");
}
function payOk(j){
  var f = fs.pay[j.work_type];
  if (!f || (f.h == null && f.t == null)) return true;
  var conds = [[f.h, j.effective_hourly], [f.t, j.total_pay]].filter(function(c){return c[0] != null;});
  // 値のある条件のうち、どれかを満たす・どれかが不明なら残す。全部が下限未満のときだけ除外
  return conds.some(function(c){return c[1] == null || c[1] >= c[0];});
}
function refreshSaved(selected){
  var s = document.getElementById("v-list"); s.textContent = "";
  var o0 = el("option", "保存した検索"); o0.value = ""; s.appendChild(o0);
  Object.keys(saved).sort().forEach(function(n){var o = el("option", n); o.value = n; s.appendChild(o);});
  s.value = selected && saved[selected] ? selected : "";
}
function drawJobs(){
  var t = document.getElementById("t-jobs");
  fs.passed = document.getElementById("f-passed").checked;
  fs.future = document.getElementById("f-future").checked;
  fs.site = sel.value; fs.q = document.getElementById("f-q").value;
  lsSet(LAST_KEY, fs);
  syncPrefAll();
  document.getElementById("sumline").textContent = sumText();
  var onlyPassed = fs.passed, onlyFuture = fs.future;
  var site = fs.site, q = fs.q.trim().toLowerCase();
  var rows = D.jobs.filter(function(j){
    if (onlyPassed && !j.passed) return false;
    if (onlyFuture && j.date && j.date < today) return false;
    if (site && j.site !== site) return false;
    if (fs.cities.length && fs.cities.indexOf(cityKey(j)) < 0) return false;
    if (!payOk(j)) return false;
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
  document.getElementById(id).addEventListener(id === "f-q" ? "input" : "change", edited);
});
buildFilters(); applyState(); refreshSaved("");
document.getElementById("v-save").addEventListener("click", function(){
  var n = document.getElementById("v-name").value.trim();
  if (!n) return;
  saved[n] = JSON.parse(JSON.stringify(fs));
  var ok = lsSet(SAVED_KEY, saved); refreshSaved(n);
  document.getElementById("v-msg").textContent = ok ? "" : "この端末では保存できません";
});
document.getElementById("v-list").addEventListener("change", function(){
  var n = this.value;
  if (!n || !saved[n]) return;
  fs = normState(saved[n]); document.getElementById("v-name").value = n; applyState(); drawJobs();
});
document.getElementById("v-del").addEventListener("click", function(){
  var n = document.getElementById("v-list").value;
  if (!n) return;
  delete saved[n];
  document.getElementById("v-msg").textContent = lsSet(SAVED_KEY, saved) ? "" : "この端末では保存できません";
  refreshSaved("");
});
document.getElementById("v-reset").addEventListener("click", function(){
  fs = defaultState(); applyState(); refreshSaved(""); drawJobs();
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

// 巡回・足切りの条件（読み取り専用。textContent のみ）
var CRIT_NAMES = {availability: "勤務可能日時", work_types: "勤務形態", pay: "報酬", location: "場所", specialties: "診療科",
  duties: "業務", ng_keywords: "NG キーワード", ng_facilities: "NG 施設", planning: "勤務プランの設定", score_threshold: "スコアの閾値"};
var KEY_NAMES = {weekdays: "曜日", holidays: "祝日", time_ranges: "時間帯", available_dates: "勤務可能日", ng_dates: "NG 日",
  allowed: "許可", ng: "NG", preferred: "優先", min_hourly: "最低時給", min_daily: "最低日給",
  ng_hourly_at_or_below: "時給この額以下は不可", transport_required: "交通費必須", areas: "地域", max_travel_min: "最大移動時間（分）",
  ng_requires_specialist: "専門医必須の案件は不可", max_patients: "最大患者数", ambulance_max: "救急車上限", sleep_expected: "寝当直",
  values: "値", score_threshold: "スコアの閾値", facility_penalty_yen: "新施設のペナルティ（円）", known_facilities: "勤務中の施設",
  min_gap_same_city_min: "同じ区市の間隔（分）", min_gap_other_min: "別の区市の間隔（分）", preferred_bonus_yen: "優先業務の加算（円）"};
var VAL_NAMES = {mon: "月", tue: "火", wed: "水", thu: "木", fri: "金", sat: "土", sun: "日",
  day: "日勤", night_duty: "当直", home_call: "宅直"};
var YEN_KEYS = ["min_hourly", "min_daily", "ng_hourly_at_or_below", "facility_penalty_yen", "preferred_bonus_yen"];
function blank(v){
  if (v == null || v === "") return true;
  if (Array.isArray(v)) return v.length === 0;
  if (typeof v === "object") return Object.keys(v).every(function(k){return blank(v[k]);});
  return false;
}
function chips(items){
  var d = el("div", null, "chips");
  items.forEach(function(t){d.appendChild(el("span", t, "chip"));});
  return d;
}
function prim(v){return v == null || typeof v !== "object";}
function scalarText(key, v){
  if (v === true) return "はい";
  if (v === false) return "いいえ";
  if (typeof v === "number" && YEN_KEYS.indexOf(key) >= 0) return Math.round(v).toLocaleString("ja-JP") + "円";
  if (typeof v === "number") return v.toLocaleString("ja-JP");
  return Object.prototype.hasOwnProperty.call(VAL_NAMES, v) ? VAL_NAMES[v] : String(v);
}
function valNode(key, v){
  if (Array.isArray(v)) {
    var xs = v.filter(function(x){return !blank(x);});
    if (xs.every(prim)) return chips(xs.map(function(x){return scalarText(key, x);}));
    var d = el("div");
    xs.forEach(function(x){d.appendChild(prim(x) ? el("div", scalarText(key, x)) : defList(x));});
    return d;
  }
  if (v && typeof v === "object") return defList(v);
  return el("span", scalarText(key, v));
}
function defList(o, skip){
  var dl = el("dl", null, "dl");
  Object.keys(o).forEach(function(k){
    if ((skip || []).indexOf(k) >= 0 || blank(o[k])) return;
    dl.appendChild(el("dt", KEY_NAMES[k] || k));
    var dd = el("dd"); dd.appendChild(valNode(k, o[k])); dl.appendChild(dd);
  });
  return dl;
}
function splitLabel(l){
  var i = (l || "").indexOf("／"), a = i < 0 ? (l || "") : l.slice(0, i), f = i < 0 ? "" : l.slice(i + 1);
  return {regions: a.split("・").map(function(x){return x.trim();}).filter(Boolean), filter: f.trim()};
}
function buildReadonly(){
  var cb = document.getElementById("ro-crawl"), cr = CFG.crawl || [];
  if (!cr.length) cb.appendChild(el("div", "対象サイトの情報がありません。", "empty"));
  var parsed = cr.map(function(s){return splitLabel(s.search_label);});
  var key0 = parsed.length ? parsed[0].regions.join("・") : "";
  var common = parsed.length > 0 && key0 && parsed.every(function(p){return p.regions.join("・") === key0;});
  if (common) {
    var row = el("div", null, "common"); row.appendChild(el("b", "対象地域"));
    row.appendChild(chips(parsed[0].regions)); cb.appendChild(row);
  }
  cr.forEach(function(s, i){
    var card = el("div", null, "it"), h = el("div", null, "ih"); h.appendChild(el("b", s.name || "")); card.appendChild(h);
    var dl = el("dl", null, "dl"), p = parsed[i];
    function add(t, node){dl.appendChild(el("dt", t)); var dd = el("dd"); dd.appendChild(node); dl.appendChild(dd);}
    if (!common && p.regions.length) add("地域", chips(p.regions));
    add("絞り込み", el("span", p.filter || "—"));
    add("最大ページ", el("span", s.max_pages == null ? "—" : String(s.max_pages)));
    add("間隔", el("span", s.min_interval_sec == null ? "—" : s.min_interval_sec + " 秒以上"));
    card.appendChild(dl);
    var urls = s.search_urls || [];
    if (urls.length) {
      var dt = el("details"); dt.appendChild(el("summary", "検索 URL（" + urls.length + " 件）"));
      urls.forEach(function(u){dt.appendChild(el("div", u, "kv"));});
      card.appendChild(dt);
    }
    cb.appendChild(card);
  });
  var kb = document.getElementById("ro-crit"), c = CFG.criteria || {}, n = 0;
  Object.keys(c).forEach(function(k){
    var v = c[k];
    if (blank(v)) return;
    var card = el("div", null, "it"), h = el("div", null, "ih");
    h.appendChild(el("b", CRIT_NAMES[k] || k));
    if (v && typeof v === "object" && !Array.isArray(v)) {
      if (v.mode === "required") h.appendChild(el("span", "必須", "badge req"));
      else if (v.mode === "bonus") h.appendChild(el("span", "加点", "badge bon"));
      if (v.weight != null) h.appendChild(el("span", "weight " + v.weight, "w"));
      card.appendChild(h); card.appendChild(defList(v, ["mode", "weight"]));
    } else {
      card.appendChild(h); card.appendChild(valNode(k, v));
    }
    kb.appendChild(card); n++;
  });
  if (!n) kb.appendChild(el("div", "判定する条件がありません。", "empty"));
}
buildReadonly();

// タブ
var TAB_KEY = "spotjobs.report.tab", TABS = ["jobs", "plan", "filter"];
function show(which, keep){
  if (TABS.indexOf(which) < 0) which = "jobs";
  TABS.forEach(function(n){
    document.getElementById("panel-" + n).hidden = n !== which;
    document.getElementById("tab-" + n).setAttribute("aria-selected", String(n === which));
  });
  if (!keep) lsSet(TAB_KEY, which);
}
TABS.forEach(function(n){document.getElementById("tab-" + n).addEventListener("click", function(){show(n);});});
var dlg = document.getElementById("dlg-cond");
function openCond(){if (typeof dlg.showModal === "function") {if (!dlg.open) dlg.showModal();} else dlg.setAttribute("open", "");}
document.getElementById("sumline").addEventListener("click", function(){show("filter");});
document.getElementById("gear").addEventListener("click", openCond);
document.getElementById("dlg-close").addEventListener("click", function(){if (typeof dlg.close === "function") dlg.close(); else dlg.removeAttribute("open");});
drawJobs(); drawPlan();
(function(){var t = lsGet(TAB_KEY); if (TABS.indexOf(t) >= 0) show(t, true);})();
</script>
</body>
</html>
"""
