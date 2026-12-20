"use strict";
const $ = (id) => document.getElementById(id);
const state = { job: null, report: null, payload: null, started: 0, timer: null, source: null };

/* ---------- helpers ---------- */
function el(tag, cls, text) {
  const n = document.createElement(tag);
  if (cls) n.className = cls;
  if (text !== undefined && text !== null) n.textContent = String(text);
  return n;
}
function short(h) { return h ? h.slice(0, 20) + "…" + h.slice(-8) : "—"; }
function fmtTime(sec) { return sec.toFixed(2) + "s"; }
function gateClass(gate) {
  if (gate === "NO_RECOVERY_REQUIRED_BY_ANCESTRY") return "teal";
  if (gate === "MANUAL_REVIEW_OF_UNMERGED_HISTORY") return "amber";
  return "gray";
}
function gateLabel(gate) { return (gate || "UNKNOWN").replaceAll("_", " "); }
function describeItem(x) {
  if (x === null || x === undefined) return "";
  if (typeof x === "string" || typeof x === "number") return String(x);
  try {
    if (x.path) return x.path + (x.change ? "  [" + x.change + "]" : x.status ? "  [" + x.status + "]" : "");
    if (x.file) return String(x.file);
    return JSON.stringify(x);
  } catch (_) { return String(x); }
}

/* ---------- status / telemetry ---------- */
function setPill(kind, text) {
  const p = $("statusPill");
  p.className = "pill" + (kind ? " " + kind : "");
  p.querySelector("span").textContent = text;
}
function logLine(tag, text, cls) {
  const box = $("log");
  const empty = box.querySelector(".log-empty");
  if (empty) empty.remove();
  const row = el("div", "ln");
  const t = (Date.now() - state.started) / 1000;
  row.appendChild(el("span", "ts", t.toFixed(2) + "s"));
  row.appendChild(el("span", "st " + (cls || ""), tag));
  row.appendChild(el("span", "msg", text));
  box.appendChild(row);
  while (box.children.length > 420) box.removeChild(box.firstChild);
  box.scrollTop = box.scrollHeight;
}
function tickTimer() {
  if (!state.started) return;
  $("timer").textContent = ((Date.now() - state.started) / 1000).toFixed(1) + "s elapsed";
}
function stepEl(i) { return document.querySelector('#steps li[data-step="' + i + '"]'); }
function markStep(i, cls) {
  const node = stepEl(i);
  if (!node) return;
  node.classList.remove("active", "done", "fail");
  if (cls) node.classList.add(cls);
}

/* ---------- run ---------- */
async function startRun() {
  if (state.source) { state.source.close(); state.source = null; }
  $("runBtn").disabled = true;
  $("verifyBtn").disabled = true;
  $("forgeBtn").disabled = true;
  $("restoreBtn").disabled = true;
  $("restoreOut").innerHTML = '<div class="hint">Run the analysis, then distil its verified bundle into working structure.</div>';
  $("proofOut").innerHTML = "";
  $("exhibitLink").classList.add("hidden");
  $("log").innerHTML = "";
  $("graphEmpty").hidden = false;
  var repoPath = ($("repoPath") && $("repoPath").value || "").trim();
  $("graphEmpty").textContent = repoPath ? "Executing official tools on the local repository (read-only)…" : "Executing official tools on a fresh synthetic repository…";
  for (let i = 0; i < 5; i++) markStep(i, "");
  state.report = null; state.payload = null; state.started = Date.now();
  tickTimer();
  clearInterval(state.timer);
  state.timer = setInterval(tickTimer, 100);
  setPill("running", "running");
  $("runMeta").textContent = "Running in a private scratch directory — streaming real events from the official workflow.";
  logLine("sys", "requesting run…", "warn");
  let res;
  try {
    const r = await fetch("/api/run", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ repo: repoPath }) });
    res = await r.json();
  } catch (err) {
    finishRun(false, "could not reach console server: " + err);
    return;
  }
  if (!res.id) { finishRun(false, res.error || "server did not return a job id"); return; }
  state.job = res.id;
  const source = new EventSource("/api/events?id=" + encodeURIComponent(res.id));
  state.source = source;
  source.onmessage = (msg) => {
    let ev;
    try { ev = JSON.parse(msg.data); } catch (_) { return; }
    handleEvent(ev);
  };
  source.onerror = () => {
    if (!state.finished) logLine("sys", "event stream interrupted", "err");
  };
}

