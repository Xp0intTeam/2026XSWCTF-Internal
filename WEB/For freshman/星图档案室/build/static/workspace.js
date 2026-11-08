(() => {
  const editor = document.getElementById('template');
  const gutter = document.getElementById('line-numbers');
  const updateLines = () => {
    const lines = editor.value.split('\n').length;
    gutter.textContent = Array.from({ length: lines }, (_, i) => i + 1).join('\n');
    document.getElementById('line-count').textContent = `${lines} 行`;
    gutter.scrollTop = editor.scrollTop;
  };
  editor.addEventListener('input', updateLines);
  editor.addEventListener('scroll', () => { gutter.scrollTop = editor.scrollTop; });
  updateLines();
  const file = document.getElementById('file');
  file.addEventListener('change', () => {
    document.getElementById('file-name').textContent = file.files[0]?.name || '未选择文件';
  });
  const linked = [...document.querySelectorAll('[data-star-index]')];
  const highlight = index => linked.forEach(el => el.classList.toggle('is-active', el.dataset.starIndex === index));
  linked.forEach(el => {
    el.addEventListener('mouseenter', () => highlight(el.dataset.starIndex));
    el.addEventListener('mouseleave', () => highlight(null));
    el.addEventListener('focus', () => highlight(el.dataset.starIndex));
    el.addEventListener('blur', () => highlight(null));
  });
  const form = document.getElementById('report-form');
  const button = form.querySelector('button[type="submit"]');
  form.addEventListener('submit', () => {
    button.disabled = true;
    button.querySelector('span').textContent = '正在预览…';
    form.setAttribute('aria-busy', 'true');
  });
  window.addEventListener('pageshow', () => {
    button.disabled = false;
    button.querySelector('span').textContent = '预览报告';
    form.removeAttribute('aria-busy');
  });
})();
