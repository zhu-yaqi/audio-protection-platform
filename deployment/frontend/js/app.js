'use strict';

/* ============================================================================
 * Unified audio content protection frontend (APC + WavMark)
 * Vanilla JS, no external dependencies. Every operation calls the real API.
 * ========================================================================== */

const $ = (selector, root = document) => root.querySelector(selector);
const $$ = (selector, root = document) => Array.from(root.querySelectorAll(selector));

const state = {
  user: null,
  status: null,
  cases: null,
  apcInfo: null,
  wmModels: null,
  lastApcSign: null,
  lastEncode: null,
  chartSpecs: [],
  loadingCases: false,
};

class ApiFail extends Error {
  constructor(status, errorType, message, requestId = null) {
    super(message || '请求失败');
    this.name = 'ApiFail';
    this.status = status || 0;
    this.errorType = errorType || 'ERROR';
    this.requestId = requestId;
  }
}

function esc(value) {
  return String(value === null || value === undefined ? '' : value).replace(/[&<>"']/g, (ch) => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;',
  }[ch]));
}

function isNum(value) {
  return value !== null && value !== undefined && value !== '' && Number.isFinite(Number(value));
}

function fmtNum(value, digits = 2, fallback = '—') {
  return isNum(value) ? Number(value).toFixed(digits) : fallback;
}

function fmtPercentRatio(ratio, digits = 2, fallback = '—') {
  return isNum(ratio) ? `${(Number(ratio) * 100).toFixed(digits)}%` : fallback;
}

function fmtPercentValue(value, digits = 2, fallback = '—') {
  return isNum(value) ? `${Number(value).toFixed(digits)}%` : fallback;
}

function fmtMs(ms) {
  if (!isNum(ms)) return '—';
  const n = Number(ms);
  if (n < 1000) return `${n.toFixed(0)} ms`;
  return `${(n / 1000).toFixed(2)} s`;
}

function fmtBytes(bytes) {
  if (!isNum(bytes)) return '—';
  const n = Number(bytes);
  if (n >= 1048576) return `${(n / 1048576).toFixed(1)} MiB`;
  if (n >= 1024) return `${(n / 1024).toFixed(1)} KiB`;
  return `${n} B`;
}

function fmtSeconds(seconds) {
  return isNum(seconds) ? `${Number(seconds).toFixed(2)} s` : '—';
}

function shortHash(hash, take = 12) {
  if (!hash) return '—';
  const s = String(hash);
  return s.length > take ? `${s.slice(0, take)}…` : s;
}

function show(el, visible) {
  if (el) el.classList.toggle('hidden', !visible);
}

function clearChildren(el) {
  if (el) el.innerHTML = '';
}

function toast(message, type = 'info') {
  const container = $('#toast-container');
  if (!container) return;
  const node = document.createElement('div');
  node.className = `toast ${type}`;
  node.textContent = message;
  container.appendChild(node);
  setTimeout(() => { node.remove(); }, 4200);
}

function showLogin() {
  show($('#login-view'), true);
  show($('#app-view'), false);
  document.title = '登录 · 音频内容保护平台';
}

function handleSessionLost() {
  if (!state.user) return;
  state.user = null;
  state.lastEncode = null;
  state.lastApcSign = null;
  showLogin();
  toast('登录状态已失效，请重新登录', 'error');
}

async function apiFetch(path, options = {}) {
  const { skipAuthRedirect = false, ...fetchOptions } = options;
  const headers = { Accept: 'application/json', ...(fetchOptions.headers || {}) };
  let response;
  try {
    response = await fetch(path, {
      credentials: 'same-origin',
      ...fetchOptions,
      headers,
    });
  } catch (err) {
    throw new ApiFail(0, 'NETWORK_ERROR', '无法连接本地服务，请确认统一网关正在运行');
  }
  const text = await response.text();
  let body = null;
  if (text) {
    try { body = JSON.parse(text); } catch (_) { body = null; }
  }
  if (!response.ok) {
    const detail = body && body.detail;
    let msg = null;
    if (body && typeof body.error_message === 'string') msg = body.error_message;
    if (!msg && typeof detail === 'string') msg = detail;
    if (!msg && detail && typeof detail === 'object') msg = detail.error_message || detail.message || null;
    if (!msg) msg = `请求失败（HTTP ${response.status}）`;
    const errorType = (body && body.error_type)
      || (detail && typeof detail === 'object' && detail.error_type)
      || `HTTP_${response.status}`;
    const requestId = (body && body.request_id) || response.headers.get('X-Request-ID');
    const fail = new ApiFail(response.status, errorType, msg, requestId);
    if (response.status === 401 && !skipAuthRedirect) handleSessionLost();
    throw fail;
  }
  return body;
}

function setBusy(button, busy, text) {
  if (!button) return;
  if (busy) {
    if (!button.dataset.originalHtml) button.dataset.originalHtml = button.innerHTML;
    button.disabled = true;
    button.innerHTML = `<span class="spinner"></span>${esc(text || '处理中…')}`;
  } else {
    button.disabled = false;
    if (button.dataset.originalHtml) {
      button.innerHTML = button.dataset.originalHtml;
      delete button.dataset.originalHtml;
    }
  }
}

function setLoadingStatus(el, message) {
  if (!el) return;
  el.innerHTML = `<div class="alert alert-info"><span class="loading-line">${esc(message)}</span></div>`;
  el.classList.remove('hidden');
}

function setFormAlert(el, message, type = 'error') {
  if (!el) return;
  el.innerHTML = `<div class="alert alert-${type === 'error' ? 'error' : 'warning'}">${esc(message)}</div>`;
  el.classList.remove('hidden');
}

function clearStatus(el) {
  if (!el) return;
  el.innerHTML = '';
  el.classList.add('hidden');
}

function scrollToElement(el) {
  if (!el) return;
  setTimeout(() => {
    try { el.scrollIntoView({ behavior: 'smooth', block: 'nearest' }); } catch (_) { /* ignore */ }
  }, 40);
}

/* ------------------------------------------------------------------ files */
function updateFileDrop(input) {
  const drop = input.closest('[data-file-drop]');
  if (!drop) return;
  const title = $('.file-title', drop);
  const hint = $('.file-hint', drop);
  if (!title || !hint) return;
  if (!drop.dataset.origTitle) drop.dataset.origTitle = title.textContent;
  if (!drop.dataset.origHint) drop.dataset.origHint = hint.textContent;
  const file = input.files && input.files[0];
  if (file) {
    const size = file.size >= 1048576
      ? `${(file.size / 1048576).toFixed(2)} MB`
      : `${(file.size / 1024).toFixed(1)} KB`;
    title.textContent = file.name;
    hint.textContent = `${size} · ${file.type || 'audio'} · 已选择，可重新点击更换`;
    drop.classList.add('has-file');
  } else {
    title.textContent = drop.dataset.origTitle;
    hint.textContent = drop.dataset.origHint;
    drop.classList.remove('has-file');
  }
}

function wireFileDrops() {
  $$('[data-file-drop]').forEach((drop) => {
    const input = $('input[type="file"]', drop);
    if (!input) return;
    input.addEventListener('change', () => updateFileDrop(input));
    drop.addEventListener('dragover', (e) => { e.preventDefault(); drop.classList.add('dragover'); });
    drop.addEventListener('dragleave', () => drop.classList.remove('dragover'));
    drop.addEventListener('drop', () => drop.classList.remove('dragover'));
    updateFileDrop(input);
  });
}

async function setFileFromUrl(inputId, url, filename) {
  const input = document.getElementById(inputId);
  if (!input) throw new Error('找不到上传控件');
  const response = await fetch(url, { credentials: 'same-origin' });
  if (!response.ok) {
    let message = `文件读取失败（HTTP ${response.status}）`;
    try {
      const body = await response.json();
      message = body.error_message || message;
    } catch (_) { /* ignore */ }
    throw new ApiFail(response.status, 'FILE_LOAD_FAILED', message);
  }
  const blob = await response.blob();
  const name = filename || (url.split('/').pop() || 'audio.wav').split('?')[0];
  const file = new File([blob], name, { type: blob.type || 'audio/wav' });
  const dt = new DataTransfer();
  dt.items.add(file);
  input.files = dt.files;
  input.dispatchEvent(new Event('change', { bubbles: true }));
  return file;
}

/* ------------------------------------------------------------------ charts */
function setupCanvas(canvas) {
  const rect = canvas.getBoundingClientRect();
  if (rect.width < 20 || rect.height < 20) return null;
  const dpr = Math.min(window.devicePixelRatio || 1, 2);
  const w = rect.width;
  const h = rect.height;
  const pw = Math.max(1, Math.round(w * dpr));
  const ph = Math.max(1, Math.round(h * dpr));
  if (canvas.width !== pw || canvas.height !== ph) {
    canvas.width = pw;
    canvas.height = ph;
  }
  const ctx = canvas.getContext('2d');
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  ctx.clearRect(0, 0, w, h);
  return { ctx, w, h };
}

function wavePeak(feature) {
  if (!feature || !feature.waveform) return 0;
  const mins = feature.waveform.min || [];
  const maxs = feature.waveform.max || [];
  let peak = 0;
  for (let i = 0; i < mins.length; i += 1) peak = Math.max(peak, Math.abs(Number(mins[i]) || 0));
  for (let i = 0; i < maxs.length; i += 1) peak = Math.max(peak, Math.abs(Number(maxs[i]) || 0));
  return peak;
}