function handleEvent(ev) {
  if (ev.type === "step") {
    const label = ev.label || ("step " + ev.step);
    if (ev.step === 0 || ev.step === 1) {
      if (ev.status === "start") {
        markStep(ev.step, "active");
        logLine("start", label, "warn");
      } else {
        if (ev.rc === undefined || ev.rc === 0) markStep(ev.step, "done");
        else markStep(ev.step, "fail");
        logLine("done", label + (ev.seconds ? "  (" + fmtTime(ev.seconds) + ")" : "") + (ev.rc !== undefined ? "  rc=" + ev.rc : ""), ev.rc ? "err" : "ok");
        if (ev.detail) logLine("info", ev.detail, "");
      }
    } else {
      markStep(ev.step, "done");
      logLine("file", label + (ev.file ? " · " + ev.file : ""), "ok");
    }
  } else if (ev.type === "log") {
    logLine("tool", ev.line, "");
  } else if (ev.type === "workflow") {
    logLine("info", "workflow.json received · success=" + ev.workflow.success, ev.workflow.success ? "ok" : "err");
  } else if (ev.type === "error") {
    logLine("error", ev.message, "err");
  } else if (ev.type === "done") {
    finishRun(!!ev.success, null, ev);
  }
}

async function finishRun(success, failure, ev) {
  state.finished = true;
  clearInterval(state.timer);
  if (state.source) { state.source.close(); state.source = null; }
  $("runBtn").disabled = false;
  $("runBtn").textContent = "▶ Run live analysis";
  var secs = ev && ev.seconds ? fmtTime(ev.seconds) : (state.startedAt ? fmtTime((Date.now() - state.startedAt) / 1000) : "");
  if (secs) $("timer").textContent = secs + " total";
  if (failure) {
    setPill("error", "error");
    logLine("error", failure, "err");
    $("graphEmpty").textContent = "Run failed — see telemetry.";
    $("runMeta").textContent = "Run failed: " + failure;
    return;
  }
  if (!success) {
    setPill("error", "failed");
    $("runMeta").textContent = "The workflow reported a failure after " + (secs || "a few seconds") + ". Inspect telemetry for the exact tool output.";
    $("graphEmpty").textContent = "The run did not finish — see telemetry.";
    return;
  }
  setPill("done", "verified");
  $("runMeta").textContent = "Run complete. Evidence bundle committed atomically; receipt states native_execution_verified=false and authority_attested=false.";
  logLine("sys", "loading committed bundle (read-only)…", "warn");
  const r = await fetch("/api/report?id=" + encodeURIComponent(state.job));
  const payload = await r.json();
  if (!payload.ready) { logLine("error", "committed bundle missing", "err"); return; }
  state.payload = payload;
  state.report = payload.report;
  $("verifyBtn").disabled = false;
  $("forgeBtn").disabled = false;
  $("restoreBtn").disabled = false;
  populate(payload);
}

