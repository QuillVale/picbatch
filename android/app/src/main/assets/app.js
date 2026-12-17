'use strict';

/* ============================================================
 * PicBatch 移动端逻辑：所有图片处理都在浏览器本地完成（Canvas），
 * 图片不会上传到任何服务器。
 * ============================================================ */

const $ = (sel, root = document) => root.querySelector(sel);
const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));

const state = {
  tab: 'compress',
  files: [],
  results: [],
  thumbUrls: [],
  lastSummary: '',
};

const MIME_EXT = {
  'image/jpeg': 'jpg',
  'image/png': 'png',
  'image/webp': 'webp',
  'image/gif': 'gif',
  'image/bmp': 'bmp',
  'image/avif': 'avif',
};

/* ---------- 基础工具 ---------- */

function formatSize(bytes) {
  if (bytes == null) return '-';
  let size = bytes;
  const units = ['B', 'KB', 'MB', 'GB'];
  let i = 0;
  while (size >= 1024 && i < units.length - 1) {
    size /= 1024;
    i += 1;
  }
  return i === 0 ? `${Math.round(size)} B` : `${size.toFixed(1)} ${units[i]}`;
}

function stemOf(name) {
  const i = name.lastIndexOf('.');
  return i > 0 ? name.slice(0, i) : name;
}

function extOf(name) {
  const i = name.lastIndexOf('.');
  return i > 0 ? name.slice(i + 1).toLowerCase() : '';
}

function formatDate(d) {
  const p = (n) => String(n).padStart(2, '0');
  return `${d.getFullYear()}${p(d.getMonth() + 1)}${p(d.getDate())}`;
}

function clamp(n, lo, hi) {
  return Math.min(hi, Math.max(lo, n));
}

let toastTimer = null;
function toast(msg, kind = 'info') {
  const el = $('#toast');
  el.textContent = msg;
  el.className = `toast ${kind}`;
  el.hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { el.hidden = true; }, 2800);
}

/* ---------- 图片读取与导出 ---------- */

async function loadBitmap(file) {
  if (window.createImageBitmap) {
    try {
      return await createImageBitmap(file, { imageOrientation: 'from-image' });
    } catch (err) { /* 忽略不支持的选项，尝试默认方式 */ }
    try {
      return await createImageBitmap(file);
    } catch (err) { /* 再尝试 <img> 方式 */ }
  }
  const url = URL.createObjectURL(file);
  try {
    const img = new Image();
    img.src = url;
    await img.decode();
    return img;
  } finally {
    setTimeout(() => URL.revokeObjectURL(url), 30000);
  }
}

function bmpSize(bmp) {
  return {
    w: bmp.width || bmp.naturalWidth || 0,
    h: bmp.height || bmp.naturalHeight || 0,
  };
}

function drawCanvas(bmp, w, h, whiteBg = false) {
  const canvas = document.createElement('canvas');
  canvas.width = Math.max(1, Math.round(w));
  canvas.height = Math.max(1, Math.round(h));
  const ctx = canvas.getContext('2d');
  if (whiteBg) {
    ctx.fillStyle = '#ffffff';
    ctx.fillRect(0, 0, canvas.width, canvas.height);
  }
  ctx.imageSmoothingEnabled = true;
  ctx.imageSmoothingQuality = 'high';
  ctx.drawImage(bmp, 0, 0, canvas.width, canvas.height);
  return canvas;
}

function canvasToBlob(canvas, type, quality) {
  return new Promise((resolve, reject) => {
    canvas.toBlob((blob) => {
      if (blob) resolve(blob);
      else reject(new Error('导出图片失败'));
    }, type, quality);
  });
}

function baseMime(file) {
  return ['image/jpeg', 'image/png', 'image/webp'].includes(file.type) ? file.type : 'image/png';
}

function mimeOfFormat(fmt) {
  return fmt === 'jpg' ? 'image/jpeg' : `image/${fmt}`;
}