function drawWaveformCanvas(canvas, feature, color, fill, limitOverride) {
  const c = setupCanvas(canvas);
  if (!c || !feature || !feature.waveform) return;
  const { ctx, w, h } = c;
  const pad = { l: 8, r: 8, t: 8, b: 8 };
  const plotW = w - pad.l - pad.r;
  const plotH = h - pad.t - pad.b;
  const limit = Math.max(0.02, Number(limitOverride) || 1.05);
  const yFor = (v) => pad.t + (1 - (Math.max(-limit, Math.min(limit, Number(v) || 0)) + limit) / (2 * limit)) * plotH;

  ctx.strokeStyle = '#e6edf6';
  ctx.lineWidth = 1;
  for (const frac of [0.5, 0, -0.5]) {
    const level = limit * frac;
    const y = Math.round(yFor(level)) + 0.5;
    ctx.beginPath();
    ctx.moveTo(pad.l, y);
    ctx.lineTo(w - pad.r, y);
    ctx.stroke();
  }

  const wf = feature.waveform;
  const mins = wf.min || [];
  const maxs = wf.max || [];
  const rmss = wf.rms || [];
  const n = Math.min(mins.length, maxs.length);
  if (!n) return;
  const xFor = (i) => pad.l + (n === 1 ? plotW / 2 : (i / (n - 1)) * plotW);

  ctx.beginPath();
  for (let i = 0; i < n; i += 1) {
    const x = xFor(i);
    const y = yFor(maxs[i]);
    if (i === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
  }
  for (let i = n - 1; i >= 0; i -= 1) ctx.lineTo(xFor(i), yFor(mins[i]));
  ctx.closePath();
  ctx.fillStyle = fill;
  ctx.fill();

  const rn = Math.min(rmss.length, n);
  ctx.beginPath();
  for (let i = 0; i < rn; i += 1) {
    const x = xFor(i);
    const r = Number(rmss[i]) || 0;
    if (i === 0) {
      ctx.moveTo(x, yFor(r));
    } else {
      ctx.lineTo(x, yFor(r));
      ctx.lineTo(x, yFor(-r));
    }
  }
  ctx.strokeStyle = color;
  ctx.lineWidth = 1.1;
  ctx.globalAlpha = 0.82;
  ctx.stroke();
  ctx.globalAlpha = 1;
}

function drawSpectrumCanvas(canvas, series) {
  const c = setupCanvas(canvas);
  if (!c) return;
  const { ctx, w, h } = c;
  const valid = (series || []).filter((s) => s && s.feature && s.feature.spectrum
    && Array.isArray(s.feature.spectrum.magnitude_db) && s.feature.spectrum.magnitude_db.length);
  if (!valid.length) return;

  let minDb = Infinity;
  let maxDb = -Infinity;
  let maxFreq = 1;
  valid.forEach((s) => {
    s.feature.spectrum.magnitude_db.forEach((v) => {
      const n = Number(v);
      if (Number.isFinite(n)) {
        if (n < minDb) minDb = n;
        if (n > maxDb) maxDb = n;
      }
    });
    const freqs = s.feature.spectrum.freq_hz || [];
    if (freqs.length) maxFreq = Math.max(maxFreq, Number(freqs[freqs.length - 1]) || 1);
  });
  if (!Number.isFinite(minDb) || !Number.isFinite(maxDb)) return;
  let yMin = Math.floor(minDb / 5) * 5;
  let yMax = Math.ceil(maxDb / 5) * 5;
  if (yMax - yMin < 20) { yMin = yMax - 20; }
  if (maxFreq <= 1) maxFreq = 8000;

  const pad = { l: 36, r: 10, t: 10, b: 22 };
  const plotW = w - pad.l - pad.r;
  const plotH = h - pad.t - pad.b;
  ctx.font = '10px -apple-system, "Segoe UI", sans-serif';
  ctx.lineWidth = 1;
  ctx.strokeStyle = '#e6edf6';
  ctx.fillStyle = '#8a9cb0';

  for (let i = 0; i <= 4; i += 1) {
    const val = yMin + ((yMax - yMin) * i) / 4;
    const y = pad.t + plotH - (plotH * i) / 4;
    ctx.beginPath();
    ctx.moveTo(pad.l, Math.round(y) + 0.5);
    ctx.lineTo(w - pad.r, Math.round(y) + 0.5);
    ctx.stroke();
    ctx.textAlign = 'right';
    ctx.textBaseline = 'middle';
    ctx.fillText(`${val.toFixed(0)}`, pad.l - 4, y);
  }
  for (let i = 0; i <= 4; i += 1) {
    const x = pad.l + (plotW * i) / 4;
    ctx.beginPath();
    ctx.moveTo(Math.round(x) + 0.5, pad.t);
    ctx.lineTo(Math.round(x) + 0.5, pad.t + plotH);
    ctx.stroke();
    ctx.textAlign = 'center';
    ctx.textBaseline = 'top';
    const khz = (maxFreq * i / 4) / 1000;
    ctx.fillText(`${khz.toFixed(khz >= 10 ? 0 : 1)}k`, x, pad.t + plotH + 5);
  }

  valid.forEach((s) => {
    const mags = s.feature.spectrum.magnitude_db.map(Number);
    const n = mags.length;
    if (!n) return;
    ctx.beginPath();
    for (let i = 0; i < n; i += 1) {
      const x = pad.l + (n === 1 ? plotW / 2 : (i / (n - 1)) * plotW);
      const norm = (mags[i] - yMin) / (yMax - yMin || 1);
      const y = pad.t + plotH - Math.max(0, Math.min(1, norm)) * plotH;
      if (i === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
    }
    ctx.strokeStyle = s.color || '#2563eb';
    ctx.lineWidth = 1.8;
    ctx.lineJoin = 'round';
    ctx.stroke();
  });
}

function registerChart(canvas, drawFn) {
  state.chartSpecs = state.chartSpecs.filter((spec) => document.body.contains(spec.canvas));
  state.chartSpecs.push({ canvas, drawFn });
  requestAnimationFrame(() => {
    if (document.body.contains(canvas)) {
      try { drawFn(); } catch (_) { /* ignore */ }
    }
  });
}

function redrawCharts() {
  state.chartSpecs = state.chartSpecs.filter((spec) => document.body.contains(spec.canvas));
  state.chartSpecs.forEach((spec) => {
    try { spec.drawFn(); } catch (_) { /* ignore */ }
  });
}

let resizeTimer = null;
window.addEventListener('resize', () => {
  clearTimeout(resizeTimer);
  resizeTimer = setTimeout(redrawCharts, 140);
});

function chartsPanelHtml(viz, mode) {
  if (!viz) return '';
  const orig = mode === 'pair' ? viz.original : viz.input;
  const proc = mode === 'pair' ? viz.watermarked : null;
  if (!orig) return '';
  const origMeta = `${fmtNum(orig.duration_seconds, 2)} s · ${orig.sample_rate || '—'} Hz`;
  const procMeta = proc ? `${fmtNum(proc.duration_seconds, 2)} s · ${proc.sample_rate || '—'} Hz` : '';
  const waveSection = proc
    ? `<div class="chart-stack">
        <div><div class="chart-label"><span>原始波形 · Original</span><small>${esc(origMeta)}</small></div><div class="chart-wrap"><canvas data-chart="wave-original"></canvas></div></div>
        <div><div class="chart-label"><span>处理后波形 · Watermarked</span><small>${esc(procMeta)}</small></div><div class="chart-wrap"><canvas data-chart="wave-watermarked"></canvas></div></div>
      </div>`
    : `<div class="chart-stack">
        <div><div class="chart-label"><span>上传音频波形 · Input</span><small>${esc(origMeta)}</small></div><div class="chart-wrap"><canvas data-chart="wave-original"></canvas></div></div>
      </div>`;
  const legend = proc
    ? `<div class="chart-legend"><span class="legend-item"><span class="legend-dot legend-original"></span>原始音频</span><span class="legend-item"><span class="legend-dot legend-watermarked"></span>处理后音频</span></div>`
    : `<div class="chart-legend"><span class="legend-item"><span class="legend-dot legend-original"></span>上传音频</span></div>`;
  return `<div class="panel">
    <div class="section-subhead"><h3>波形与频谱可视化</h3><small>由后端根据真实音频采样计算，非示意数据${proc ? '；原始与处理后波形按共同峰值缩放显示' : '；波形按峰值自适应缩放显示'}</small></div>
    ${waveSection}
    <div class="chart-stack chart-gap">
      <div class="chart-wrap spectrum">
        <div class="chart-head"><strong>平均频谱${proc ? '对比' : ''}（dB）</strong>${legend}</div>
        <canvas data-chart="spectrum"></canvas>
      </div>
    </div>
  </div>`;
}

function mountCharts(root, viz, mode) {
  if (!root || !viz) return;
  const orig = mode === 'pair' ? viz.original : viz.input;
  const proc = mode === 'pair' ? viz.watermarked : null;
  if (!orig) return;
  const peak = Math.max(wavePeak(orig), proc ? wavePeak(proc) : 0);
  const waveLimit = peak > 0 ? Math.max(0.02, peak * 1.15) : 1.05;
  const cOrig = $('[data-chart="wave-original"]', root);
  if (cOrig) registerChart(cOrig, () => drawWaveformCanvas(cOrig, orig, '#2563eb', 'rgba(37, 99, 235, 0.22)', waveLimit));
  if (proc) {
    const cProc = $('[data-chart="wave-watermarked"]', root);
    if (cProc) registerChart(cProc, () => drawWaveformCanvas(cProc, proc, '#0f8a7f', 'rgba(15, 138, 127, 0.22)', waveLimit));
  }
  const spec = $('[data-chart="spectrum"]', root);
  if (spec) {
    const series = [{ feature: orig, color: '#2563eb' }];
    if (proc) series.push({ feature: proc, color: '#0f8a7f' });
    registerChart(spec, () => drawSpectrumCanvas(spec, series));
  }
}

/* ------------------------------------------------------------------ shared result builders */
function bannerHtml(tone, icon, title, description, badges = []) {
  const badgeHtml = badges.map((b) => `<span class="status-pill ${esc(b.cls || 'status-neutral')}">${esc(b.text)}</span>`).join('');
  return `<div class="result-banner ${esc(tone)}">
    <div class="result-banner-main">
      <span class="result-icon">${esc(icon)}</span>
      <div><h3>${esc(title)}</h3><p>${esc(description || '')}</p></div>
    </div>
    <div class="result-badges">${badgeHtml}</div>
  </div>`;
}

function metaChips(items) {
  return `<div class="result-meta">${items.filter(Boolean).map((item) => (
    `<span class="meta-chip">${esc(item.label)} <strong>${esc(item.value)}</strong></span>`
  )).join('')}</div>`;
}

function detailRows(rows) {
  return `<div class="detail-list">${rows.filter(Boolean).map((row) => (
    `<div class="detail-row"><span>${esc(row.label)}</span><strong>${esc(row.value)}</strong></div>`
  )).join('')}</div>`;
}

function metricCard(label, value, sub, toneClass = '') {
  return `<div class="metric-card ${esc(toneClass)}">
    <span class="metric-label">${esc(label)}</span>
    <span class="metric-value">${esc(value)}</span>
    <span class="metric-sub">${esc(sub || '')}</span>
  </div>`;
}

function errorResultHtml(title, err) {
  const et = (err && err.errorType) || 'ERROR';
  const msg = (err && err.message) || '请求失败';
  const rid = err && err.requestId
    ? `<div class="result-meta"><span class="meta-chip">请求 ID <strong>${esc(err.requestId)}</strong></span></div>`
    : '';
  return `${bannerHtml('danger', '×', title, msg, [{ text: et, cls: 'status-danger' }])}
    <div class="panel">${rid || '<p class="muted">未生成结果文件。</p>'}</div>`;
}

function renderRequestError(containerSelector, title, err) {
  const el = $(containerSelector);
  if (!el) return;
  el.innerHTML = errorResultHtml(title, err);
  el.classList.remove('hidden');
  scrollToElement(el);
}

function bitsDisplayHtml(bits) {
  if (!bits) return '<span class="muted">—</span>';
  const s = String(bits);
  const pattern = s.slice(0, 10);
  const payload = s.slice(10);
  return `<div class="bit-display">
    <div class="bit-group"><span class="bit-label">定位 pattern · 10 bit</span><span class="bit-seq pattern">${esc(pattern || '—')}</span></div>
    <div class="bit-group"><span class="bit-label">载荷 payload · 22 bit</span><span class="bit-seq payload">${esc(payload || '—')}</span></div>
    <div class="bit-group"><span class="bit-label">完整消息 · 32 bit</span><span class="bit-seq">${esc(s)}</span></div>
  </div>`;
}

/* ------------------------------------------------------------------ auth & shell */
async function doLogin(event) {
  event.preventDefault();
  const errorBox = $('#login-error');
  const button = $('#login-submit');
  const username = $('#login-username').value.trim();
  const password = $('#login-password').value;
  show(errorBox, false);
  if (!username || !password) {
    errorBox.textContent = '请输入用户名和密码';
    show(errorBox, true);
    return;
  }
  setBusy(button, true, '正在登录…');
  try {
    const result = await apiFetch('/api/auth/login', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ username, password }),
      skipAuthRedirect: true,
    });
    state.user = result.user;
    state.status = null;
    state.cases = null;
    state.apcInfo = null;
    state.wmModels = null;
    state.lastEncode = null;
    state.lastApcSign = null;
    $('#login-form').reset();
    enterApp();
    toast(`欢迎，${result.user.username}（${result.user.role_label || result.user.role}）`, 'success');
  } catch (err) {
    errorBox.textContent = `登录失败：${err.message}${err.errorType ? `（${err.errorType}）` : ''}`;
    show(errorBox, true);
  } finally {
    setBusy(button, false);
  }
}