/* ---------- populate ---------- */
function populate(p) {
  const d = p.digests;
  $("dReport").textContent = short(d.report); $("dReport").title = d.report;
  $("dReceipt").textContent = short(d.receipt); $("dReceipt").title = d.receipt;
  $("dCommit").textContent = short(d.commit); $("dCommit").title = d.commit;
  $("dMarker").textContent = short(d.marker || "—"); $("dMarker").title = d.marker || "";
  if (d.marker) $("dMarker").textContent = short(d.marker);
  $("dMarker").textContent = d.marker ? short(d.marker) : "not found";
  if (p.exhibit) {
    $("exhibitLink").href = "/api/exhibit?id=" + encodeURIComponent(state.job);
    $("exhibitLink").classList.remove("hidden");
  }
  populateFacts(p);
  setupGraph(p.report);
  logLine("sys", "observatory ready · " + p.report.branches.length + " branches · " + p.report.branch_count_excluding_baseline + " non-baseline", "ok");
}
function setFact(idx, label, value, kind, note) {
  const card = $("factGrid").children[idx];
  card.querySelector("label").textContent = label;
  const b = card.querySelector("b");
  b.className = kind;
  b.textContent = value;
  if (note) card.querySelector("small").textContent = note;
}
function populateFacts(p) {
  const rc = p.receipt || {};
  const report = p.report || {};
  const has = (k) => Object.prototype.hasOwnProperty.call(rc, k);
  setFact(0, "native_execution_verified",
    has("native_execution_verified") ? String(rc.native_execution_verified) : "not asserted",
    has("native_execution_verified") && rc.native_execution_verified === true ? "true" : "false",
    "the receipt never claims more than it can prove");
  setFact(1, "authority_attested",
    has("authority_attested") ? String(rc.authority_attested) : "not asserted",
    has("authority_attested") && rc.authority_attested === true ? "true" : "false",
    "human authority is never inferred");
  const c = report.constraints || {};
  setFact(2, "repository constraints", JSON.stringify(c), "true", "the census only reads Git objects");
  const gates = {};
  (report.branches || []).forEach((b) => { gates[b.recovery_review_gate] = (gates[b.recovery_review_gate] || 0) + 1; });
  const auto = (report.branches || []).some((b) => b.auto_merge_authorized !== false || b.auto_delete_authorized !== false);
  setFact(3, "auto_merge / auto_delete", auto ? "VIOLATION" : "false / false", auto ? "false" : "true",
    Object.entries(gates).map(([k, v]) => v + " × " + gateLabel(k)).join(" · "));
}

