/* 留言板逻辑:滑块验证 -> 一次性 token -> 发留言 */
const postBtn = document.querySelector('#postBtn');
const postLabel = postBtn.querySelector('span');
const sliderStatus = document.querySelector('#sliderStatus');
const nickInput = document.querySelector('#nickInput');
const contentInput = document.querySelector('#contentInput');

let captKey = '';
let passToken = '';

function setStatus(text, cls) {
  sliderStatus.textContent = text;
  sliderStatus.className = 'slider-status' + (cls ? ' ' + cls : '');
}

function setToken(t) {
  passToken = t;
  postBtn.disabled = !t;
  postLabel.textContent = t ? '发布留言' : '请先完成滑块验证';
}

const capt = new GoCaptcha.Slide({ width: 300, height: 220 });
capt.mount(document.querySelector('#slide-wrap'));
capt.setEvents({
  confirm: point => confirmEvent(point),
  refresh: () => { capt.clear(); requestCaptchaData(); },
  close: () => {}
});

function requestCaptchaData() {
  capt.clear();
  captKey = '';
  setToken('');
  fetch('/api/captcha/slide/generate')
    .then(r => r.json())
    .then(d => {
      if (d.ok) {
        capt.setData({
          image: d.image_base64 || '',
          thumb: d.tile_base64 || '',
          thumbX: d.tile_x || 0,
          thumbY: d.tile_y || 0,
          thumbWidth: d.tile_width || 0,
          thumbHeight: d.tile_height || 0
        });
        captKey = d.captcha_key || '';
        setStatus('拖动滑块完成验证,每次留言均需验证');
      } else {
        setStatus('验证码加载失败,请刷新重试', 'err');
      }
    })
    .catch(() => setStatus('验证码加载失败,请刷新重试', 'err'));
}

function confirmEvent(point) {
  const body = new URLSearchParams({
    point: [point.x, point.y].join(','),
    key: captKey || ''
  });
  fetch('/api/captcha/slide/verify', { method: 'POST', body })
    .then(r => r.json())
    .then(d => {
      if (d.ok && d.token) {
        setToken(d.token);
        setStatus('验证通过,可以发布本次留言', 'ok');
      } else {
        setStatus('验证失败,请重新滑动', 'err');
        setTimeout(requestCaptchaData, 600);
      }
    })
    .catch(() => {
      setStatus('验证请求失败,请重试', 'err');
      setTimeout(requestCaptchaData, 600);
    });
}

postBtn.addEventListener('click', () => {
  if (!passToken) return;
  const content = contentInput.value.trim();
  if (!content) { setStatus('留言内容不能为空', 'err'); return; }

  const body = new URLSearchParams({
    nick: nickInput.value.trim(),
    content: content,
    token: passToken
  });
  postBtn.disabled = true;
  postLabel.textContent = '发布中…';

  fetch('/message', { method: 'POST', body })
    .then(r => r.json().then(d => ({ ok: r.ok && d.ok, error: d.error })))
    .then(({ ok, error }) => {
      if (ok) { location.reload(); return; }
      setStatus(error || '发布失败,请重试', 'err');
      postLabel.textContent = '请先完成滑块验证';
    })
    .catch(() => {
      setStatus('网络错误,请重试', 'err');
      postLabel.textContent = '请先完成滑块验证';
      postBtn.disabled = !passToken;
    });
});

requestCaptchaData();