function extOfMime(mime) {
  return MIME_EXT[mime] || 'png';
}

/* ---------- 结果管理 ---------- */

function addResult({ name, blob, before = null, note = '', previewUrl = null }) {
  const url = blob ? URL.createObjectURL(blob) : null;
  state.results.push({
    name,
    blob,
    before,
    note,
    url,
    previewUrl: previewUrl || url,
  });
}

function clearResults() {
  state.results.forEach((r) => {
    if (r.url) URL.revokeObjectURL(r.url);
    if (r.previewUrl && r.previewUrl !== r.url) URL.revokeObjectURL(r.previewUrl);
  });
  state.results = [];
  state.lastSummary = '';
  $('#results').innerHTML = '';
  $('#resultsCard').hidden = true;
  $('#summary').textContent = '';
  $('#downloadAll').hidden = true;
}

function renderResults(summary) {
  state.lastSummary = summary || '';
  const box = $('#results');
  box.innerHTML = '';
  state.results.forEach((r) => {
    const item = document.createElement('div');
    item.className = 'result';

    const preview = document.createElement('div');
    preview.className = 'preview';
    if (r.previewUrl) {
      const img = document.createElement('img');
      img.src = r.previewUrl;
      img.alt = '';
      preview.appendChild(img);
    }
    item.appendChild(preview);

    const info = document.createElement('div');
    info.className = 'info';
    const name = document.createElement('div');
    name.className = 'name';
    name.textContent = r.name;
    name.title = r.name;
    info.appendChild(name);

    const meta = document.createElement('div');
    meta.className = 'meta';
    if (r.before != null && r.blob) {
      const pct = r.before ? Math.round(((r.blob.size - r.before) / r.before) * 100) : 0;
      const sign = pct > 0 ? '+' : '';
      meta.innerHTML = `${formatSize(r.before)} → ${formatSize(r.blob.size)} ` +
        `<span class="${pct <= 0 ? 'good' : 'bad'}">(${sign}${pct}%)</span>`;
    } else {
      meta.textContent = r.note || formatSize(r.blob ? r.blob.size : null);
    }
    info.appendChild(meta);
    item.appendChild(info);

    if (r.blob) {
      const a = document.createElement('a');
      a.className = 'btn small';
      a.textContent = '下载';
      a.href = r.url;
      a.download = r.name;
      item.appendChild(a);
    }
    box.appendChild(item);
  });

  $('#summary').textContent = state.lastSummary;
  $('#resultsCard').hidden = false;
  $('#downloadAll').hidden = !state.results.some((r) => r.blob);
}

async function downloadAll() {
  const items = state.results.filter((r) => r.blob);
  if (!items.length) return;
  for (const r of items) {
    const a = document.createElement('a');
    a.href = r.url;
    a.download = r.name;
    document.body.appendChild(a);
    a.click();
    a.remove();
    await new Promise((res) => setTimeout(res, 180));
  }
  toast(`已触发 ${items.length} 个下载，请在浏览器下载列表查看`, 'ok');
}

/* ---------- 任务执行框架 ---------- */

function summarize() {
  const items = state.results.filter((r) => r.before != null && r.blob);
  if (!items.length) return `完成 ${state.results.length} 项`;
  const before = items.reduce((s, r) => s + r.before, 0);
  const after = items.reduce((s, r) => s + r.blob.size, 0);
  const saved = before - after;
  const pct = before ? Math.round((Math.abs(saved) / before) * 100) : 0;
  const word = saved >= 0 ? `节省 ${formatSize(saved)}（${pct}%）` : `增大 ${formatSize(-saved)}`;
  return `${items.length} 项 · ${formatSize(before)} → ${formatSize(after)}，${word}`;
}