/* ---------- observatory (canvas, projected 3D) ---------- */
const G = {
  nodes: [], edges: [], yaw: 0.55, pitch: -0.32, zoom: 1, dragging: false, moved: 0,
  lastX: 0, lastY: 0, hover: null, selected: null, canvas: null, ctx: null, w: 0, h: 0, dpr: 1,
  t0: performance.now(), lastInteract: 0,
};
function setupGraph(report) {
  const branches = report.branches || [];
  const n = branches.length;
  const nodes = [];
  nodes.push({ type: "core", key: "__core__", label: report.baseline_branch || "main", head: report.baseline_head, x: 0, y: 0, z: 0, size: 15, appear: 0 });
  const byHead = {};
  branches.forEach((b, i) => {
    const angle = -Math.PI / 2 + (i * 2 * Math.PI) / Math.max(1, n);
    const radius = 1.0 + ((i % 2) ? 0.08 : 0);
    const changeCount = (b.observed_file_changes || []).length + (b.missing_from_branch_tree || []).length + (b.exact_content_relocation_candidates || []).length;
    const node = {
      type: "branch", key: b.branch, rec: b, label: b.branch,
      x: Math.cos(angle) * radius, z: Math.sin(angle) * radius,
      y: (((i * 7) % 5) - 2) * 0.07,
      angle, gate: b.recovery_review_gate, size: 9 + Math.min(11, changeCount * 2.0),
      appear: 0.08 + i * 0.05,
    };
    nodes.push(node);
    byHead[b.head] = node;
  });
  const edges = [];
  branches.forEach((b) => {
    let from = nodes.find((x) => x.type === "branch" && x.rec === b);
    let to = nodes[0];
    if (b.merge_base && byHead[b.merge_base] && byHead[b.merge_base] !== from) to = byHead[b.merge_base];
    edges.push({ from, to, gate: b.recovery_review_gate });
  });
  G.nodes = nodes; G.edges = edges; G.selected = null; G.hover = null;
  $("graphEmpty").hidden = true;
  $("bpEmpty").hidden = false; $("bpBody").hidden = true;
  if (!G.canvas) initCanvas();
}
function initCanvas() {
  G.canvas = $("graph");
  G.ctx = G.canvas.getContext("2d");
  const resize = () => {
    const rect = G.canvas.getBoundingClientRect();
    G.dpr = Math.min(2, window.devicePixelRatio || 1);
    G.w = rect.width; G.h = rect.height;
    G.canvas.width = Math.round(rect.width * G.dpr);
    G.canvas.height = Math.round(rect.height * G.dpr);
  };
  new ResizeObserver(resize).observe(G.canvas.parentElement);
  resize();
  G.canvas.addEventListener("pointerdown", (e) => {
    G.dragging = true; G.moved = 0; G.lastX = e.clientX; G.lastY = e.clientY;
    G.canvas.setPointerCapture(e.pointerId);
  });
  G.canvas.addEventListener("pointermove", (e) => {
    if (G.dragging) {
      const dx = e.clientX - G.lastX, dy = e.clientY - G.lastY;
      G.lastX = e.clientX; G.lastY = e.clientY;
      G.moved += Math.abs(dx) + Math.abs(dy);
      G.yaw += dx * 0.006;
      G.pitch = Math.max(-1.1, Math.min(0.5, G.pitch + dy * 0.004));
      G.lastInteract = performance.now();
      hideTip();
    } else {
      updateHover(e);
    }
  });
  G.canvas.addEventListener("pointerup", (e) => {
    G.dragging = false;
    G.lastInteract = performance.now();
    if (G.moved < 5) {
      const hit = pick(e);
      if (hit) selectNode(hit); else { G.selected = null; $("bpEmpty").hidden = false; $("bpBody").hidden = true; }
    }
  });
  G.canvas.addEventListener("pointerleave", () => { hideTip(); G.hover = null; });
  G.canvas.addEventListener("wheel", (e) => {
    e.preventDefault();
    G.zoom = Math.max(0.55, Math.min(2.4, G.zoom * (e.deltaY > 0 ? 0.92 : 1.08)));
    G.lastInteract = performance.now();
  }, { passive: false });
  requestAnimationFrame(frame);
}
function project(node) {
  const cy = Math.cos(G.yaw), sy = Math.sin(G.yaw);
  const cp = Math.cos(G.pitch), sp = Math.sin(G.pitch);
  const x1 = node.x * cy - node.z * sy;
  const z1 = node.x * sy + node.z * cy;
  const y2 = node.y * cp - z1 * sp;
  const z2 = node.y * sp + z1 * cp;
  const persp = 1 / (1 + z2 * 0.24);
  const S = Math.min(G.w, G.h) * 0.33 * G.zoom;
  return { px: G.w / 2 + x1 * persp * S, py: G.h / 2 + y2 * persp * S + 8 * persp, scale: persp, depth: z2 };
}
function frame(now) {
  const ctx = G.ctx;
  if (ctx && G.w && G.h) {
    ctx.setTransform(G.dpr, 0, 0, G.dpr, 0, 0);
    ctx.clearRect(0, 0, G.w, G.h);
    const t = (now - G.t0) / 1000;
    if (!G.dragging && now - G.lastInteract > 1200) G.yaw += 0.0016;
    drawRings(ctx);
    drawScene(ctx, t);
  }
  requestAnimationFrame(frame);
}
function drawRings(ctx) {
  const S = Math.min(G.w, G.h) * 0.33 * G.zoom;
  for (const radius of [1.0, 1.16]) {
    ctx.beginPath();
    let started = false;
    for (let a = 0; a <= Math.PI * 2 + 0.01; a += Math.PI / 48) {
      const p = project({ x: Math.cos(a) * radius, y: 0, z: Math.sin(a) * radius });
      const x = G.w / 2 + (p.px - G.w / 2) * (radius === 1.0 ? 1 : 1);
      const yBase = project({ x: 0, y: 0, z: 0 });
      const y = p.py;
      if (!started) { ctx.moveTo(x, y); started = true; } else ctx.lineTo(x, y);
    }
    ctx.strokeStyle = radius === 1.0 ? "rgba(64,96,140,.38)" : "rgba(44,68,100,.22)";
    ctx.lineWidth = 1;
    ctx.setLineDash(radius === 1.0 ? [] : [3, 6]);
    ctx.stroke();
    ctx.setLineDash([]);
  }
  const c = project({ x: 0, y: 0, z: 0 });
  ctx.fillStyle = "rgba(120,160,220,.05)";
  ctx.beginPath(); ctx.arc(c.px, c.py, S * 1.16, 0, Math.PI * 2); ctx.fill();
}
function drawScene(ctx, t) {
  const items = [];
  G.nodes.forEach((node, i) => {
    const age = t - node.appear;
    if (age < 0) return;
    const p = project(node);
    node._p = p;
    items.push({ kind: "node", node, p, depth: p.depth });
  });
  const byKey = {};
  G.nodes.forEach((n) => { byKey[n.key] = n; });
  // edges first (behind nodes)
  G.edges.forEach((e, i) => {
    const a = e.from._p, b = e.to._p;
    if (!a || !b) return;
    const t0 = performance.now() - G.t0;
    const start = 80 + i * 50;
    ctx.save();
    ctx.globalAlpha = 0.6;
    const amber = e.gate === "MANUAL_REVIEW_OF_UNMERGED_HISTORY";
    ctx.strokeStyle = amber ? "rgba(251,191,36,.55)" : "rgba(45,212,191,.5)";
    ctx.lineWidth = amber ? 1.3 : 1.5;
    ctx.setLineDash(amber ? [5, 5] : []);
    ctx.lineDashOffset = -(t * 26 + i * 9);
    ctx.beginPath();
    const mx = (a.px + b.px) / 2, my = (a.py + b.py) / 2;
    const cx = G.w / 2, cy = G.h / 2;
    const pull = 0.28;
    ctx.moveTo(a.px, a.py);
    ctx.quadraticCurveTo(mx + (cx - mx) * pull, my + (cy - my) * pull, b.px, b.py);
    ctx.stroke();
    ctx.restore();
  });
  items.sort((x, y) => y.depth - x.depth);
  items.forEach(({ node, p }) => {
    const r = Math.max(4, node.size * p.scale * (G.zoom * 0.85));
    const isCore = node.type === "core";
    const isSel = G.selected === node || G.hover === node;
    const color = isCore ? "#e8f2ff" : node.gate === "NO_RECOVERY_REQUIRED_BY_ANCESTRY" ? "#2dd4bf" : node.gate === "MANUAL_REVIEW_OF_UNMERGED_HISTORY" ? "#fbbf24" : "#94a3b8";
    const glow = ctx.createRadialGradient(p.px, p.py, 0, p.px, p.py, r * 3.1);
    glow.addColorStop(0, isCore ? "rgba(160,205,255,.42)" : node.gate === "NO_RECOVERY_REQUIRED_BY_ANCESTRY" ? "rgba(45,212,191,.32)" : "rgba(251,191,36,.3)");
    glow.addColorStop(1, "rgba(0,0,0,0)");
    ctx.fillStyle = glow;
    ctx.beginPath(); ctx.arc(p.px, p.py, r * 3.1, 0, Math.PI * 2); ctx.fill();
    ctx.beginPath(); ctx.arc(p.px, p.py, r, 0, Math.PI * 2);
    if (isCore) {
      ctx.fillStyle = "#0c1525"; ctx.fill();
      ctx.lineWidth = 2; ctx.strokeStyle = color; ctx.stroke();
      ctx.beginPath(); ctx.arc(p.px, p.py, r * 0.42, 0, Math.PI * 2); ctx.fillStyle = color; ctx.fill();
    } else {
      ctx.fillStyle = color; ctx.globalAlpha = 0.92; ctx.fill(); ctx.globalAlpha = 1;
      ctx.lineWidth = 1.2; ctx.strokeStyle = "rgba(8,14,24,.9)"; ctx.stroke();
    }
    if (isSel) {
      ctx.beginPath(); ctx.arc(p.px, p.py, r + 6, 0, Math.PI * 2);
      ctx.strokeStyle = isCore ? "#bcd7ff" : color; ctx.lineWidth = 1.2; ctx.setLineDash([3, 3]);
      ctx.lineDashOffset = -t * 12; ctx.stroke(); ctx.setLineDash([]);
    }
    if (!isCore || items.length === 1) {
      const dx = p.px - G.w / 2, dy = p.py - G.h / 2;
      const len = Math.hypot(dx, dy) || 1;
      const lx = p.px + (dx / len) * (r + 14), ly = p.py + (dy / len) * (r + 14) + 4;
      ctx.font = (isSel ? "600 " : "") + (isCore ? "600 13px " : "12.5px ") + '"Segoe UI",system-ui,sans-serif';
      ctx.textAlign = (dx >= -6 && dx <= 6) ? "center" : dx > 0 ? "left" : "right";
      ctx.textBaseline = "middle";
      ctx.fillStyle = isSel ? "#ffffff" : isCore ? "#cfe3ff" : "#c2d1e8";
      ctx.fillText(node.label, lx, ly);
      if (!isCore) {
        ctx.font = '10.5px ui-monospace,Consolas,monospace';
        ctx.fillStyle = "rgba(142,160,188,.85)";
        ctx.fillText((node.gate === "NO_RECOVERY_REQUIRED_BY_ANCESTRY" ? "ancestry closed" : node.gate === "MANUAL_REVIEW_OF_UNMERGED_HISTORY" ? "review required" : gateLabel(node.gate)), lx, ly + 14);
      }
    }
  });
}
function pick(e) {
  const rect = G.canvas.getBoundingClientRect();
  const x = e.clientX - rect.left, y = e.clientY - rect.top;
  let best = null, bestD = 1e9;
  G.nodes.forEach((n) => {
    if (!n._p) return;
    const r = Math.max(9, n.size * n._p.scale * G.zoom * 0.85) + 8;
    const d = Math.hypot(x - n._p.px, y - n._p.py);
    if (d < r && d < bestD) { best = n; bestD = d; }
  });
  return best;
}
function updateHover(e) {
  const hit = pick(e);
  G.hover = hit;
  const tip = $("tooltip");
  if (!hit) { hideTip(); return; }
  const rect = G.canvas.getBoundingClientRect();
  const wrapRect = G.canvas.parentElement.getBoundingClientRect();
  tip.hidden = false;
  tip.innerHTML = "";
  tip.appendChild(el("b", "", hit.type === "core" ? "baseline · " + hit.label : hit.label));
  const small = el("small", "");
  if (hit.type === "core") small.textContent = "head " + short(hit.head) + " — the reference point of the census";
  else small.textContent = gateLabel(hit.gate) + " · " + (hit.rec.observed_file_changes || []).length + " observed change(s) · " + (hit.rec.missing_from_branch_tree || []).length + " missing file(s)";
  tip.appendChild(small);
  const x = e.clientX - wrapRect.left + 14, y = e.clientY - wrapRect.top + 12;
  tip.style.left = Math.min(x, wrapRect.width - 250) + "px";
  tip.style.top = Math.max(6, y) + "px";
}
function hideTip() { $("tooltip").hidden = true; }
function selectNode(node) {
  if (node.type === "core") {
    G.selected = null;
    $("bpEmpty").hidden = false; $("bpBody").hidden = true;
    return;
  }
  G.selected = node;
  renderBranch(node.rec);
}
function listBlock(title, arr) {
  const wrap = el("div", "bp-cell");
  wrap.appendChild(el("label", "", title + " · " + (arr || []).length));
  if (!arr || !arr.length) { wrap.appendChild(el("span", "bp-note", "none")); return wrap; }
  const ul = el("ul", "bp-list");
  arr.slice(0, 14).forEach((item) => ul.appendChild(el("li", "", describeItem(item))));
  if (arr.length > 14) ul.appendChild(el("li", "", "… " + (arr.length - 14) + " more (full data in report.json)"));
  wrap.appendChild(ul);
  return wrap;
}
function cell(label, value) {
  const c = el("div", "bp-cell");
  c.appendChild(el("label", "", label));
  c.appendChild(el("code", "", value));
  return c;
}
function renderBranch(rec) {
  const body = $("bpBody");
  body.innerHTML = "";
  const head = el("div", "bp-head");
  head.appendChild(el("h3", "", rec.branch));
  const badges = el("div", "actions");
  badges.appendChild(el("span", "badge " + gateClass(rec.recovery_review_gate), gateLabel(rec.recovery_review_gate)));
  badges.appendChild(el("span", "badge gray", rec.classification || "unclassified"));
  head.appendChild(badges);
  body.appendChild(head);
  const grid = el("div", "bp-grid");
  grid.appendChild(cell("head commit", rec.head || "—"));
  grid.appendChild(cell("merge base", rec.merge_base || "—"));
  grid.appendChild(cell("unique commits", String((rec.branch_unique_commit_ids || []).length)));
  grid.appendChild(cell("auto_merge_authorized", String(rec.auto_merge_authorized)));
  grid.appendChild(cell("auto_delete_authorized", String(rec.auto_delete_authorized)));
  grid.appendChild(cell("lineage", JSON.stringify(rec.lineage || {})));
  body.appendChild(grid);
  const lists = el("div", "bp-grid");
  lists.appendChild(listBlock("observed file changes", rec.observed_file_changes));
  lists.appendChild(listBlock("missing from branch tree", rec.missing_from_branch_tree));
  lists.appendChild(listBlock("exact content relocation candidates", rec.exact_content_relocation_candidates));
  body.appendChild(lists);
  const note = el("p", "bp-note", "A relocation candidate is an exact blob match, never a proven rename. A manual review gate blocks any automatic merge or deletion.");
  body.appendChild(note);
  $("bpEmpty").hidden = true;
  body.hidden = false;
}