async function doLogout() {
  try {
    await apiFetch('/api/auth/logout', { method: 'POST', skipAuthRedirect: true });
  } catch (_) { /* cookie still cleared server-side when reachable */ }
  state.user = null;
  state.status = null;
  state.cases = null;
  state.apcInfo = null;
  state.wmModels = null;
  state.lastEncode = null;
  state.lastApcSign = null;
  state.chartSpecs = [];
  ['#apc-result', '#wm-result'].forEach((selector) => {
    const el = $(selector);
    if (el) { el.innerHTML = ''; el.classList.add('hidden'); }
  });
  ['#apc-sign-form', '#apc-verify-form', '#wm-encode-form', '#wm-decode-form'].forEach((selector) => {
    const form = $(selector);
    if (form) form.reset();
  });
  updateApcCounter();
  updateWmEncodeCounter();
  updateWmDecodeCounter();
  show($('#wm-use-last-encode'), false);
  showLogin();
  toast('已退出登录', 'info');
}

function applyUserUI() {
  if (!state.user) return;
  const name = state.user.username || '';
  $('#user-name').textContent = name;
  $('#user-role').textContent = state.user.role_label || state.user.role || '';
  $('#user-avatar').textContent = (name || 'U').slice(0, 1).toUpperCase();
}

function enterApp() {
  applyUserUI();
  show($('#login-view'), false);
  show($('#app-view'), true);
  document.title = '音频内容保护平台 · APC × WavMark';
  if (!['#/home', '#/apc', '#/wavmark', '#/cases'].includes(location.hash)) {
    history.replaceState(null, '', '#/home');
  }
  route();
}

function route() {
  if (!state.user) return;
  const hash = (location.hash || '#/home').split('?')[0];
  const map = { '#/home': 'home', '#/apc': 'apc', '#/wavmark': 'wavmark', '#/cases': 'cases' };
  const pageName = map[hash] || 'home';
  $$('.page').forEach((p) => show(p, p.id === `page-${pageName}`));
  $$('[data-nav]').forEach((a) => a.classList.toggle('active', a.dataset.nav === pageName));
  window.scrollTo(0, 0);
  if (pageName === 'home') loadHomePage();
  if (pageName === 'apc') loadApcPage();
  if (pageName === 'wavmark') loadWavmarkPage();
  if (pageName === 'cases') loadCasesPage();
  setTimeout(redrawCharts, 80);
}

/* ------------------------------------------------------------------ home */
async function loadStatus(force = false) {
  if (state.status && !force) return state.status;
  const data = await apiFetch('/api/status');
  state.status = data;
  return data;
}

async function ensureCases() {
  if (state.cases) return state.cases;
  const data = await apiFetch('/api/cases');
  state.cases = data;
  return data;
}

function renderHomeStatus(status) {
  const badge = $('#home-status-badge');
  const body = $('#home-status-body');
  const healthy = status.apc && status.apc.available && status.wavmark && status.wavmark.available;
  badge.className = `status-pill ${healthy ? 'status-success' : 'status-warning'}`;
  badge.textContent = healthy ? '运行正常' : '部分需检查';
  const models = (status.wavmark && status.wavmark.models) || [];
  const modelText = models.length
    ? models.map((m) => `${m.display_name}：${m.available ? '可用' : '不可用'}`).join('；')
    : '未配置';
  const limits = status.limits || {};
  const rows = [
    ['服务名称', status.service || '—'],
    ['当前登录身份', `${status.user.username} · ${status.user.role_label || status.user.role}`],
    ['APC 服务', status.apc && status.apc.available ? `可用 · ${status.apc.core_version || 'apcaw'}` : '未就绪'],
    ['APC 演示密钥', status.apc && status.apc.key_ready ? '已就绪（私钥不出后端）' : '未初始化'],
    ['WavMark 模型', modelText],
    ['案例数据', status.cases_available ? '已生成，可访问 /api/cases' : '尚未生成'],
    ['音频时长限制', `APC ≤ ${limits.apc_max_duration_seconds || '—'} s · WavMark 1–${limits.wavmark_max_duration_seconds || '—'} s`],
    ['后端隔离', 'APC 与 WavMark 使用各自独立 Python 环境；网关子进程调用'],
  ];
  body.innerHTML = rows.map(([label, value]) => `<div class="kv-row"><span>${esc(label)}</span><strong>${esc(value)}</strong></div>`).join('');
  const limitItems = [
    ['APC 上传上限', `${Math.round((limits.apc_max_upload_bytes || 0) / 1048576)} MiB`],
    ['WavMark 上传上限', `${Math.round((limits.wavmark_max_upload_bytes || 0) / 1048576)} MiB`],
    ['并发处理', `APC ${limits.apc_concurrency || '—'} · WavMark ${limits.wavmark_concurrency || '—'}`],
    ['处理超时', `APC ${limits.apc_timeout_seconds || '—'} s · WavMark ${limits.wavmark_timeout_seconds || '—'} s`],
    ['结果保留', `${Math.round((limits.artifact_ttl_seconds || 0) / 60)} 分钟后自动清理`],
    ['认证方式', '会话签名 Cookie · 仅 admin / teacher'],
  ];
  $('#home-limits').innerHTML = limitItems.map(([label, value]) => (
    `<div class="limit-tile"><span>${esc(label)}</span><strong>${esc(value)}</strong></div>`
  )).join('');
}

async function loadHomePage() {
  const body = $('#home-status-body');
  const badge = $('#home-status-badge');
  if (!state.status) {
    body.innerHTML = '<div class="loading-line">正在读取 /api/status …</div>';
    badge.className = 'status-pill status-neutral';
    badge.textContent = '读取中';
  }
  try {
    const [status] = await Promise.all([loadStatus(), ensureCases().catch(() => null)]);
    if (state.user) renderHomeStatus(status);
  } catch (err) {
    badge.className = 'status-pill status-danger';
    badge.textContent = '状态读取失败';
    body.innerHTML = `<div class="alert alert-error">${esc(err.message || '无法读取平台状态')}</div>`;
  }
}

/* ------------------------------------------------------------------ APC */
function updateApcCounter() {
  const input = $('#apc-sign-message');
  const counter = $('#apc-sign-counter');
  if (!input || !counter) return;
  const bytes = new TextEncoder().encode(input.value).length;
  counter.textContent = `${bytes} / 159 字节`;
  counter.classList.toggle('over', bytes > 159);
}

function activateApcTab(name) {
  $$('[data-apc-tab]').forEach((btn) => {
    const active = btn.dataset.apcTab === name;
    btn.classList.toggle('active', active);
    btn.setAttribute('aria-selected', active ? 'true' : 'false');
  });
  $$('.apc-pane').forEach((pane) => show(pane, pane.dataset.apcPane === name));
}

function renderApcKeyBox(info) {
  const badge = $('#apc-key-badge');
  const box = $('#apc-key-box');
  if (!info || !info.available) {
    badge.className = 'status-pill status-danger';
    badge.textContent = '未初始化';
    box.innerHTML = '<div class="alert alert-warning">APC 演示密钥尚未准备好，请运行本地初始化脚本。</div>';
    return;
  }
  badge.className = 'status-pill status-success';
  badge.textContent = '密钥就绪';
  const rows = [
    ['状态', '服务器私钥已加载保护 · 公钥可下载'],
    ['公钥 SHA-256 指纹', shortHash(info.public_key_sha256, 24)],
    ['公钥 HEX（raw 32 B）', info.public_key_hex || '—'],
    ['固定 profile', info.requested_profile || 'wb'],
    ['消息上限', `${info.message_max_bytes || 159} UTF-8 字节`],
    ['音频时长上限', `${info.max_duration_seconds || 30} 秒`],
  ];
  box.innerHTML = `<div class="key-status-line"><span class="legend-dot" style="background:#15803d"></span>演示签名身份可用</div>`
    + rows.map(([k, v]) => `<div class="key-meta-row"><span>${esc(k)}</span><strong>${esc(v)}</strong></div>`).join('');
}

async function loadApcInfo(force = false) {
  if (state.apcInfo && !force) {
    renderApcKeyBox(state.apcInfo);
    return state.apcInfo;
  }
  if (!state.apcInfo) {
    const box = $('#apc-key-box');
    if (box) box.innerHTML = '<div class="loading-line">正在读取 /api/apc/info …</div>';
  }
  try {
    const info = await apiFetch('/api/apc/info');
    state.apcInfo = info;
    renderApcKeyBox(info);
    return info;
  } catch (err) {
    const badge = $('#apc-key-badge');
    const box = $('#apc-key-box');
    if (badge) { badge.className = 'status-pill status-danger'; badge.textContent = '读取失败'; }
    if (box) box.innerHTML = `<div class="alert alert-error">${esc(err.message || '读取公钥信息失败')}</div>`;
    return null;
  }
}

async function loadApcPage() {
  updateApcCounter();
  loadApcInfo(false);
}

