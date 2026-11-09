<?php
/**
 * 发表新主题
 */
require __DIR__ . '/../app/bootstrap.php';

require_login();

$boards = db_all('SELECT fid, name FROM boards ORDER BY sort_order, fid');
$fid    = input_int('fid', $boards ? (int) $boards[0]['fid'] : 1);
$error  = '';
$title  = '';
$content = '';

if ($_SERVER['REQUEST_METHOD'] === 'POST') {
    csrf_check();

    $fid     = input_int('fid', 0);
    $title   = input_str('title');
    $content = isset($_POST['content']) && is_string($_POST['content']) ? trim($_POST['content']) : '';

    $boardOk = db_val('SELECT fid FROM boards WHERE fid = ?', array($fid));

    if (!$boardOk) {
        $error = '请选择一个有效的版块。';
    } elseif (mb_strlen($title, 'UTF-8') < 2) {
        $error = '标题太短了，至少 2 个字。';
    } elseif (mb_strlen($title, 'UTF-8') > 80) {
        $error = '标题不能超过 80 个字。';
    } elseif (trim($content) === '') {
        $error = '正文不能为空。';
    } elseif (mb_strlen($content, 'UTF-8') > 20000) {
        $error = '正文太长了，最多 20000 个字。';
    } else {
        $uid = (int) current_user()['uid'];

        db_exec(
            'INSERT INTO threads (fid, uid, title, content, is_pinned, is_locked, is_essence,
                                  views, created_at, last_uid, last_at)
             VALUES (?, ?, ?, ?, 0, 0, 0, 0, ?, ?, ?)',
            array($fid, $uid, $title, $content, now(), $uid, now())
        );

        $tid = db_last_id();
        flash_set('ok', '主题发表成功。');
        redirect(url('thread.php?tid=' . $tid));
    }
}

$me = current_user();
page_header('发表新主题', 'forum');
?>

<div class="layout">
  <main class="main">

    <div class="crumb">
      <a href="<?= e(url('index.php')) ?>">首页</a><span class="sep">/</span>
      <span>发表新主题</span>
    </div>

    <div class="card">
      <div class="card-hd"><h2>发表新主题</h2></div>
      <div class="card-bd">

        <?php if ($error): ?>
          <div class="notice err"><?= e($error) ?></div>
        <?php endif; ?>

        <div class="notice">
          发帖前请先搜索是否已有相同问题。标题请写清楚，不要用「救命」「在线等」这类无信息量的标题。
        </div>

        <form action="<?= e(url('new-thread.php')) ?>" method="post">
          <?= csrf_field() ?>

          <div class="field">
            <label for="fid">发布到版块</label>
            <select class="select" id="fid" name="fid">
              <?php foreach ($boards as $b): ?>
                <option value="<?= (int) $b['fid'] ?>"<?= (int) $b['fid'] === $fid ? ' selected' : '' ?>><?= e($b['name']) ?></option>
              <?php endforeach; ?>
            </select>
          </div>

          <div class="field">
            <label for="title">标题 <span class="hint">不超过 80 个字</span></label>
            <input class="input" type="text" id="title" name="title" maxlength="80"
                   value="<?= e($title) ?>" placeholder="一句话说清楚你要问什么" required autofocus>
          </div>

          <div class="field">
            <label for="content">正文</label>

            <div class="editor-tools">
              <button type="button" data-target="content" data-wrap="**" title="加粗"><b>B</b></button>
              <button type="button" data-target="content" data-wrap="*" title="斜体"><i>I</i></button>
              <button type="button" data-target="content" data-wrap="&gt; " data-line="1" title="引用">&ldquo;</button>
              <button type="button" data-target="content" data-wrap="    " data-line="1" title="代码块">{ }</button>
            </div>

            <textarea class="textarea" id="content" name="content"
                      style="min-height:260px" placeholder="描述你的问题：环境、复现步骤、已经试过什么、报错信息…" required><?= e($content) ?></textarea>
          </div>

          <div style="display:flex;gap:10px;padding-top:4px">
            <button type="submit" class="btn">发表主题</button>
            <a class="btn ghost" href="<?= e(url('forum.php?fid=' . $fid)) ?>">取消</a>
          </div>
        </form>

      </div>
    </div>

  </main>

  <aside class="side">
    <div class="card">
      <div class="card-hd"><h3>发帖须知</h3></div>
      <div class="card-bd" style="padding-top:12px">
        <ul style="margin:0;padding-left:18px;font-size:13px;color:var(--ink-3);line-height:2">
          <li>标题要能概括问题</li>
          <li>贴出完整报错信息</li>
          <li>说明已经尝试过什么</li>
          <li>问题解决后请修改标题标记「已解决」</li>
          <li>禁止发布广告与侵权内容</li>
        </ul>
      </div>
    </div>

    <div class="card">
      <div class="card-hd"><h3>当前身份</h3></div>
      <div class="me-card">
        <?= avatar_html($me, 's96') ?>
        <div class="n"><?= e($me['username']) ?></div>
        <div class="r"><?= is_admin() ? '管理员' : '普通会员' ?> · UID <?= (int) $me['uid'] ?></div>
      </div>
    </div>
  </aside>
</div>

<?php page_footer(); ?>