async function runTask(button, task) {
  if (!state.files.length) {
    toast('请先选择图片', 'warn');
    return;
  }
  clearResults();
  const oldText = button.textContent;
  button.disabled = true;
  button.textContent = '处理中...';
  try {
    const summary = await task();
    if (summary == null) return; // 参数校验未通过（已弹出提示）
    renderResults(summary);
    toast(`完成：${state.results.length} 项`, 'ok');
  } catch (err) {
    console.error(err);
    toast(`处理失败：${err && err.message ? err.message : err}`, 'error');
  } finally {
    button.disabled = false;
    button.textContent = oldText;
  }
}

/* ---------- 1. 压缩 ---------- */

async function runCompress(button) {
  return runTask(button, async () => {
    const quality = Number($('#compressQuality').value) / 100;
    const maxW = parseInt($('#compressMaxW').value, 10) || 0;
    const maxH = parseInt($('#compressMaxH').value, 10) || 0;
    const fmt = $('#compressFormat').value;

    for (const file of state.files) {
      const bmp = await loadBitmap(file);
      const { w: ow, h: oh } = bmpSize(bmp);
      let w = ow;
      let h = oh;
      if (maxW || maxH) {
        const scale = Math.min(1, (maxW || ow) / ow, (maxH || oh) / oh);
        w = Math.max(1, Math.round(ow * scale));
        h = Math.max(1, Math.round(oh * scale));
      }
      const mime = fmt === 'keep' ? baseMime(file) : mimeOfFormat(fmt);
      const canvas = drawCanvas(bmp, w, h, mime === 'image/jpeg');
      const blob = await canvasToBlob(canvas, mime, quality);
      const ext = extOfMime(blob.type);
      addResult({ name: `${stemOf(file.name)}_compressed.${ext}`, blob, before: file.size });
    }
    return summarize();
  });
}

/* ---------- 2. 格式转换 ---------- */

async function runConvert(button) {
  return runTask(button, async () => {
    const fmt = $('#convertFormat').value;
    const quality = Number($('#convertQuality').value) / 100;
    const mime = mimeOfFormat(fmt);
    for (const file of state.files) {
      const bmp = await loadBitmap(file);
      const { w, h } = bmpSize(bmp);
      const canvas = drawCanvas(bmp, w, h, mime === 'image/jpeg');
      const blob = await canvasToBlob(canvas, mime, quality);
      const ext = extOfMime(blob.type);
      addResult({ name: `${stemOf(file.name)}.${ext}`, blob, before: file.size });
    }
    return summarize();
  });
}

/* ---------- 3. 添加水印 ---------- */

async function runWatermark(button) {
  return runTask(button, async () => {
    const text = $('#wmText').value.trim();
    if (!text) {
      toast('请输入水印文字', 'warn');
      return null;
    }
    const pos = $('#wmPosition').value;
    const opacity = Number($('#wmOpacity').value);
    const color = $('#wmColor').value || '#ffffff';
    const inputSize = parseInt($('#wmSize').value, 10) || 0;

    for (const file of state.files) {
      const bmp = await loadBitmap(file);
      const { w, h } = bmpSize(bmp);
      const mime = baseMime(file);
      const canvas = drawCanvas(bmp, w, h, mime === 'image/jpeg');
      const ctx = canvas.getContext('2d');

      let size = inputSize || Math.max(16, Math.round(Math.min(w, h) * 0.05));
      const fontOf = () => `${size}px "PingFang SC","Microsoft YaHei","Noto Sans SC","Hiragino Sans GB",sans-serif`;
      const marginOf = () => Math.max(8, Math.round(size / 2));
      ctx.font = fontOf();
      while (ctx.measureText(text).width > w - marginOf() * 2 && size > 6) {
        size = Math.max(6, Math.round(size * 0.85));
        ctx.font = fontOf();
      }
      const tw = ctx.measureText(text).width;
      const parts = pos === 'center' ? ['center', 'center'] : pos.split('-');
      const v = parts[0];
      const hp = parts[1];
      const margin = marginOf();
      const x = hp === 'left' ? margin : hp === 'right' ? w - margin - tw : (w - tw) / 2;
      const y = v === 'top' ? margin + size / 2 : v === 'bottom' ? h - margin - size / 2 : h / 2;

      ctx.save();
      ctx.globalAlpha = opacity;
      ctx.textBaseline = 'middle';
      ctx.textAlign = 'left';
      ctx.lineJoin = 'round';
      ctx.lineWidth = Math.max(2, Math.round(size / 8));
      ctx.strokeStyle = '#000000';
      ctx.strokeText(text, x, y);
      ctx.fillStyle = color;
      ctx.fillText(text, x, y);
      ctx.restore();

      const blob = await canvasToBlob(canvas, mime, 0.88);
      const ext = extOfMime(blob.type);
      addResult({ name: `${stemOf(file.name)}_watermarked.${ext}`, blob, before: file.size });
    }
    return summarize();
  });
}