async function submitApcSign(event) {
  event.preventDefault();
  const form = $('#apc-sign-form');
  const statusBox = $('#apc-sign-status');
  const resultBox = $('#apc-result');
  const button = $('#apc-sign-submit');
  const fileInput = $('#apc-sign-audio');
  const messageInput = $('#apc-sign-message');
  clearStatus(statusBox);
  const file = fileInput.files && fileInput.files[0];
  if (!file) {
    setFormAlert(statusBox, '请先上传原始音频文件。');
    return;
  }
  const message = messageInput.value;
  const bytes = new TextEncoder().encode(message).length;
  if (!bytes) {
    setFormAlert(statusBox, '签名消息不能为空。');
    return;
  }
  if (bytes > 159) {
    setFormAlert(statusBox, `签名消息过长：当前 UTF-8 编码后 ${bytes} 字节，上限为 159 字节。`);
    return;
  }
  const fd = new FormData();
  fd.append('audio', file, file.name);
  fd.append('message', message);
  setBusy(button, true, '正在签名并闭环验证…');
  setLoadingStatus(statusBox, '正在调用 APC 独立后端签名并回读验证，请稍候…');
  try {
    const data = await apiFetch('/api/apc/sign', { method: 'POST', body: fd });
    renderApcResult(data);
    resultBox.classList.remove('hidden');
    scrollToElement(resultBox);
  } catch (err) {
    renderRequestError('#apc-result', 'APC 签名请求失败', err);
  } finally {
    clearStatus(statusBox);
    setBusy(button, false);
  }
}

async function submitApcVerify(event) {
  event.preventDefault();
  const statusBox = $('#apc-verify-status');
  const resultBox = $('#apc-result');
  const button = $('#apc-verify-submit');
  clearStatus(statusBox);
  const fileInput = $('#apc-verify-audio');
  const file = fileInput.files && fileInput.files[0];
  if (!file) {
    setFormAlert(statusBox, '请先上传待验证音频文件。');
    return;
  }
  const useServer = $('#apc-use-server-key').checked;
  const pkInput = $('#apc-verify-public-key');
  const pkFile = pkInput.files && pkInput.files[0];
  if (!useServer && !pkFile) {
    setFormAlert(statusBox, '已取消使用服务器演示公钥，请上传自定义 Ed25519 公钥文件。');
    return;
  }
  const fd = new FormData();
  fd.append('audio', file, file.name);
  fd.append('use_server_key', useServer ? 'true' : 'false');
  if (!useServer) fd.append('public_key', pkFile, pkFile.name);
  setBusy(button, true, '正在提取消息并验证签名…');
  setLoadingStatus(statusBox, '正在调用 APC 独立后端提取消息并校验 Ed25519 签名，请稍候…');
  try {
    const data = await apiFetch('/api/apc/verify', { method: 'POST', body: fd });
    renderApcResult(data);
    resultBox.classList.remove('hidden');
    scrollToElement(resultBox);
  } catch (err) {
    renderRequestError('#apc-result', 'APC 验证请求失败', err);
  } finally {
    clearStatus(statusBox);
    setBusy(button, false);
  }
}

function renderApcResult(data) {
  const resultBox = $('#apc-result');
  const isSign = data.operation === 'sign';
  const files = data.files || {};
  let tone = 'neutral';
  let icon = 'i';
  let title = '';
  let description = '';
  if (isSign) {
    if (data.verified) {
      tone = 'success'; icon = '✓';
      title = '签名完成，闭环验证通过';
      description = '已生成水印音频并回读验证，提取消息与输入消息一致。';
    } else {
      tone = 'danger'; icon = '×';
      title = '签名未完成';
      description = data.error_message || '签名失败，未发布水印文件。';
    }
  } else if (data.verified) {
    tone = 'success'; icon = '✓';
    title = '验证通过：签名有效';
    description = '已从音频中提取消息并通过 Ed25519 公钥验签。';
  } else {
    tone = 'danger'; icon = '×';
    title = '验证未通过';
    description = data.error_message || data.reason || '未通过 APC 签名验证。';
  }
  const sigStatus = data.signature_status || 'not_checked';
  const sigCls = sigStatus === 'valid' ? 'status-success' : (sigStatus === 'invalid' ? 'status-danger' : 'status-neutral');
  const badges = [
    { text: data.verified ? 'verified = true' : 'verified = false', cls: data.verified ? 'status-success' : 'status-danger' },
    { text: `signature: ${sigStatus}`, cls: sigCls },
    { text: data.error_type ? `error: ${data.error_type}` : 'error: 无', cls: data.error_type ? 'status-warning' : 'status-neutral' },
    { text: fmtMs(data.elapsed_ms), cls: 'status-info' },
  ];
  const messageText = data.message !== null && data.message !== undefined ? data.message : '未提取到消息';
  const messageSub = data.message_utf8_valid === false ? '消息字节不是合法 UTF-8，已以替换字符显示' : '';
  const rows = [
    { label: 'verified', value: String(data.verified) },
    { label: 'signature_status', value: sigStatus },
    { label: 'error_type', value: data.error_type || '无' },
    data.error_message ? { label: 'error_message', value: data.error_message } : null,
    { label: 'reason（官方返回）', value: data.reason || '—' },
    { label: 'channel', value: data.channel || '—' },
    { label: 'profile', value: data.profile || data.requested_profile || 'wb' },
    { label: 'path', value: data.path || '—' },
    { label: 'rs_corrected', value: data.rs_corrected === null || data.rs_corrected === undefined ? '—' : String(data.rs_corrected) },
    { label: 'payload_bits', value: data.payload_bits === null || data.payload_bits === undefined ? '—' : String(data.payload_bits) },
    { label: 'candidates_tried / rs_passes / sig_checks', value: `${data.candidates_tried ?? '—'} / ${data.rs_passes ?? '—'} / ${data.sig_checks ?? '—'}` },
  ];
  if (isSign) rows.push({ label: 'message_length_bytes', value: `${data.message_length_bytes ?? '—'} 字节` });
  if (data.metrics && data.metrics.snr_db !== null && data.metrics.snr_db !== undefined) {
    rows.push({ label: 'SNR（归一化原始 vs 水印）', value: `${fmtNum(data.metrics.snr_db, 2)} dB` });
  }
  const audioInput = (data.audio && data.audio.input) || {};
  rows.push({ label: '输入音频时长 / 采样率', value: `${fmtNum(audioInput.normalized_duration_seconds ?? audioInput.duration_seconds, 2)} s · 归一化 ${audioInput.normalized_sample_rate || 44100} Hz` });
  if (data.audio && data.audio.output) {
    rows.push({ label: '输出音频', value: `${data.audio.output.sample_rate || 44100} Hz · ${data.audio.output.subtype || 'PCM_16'} · ${fmtNum(data.audio.output.duration_seconds, 2)} s` });
  }
  const meta = metaChips([
    { label: 'operation', value: data.operation || '—' },
    isSign ? { label: 'sign_status', value: data.sign_status || '—' } : null,
    { label: 'elapsed', value: fmtMs(data.elapsed_ms) },
    { label: 'worker', value: fmtMs(data.worker_elapsed_ms) },
    { label: 'artifact', value: shortHash(data.artifact_id, 10) },
  ]);
  const downloadButtons = [];
  if (isSign && files.watermarked_wav) {
    downloadButtons.push(`<a class="btn btn-primary btn-sm" href="${esc(files.watermarked_wav)}?download=1">下载水印 WAV</a>`);
    downloadButtons.push('<button class="btn btn-secondary btn-sm" type="button" data-verify-last>验证这份水印音频</button>');
  }
  if (files.original_wav) {
    downloadButtons.push(`<a class="btn btn-ghost btn-sm" href="${esc(files.original_wav)}?download=1">下载${isSign ? '原始归一化' : '上传归一化'} WAV</a>`);
  }
  if (files.result_json) {
    downloadButtons.push(`<a class="btn btn-ghost btn-sm" href="${esc(files.result_json)}?download=1">下载结果 JSON</a>`);
  }
  const audioCards = isSign
    ? `<div class="audio-compare">
        <div class="audio-card"><div class="audio-card-head"><strong>原始音频</strong><span>归一化 PCM16 WAV</span></div><audio controls preload="metadata" src="${esc(files.original_wav || '')}"></audio></div>
        <div class="audio-card"><div class="audio-card-head"><strong>水印音频</strong><span>签名后 PCM16 WAV</span></div><audio controls preload="metadata" src="${esc(files.watermarked_wav || '')}"></audio></div>
      </div>`
    : `<div class="audio-compare">
        <div class="audio-card"><div class="audio-card-head"><strong>待验证音频</strong><span>归一化 PCM16 播放</span></div><audio controls preload="metadata" src="${esc(files.original_wav || '')}"></audio></div>
      </div>`;
  const mediaPanel = `<div class="panel">
    <div class="section-subhead"><h3>音频播放与文件下载</h3><small>${isSign ? '原始与处理后同格式对比' : '上传音频归一化回读'}</small></div>
    ${audioCards}
    <div class="download-row chart-gap">${downloadButtons.join('')}</div>
  </div>`;
  const chartHtml = chartsPanelHtml(data.visualization, isSign ? 'pair' : 'single');
  resultBox.innerHTML = `
    ${bannerHtml(tone, icon, title, description, badges)}
    <div class="result-grid">
      <div class="panel">
        <div class="section-subhead"><h3>${isSign ? '签名与验证结果' : '验签结果与提取消息'}</h3><small>官方 apcaw 核心 · 固定 WB profile</small></div>
        <div class="message-box"><span class="label">提取消息（UTF-8）${messageSub ? ` · ${esc(messageSub)}` : ''}</span><div class="value">${esc(messageText)}</div></div>
        <div class="chart-gap">${detailRows(rows)}</div>
        <div class="chart-gap">${meta}</div>
      </div>
      ${mediaPanel}
    </div>
    ${chartHtml}
  `;
  if (chartHtml) mountCharts(resultBox, data.visualization, isSign ? 'pair' : 'single');
  if (isSign && files.watermarked_wav) {
    state.lastApcSign = {
      url: files.watermarked_wav,
      filename: 'apc_signed_watermarked.wav',
      artifactId: data.artifact_id,
    };
  }
}

async function useLastApcForVerify() {
  if (!state.lastApcSign) {
    toast('还没有可用的 APC 签名结果', 'error');
    return;
  }
  try {
    await setFileFromUrl('apc-verify-audio', state.lastApcSign.url, state.lastApcSign.filename);
    const cb = $('#apc-use-server-key');
    cb.checked = true;
    show($('#apc-custom-key-wrap'), false);
    activateApcTab('verify');
    clearStatus($('#apc-verify-status'));
    toast('已填入刚生成的水印音频，可直接点击验证', 'success');
    const form = $('#apc-verify-form');
    if (form) form.scrollIntoView({ behavior: 'smooth', block: 'center' });
  } catch (err) {
    toast(`载入水印音频失败：${err.message}`, 'error');
  }
}

/* ------------------------------------------------------------------ WavMark */
function cleanBitsInput(value) {
  return String(value || '').replace(/\s+/g, '');
}

