<?php
/**
 * 管理后台 · 站点外观
 *
 * 管理员选择首页公告用哪个模板文件，并填写公告内容。
 */
require __DIR__ . '/../../app/bootstrap.php';

require_admin();

$error  = '';
$dir    = template_dir();
$avail  = template_list();

if ($_SERVER['REQUEST_METHOD'] === 'POST') {
    csrf_check();

    $tpl    = input_str('template');
    $notice = input_str('notice');

    // 模板文件必须存在
    $path = template_path($tpl);

    if ($tpl === '') {
        $error = '请填写模板文件名。';
    } elseif (!is_file($path)) {
        $error = '模板文件不存在：' . $path;
    } elseif (mb_strlen($notice, 'UTF-8') > 500) {
        $error = '公告内容太长了，最多 500 字。';
    } else {
        setting_set('template', $tpl);
        setting_set('notice', $notice);
        flash_set('ok', '站点外观已保存。');
        redirect(url('admin/theme.php'));
    }
}

$cur    = setting('template', 'classic.php');
$notice = setting('notice', '');

page_header('站点外观', '');
?>

<div class="layout">
  <main class="main">

    <?= admin_nav('theme') ?>

    <?php if ($error): ?>
      <div class="notice err"><?= e($error) ?></div>
    <?php endif; ?>

    <div class="card">
      <div class="card-hd"><h2>站点外观</h2></div>
      <div class="card-bd">



        <form action="<?= e(url('admin/theme.php')) ?>" method="post">
          <?= csrf_field() ?>

          <div class="field">
            <label for="notice">首页公告内容 <span class="hint">最多 500 字，留空则不显示公告</span></label>
            <textarea class="textarea" id="notice" name="notice"
                      style="min-height:120px" maxlength="500"><?= e($notice) ?></textarea>
          </div>

          <div class="field">
            <label for="template">公告模板文件 <span class="hint">填 templates/ 目录下的文件名</span></label>
            <input class="input" type="text" id="template" name="template"
                   value="<?= e($cur) ?>" maxlength="128" required>
            <div class="muted" style="font-size:12px;margin-top:6px">
              模板目录：<code><?= e($dir) ?></code>
            </div>
          </div>

          <button type="submit" class="btn">保存</button>
        </form>

      </div>
    </div>

    <div class="card">
      <div class="card-hd"><h3>可用模板</h3><span class="more">templates/</span></div>
      <div class="card-bd" style="padding-top:12px">
        <?php if (!$avail): ?>
          <span class="muted" style="font-size:13px">目录里没有模板文件</span>
        <?php else: ?>
          <div style="display:flex;flex-direction:column;gap:9px">
            <?php foreach ($avail as $f): ?>
              <a href="<?= e(url('admin/theme.php')) ?>"
                 onclick="document.getElementById('template').value='<?= e($f) ?>';return false;"
                 style="display:flex;align-items:center;gap:9px;font-size:13.5px">
                <span class="dot" style="width:8px;height:8px;border-radius:3px;background:#3B82F6"></span>
                <code><?= e($f) ?></code>
                <?php if ($f === $cur): ?>
                  <span class="tag g" style="margin-left:auto">使用中</span>
                <?php endif; ?>
              </a>
            <?php endforeach; ?>
          </div>
        <?php endif; ?>
      </div>
    </div>

    <div class="card">
      <div class="card-hd"><h3>当前效果</h3><span class="more">保存后生效</span></div>
      <div class="card-bd">
        <?php render_notice(); ?>
      </div>
    </div>

  </main>

  <aside class="side">
    <div class="card">
      <div class="card-hd"><h3>说明</h3></div>
      <div class="card-bd" style="padding-top:12px">
        <p class="muted" style="margin:0;font-size:12.5px;line-height:1.8">
          换模板只影响首页顶部的公告条，不影响帖子内容。
        </p>
      </div>
    </div>

    <div class="card">
      <div class="card-hd"><h3>当前模板</h3></div>
      <div class="statlist">
        <div><span>文件名</span><b style="font-size:12px"><?= e($cur) ?></b></div>
        <div><span>模板数量</span><b><?= count($avail) ?></b></div>
      </div>
    </div>
  </aside>
</div>

<?php page_footer(); ?>
