/* 扩展包中心 · 控制台逻辑(暖纸版) */
const logEl = document.querySelector('#log');
const packageList = document.querySelector('#packageList');
const dropzone = document.querySelector('#dropzone');
const fileInput = document.querySelector('#fileInput');
const fileChip = document.querySelector('#fileChip');
const fcName = document.querySelector('#fcName');
const fcSize = document.querySelector('#fcSize');
const fcDel = document.querySelector('#fcDel');
const captchaImg = document.querySelector('#captchaImg');
const captchaText = document.querySelector('#captchaText');
const uploadBtn = document.querySelector('#uploadBtn');

let captchaId = '';
let selectedFile = null;

function fmtSize(n) {
  return n < 1024 ? `${n} B` : `${(n / 1024).toFixed(1)} KB`;
}

function log(line, cls) {
  const time = new Date().toLocaleTimeString('zh-CN', { hour12: false });
  const p = document.createElement('p');
  const ts = document.createElement('span');
  ts.className = 'ts';
  ts.textContent = `[${time}] `;
  p.appendChild(ts);
  if (cls) {
    const s = document.createElement('span');
    s.className = cls;
    s.textContent = line;
    p.appendChild(s);
  } else {
    p.appendChild(document.createTextNode(line));
  }
  const live = logEl.querySelector('.log-live-line');
  logEl.insertBefore(p, live);
  logEl.scrollTop = logEl.scrollHeight;
}

/* ---------- 身份 ---------- */
async function checkRole() {
  const el = document.querySelector('#roleText');
  try {
    const res = await fetch('/api/me');
    const data = await res.json();
    el.textContent = (data.claims && data.claims.role) || 'guest';
  } catch { el.textContent = 'unknown'; }
}

/* ---------- 包列表(索引目录) ---------- */
async function loadPackages() {
  const res = await fetch('/packages');
  const data = await res.json();
  packageList.replaceChildren();
  if (!data.packages || data.packages.length === 0) {
    packageList.classList.add('is-empty');
    log('package list refreshed: empty');
    return;
  }
  packageList.classList.remove('is-empty');
  data.packages.forEach((pkg, i) => {
    const li = document.createElement('li');
    const idx = document.createElement('span');
    idx.className = 'idx';
    idx.textContent = String(i + 1).padStart(2, '0');
    const a = document.createElement('a');
    a.className = 'pkg';
    a.href = `/packages/file/${encodeURIComponent(pkg.name)}`;
    a.target = '_blank';
    a.textContent = pkg.name;
    const leader = document.createElement('span');
    leader.className = 'leader';
    const meta = document.createElement('span');
    meta.className = 'meta';
    meta.textContent = `${pkg.modified} · ${fmtSize(pkg.size)}`;
    li.append(idx, a, leader, meta);
    packageList.appendChild(li);
  });
  log(`package list refreshed: ${data.packages.length} file(s)`);
  if (data.pkg_path) log(`site-packages: ${data.pkg_path}`, 't');
}

/* ---------- 拖拽(label 原生处理点击选择) ---------- */
['dragover', 'dragenter'].forEach(ev =>
  dropzone.addEventListener(ev, e => { e.preventDefault(); dropzone.classList.add('drag'); }));
['dragleave', 'drop'].forEach(ev =>
  dropzone.addEventListener(ev, e => { e.preventDefault(); dropzone.classList.remove('drag'); }));
dropzone.addEventListener('drop', e => setFile(e.dataTransfer.files[0]));
fileInput.addEventListener('change', () => setFile(fileInput.files[0]));

function setFile(f) {
  if (!f) return;
  selectedFile = f;
  fcName.textContent = f.name;
  fcSize.textContent = fmtSize(f.size);
  fileChip.classList.add('show');
  log(`file selected: ${f.name} (${fmtSize(f.size)})`);
}
fcDel.addEventListener('click', () => {
  selectedFile = null;
  fileInput.value = '';
  fileChip.classList.remove('show');
});

/* ---------- 图片验证码 ---------- */
async function loadCaptcha() {
  captchaId = '';
  captchaText.value = '';
  try {
    const res = await fetch('/api/captcha/image/generate');
    const data = await res.json();
    if (data.ok) {
      captchaId = data.captcha_id;
      captchaImg.src = data.image_base64;
    } else {
      log('captcha load failed', 'err');
    }
  } catch { log('captcha load failed', 'err'); }
}
captchaImg.addEventListener('click', loadCaptcha);
document.querySelector('#captchaRefresh').addEventListener('click', loadCaptcha);

/* ---------- 上传 ---------- */
uploadBtn.addEventListener('click', async () => {
  if (!selectedFile) { log('upload failed: no file selected', 'err'); return; }
  if (!captchaText.value.trim()) { log('upload failed: captcha empty', 'err'); return; }

  const fd = new FormData();
  fd.append('file', selectedFile);
  fd.append('captcha_id', captchaId);
  fd.append('captcha_text', captchaText.value.trim());

  const res = await fetch('/packages/upload', {
    method: 'POST',
    body: fd,
    headers: { Authorization: `Bearer ${TOKEN}` }
  });
  let data;
  try { data = await res.json(); } catch { data = {}; }

  if (res.ok && data.ok) {
    log(`install ok: ${data.file} (${fmtSize(data.size)})`, 'ok');
  } else if (res.status === 403) {
    log(`upload denied: ${data.error || 'admin only'}`, 'err');
  } else if (res.status === 401) {
    log(`auth failed: ${data.error || 'missing bearer token'}`, 'err');
  } else {
    log(`upload failed (${res.status}): ${data.error || 'unknown'}`, 'err');
  }
  await loadCaptcha();
  await loadPackages();
});

document.querySelector('#loadPackages').addEventListener('click', loadPackages);

/* ---------- 启动 ---------- */
checkRole();
loadCaptcha();
loadPackages();