function updateWmEncodeCounter() {
  const input = $('#wm-encode-message');
  const counter = $('#wm-encode-counter');
  if (!input || !counter) return;
  const bits = cleanBitsInput(input.value);
  const valid = /^[01]{32}$/.test(bits);
  counter.textContent = `${bits.length} / 32 bit${valid ? ' · 格式正确' : ' · 需为 32 位 0/1'}`;
  counter.classList.toggle('over', bits.length > 32);
}

function updateWmDecodeCounter() {
  const input = $('#wm-decode-message');
  const counter = $('#wm-decode-counter');
  if (!input || !counter) return;
  const raw = input.value;
  const bits = cleanBitsInput(raw);
  if (!bits) {
    counter.textContent = '未填写（将输出未验证解码）';
    counter.classList.remove('over');
    return;
  }
  const valid = /^[01]{32}$/.test(bits);
  counter.textContent = `${bits.length} / 32 bit${valid ? ' · 格式正确' : ' · 需为 32 位 0/1'}`;
  counter.classList.toggle('over', !valid && bits.length >= 32);
}

function setRandomMessage() {
  const input = $('#wm-encode-message');
  if (!input) return;
  let bits = '';
  for (let i = 0; i < 32; i += 1) bits += Math.random() < 0.5 ? '0' : '1';
  input.value = bits;
  updateWmEncodeCounter();
}

function activateWmTab(name) {
  $$('[data-wm-tab]').forEach((btn) => {
    const active = btn.dataset.wmTab === name;
    btn.classList.toggle('active', active);
    btn.setAttribute('aria-selected', active ? 'true' : 'false');
  });
  $$('.wm-pane').forEach((pane) => show(pane, pane.dataset.wmPane === name));
  if (name === 'decode' && state.lastEncode) show($('#wm-use-last-encode'), true);
}

function populateModelSelect(select, models) {
  if (!select) return;
  const previous = select.value;
  select.innerHTML = '';
  models.forEach((m) => {
    const opt = document.createElement('option');
    opt.value = m.key;
    opt.textContent = m.available ? m.display_name : `${m.display_name}（不可用）`;
    opt.disabled = !m.available;
    opt.dataset.description = m.description || '';
    opt.dataset.sha = m.sha256 || '';
    opt.dataset.step = m.step === null || m.step === undefined ? '' : String(m.step);
    select.appendChild(opt);
  });
  const wanted = models.find((m) => m.key === previous && m.available)
    || models.find((m) => m.available)
    || models.find((m) => m.key === previous)
    || models[0];
  if (wanted) select.value = wanted.key;
}

function updateModelHint(which) {
  const select = which === 'encode' ? $('#wm-encode-model') : $('#wm-decode-model');
  const hint = which === 'encode' ? $('#wm-encode-model-hint') : null;
  if (!select) return;
  const opt = select.options[select.selectedIndex];
  if (which === 'decode') return;
  if (!opt) { if (hint) hint.textContent = '暂无可用模型。'; return; }
  const model = state.wmModels && state.wmModels.models ? state.wmModels.models.find((m) => m.key === select.value) : null;
  if (hint) {
    if (model) {
      hint.textContent = `${model.description || '模型'} ${model.step ? `· step ${model.step}` : ''} · SHA-256 ${shortHash(model.sha256, 16)}`;
    } else {
      hint.textContent = '模型在独立 WavMark 环境中 CPU 加载，并校验权重 SHA256。';
    }
  }
}

function renderWmModelsBox(data) {
  const badge = $('#wm-models-badge');
  const box = $('#wm-models-box');
  const models = (data && data.models) || [];
  const available = models.filter((m) => m.available).length;
  badge.className = `status-pill ${available === models.length && available > 0 ? 'status-success' : (available > 0 ? 'status-warning' : 'status-danger')}`;
  badge.textContent = `${available} / ${models.length} 可用`;
  if (!models.length) {
    box.innerHTML = '<div class="alert alert-warning">没有配置 WavMark 模型。</div>';
    return;
  }
  box.innerHTML = models.map((m) => {
    const meta = [];
    if (m.step) meta.push(`step ${m.step}`);
    meta.push(`SHA-256 ${shortHash(m.sha256, 16)}`);
    meta.push(m.available ? '权重文件可用' : '权重文件或环境缺失');
    return `<div class="model-item">
      <div class="model-item-head"><strong>${esc(m.display_name)}</strong><span class="status-pill ${m.available ? 'status-success' : 'status-danger'}">${m.available ? '可用' : '不可用'}</span></div>
      <p>${esc(m.description || '')}</p>
      <small>${esc(meta.join(' · '))}</small>
    </div>`;
  }).join('');
}

async function loadWmModels(force = false) {
  if (state.wmModels && !force) {
    const models = state.wmModels.models || [];
    populateModelSelect($('#wm-encode-model'), models);
    populateModelSelect($('#wm-decode-model'), models);
    renderWmModelsBox(state.wmModels);
    updateModelHint('encode');
    return state.wmModels;
  }
  if (!state.wmModels) {
    const box = $('#wm-models-box');
    if (box) box.innerHTML = '<div class="loading-line">正在读取 /api/wavmark/models …</div>';
  }
  try {
    const data = await apiFetch('/api/wavmark/models');
    state.wmModels = data;
    const models = data.models || [];
    populateModelSelect($('#wm-encode-model'), models);
    populateModelSelect($('#wm-decode-model'), models);
    renderWmModelsBox(data);
    updateModelHint('encode');
    return data;
  } catch (err) {
    const badge = $('#wm-models-badge');
    const box = $('#wm-models-box');
    if (badge) { badge.className = 'status-pill status-danger'; badge.textContent = '读取失败'; }
    if (box) box.innerHTML = `<div class="alert alert-error">${esc(err.message || '读取模型信息失败')}</div>`;
    return null;
  }
}

async function loadWavmarkPage() {
  updateWmEncodeCounter();
  updateWmDecodeCounter();
  await loadWmModels(false);
  if (state.lastEncode) show($('#wm-use-last-encode'), true);
}

async function submitWmEncode(event) {
  event.preventDefault();
  const statusBox = $('#wm-encode-status');
  const resultBox = $('#wm-result');
  const button = $('#wm-encode-submit');
  clearStatus(statusBox);
  const file = $('#wm-encode-audio').files && $('#wm-encode-audio').files[0];
  if (!file) {
    setFormAlert(statusBox, '请先上传原始音频文件。');
    return;
  }
  const bits = cleanBitsInput($('#wm-encode-message').value);
  if (!/^[01]{32}$/.test(bits)) {
    setFormAlert(statusBox, '32-bit 消息格式无效：必须恰好包含 32 个字符，且只能是 0 和 1。');
    return;
  }
  const model = $('#wm-encode-model').value;
  const fd = new FormData();
  fd.append('audio', file, file.name);
  fd.append('message', bits);
  fd.append('model', model);
  setBusy(button, true, '正在嵌入并闭环解码…');
  setLoadingStatus(statusBox, '正在独立 WavMark 环境中执行编码与闭环解码；CPU 推理可能需要数秒到数十秒，请保持页面打开…');
  try {
    const data = await apiFetch('/api/wavmark/encode', { method: 'POST', body: fd });
    renderWmEncodeResult(data);
    resultBox.classList.remove('hidden');
    scrollToElement(resultBox);
    if (data.files && data.files.watermarked_wav) {
      state.lastEncode = {
        url: data.files.watermarked_wav,
        filename: `wavmark_${(data.model && data.model.key) || model}_watermarked.wav`,
        message: (data.message && data.message.bits) || bits,
        model: (data.model && data.model.key) || model,
        artifactId: data.artifact_id,
      };
      show($('#wm-use-last-encode'), true);
    }
  } catch (err) {
    renderRequestError('#wm-result', 'WavMark 嵌入请求失败', err);
  } finally {
    clearStatus(statusBox);
    setBusy(button, false);
  }
}

async function submitWmDecode(event) {
  event.preventDefault();
  const statusBox = $('#wm-decode-status');
  const resultBox = $('#wm-result');
  const button = $('#wm-decode-submit');
  clearStatus(statusBox);
  const file = $('#wm-decode-audio').files && $('#wm-decode-audio').files[0];
  if (!file) {
    setFormAlert(statusBox, '请先上传待解码音频文件。');
    return;
  }
  const raw = cleanBitsInput($('#wm-decode-message').value);
  if (raw && !/^[01]{32}$/.test(raw)) {
    setFormAlert(statusBox, '参考消息格式无效：留空，或填写恰好 32 位仅包含 0/1 的消息。');
    return;
  }
  const model = $('#wm-decode-model').value;
  const fd = new FormData();
  fd.append('audio', file, file.name);
  fd.append('message', raw || '');
  fd.append('model', model);
  setBusy(button, true, '正在解码并评估…');
  setLoadingStatus(statusBox, '正在独立 WavMark 环境中解码；如未命中分片网格，将执行有限范围的 5% EUL 偏移搜索…');
  try {
    const data = await apiFetch('/api/wavmark/decode', { method: 'POST', body: fd });
    renderWmDecodeResult(data);
    resultBox.classList.remove('hidden');
    scrollToElement(resultBox);
  } catch (err) {
    renderRequestError('#wm-result', 'WavMark 解码请求失败', err);
  } finally {
    clearStatus(statusBox);
    setBusy(button, false);
  }
}

function segmentsTableHtml(segments) {
  if (!Array.isArray(segments) || !segments.length) return '<p class="muted">无分片记录</p>';
  const rows = segments.map((s) => `<tr>
    <td>${esc(s.index ?? '—')}</td>
    <td class="num">${esc(fmtNum(s.start_seconds, 2))}</td>
    <td>${s.encoded ? '已嵌入' : (s.skipped ? '已跳过' : '—')}</td>
    <td class="num">${esc(s.encode_calls ?? '—')}</td>
    <td class="num">${esc(s.repeats ?? '—')}</td>
    <td class="num">${esc(fmtNum(s.first_pass_snr_db, 2))}</td>
    <td class="num">${esc(fmtNum(s.final_snr_db, 2))}</td>
    <td>${esc(s.reason || '—')}</td>
  </tr>`).join('');
  return `<div class="table-wrap"><table class="data-table">
    <thead><tr><th>#</th><th class="num">起始 s</th><th>状态</th><th class="num">编码次数</th><th class="num">额外重复</th><th class="num">首遍 SNR dB</th><th class="num">最终 SNR dB</th><th>原因</th></tr></thead>
    <tbody>${rows}</tbody>
  </table></div>`;
}