/* ---------- 4. 缩放裁剪 ---------- */

async function runResize(button) {
  return runTask(button, async () => {
    const fit = $('#resizeFit').value;
    const inputW = parseInt($('#resizeW').value, 10) || 0;
    const inputH = parseInt($('#resizeH').value, 10) || 0;
    if (!inputW && !inputH) {
      toast('宽度和高度至少填一个', 'warn');
      return null;
    }

    for (const file of state.files) {
      const bmp = await loadBitmap(file);
      const { w: ow, h: oh } = bmpSize(bmp);
      let tw = inputW;
      let th = inputH;
      if (!tw) tw = Math.max(1, Math.round((ow * th) / oh));
      if (!th) th = Math.max(1, Math.round((oh * tw) / ow));

      const mime = baseMime(file);
      const white = mime === 'image/jpeg';
      let canvas;
      if (fit === 'contain') {
        const s = Math.min(tw / ow, th / oh);
        canvas = drawCanvas(bmp, Math.max(1, Math.round(ow * s)), Math.max(1, Math.round(oh * s)), white);
      } else if (fit === 'cover' && inputW && inputH) {
        const s = Math.max(tw / ow, th / oh);
        const sw = tw / s;
        const sh = th / s;
        const sx = (ow - sw) / 2;
        const sy = (oh - sh) / 2;
        canvas = document.createElement('canvas');
        canvas.width = tw;
        canvas.height = th;
        const ctx = canvas.getContext('2d');
        if (white) {
          ctx.fillStyle = '#ffffff';
          ctx.fillRect(0, 0, tw, th);
        }
        ctx.imageSmoothingEnabled = true;
        ctx.imageSmoothingQuality = 'high';
        ctx.drawImage(bmp, sx, sy, sw, sh, 0, 0, tw, th);
      } else {
        canvas = drawCanvas(bmp, tw, th, white);
      }
      const blob = await canvasToBlob(canvas, mime, 0.9);
      const ext = extOfMime(blob.type);
      addResult({
        name: `${stemOf(file.name)}_${canvas.width}x${canvas.height}.${ext}`,
        blob,
        before: file.size,
      });
    }
    return summarize();
  });
}

/* ---------- 5. 批量重命名（按新名称下载） ---------- */

function formatPattern(pattern, vars) {
  return pattern.replace(/\{(\w+)(?::0?(\d+)d)?\}/g, (match, key, pad) => {
    if (!Object.prototype.hasOwnProperty.call(vars, key)) {
      throw new Error(`未知占位符 {${key}}`);
    }
    let val = String(vars[key]);
    if (pad) val = val.padStart(parseInt(pad, 10), '0');
    return val;
  });
}

