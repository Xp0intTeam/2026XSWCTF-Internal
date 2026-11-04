/* ==========================================================================
   星辰社区 · 前端交互
   只做纯前端的体验增强，不依赖任何库。
   所有真正的数据提交都走原生表单 POST，后端 PHP 不需要配合这里的逻辑。
   ========================================================================== */
(function () {
  'use strict';

  /* ---------- 1. 编辑器工具条：往 textarea 里插 Markdown 标记 ---------- */
  document.querySelectorAll('.editor-tools button').forEach(function (btn) {
    btn.addEventListener('click', function () {
      // data-target 缺省时，找同一表单里的 textarea
      var form = btn.closest('form');
      var target = btn.dataset.target
        ? document.getElementById(btn.dataset.target)
        : (form && form.querySelector('textarea'));
      if (!target) return;

      var wrap = btn.dataset.wrap || '';
      var isLine = btn.dataset.line === '1';
      var start = target.selectionStart;
      var end = target.selectionEnd;
      var value = target.value;
      var selected = value.slice(start, end);

      // 代码块这类成对标记（```\n）
      if (wrap.indexOf('\n') !== -1) {
        var open = wrap.slice(0, wrap.indexOf('\n') + 1);
        var close = wrap.slice(wrap.indexOf('\n') + 1);
        var insert = open + selected + '\n' + close;
        target.value = value.slice(0, start) + insert + value.slice(end);
        target.selectionStart = target.selectionEnd = start + open.length + selected.length + 1;
      } else if (isLine) {
        // 引用：在每行开头加 "> "
        var lines = (selected || '').split('\n');
        var out = lines.map(function (l) { return wrap + l; }).join('\n');
        target.value = value.slice(0, start) + out + value.slice(end);
        target.selectionStart = start;
        target.selectionEnd = start + out.length;
      } else {
        var text = selected || '文本';
        target.value = value.slice(0, start) + wrap + text + wrap + value.slice(end);
        target.selectionStart = start + wrap.length;
        target.selectionEnd = start + wrap.length + text.length;
      }

      target.focus();
      target.dispatchEvent(new Event('input'));
    });
  });

  /* ---------- 2. 正文字数统计 ---------- */
  document.querySelectorAll('[data-count]').forEach(function (out) {
    var src = document.getElementById(out.dataset.count);
    if (!src) return;
    var max = src.getAttribute('maxlength');
    var update = function () {
      out.textContent = src.value.length;
      if (max && src.value.length > max * 0.9) out.style.color = 'var(--warn)';
      else out.style.color = '';
    };
    src.addEventListener('input', update);
    update();
  });

  /* ---------- 3. 表单基本校验（真正的校验仍必须由 PHP 再做一遍） ---------- */
  document.querySelectorAll('form').forEach(function (form) {
    form.addEventListener('submit', function (e) {
      var p1 = form.querySelector('input[name="password"]');
      var p2 = form.querySelector('input[name="password2"]');
      if (p1 && p2 && p1.value !== p2.value) {
        e.preventDefault();
        showNotice(form, '两次输入的密码不一致。');
        p2.focus();
      }
    });
  });

  function showNotice(form, msg) {
    var box = form.closest('.card-bd') && form.closest('.card-bd').querySelector('.notice');
    if (box) {
      box.textContent = msg;
      box.hidden = false;
      box.scrollIntoView({ block: 'center', behavior: 'smooth' });
    } else {
      alert(msg);
    }
  }

  /* ---------- 4. 回复跳转：点「回复」把引用带进输入框 ---------- */
  document.querySelectorAll('.pfoot a').forEach(function (a) {
    if (a.textContent.trim() !== '引用') return;
    a.addEventListener('click', function (e) {
      e.preventDefault();
      var post = a.closest('.post');
      var ta = document.querySelector('.editor textarea, textarea[name="content"]');
      if (!post || !ta) return;
      var name = post.querySelector('.pname');
      var name_ = name ? name.textContent.trim() : '匿名';
      var prefix = '> ' + name_ + ' 发表于 ' +
        (post.querySelector('.when') ? post.querySelector('.when').textContent.trim() : '') + '\n\n';
      ta.value = prefix + ta.value;
      ta.focus();
      ta.selectionStart = ta.selectionEnd = ta.value.length;
      ta.scrollIntoView({ block: 'center', behavior: 'smooth' });
    });
  });

  /* ---------- 5. 回复框快捷键：Ctrl/Cmd + Enter 提交 ---------- */
  document.querySelectorAll('.editor textarea').forEach(function (ta) {
    ta.addEventListener('keydown', function (e) {
      if ((e.ctrlKey || e.metaKey) && e.key === 'Enter') {
        var form = ta.closest('form');
        if (form) form.requestSubmit ? form.requestSubmit() : form.submit();
      }
    });
  });

})();