function renderWmEncodeResult(data) {
  const resultBox = $('#wm-result');
  const files = data.files || {};
  const metrics = data.metrics || {};
  const rt = data.decode || {};
  const rtMetrics = rt.metrics || {};
  const proto = data.protocol || {};
  const model = data.model || {};
  const warnings = Array.isArray(data.warnings) ? data.warnings.slice() : [];
  if (data.warning && !warnings.includes(data.warning)) warnings.unshift(data.warning);
  if (rt.warning && !warnings.includes(rt.warning)) warnings.push(rt.warning);
  const exact = metrics.exact_match === true;
  const tone = exact ? 'success' : 'warning';
  const icon = exact ? '✓' : '!';
  const title = exact ? '水印嵌入完成，闭环解码精确恢复' : '水印嵌入完成，但闭环解码未完全一致';
  const description = exact
    ? '已生成 16 kHz 单声道 PCM16 水印 WAV；回读后的音频通过长音频协议解码，恢复出与输入相同的 32-bit 消息。'
    : (rt.warning || data.warning || '水印音频已生成，但闭环解码结果未达到精确匹配，请查看指标与告警。');
  const badges = [
    { text: model.display_name || model.key || 'WavMark', cls: 'status-info' },
    { text: 'encode', cls: 'status-neutral' },
    { text: `BER ${fmtPercentValue(metrics.ber_percent, 2)}`, cls: exact ? 'status-success' : 'status-warning' },
    { text: fmtMs(data.elapsed_ms), cls: 'status-neutral' },
  ];
  const metricHtml = [
    metricCard('BER', fmtPercentValue(metrics.ber_percent, 2), `${metrics.bit_errors ?? '—'} / ${metrics.bit_count ?? 32} bit · ${metrics.ber_status || '—'}`, 'accent-blue'),
    metricCard('Exact Rate', fmtPercentRatio(metrics.exact_rate, 1), metrics.exact_match === true ? '32 / 32 精确匹配' : '未达到精确匹配', 'accent-teal'),
    metricCard('SNR', isNum(metrics.snr_db) ? `${fmtNum(metrics.snr_db, 2)} dB` : '—', `原音 vs 水印 · ${metrics.snr_status || '—'}`, 'accent-blue'),
    metricCard('PESQ', isNum(metrics.pesq) ? fmtNum(metrics.pesq, 3) : '—', `PESQ-WB raw MOS · ${metrics.pesq_status || '—'}`, 'accent-amber'),
  ].join('');
  const protocolRows = [
    { label: '模型', value: `${model.display_name || '—'}${model.checkpoint_step ? ` · step ${model.checkpoint_step}` : ''}` },
    { label: '权重 SHA-256', value: model.checkpoint_sha256 ? shortHash(model.checkpoint_sha256, 20) : '—' },
    { label: '协议', value: `${proto.name || 'wavmark_long_audio_paper10_22'} · ${proto.description || ''}` },
    { label: '消息拆分', value: `pattern ${proto.message_pattern_bits ?? 10} bit + payload ${proto.message_payload_bits ?? 22} bit` },
    { label: '分片规格', value: `EUL ${proto.eul_samples ?? 16000} 采样 (1 s) · guard ${proto.guard_samples ?? '—'} 采样 (${fmtMs((proto.guard_samples || 0) / 16)}) · chunk ${proto.chunk_samples ?? '—'}` },
    { label: '分片统计', value: `共 ${proto.n_chunks ?? '—'} 片段 · 已嵌入 ${proto.encoded_segments ?? '—'} · 跳过 ${proto.skipped_segments ?? '—'}` },
    { label: '覆盖与尾部', value: `水印覆盖 ${fmtPercentRatio(proto.coverage_ratio, 1)} · 尾部 ${proto.tail_samples_unwatermarked ?? '—'} 采样 (${fmtNum(proto.tail_seconds_unwatermarked, 3)} s) 保持原样` },
    { label: 'SNR 重复控制', value: `首遍 < ${proto.snr_min_db ?? 20} dB 跳过 · > ${proto.max_snr_db ?? 38} dB 重复，最多额外 ${proto.max_extra_encodes ?? 10} 次（${proto.repeat_rule || 'paper_gt'}）` },
    proto.single_fragment_no_guard ? { label: '边界适配', value: '1.0–1.1 秒单片段：使用 0 guard 单 EUL 编码，无后续块' } : null,
    { label: '解码窗口', value: rt.details ? `${rt.details.windows_in_grid ?? '—'} 个网格窗口，共解码 ${rt.details.windows_decoded_total ?? '—'} 次 · 偏移搜索 ${rt.details.offset_search_performed ? '是' : '否'}` : '—' },
    { label: '解码耗时', value: fmtSeconds(rt.details ? rt.details.decode_seconds : null) },
  ];
  const rtRows = [
    { label: '闭环 decode_status', value: rt.decode_status || '—' },
    { label: 'watermark_detected', value: String(rt.watermark_detected) },
    { label: '恢复消息', value: rt.decoded && rt.decoded.message ? rt.decoded.message : '—' },
    { label: '与输入消息一致', value: rtMetrics.exact_match === true ? '是（32 / 32 bit）' : '否' },
    { label: '最佳 pattern 相似度', value: isNum(rtMetrics.best_pattern_similarity) ? `${fmtNum(rtMetrics.best_pattern_similarity, 2)}（阈值 ${rtMetrics.detection_threshold ?? 0.8}）` : '—' },
    { label: '解码聚合方式', value: rt.details && rt.details.aggregation ? `${rt.details.aggregation}（paper_best）` : '—' },
    rt.warning ? { label: '解码告警', value: rt.warning } : null,
  ];
  const warningHtml = warnings.length
    ? `<div class="alert alert-warning"><strong>处理提示</strong>${warnings.map((w) => `<div>${esc(w)}</div>`).join('')}</div>`
    : '';
  const downloadButtons = [
    files.watermarked_wav ? `<a class="btn btn-primary btn-sm" href="${esc(files.watermarked_wav)}?download=1">下载水印 WAV</a>` : '',
    files.watermarked_wav ? '<button class="btn btn-secondary btn-sm" type="button" data-use-for-decode>使用此结果去提取</button>' : '',
    files.original_wav ? `<a class="btn btn-ghost btn-sm" href="${esc(files.original_wav)}?download=1">下载原始归一化 WAV</a>` : '',
    files.result_json ? `<a class="btn btn-ghost btn-sm" href="${esc(files.result_json)}?download=1">下载结果 JSON</a>` : '',
  ].filter(Boolean).join('');
  const meta = metaChips([
    { label: 'operation', value: data.operation || 'encode' },
    { label: 'elapsed', value: fmtMs(data.elapsed_ms) },
    { label: 'worker', value: fmtMs(data.worker_elapsed_ms) },
    { label: 'embed', value: fmtSeconds(data.timing && data.timing.embed_seconds) },
    { label: 'artifact', value: shortHash(data.artifact_id, 10) },
  ]);
  const input = (data.audio && data.audio.input) || {};
  const output = (data.audio && data.audio.output) || {};
  const audioPanel = `<div class="panel">
    <div class="section-subhead"><h3>音频播放与文件下载</h3><small>输出为 16 kHz 单声道 PCM16 WAV</small></div>
    <div class="audio-compare">
      <div class="audio-card"><div class="audio-card-head"><strong>原始音频（归一化）</strong><span>${esc(fmtNum(input.normalized_duration_seconds, 2))} s · 16 kHz</span></div><audio controls preload="metadata" src="${esc(files.original_wav || '')}"></audio></div>
      <div class="audio-card"><div class="audio-card-head"><strong>含水印音频</strong><span>${esc(fmtNum(output.duration_seconds, 2))} s · ${esc(output.subtype || 'PCM_16')} · ${esc(fmtBytes(output.bytes))}</span></div><audio controls preload="metadata" src="${esc(files.watermarked_wav || '')}"></audio></div>
    </div>
    <div class="chart-gap">${detailRows([
      { label: '输入原始采样率 / 声道', value: `${input.original_sample_rate ?? '—'} Hz / ${input.original_channels ?? '—'} 声道` },
      { label: '预处理', value: `${input.reader || '—'} · mono=${input.mono_mode || '—'} · ${input.resample_method || 'none'}` },
      { label: '输出量化裁剪采样数', value: String(output.clipping_samples ?? 0) },
      (input.notices && input.notices.length) ? { label: '预处理提示', value: input.notices.join('；') } : null,
    ])}</div>
    <div class="download-row chart-gap">${downloadButtons}</div>
  </div>`;
  const msgPanel = `<div class="panel">
    <div class="section-subhead"><h3>消息与长音频协议</h3><small>32-bit 消息 = 10-bit pattern + 22-bit payload</small></div>
    <div class="message-box"><span class="label">输入 32-bit 消息</span>${bitsDisplayHtml(data.message && data.message.bits)}</div>
    <div class="chart-gap">${detailRows(protocolRows)}</div>
    ${Array.isArray(proto.segments) && proto.segments.length ? `<details class="segments-details chart-gap"><summary>查看分片明细（${proto.segments.length} 个片段）</summary>${segmentsTableHtml(proto.segments)}</details>` : ''}
    <div class="chart-gap">${meta}</div>
  </div>`;
  const metricPanel = `<div class="panel">
    <div class="section-subhead"><h3>质量与恢复指标</h3><small>SNR/PESQ 基于嵌入数组；BER/Exact Rate 基于返回 PCM16 WAV 回读闭环解码</small></div>
    <div class="metric-grid">${metricHtml}</div>
    ${warningHtml ? `<div class="chart-gap">${warningHtml}</div>` : ''}
  </div>`;
  const rtPanel = `<div class="panel">
    <div class="section-subhead"><h3>闭环解码详情</h3><small>与单独调用 Decode 相同的长音频解码规则</small></div>
    <div class="message-box"><span class="label">闭环解码消息</span>${bitsDisplayHtml(rt.decoded && rt.decoded.message)}</div>
    <div class="chart-gap">${detailRows(rtRows)}</div>
  </div>`;
  const chartHtml = chartsPanelHtml(data.visualization, 'pair');
  resultBox.innerHTML = `
    ${bannerHtml(tone, icon, title, description, badges)}
    <div class="result-grid">${metricPanel}${audioPanel}</div>
    <div class="result-grid">${msgPanel}${rtPanel}</div>
    ${chartHtml}
  `;
  if (chartHtml) mountCharts(resultBox, data.visualization, 'pair');
}