/* ---------- proof actions ---------- */
function verdict(cls, title, detail) {
  const v = el("div", "verdict " + cls);
  v.appendChild(el("b", "", title));
  if (detail) v.appendChild(el("small", "", detail));
  return v;
}
async function verifyNow() {
  const out = $("proofOut");
  out.innerHTML = "";
  $("verifyBtn").disabled = true;
  out.appendChild(verdict("", "Re-deriving evidence from live Git objects…", "recoverable_run.py --verify"));
  try {
    const r = await fetch("/api/verify", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ id: state.job }) });
    const res = await r.json();
    out.innerHTML = "";
    if (res.ok) {
      out.appendChild(verdict("pass", "Re-verification PASSED · " + res.seconds + "s",
        "rc=0 · the report was re-derived from the repository rather than trusted from the chain." + (res.stdout ? "\n" + res.stdout : "")));
      logLine("proof", "live re-verification passed in " + res.seconds + "s", "ok");
    } else {
      out.appendChild(verdict("bad", "Re-verification FAILED · rc=" + res.rc,
        (res.stderr || res.stdout || "no diagnostic").slice(0, 500)));
      logLine("proof", "live re-verification failed", "err");
    }
  } catch (err) {
    out.appendChild(verdict("bad", "Console request failed", String(err)));
  }
  $("verifyBtn").disabled = false;
}
async function forgeTest() {
  const out = $("proofOut");
  out.innerHTML = "";
  $("forgeBtn").disabled = true;
  out.appendChild(verdict("", "Forging a self-consistent bundle…", "flipping a manual-review gate and recomputing every digest"));
  try {
    const r = await fetch("/api/forge", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ id: state.job }) });
    const res = await r.json();
    out.innerHTML = "";
    if (!res.ok) {
      out.appendChild(verdict("bad", "Forgery probe could not run", res.error || "unknown error"));
    } else {
      out.appendChild(verdict("bad", "Adversarial attack · " + res.flipped.length + " gate(s) quietly flipped",
        "branches rewritten: " + (res.flipped.join(", ") || "(none found)") + " · every hash recomputed (" + res.seconds + "s)"));
      out.appendChild(verdict(res.chain_self_consistent ? "pass" : "reject",
        "Hash-chain check: " + (res.chain_self_consistent ? "SELF-CONSISTENT (a naive verifier would accept)" : "failed: " + res.chain_error),
        "report → receipt → commit digest chain verifies; this proves integrity, not provenance."));
      out.appendChild(verdict(res.rederived_ok ? "bad" : "pass",
        "Re-derivation check: " + (res.rederived_ok ? "NOT REJECTED" : "FORGERY REJECTED"),
        res.rederived_ok ? "rederive unexpectedly accepted the tampered bundle" : (res.rederived_error || "").slice(0, 400)));
      logLine("proof", "forgery probe: chain=" + (res.chain_self_consistent ? "consistent" : "broken") + " · re-derivation=" + res.rederived_ok, res.rederived_ok ? "err" : "ok");
    }
  } catch (err) {
    out.appendChild(verdict("bad", "Console request failed", String(err)));
  }
  $("forgeBtn").disabled = false;
}