async function runRename(button) {
  return runTask(button, async () => {
    const pattern = $('#renamePattern').value.trim() || 'image_{index:03d}';
    const start = Math.max(0, parseInt($('#renameStart').value, 10) || 0);
    const files = [...state.files].sort((a, b) => a.name.localeCompare(b.name, 'zh-CN', { numeric: true }));

    for (let i = 0; i < files.length; i += 1) {
      const file = files[i];
      let stem;
      try {
        stem = formatPattern(pattern, {
          index: start + i,
          name: stemOf(file.name),
          date: formatDate(new Date(file.lastModified)),
        }).trim();
      } catch (err) {
        toast(`命名模板无效：${err.message}`, 'error');
        return null;
      }
      if (!stem || /[<>:"/\\|?*]/.test(stem)) {
        toast(`模板生成的文件名不合法：${stem || '(空)'}`, 'error');
        return null;
      }
      const ext = extOf(file.name);
      addResult({
        name: ext ? `${stem}.${ext}` : stem,
        blob: file,
        before: null,
        note: `原名：${file.name} · ${formatSize(file.size)}`,
        previewUrl: URL.createObjectURL(file),
      });
    }
    return `已生成 ${files.length} 个新名称，点击“全部下载”按新名称保存`;
  });
}

/* ---------- 6. 图片信息 ---------- */

async function runInfo(button) {
  return runTask(button, async () => {
    let total = 0;
    for (const file of state.files) {
      const bmp = await loadBitmap(file);
      const { w, h } = bmpSize(bmp);
      total += file.size;
      const fmt = (file.type || '').replace('image/', '').toUpperCase() ||
        extOf(file.name).toUpperCase() || '-';
      addResult({
        name: file.name,
        blob: null,
        before: null,
        note: `${fmt} · ${w}×${h} · ${formatSize(file.size)}`,
        previewUrl: URL.createObjectURL(file),
      });
    }
    return `共 ${state.files.length} 张图片，总大小 ${formatSize(total)}`;
  });
}

/* ---------- 7. 拼图（九宫格） ---------- */

async function runCollage(button) {
  return runTask(button, async () => {
    const cols = clamp(parseInt($('#collageCols').value, 10) || 3, 1, 10);
    const cell = clamp(parseInt($('#collageCell').value, 10) || 400, 20, 4000);
    const gap = clamp(parseInt($('#collageGap').value, 10) || 0, 0, 400);
    const bg = $('#collageBg').value || '#ffffff';

    const bitmaps = [];
    for (const file of state.files) bitmaps.push(await loadBitmap(file));

    const rows = Math.ceil(bitmaps.length / cols);
    const usedCols = Math.min(cols, bitmaps.length);
    const width = usedCols * cell + (usedCols - 1) * gap;
    const height = rows * cell + (rows - 1) * gap;

    const canvas = document.createElement('canvas');
    canvas.width = width;
    canvas.height = height;
    const ctx = canvas.getContext('2d');
    ctx.fillStyle = bg;
    ctx.fillRect(0, 0, width, height);
    ctx.imageSmoothingEnabled = true;
    ctx.imageSmoothingQuality = 'high';

    bitmaps.forEach((bmp, i) => {
      const r = Math.floor(i / cols);
      const c = i % cols;
      const { w: ow, h: oh } = bmpSize(bmp);
      const side = Math.min(ow, oh);
      const sx = (ow - side) / 2;
      const sy = (oh - side) / 2;
      ctx.drawImage(bmp, sx, sy, side, side, c * (cell + gap), r * (cell + gap), cell, cell);
    });

    const blob = await canvasToBlob(canvas, 'image/jpeg', 0.9);
    addResult({
      name: 'collage.jpg',
      blob,
      before: null,
      note: `${usedCols}×${rows} 网格 · ${width}×${height}px · ${formatSize(blob.size)}`,
    });
    return `已生成拼图（${usedCols}×${rows}，共 ${bitmaps.length} 张）`;
  });
}

/* ---------- 选图与界面交互 ---------- */

function clearFiles() {
  state.thumbUrls.forEach((u) => URL.revokeObjectURL(u));
  state.thumbUrls = [];
  state.files = [];
}

function renderSelected() {
  const info = $('#selectedInfo');
  const thumbs = $('#thumbs');
  if (!state.files.length) {
    info.hidden = true;
    thumbs.innerHTML = '';
    return;
  }
  info.hidden = false;
  const total = state.files.reduce((s, f) => s + f.size, 0);
  $('#selectedCount').textContent = `已选 ${state.files.length} 张 · 共 ${formatSize(total)}`;
  thumbs.innerHTML = '';
  const show = state.files.slice(0, 7);
  show.forEach((f) => {
    const div = document.createElement('div');
    div.className = 'thumb';
    const img = document.createElement('img');
    const url = URL.createObjectURL(f);
    state.thumbUrls.push(url);
    img.src = url;
    img.alt = '';
    const span = document.createElement('span');
    span.textContent = f.name;
    div.appendChild(img);
    div.appendChild(span);
    thumbs.appendChild(div);
  });
  if (state.files.length > show.length) {
    const more = document.createElement('div');
    more.className = 'thumb more';
    more.textContent = `+${state.files.length - show.length}`;
    thumbs.appendChild(more);
  }
}

function bindRange(inputSel, labelSel, fmt) {
  const input = $(inputSel);
  const label = $(labelSel);
  const update = () => { label.textContent = fmt(input.value); };
  input.addEventListener('input', update);
  update();
}

function init() {
  // 标签切换
  $$('.tab').forEach((tab) => {
    tab.addEventListener('click', () => {
      state.tab = tab.dataset.tab;
      $$('.tab').forEach((t) => t.classList.toggle('active', t === tab));
      $$('.panel').forEach((p) => { p.hidden = p.id !== `panel-${state.tab}`; });
    });
  });

  // 选图
  const fileInput = $('#fileInput');
  fileInput.addEventListener('change', () => {
    const all = Array.from(fileInput.files || []);
    const picked = all.filter((f) => f.type.startsWith('image/'));
    if (all.length && !picked.length) toast('请选择图片文件', 'warn');
    clearFiles();
    state.files = picked;
    renderSelected();
    fileInput.value = '';
    if (picked.length) toast(`已选择 ${picked.length} 张图片`, 'ok');
  });
  $('#clearFiles').addEventListener('click', () => {
    clearFiles();
    renderSelected();
  });

  // 滑块数值显示
  bindRange('#compressQuality', '#compressQualityVal', (v) => v);
  bindRange('#convertQuality', '#convertQualityVal', (v) => v);
  bindRange('#wmOpacity', '#wmOpacityVal', (v) => Number(v).toFixed(2));

  // 执行按钮
  $('#btnCompress').addEventListener('click', (e) => runCompress(e.currentTarget));
  $('#btnConvert').addEventListener('click', (e) => runConvert(e.currentTarget));
  $('#btnWatermark').addEventListener('click', (e) => runWatermark(e.currentTarget));
  $('#btnResize').addEventListener('click', (e) => runResize(e.currentTarget));
  $('#btnRename').addEventListener('click', (e) => runRename(e.currentTarget));
  $('#btnInfo').addEventListener('click', (e) => runInfo(e.currentTarget));
  $('#btnCollage').addEventListener('click', (e) => runCollage(e.currentTarget));

  // 结果区
  $('#clearResults').addEventListener('click', clearResults);
  $('#downloadAll').addEventListener('click', downloadAll);

  // PWA：在 https 或 localhost 下注册 Service Worker（支持离线使用）
  if ('serviceWorker' in navigator &&
      (location.protocol === 'https:' || ['localhost', '127.0.0.1'].includes(location.hostname))) {
    window.addEventListener('load', () => {
      navigator.serviceWorker.register('sw.js').catch(() => {});
    });
  }
}

document.addEventListener('DOMContentLoaded', init);

// 暴露给自动化测试使用
window.__picbatch = { state, clearFiles, clearResults };