function renderWmDecodeResult(data) {
  const resultBox = $('#wm-result');
  const files = data.files || {};
  const metrics = data.metrics || {};
  const details = data.decode_details || {};
  const model = data.model || {};
  const decoded = data.decoded || {};
  const status = data.decode_status || 'unknown';
  const detected = data.watermark_detected;
  let tone = 'warning';
  let icon = '!';
  let title = '';
  let description = '';
  if (status === 'ok' && detected === true) {
    tone = 'success'; icon = '✓';
    title = '解码完成：检测到可靠水印';
    description = '聚合解码消息通过 10-bit pattern 置信度检查，并已按参考消息计算 BER 与 Exact Rate。';
  } else if (status === 'low_confidence' || detected === false) {
    tone = 'danger'; icon = '×';
    title = '解码完成：未检测到可靠水印';
    description = data.warning || '最佳 pattern 匹配度低于阈值，解码消息不可信；请确认音频、模型与参考消息是否正确。';
  } else if (status === 'unverified') {
    tone = 'warning'; icon = '?';
    title = '已输出解码消息（未提供参考消息）';
    description = data.warning || '未提供参考消息时无法校验 pattern 置信度，也无法计算 BER / Exact Rate。';
  } else {
    title = '解码结果需要检查';
    description = data.warning || '请查看详细解码信息。';
  }
  const badges = [
    { text: `decode: ${status}`, cls: status === 'ok' ? 'status-success' : (status === 'low_confidence' ? 'status-danger' : 'status-warning') },
    { text: `watermark_detected: ${String(detected)}`, cls: detected === true ? 'status-success' : (detected === false ? 'status-danger' : 'status-neutral') },
    { text: model.display_name || model.key || 'WavMark', cls: 'status-info' },
    { text: fmtMs(data.elapsed_ms), cls: 'status-neutral' },
  ];
  const metricHtml = [
    metricCard('BER', metrics.ber_percent !== null && metrics.ber_percent !== undefined ? fmtPercentValue(metrics.ber_percent, 2) : '—', metrics.reference_provided ? `${metrics.bit_errors ?? '—'} / ${metrics.bit_count ?? 32} bit` : '未提供参考消息，不可计算', 'accent-blue'),
    metricCard('Exact Rate', metrics.exact_rate !== null && metrics.exact_rate !== undefined ? fmtPercentRatio(metrics.exact_rate, 1) : '—', metrics.reference_provided ? (metrics.exact_match ? '32 / 32 精确匹配' : '未精确匹配') : '未提供参考消息，不可计算', 'accent-teal'),
    metricCard('Pattern 相似度', isNum(metrics.best_pattern_similarity) ? fmtNum(metrics.best_pattern_similarity, 2) : '—', `阈值 ${metrics.detection_threshold ?? 0.8} · ${detected === true ? '检测到可靠水印' : (detected === false ? '未检测到可靠水印' : '未校验')}`, 'accent-amber'),
    metricCard('比特错误', metrics.bit_errors !== null && metrics.bit_errors !== undefined ? `${metrics.bit_errors} / ${metrics.bit_count ?? 32}` : '—', metrics.reference_provided ? (metrics.exact_match ? '无错误' : '存在错误比特') : '未提供参考消息，不可计算', 'accent-blue'),
  ].join('');
  const rows = [
    { label: '模型', value: `${model.display_name || '—'}${model.checkpoint_step ? ` · step ${model.checkpoint_step}` : ''}` },
    { label: '权重 SHA-256', value: model.checkpoint_sha256 ? shortHash(model.checkpoint_sha256, 20) : '—' },
    { label: '参考消息', value: data.reference_provided ? (data.reference_message && data.reference_message.bits) || '已提供' : '未提供' },
    { label: 'watermark_detected', value: String(detected) },
    { label: '最佳 pattern 相似度 / 阈值', value: isNum(metrics.best_pattern_similarity) ? `${fmtNum(metrics.best_pattern_similarity, 4)} / ${metrics.detection_threshold ?? 0.8}` : `— / ${metrics.detection_threshold ?? 0.8}` },
    { label: '解码网格窗口数', value: String(details.windows_in_grid ?? '—') },
    { label: '总解码窗口调用次数', value: String(details.windows_decoded_total ?? '—') },
    { label: '选中的聚合窗口数', value: String(details.selected_count ?? (Array.isArray(details.selected_windows) ? details.selected_windows.length : '—')) },
    { label: '选中位置（采样）', value: Array.isArray(details.selected_positions_samples) && details.selected_positions_samples.length ? details.selected_positions_samples.slice(0, 8).join(', ') + (details.selected_positions_samples.length > 8 ? ' …' : '') : '—' },
    { label: '偏移搜索', value: details.offset_search_performed ? `是 · 偏移 ${details.offset_samples ?? 0} 采样（${fmtMs((details.offset_samples || 0) / 16)}）· ${details.offset_search_windows ?? 0} 个窗口（5% EUL 步长）` : '否（编码分片网格已命中）' },
    { label: '聚合方式', value: `${details.aggregation || 'paper_best'} · pattern ${details.pattern_bits ?? 10} bit + payload ${details.payload_bits ?? 22} bit` },
    { label: '单片段无 guard 适配', value: details.single_chunk_no_guard ? '是（1.0–1.1 秒单片段编码）' : '否' },
    { label: '解码耗时', value: fmtSeconds(details.decode_seconds) },
  ];
  if (metrics.snr_reason || metrics.pesq_reason) {
    rows.push({ label: 'SNR / PESQ', value: '解码接口没有原始宿主音频，无法计算 SNR / PESQ（不适用）' });
  }
  if (data.warning) rows.push({ label: '告警', value: data.warning });
  const input = (data.audio && data.audio.input) || {};
  const downloadButtons = [
    files.original_wav ? `<a class="btn btn-primary btn-sm" href="${esc(files.original_wav)}?download=1">下载归一化输入 WAV</a>` : '',
    files.result_json ? `<a class="btn btn-ghost btn-sm" href="${esc(files.result_json)}?download=1">下载结果 JSON</a>` : '',
  ].filter(Boolean).join('');
  const warningHtml = data.warning
    ? `<div class="alert alert-${tone === 'danger' ? 'error' : 'warning'}"><strong>解码提示</strong><div>${esc(data.warning)}</div></div>`
    : '';
  const meta = metaChips([
    { label: 'operation', value: data.operation || 'decode' },
    { label: 'elapsed', value: fmtMs(data.elapsed_ms) },
    { label: 'worker', value: fmtMs(data.worker_elapsed_ms) },
    { label: 'reference', value: data.reference_provided ? 'provided' : 'not provided' },
    { label: 'artifact', value: shortHash(data.artifact_id, 10) },
  ]);
  const messagePanel = `<div class="panel">
    <div class="section-subhead"><h3>解码消息与判定</h3><small>先看 decode_status / watermark_detected，再解读 BER</small></div>
    ${warningHtml ? `<div class="chart-gap">${warningHtml}</div>` : ''}
    <div class="message-box chart-gap"><span class="label">解码消息（32 bit）</span>${bitsDisplayHtml(decoded.message)}</div>
    ${data.reference_provided ? `<div class="message-box chart-gap"><span class="label">参考消息（32 bit）</span>${bitsDisplayHtml(data.reference_message && data.reference_message.bits)}</div>` : ''}
    <div class="chart-gap">${detailRows(rows)}</div>
    <div class="chart-gap">${meta}</div>
  </div>`;
  const metricPanel = `<div class="panel">
    <div class="section-subhead"><h3>解码指标</h3><small>BER / Exact Rate 仅在提供参考消息时计算；SNR / PESQ 不适用于纯解码</small></div>
    <div class="metric-grid">${metricHtml}</div>
  </div>`;
  const audioPanel = `<div class="panel">
    <div class="section-subhead"><h3>音频播放与文件下载</h3><small>归一化播放文件 · ${esc(fmtNum(input.normalized_duration_seconds, 2))} s · 16 kHz 单声道 PCM16</small></div>
    <div class="audio-compare">
      <div class="audio-card"><div class="audio-card-head"><strong>待解码音频（归一化）</strong><span>${esc(fmtNum(input.normalized_duration_seconds, 2))} s · 16 kHz</span></div><audio controls preload="metadata" src="${esc(files.original_wav || '')}"></audio></div>
    </div>
    <div class="chart-gap">${detailRows([
      { label: '输入原始采样率 / 声道', value: `${input.original_sample_rate ?? '—'} Hz / ${input.original_channels ?? '—'} 声道` },
      { label: '预处理', value: `${input.reader || '—'} · mono=${input.mono_mode || '—'} · ${input.resample_method || 'none'}` },
      (input.notices && input.notices.length) ? { label: '预处理提示', value: input.notices.join('；') } : null,
    ])}</div>
    <div class="download-row chart-gap">${downloadButtons}</div>
  </div>`;
  const chartHtml = chartsPanelHtml(data.visualization, 'single');
  resultBox.innerHTML = `
    ${bannerHtml(tone, icon, title, description, badges)}
    <div class="result-grid">${messagePanel}${metricPanel}</div>
    ${audioPanel}
    ${chartHtml}
  `;
  if (chartHtml) mountCharts(resultBox, data.visualization, 'single');
}

async function useLastEncodeForDecode() {
  if (!state.lastEncode) {
    toast('还没有可用的 WavMark 嵌入结果', 'error');
    return;
  }
  try {
    await setFileFromUrl('wm-decode-audio', state.lastEncode.url, state.lastEncode.filename);
    $('#wm-decode-message').value = state.lastEncode.message || '';
    updateWmDecodeCounter();
    const select = $('#wm-decode-model');
    if (select && Array.from(select.options).some((opt) => opt.value === state.lastEncode.model && !opt.disabled)) {
      select.value = state.lastEncode.model;
    }
    activateWmTab('decode');
    clearStatus($('#wm-decode-status'));
    toast('已填入上次嵌入的水印音频、模型与消息，可直接解码', 'success');
    const form = $('#wm-decode-form');
    if (form) form.scrollIntoView({ behavior: 'smooth', block: 'center' });
  } catch (err) {
    toast(`载入水印音频失败：${err.message}`, 'error');
  }
}