async function restorePlan() {
  const out = $("restoreOut");
  out.innerHTML = "";
  $("restoreBtn").disabled = true;
  out.appendChild(verdict("", "Distilling the verified census into restoration dispositions…", "restoration_architect.py · trial merges in a disposable clone only"));
  let res;
  try {
    const r = await fetch("/api/restore", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ id: state.job }) });
    res = await r.json();
  } catch (err) {
    out.innerHTML = ""; out.appendChild(verdict("bad", "Console request failed", String(err)));
    $("restoreBtn").disabled = false; return;
  }
  out.innerHTML = "";
  if (!res.ok) {
    out.appendChild(verdict("bad", "Restoration plan failed · rc=" + res.rc, (res.error || "unknown error").slice(0, 600)));
    $("restoreBtn").disabled = false; return;
  }
  const m = res.manifest;
  const device = m.integration;
  out.appendChild(verdict("pass", "Restoration plan produced · " + res.seconds + "s",
    "integrated: " + (device.integrated_branches.join(", ") || "none") + " · changed files: " +
    (device.changed_files.join(", ") || "none") + " · cumulative patch reproduces tree " + device.tree.slice(0, 12) + "…"));
  const note = el("div", "bp-note",
    "Source repository mutated: " + (m.invariants.source_repository_mutated ? "YES" : "no") +
    " · fingerprint equal before/after: " + (m.invariants.source_fingerprint_before === m.invariants.source_fingerprint_after) +
    " · auto-merge in source: " + m.invariants.auto_merge_in_source + " · auto-delete in source: " + m.invariants.auto_delete_in_source +
    ". Patches are proposals for owner review; nothing was merged, moved or deleted in the examined repository.");
  out.appendChild(note);
  const table = el("table", "rtable");
  const head = el("tr", "");
  ["Branch", "Gate", "Disposition", "Evidence-backed reason", "Patch"].forEach((t) => head.appendChild(el("th", "", t)));
  table.appendChild(head);
  for (const e of m.entries) {
    const row = el("tr", "");
    row.appendChild(el("td", "", e.branch));
    const gate = el("td", "");
    gate.appendChild(el("span", "badge " + gateClass(e.recovery_review_gate), gateLabel(e.recovery_review_gate)));
    row.appendChild(gate);
    const disp = el("td", "");
    disp.appendChild(el("span", "badge " + (e.disposition === "restoration_candidate" ? "teal" : e.disposition.startsWith("archive") ? "gray" : "amber"), e.disposition));
    row.appendChild(disp);
    row.appendChild(el("td", "", e.reason + (e.conflict_paths && e.conflict_paths.length ? " · conflicts: " + e.conflict_paths.join(", ") : "")));
    const pc = el("td", "");
    if (e.patch) {
      const a = el("a", "", e.patch.replace("patches/", ""));
      a.href = "/api/patch?id=" + encodeURIComponent(state.job) + "&name=" + encodeURIComponent(e.patch.replace("patches/", ""));
      a.target = "_blank"; a.rel = "noopener";
      pc.appendChild(a);
    } else { pc.textContent = "—"; }
    row.appendChild(pc);
    table.appendChild(row);
  }
  out.appendChild(table);
  const cum = el("div", "proof");
  const link = el("a", "", "Download cumulative patch · restoration-integration.patch");
  link.href = "/api/patch?id=" + encodeURIComponent(state.job) + "&name=restoration-integration.patch";
  link.target = "_blank"; link.rel = "noopener";
  cum.appendChild(link);
  out.appendChild(cum);
  logLine("proof", "restoration plan: " + JSON.stringify(m.summary), "ok");
  $("restoreBtn").disabled = false;
}

/* ---------- wire up ---------- */
$("runBtn").addEventListener("click", startRun);
$("verifyBtn").addEventListener("click", verifyNow);
$("forgeBtn").addEventListener("click", forgeTest);
$("restoreBtn").addEventListener("click", restorePlan);
setInterval(() => { if (state.started && $("statusPill").classList.contains("running")) tickTimer(); }, 200);
