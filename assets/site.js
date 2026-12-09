// 공용 스크립트: 데이터 JSON을 읽어 각 페이지를 채움
(function () {
  "use strict";

  const $ = (sel) => document.querySelector(sel);
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const num = (v, d = 2) => (v == null ? "–" : Number(v).toLocaleString("ko-KR", { minimumFractionDigits: d, maximumFractionDigits: d }));
  const dot = (iso) => (iso && iso.length >= 10 ? iso.slice(0, 10).replace(/-/g, ".") : iso || "");
  const md = (iso) => { const [, m, d] = iso.split("-"); return `${+m}/${+d}`; };

  async function load(path) {
    const res = await fetch(path, { cache: "no-cache" });
    if (!res.ok) throw new Error(path + " " + res.status);
    return res.json();
  }

  function fail(el, err) {
    if (!el) return;
    el.innerHTML = `<div class="empty">데이터를 불러오지 못했습니다. 파일을 직접 열었다면 로컬 서버나 GitHub Pages 주소로 열어 주세요. (${esc(err.message)})</div>`;
  }

  // 막대 차트 (SVG)
  function barChart(items, { unit = "", height = 200, width = 640 } = {}) {
    const W = Math.max(300, width), H = height, padL = 36, padB = 28, padT = 22, padR = 8;
    const max = Math.max(...items.map((i) => i.value), 1);
    const step = Math.pow(10, Math.floor(Math.log10(max)));
    const half = step / 2;
    const top = Math.ceil(max / half) * half;
    const iw = (W - padL - padR) / items.length;
    const bw = Math.min(56, iw * 0.55);
    const y = (v) => padT + (H - padT - padB) * (1 - v / top);
    let s = `<svg class="chart" viewBox="0 0 ${W} ${H}" role="img">`;
    for (let k = 0; k <= 2; k++) {
      const v = (top / 2) * k, yy = y(v);
      s += `<line class="grid" x1="${padL}" x2="${W - padR}" y1="${yy}" y2="${yy}"/>`;
      s += `<text x="${padL - 6}" y="${yy + 4}" text-anchor="end">${v}</text>`;
    }
    items.forEach((it, i) => {
      const cx = padL + iw * i + iw / 2, yy = y(it.value);
      s += `<rect class="bar" x="${cx - bw / 2}" y="${yy}" width="${bw}" height="${H - padB - yy}" rx="3" ${it.partial ? 'opacity="0.55"' : ""}><title>${esc(it.label)} ${it.value}${unit}</title></rect>`;
      s += `<text class="val" x="${cx}" y="${yy - 6}" text-anchor="middle">${it.value}<tspan class="u">${unit}</tspan></text>`;
      s += `<text x="${cx}" y="${H - 8}" text-anchor="middle">${esc(it.label)}</text>`;
    });
    return s + "</svg>";
  }

  // 꺾은선 차트 (공포탐욕 추이, 0~100 고정)
  function lineChart(points, { height = 180, width = 640 } = {}) {
    const W = Math.max(300, width), H = height, padL = 36, padB = 28, padT = 16, padR = 16;
    const n = points.length;
    const x = (i) => padL + (n === 1 ? (W - padL - padR) / 2 : ((W - padL - padR) * i) / (n - 1));
    const y = (v) => padT + (H - padT - padB) * (1 - v / 100);
    let s = `<svg class="chart" viewBox="0 0 ${W} ${H}" role="img">`;
    [0, 25, 50, 75, 100].forEach((v) => {
      s += `<line class="grid" x1="${padL}" x2="${W - padR}" y1="${y(v)}" y2="${y(v)}"/>`;
      s += `<text x="${padL - 6}" y="${y(v) + 4}" text-anchor="end">${v}</text>`;
    });
    if (n > 1) {
      const d = points.map((p, i) => `${i ? "L" : "M"}${x(i)},${y(p.value)}`).join(" ");
      s += `<path d="${d}" fill="none" stroke="var(--accent)" stroke-width="2"/>`;
    }
    const every = Math.max(1, Math.ceil(n / 8));
    points.forEach((p, i) => {
      s += `<circle cx="${x(i)}" cy="${y(p.value)}" r="3.5" fill="var(--accent)"><title>${dot(p.date)} ${p.value}</title></circle>`;
      if (i % every === 0 || i === n - 1) s += `<text x="${x(i)}" y="${H - 8}" text-anchor="middle">${md(p.date)}</text>`;
    });
    if (n) {
      const last = points[n - 1];
      s += `<text class="val" x="${x(n - 1)}" y="${y(last.value) - 8}" text-anchor="middle">${last.value}</text>`;
    }
    return s + "</svg>";
  }

  function fgLabel(v) {
    if (v == null) return "–";
    if (v < 25) return "극단적 공포";
    if (v < 45) return "공포";
    if (v <= 55) return "중립";
    if (v <= 75) return "탐욕";
    return "극단적 탐욕";
  }

  function change(o, d = 2) {
    if (!o || o.pct == null) return "";
    const cls = o.pct > 0 ? "up" : o.pct < 0 ? "down" : "";
    const sign = o.pct > 0 ? "+" : "";
    const pt = o.chg == null ? "" : `${sign}${num(o.chg, d)} · `;
    return `<span class="${cls}">${pt}${sign}${num(o.pct, 2)}%</span>`;
  }

  function pctOnly(o) {
    if (!o || o.pct == null) return "";
    const cls = o.pct > 0 ? "up" : o.pct < 0 ? "down" : "";
    return `<small class="${cls}">${o.pct > 0 ? "+" : ""}${num(o.pct, 2)}%</small>`;
  }

  // ---------- 러닝 ----------
  async function running() {
    let data;
    try { data = await load("data/running.json"); } catch (e) { fail($("#run-root"), e); return; }


    // 주간 목표: 갱신일 기준 이번 주(월~일)와 지난주의 '달린 날' 수
    const ref = new Date(data.updated + "T00:00:00");
    const monday = new Date(ref); monday.setDate(ref.getDate() - ((ref.getDay() + 6) % 7));
    const prevMonday = new Date(monday); prevMonday.setDate(monday.getDate() - 7);
    const iso = (d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
    const dates = data.runDates || data.runs.map((r) => r.date);
    const days = (from, to) => new Set(dates.filter((d) => d >= iso(from) && d < iso(to))).size;
    const nextMonday = new Date(monday); nextMonday.setDate(monday.getDate() + 7);
    const thisWeek = days(monday, nextMonday), lastWeek = days(prevMonday, monday);
    const goal = data.goal.perWeek;
    const mark = (n) => (n >= goal ? "달성" : `${goal - n}회 남음`);

    const thisMonth = data.monthly[data.monthly.length - 1];
    const yearKm = (data.years || []).find((y) => y.year === +data.updated.slice(0, 4))?.km || data.monthly.reduce((a, m) => a + m.km, 0);
    $("#run-stats").innerHTML = `
      <div class="stat"><div class="label">이번 주</div><div class="value">${thisWeek}번</div></div>
      <div class="stat"><div class="label">${+thisMonth.month.slice(5)}월</div><div class="value">${num(thisMonth.km, 1)}km</div></div>
      <div class="stat"><div class="label">올해</div><div class="value">${num(yearKm, 0)}km</div></div>
      <div class="stat"><div class="label">10km 최고</div><div class="value">45:58</div></div>`;

    $("#run-monthly").innerHTML = barChart(
      data.monthly.map((m) => ({ label: `${+m.month.slice(5)}`, value: Math.round(m.km), partial: m.partial })),
      { unit: "km", width: $("#run-monthly").clientWidth - 40 }
    );

    $("#run-races").innerHTML = data.races.map((r) => `
      <tr><td>${esc(r.date.length > 4 ? dot(r.date) : r.date)}</td><td>${esc(r.name)}${r.note ? `<small class="rnote">${esc(r.note)}</small>` : ""}</td><td>${esc(r.dist)}</td>
      <td class="num"><b>${esc(r.time)}</b></td></tr>`).join("");

    if ($("#run-cal") && data.days) {
      const days = data.days;
      let cur = new Date(data.updated + "T00:00:00"); cur.setDate(1);
      const first = new Date(Object.keys(days).sort()[0] + "T00:00:00"); first.setDate(1);
      const last = new Date(data.updated + "T00:00:00"); last.setDate(1);
      const draw = () => {
        const y = cur.getFullYear(), mo = cur.getMonth();
        const start = new Date(y, mo, 1), n = new Date(y, mo + 1, 0).getDate();
        const lead = (start.getDay() + 6) % 7;
        const key = (d) => `${y}-${String(mo + 1).padStart(2, "0")}-${String(d).padStart(2, "0")}`;
        let cells = "", wk = 0, km = 0, runs = 0, rows = "";
        const total = Math.ceil((lead + n) / 7) * 7;
        for (let i = 0; i < total; i++) {
          const d = i - lead + 1, inM = d >= 1 && d <= n, v = inM ? days[key(d)] : 0;
          if (v) { wk++; km += v; runs++; }
          const today = inM && key(d) === data.updated;
          const ty = inM && v ? (data.types || {})[key(d)] : "", hard = ["Tempo", "Threshold", "Anaerobic", "Sprint", "Race"].includes(ty);
          const short = { Recovery: "REC", Base: "BASE", "Aerobic Endurance": "AER", Tempo: "TEMPO", Threshold: "THR", Anaerobic: "ANA", Sprint: "SPR", Race: "RACE" }[ty] || ty;
          cells += `<div class="c${inM ? "" : " out"}${v ? (hard ? " on hard" : " on") : ""}${today ? " today" : ""}">${inM ? `<i>${d}</i>${v ? `<b>${v.toFixed(1)}<small>KM</small></b>${ty ? `<em><span class="full">${ty}</span><span class="short">${short}</span></em>` : ""}` : ""}` : ""}</div>`;
          if (i % 7 === 6) { rows += `<div class="wk">${cells}<div class="c sum">${wk ? wk + "회" : ""}</div></div>`; cells = ""; wk = 0; }
        }
        const prevOk = cur > first, nextOk = cur < last;
        $("#run-cal").innerHTML = `
          <div class="cal-head"><button type="button" data-d="-1" ${prevOk ? "" : "disabled"} aria-label="이전 달">‹</button>
          <b>${y}.${String(mo + 1).padStart(2, "0")}</b><span>${runs}회 · ${km.toFixed(1)}km</span>
          <button type="button" data-d="1" ${nextOk ? "" : "disabled"} aria-label="다음 달">›</button></div>
          <div class="wk dow">${["월","화","수","목","금","토","일"].map((x) => `<div class="c">${x}</div>`).join("")}<div class="c sum">주</div></div>${rows}
          <dl class="cal-key">
            <div><dt><span class="k"></span>RECOVERY<small>REC</small></dt><dd>숨이 편하고 대화가 쉬운 아주 가벼운 강도</dd></div>
            <div><dt><span class="k"></span>BASE</dt><dd>대화는 되지만 꾸준히 힘이 드는 강도. 몇 시간도 유지 가능</dd></div>
            <div><dt><span class="k hard"></span>TEMPO</dt><dd>하프·풀코스 페이스 근처. 빠르게 오래 버티는 강도</dd></div>
            <div><dt><span class="k hard"></span>THRESHOLD<small>THR</small></dt><dd>10K 페이스 근처. 힘들지만 30~60분은 유지되는 강도</dd></div>
            <div><dt><span class="k hard"></span>RACE</dt><dd>대회</dd></div>
          </dl>
          <p class="cal-src">라벨은 COROS가 러닝마다 매기는 Training Focus를 그대로 옮겼습니다. 설명은 COROS 강도 구간 기준입니다.</p>`;
        $("#run-cal").querySelectorAll("button[data-d]").forEach((b) => b.addEventListener("click", () => { cur.setMonth(cur.getMonth() + +b.dataset.d); draw(); }));
      };
      draw();
    }

    if ($("#run-certs")) {
      $("#run-certs").innerHTML = data.races.filter((r) => r.cert).map((r) =>
        `<a href="${esc(r.cert)}"><img src="${esc(r.cert)}" alt="${esc(r.name)} 기록증" loading="lazy">${esc(r.name)} ${esc(r.time)}</a>`).join("");
    }

    $("#run-recent").innerHTML = data.runs.map((r) => `
      <tr><td>${dot(r.date)}</td><td class="num">${num(r.km, 2)}km</td><td class="num">${esc(r.time || "–")}</td>
      <td class="num">${esc(r.pace ? r.pace + "/km" : "–")}</td></tr>`).join("");

    if (data.years && $("#run-years")) {
      $("#run-years").innerHTML = data.years.slice().reverse().map((y) => `
        <tr><td>${y.year}</td><td class="num">${num(y.km, 1)}km</td><td class="num">${y.runs}회</td>
        <td class="num">${esc(y.pace)}/km</td><td class="num">${num(y.longest, 1)}km</td></tr>`).join("");
    }

    const p = data.fitness.predictions;
    if ($("#run-pred")) $("#run-pred").innerHTML = Object.keys(p).map((k) =>
      `<div class="stat"><div class="label">${esc(k)}</div><div class="value">${esc(p[k])}</div></div>`).join("");
  }

  // ---------- 투자일기 ----------
  async function invest() {
    let m, ins;
    try { m = await load("data/market.json"); } catch (e) { fail($("#mkt-root"), e); return; }
    try { ins = await load("data/insights.json"); } catch (e) { ins = { posts: [] }; }

    const last = (f) => { for (let i = m.days.length - 1; i >= 0; i--) if (f(m.days[i])) return m.days[i]; return null; };
    const dk = last((x) => x.kr && x.kr.kospi && x.kr.kospi.close != null);
    const du = last((x) => x.us && x.us.sp500 && x.us.sp500.close != null);
    const dfx = last((x) => x.fx && x.fx.usdkrw && x.fx.usdkrw.close != null);
    const dfg = last((x) => x.fg && x.fg.value != null);
    const d = m.days[m.days.length - 1];
    $("#mkt-updated").textContent = `${dot(m.updated)} 기준 · 미국 지수는 정규장 마감, 코스피는 장 마감`;
    const card = (label, day, o, digits = 2) => day
      ? `<div class="stat"><div class="label">${label} · ${md(day.session || day.date)}</div><div class="value">${num(o.close, digits)}</div><div class="note">${change(o, digits)}</div></div>`
      : `<div class="stat"><div class="label">${label}</div><div class="value">–</div></div>`;
    $("#mkt-cards").innerHTML =
      card("코스피", dk && { session: dk.kr.session }, dk && dk.kr.kospi) +
      card("코스닥", dk && { session: dk.kr.session }, dk && dk.kr.kosdaq) +
      card("S&amp;P 500", du && { session: du.us.session }, du && du.us.sp500) +
      card("나스닥", du && { session: du.us.session }, du && du.us.nasdaq) +
      card("원/달러", dfx && { session: dfx.fx.session }, dfx && dfx.fx.usdkrw, 1);

    const memo = $("#mkt-memo");
    memo.textContent = d.note || "";
    memo.hidden = !d.note;

    const fg = dfg ? dfg.fg.value : null;
    $("#fg-gauge").innerHTML = `
      <div class="gauge"><div class="num">${fg ?? "–"}</div>
        <div style="flex:1"><div class="bar"><div class="pin" style="left:${fg ?? 50}%"></div></div>
        <div class="gauge-scale"><span>0 극단적 공포</span><span>50</span><span>극단적 탐욕 100</span></div></div></div>
      <p class="note">${fgLabel(fg)} · CNN Fear &amp; Greed · ${dfg ? md(dfg.fg.session) : ""}</p>`;
    $("#fg-chart").innerHTML = m.fgHistory.length > 1
      ? lineChart(m.fgHistory, { width: $("#fg-chart").clientWidth - 40 })
      : `<div class="empty">기록이 쌓이면 추이 그래프가 그려집니다.</div>`;

    $("#mkt-history").innerHTML = m.days.slice().reverse().map((x) => `
      <tr><td>${dot(x.date)}</td><td class="num">${num(x.kr?.kospi?.close)}<br>${pctOnly(x.kr?.kospi)}</td>
      <td class="num">${num(x.us?.sp500?.close)}<br>${pctOnly(x.us?.sp500)}</td>
      <td class="num">${num(x.fx?.usdkrw?.close, 1)}</td><td class="num">${x.fg?.value ?? "–"}</td></tr>`).join("");

    const posts = (ins.posts || []).slice().sort((a, b) => (a.date < b.date ? 1 : -1));
    if ($("#insights")) $("#insights").innerHTML = posts.length
      ? posts.map((p) => `<article class="post"><div class="date">${dot(p.date)}${(p.tags || []).map((t) => ` <span class="tag">${esc(t)}</span>`).join("")}</div>
          <h3>${esc(p.title)}</h3>${String(p.body || "").split(/\n{2,}/).map((para) => `<p>${esc(para)}</p>`).join("")}</article>`).join("")
      : `<div class="empty">아직 작성한 인사이트가 없습니다. <code>data/insights.json</code>의 <code>posts</code>에 날짜·제목·본문을 넣으면 여기에 최신순으로 표시됩니다.</div>`;
  }

  const page = document.body.dataset.page;
  if (page === "running") running();
  if (page === "invest") invest();
})();