/* ------------------------------------------------------------------ cases */
function renderCases(data) {
  const box = $('#cases-content');
  const apc = data.apc || {};
  const wm = data.wavmark || {};
  const sources = data.sources || [];
  const disclaimer = `<div class="disclaimer-box">
    <span class="result-icon" style="background:#e6efff;color:#14337d">i</span>
    <div><strong>数据口径声明</strong>${esc(data.disclaimer || '以下全部为已有真实实验结果的只读整理，未使用示意数据。')}</div>
  </div>`;
  const overviewCards = (cards) => `<div class="case-overview-grid">${(cards || []).map((c) => (
    `<div class="stat-tile"><span class="stat-label">${esc(c.label)}</span><strong>${esc(c.value)}</strong><small>${esc(c.sub || '')}</small></div>`
  )).join('')}</div>`;

  const apcRows = (apc.verification_rows || []).map((r) => `<tr class="${r.condition === 'identity' ? 'highlight-row' : ''}">
    <td>${esc(r.attack)}</td><td class="num">${esc(r.verified)} / ${esc(r.n)}</td><td class="num">${esc(r.rejected)}</td>
    <td class="num">${esc(r.rate)}</td><td class="num">${esc(r.paper)}</td><td class="num">${esc(r.unquantized)}</td>
  </tr>`).join('');
  const apcQualityRows = (apc.quality_rows || []).map((r) => `<tr>
    <td>${esc(r.attack)}</td><td class="num">${esc(r.pesq)}</td><td class="num">${esc(r.snr)}</td><td class="num">${esc(r.stoi)}</td>
  </tr>`).join('');
  const apcCases = (apc.cases || []).map((c) => `<article class="case-card ${c.tone === 'success' ? 'success' : 'danger'}">
    <h4>${esc(c.title)} <span class="status-pill ${c.tone === 'success' ? 'status-success' : 'status-danger'}">${esc(c.badge || (c.tone === 'success' ? '验签成功' : '验签失败'))}</span></h4>
    <p>${esc(c.description || '')}</p>
    <div class="case-fields">${(c.fields || []).map((f) => `<div><span>${esc(f.label)}</span><strong>${esc(f.value)}</strong></div>`).join('')}</div>
  </article>`).join('');
  const apcFigures = (apc.figures || []).map((f) => figureHtml(f)).join('');
  const apcSection = `<section class="case-section">
    <div class="panel">
      <div class="section-subhead"><div><p class="eyebrow">APC · Real experiments</p><h2>${esc(apc.title || 'APC 真实实验与案例')}</h2></div><span class="chip chip-info">${esc(apc.badge || 'Phase 4 PCM16')}</span></div>
      <p class="muted">${esc(apc.subtitle || '')}</p>
      ${overviewCards(apc.overview_cards)}
      <div class="section-subhead chart-gap"><h3>八种条件验签率（PCM16 主实验）</h3><small>真实实验计数与论文/未量化候选对照</small></div>
      <div class="table-wrap"><table class="data-table">
        <thead><tr><th>攻击 / 条件</th><th class="num">本地 verified / n</th><th class="num">rejected</th><th class="num">本地验签率</th><th class="num">论文验签率</th><th class="num">未量化候选验签率</th></tr></thead>
        <tbody>${apcRows}</tbody>
      </table></div>
      <details class="segments-details chart-gap"><summary>本地音频质量指标（各条件均值）</summary>
        <div class="table-wrap chart-gap"><table class="data-table">
          <thead><tr><th>攻击 / 条件</th><th class="num">PESQ-WB</th><th class="num">SNR dB</th><th class="num">STOI</th></tr></thead>
          <tbody>${apcQualityRows}</tbody>
        </table></div>
      </details>
      <div class="section-subhead chart-gap"><h3>真实验签成功与失败案例</h3><small>来自 Stage E07 与 Phase 4 的逐样本结果</small></div>
      <div class="case-case-grid">${apcCases}</div>
      <div class="section-subhead chart-gap"><h3>APC 实验图表</h3><small>复制自已归档 PNG，内容未修改</small></div>
      <div class="figure-grid">${apcFigures}</div>
    </div>
  </section>`;

  const modelRows = (wm.model_comparison || []).map((r) => `<tr>
    <td>${esc(r.label)}</td><td class="num">${esc(r.official)}</td><td class="num">${esc(r.cv)}</td><td class="wrap">${esc(r.note || '')}</td>
  </tr>`).join('');
  const attackRows = (wm.attack_rows || []).map((r) => `<tr>
    <td>${esc(r.condition)}</td><td class="num">${esc(r.official_ber)}</td><td class="num">${esc(r.cv_ber)}</td><td class="num">${esc(r.official_exact)}</td><td class="num">${esc(r.cv_exact)}</td>
  </tr>`).join('');
  const e03Rows = (wm.e03_rows || []).map((r) => `<tr><td>${esc(r.label)}</td><td class="num">${esc(r.official)}</td><td class="num">${esc(r.cv)}</td></tr>`).join('');
  const wmFigures = (wm.figures || []).map((f) => figureHtml(f)).join('');
  const demo = wm.demo || null;
  const demoHtml = demo ? `<div class="callout callout-soft chart-gap"><strong>${esc(demo.title || '演示记录')}</strong><p>${esc(demo.text || '')}</p>${(demo.facts || []).length ? `<div class="result-meta chart-gap">${demo.facts.map((f) => `<span class="meta-chip"><strong>${esc(f)}</strong></span>`).join('')}</div>` : ''}</div>` : '';
  const wmSection = `<section class="case-section">
    <div class="panel">
      <div class="section-subhead"><div><p class="eyebrow">WavMark · Real experiments</p><h2>${esc(wm.title || 'WavMark 真实实验与模型对比')}</h2></div><span class="chip chip-info">${esc(wm.badge || 'Protocol B · E03')}</span></div>
      <p class="muted">${esc(wm.subtitle || '')}</p>
      ${overviewCards(wm.overview_cards)}
      <div class="section-subhead chart-gap"><h3>Official WavMark vs WavMark-CV Final</h3><small>${esc(wm.protocol || 'Protocol B · seed 42 · 1,600 hosts')}</small></div>
      <div class="table-wrap"><table class="data-table">
        <thead><tr><th>指标</th><th class="num">Official WavMark</th><th class="num">WavMark-CV Final</th><th>说明</th></tr></thead>
        <tbody>${modelRows}</tbody>
      </table></div>
      <div class="section-subhead chart-gap"><h3>各攻击条件指标（Protocol B overall）</h3><small>BER 与 Exact Rate 越低/越高按表头含义解读</small></div>
      <div class="table-wrap"><table class="data-table">
        <thead><tr><th>条件</th><th class="num">Official BER</th><th class="num">CV BER</th><th class="num">Official Exact</th><th class="num">CV Exact</th></tr></thead>
        <tbody>${attackRows}</tbody>
      </table></div>
      <div class="section-subhead chart-gap"><h3>长音频 E03 指标（no_clip overall）</h3><small>10-bit pattern + 22-bit payload 协议真实评估</small></div>
      <div class="table-wrap"><table class="data-table">
        <thead><tr><th>指标</th><th class="num">Official WavMark</th><th class="num">WavMark-CV Final</th></tr></thead>
        <tbody>${e03Rows}</tbody>
      </table></div>
      ${demoHtml}
      <div class="section-subhead chart-gap"><h3>WavMark 实验图表</h3><small>复制自已归档 PNG，附 provenance 源信息</small></div>
      <div class="figure-grid">${wmFigures}</div>
    </div>
  </section>`;

  const sourceRows = sources.map((s) => `<div><span class="chip">${esc(s.project || '')}</span><code>${esc(s.path || '')}</code><small class="muted">${esc(shortHash(s.sha256, 12))}</small></div>`).join('');
  const sourcePanel = `<div class="panel">
    <div class="section-subhead"><h3>数据来源与可追溯性</h3><small>只读读取既有结果文件；未修改任何历史实验产出</small></div>
    <div class="source-list">${sourceRows}</div>
  </div>`;
  box.innerHTML = `${disclaimer}${apcSection}${wmSection}${sourcePanel}`;
}

function figureHtml(fig) {
  return `<figure class="figure-card">
    <img loading="lazy" alt="${esc(fig.title || 'real experiment figure')}" src="${esc(fig.src || '')}">
    <figcaption class="figure-card-body">
      <strong>${esc(fig.title || '')}</strong>
      <p>${esc(fig.caption || '')}</p>
      <div class="figure-source">来源：${esc(fig.source || '')}</div>
    </figcaption>
  </figure>`;
}

async function loadCasesPage() {
  const box = $('#cases-content');
  if (state.cases) {
    renderCases(state.cases);
    return;
  }
  if (state.loadingCases) return;
  state.loadingCases = true;
  box.innerHTML = '<div class="panel"><div class="loading-line">正在读取 /api/cases …</div></div>';
  try {
    const data = await apiFetch('/api/cases');
    state.cases = data;
    renderCases(data);
  } catch (err) {
    box.innerHTML = `<div class="panel"><div class="alert alert-error">${esc(err.message || '读取案例数据失败')}${err.errorType ? `（${esc(err.errorType)}）` : ''}</div></div>`;
  } finally {
    state.loadingCases = false;
  }
}

/* ------------------------------------------------------------------ wiring */
function wireStaticEvents() {
  $('#login-form').addEventListener('submit', doLogin);
  $('#logout-btn').addEventListener('click', doLogout);

  $$('[data-apc-tab]').forEach((btn) => btn.addEventListener('click', () => activateApcTab(btn.dataset.apcTab)));
  $$('[data-wm-tab]').forEach((btn) => btn.addEventListener('click', () => activateWmTab(btn.dataset.wmTab)));

  $('#apc-sign-form').addEventListener('submit', submitApcSign);
  $('#apc-verify-form').addEventListener('submit', submitApcVerify);
  $('#wm-encode-form').addEventListener('submit', submitWmEncode);
  $('#wm-decode-form').addEventListener('submit', submitWmDecode);

  $('#apc-sign-message').addEventListener('input', updateApcCounter);
  $('#wm-encode-message').addEventListener('input', updateWmEncodeCounter);
  $('#wm-decode-message').addEventListener('input', updateWmDecodeCounter);
  $('#wm-random-message').addEventListener('click', setRandomMessage);
  $('#wm-use-last-encode').addEventListener('click', useLastEncodeForDecode);

  $('#wm-encode-model').addEventListener('change', () => updateModelHint('encode'));

  $('#apc-use-server-key').addEventListener('change', (event) => {
    const wrap = $('#apc-custom-key-wrap');
    show(wrap, !event.target.checked);
  });

  // Result action buttons (delegated because result HTML is rendered dynamically).
  $('#apc-result').addEventListener('click', (event) => {
    if (event.target.closest('[data-verify-last]')) useLastApcForVerify();
  });
  $('#wm-result').addEventListener('click', (event) => {
    if (event.target.closest('[data-use-for-decode]')) useLastEncodeForDecode();
  });

  // Sample audio buttons call the protected /api/samples endpoint via fetch.
  document.addEventListener('click', async (event) => {
    const btn = event.target.closest('[data-sample-url]');
    if (!btn) return;
    const inputId = btn.dataset.target;
    const url = btn.dataset.sampleUrl;
    if (!inputId || !url) return;
    const oldText = btn.textContent;
    btn.disabled = true;
    btn.textContent = '载入中…';
    try {
      const name = url.split('/').pop().split('?')[0] || 'sample.wav';
      await setFileFromUrl(inputId, url, name);
      toast(`已载入示例音频（LibriSpeech CC BY 4.0）：${name}`, 'success');
    } catch (err) {
      toast(`示例音频载入失败：${err.message}`, 'error');
    } finally {
      btn.disabled = false;
      btn.textContent = oldText;
    }
  });

  wireFileDrops();
  updateApcCounter();
  updateWmEncodeCounter();
  updateWmDecodeCounter();
}

async function init() {
  wireStaticEvents();
  window.addEventListener('hashchange', () => {
    if (state.user) route();
  });
  try {
    const me = await apiFetch('/api/auth/me', { skipAuthRedirect: true });
    if (me && me.authenticated && me.user) {
      state.user = me.user;
      enterApp();
      return;
    }
  } catch (_) { /* not logged in */ }
  showLogin();
}

if (document.readyState === 'loading') {
  document.addEventListener('DOMContentLoaded', init);
} else {
  init();
}
