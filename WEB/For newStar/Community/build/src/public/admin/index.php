<?php
/**
 * 管理后台 · 站点概况
 */
require __DIR__ . '/../../app/bootstrap.php';

require_admin();

$me = current_user();

$stat = array(
    'users'   => (int) db_val('SELECT COUNT(*) FROM users', array(), 0),
    'admins'  => (int) db_val('SELECT COUNT(*) FROM users WHERE isadmin = 1', array(), 0),
    'threads' => (int) db_val('SELECT COUNT(*) FROM threads', array(), 0),
    'posts'   => (int) db_val('SELECT COUNT(*) FROM posts', array(), 0),
    'boards'  => (int) db_val('SELECT COUNT(*) FROM boards', array(), 0),
    'today'   => (int) db_val('SELECT COUNT(*) FROM posts WHERE created_at >= ?', array(date('Y-m-d') . ' 00:00:00'), 0),
);

$newUsers = db_all('SELECT uid, username, email, isadmin, created_at FROM users ORDER BY uid DESC LIMIT 5');

$recentThreads = db_all(
    'SELECT t.tid, t.title, t.created_at, u.username
       FROM threads t LEFT JOIN users u ON u.uid = t.uid
      ORDER BY t.tid DESC LIMIT 5'
);

page_header('管理后台', '');
?>

<div class="layout">
  <main class="main">

    <?= admin_nav('index') ?>

    <div class="card">
      <div class="card-hd"><h2>站点概况</h2></div>
      <div class="pf-stats" style="grid-template-columns:repeat(3,1fr);border-top:0">
        <div><b><?= $stat['users'] ?></b><span>注册用户</span></div>
        <div><b><?= $stat['admins'] ?></b><span>管理员</span></div>
        <div><b><?= $stat['boards'] ?></b><span>版块</span></div>
        <div><b><?= $stat['threads'] ?></b><span>主题</span></div>
        <div><b><?= $stat['posts'] ?></b><span>回复</span></div>
        <div><b><?= $stat['today'] ?></b><span>今日回复</span></div>
      </div>
    </div>

    <div class="card">
      <div class="card-hd"><h2>系统信息</h2></div>
      <div class="statlist">
        <div><span>站点密钥</span><b>不通过控制台展示</b></div>
        <div><span>当前登录</span><b><?= e($me['username']) ?> (UID <?= (int) $me['uid'] ?>)</b></div>
        <div><span>数据库驱动</span><b><?= e(db_driver()) ?></b></div>
        <div><span>PHP 版本</span><b><?= e(PHP_VERSION) ?></b></div>
        <div><span>服务器时间</span><b><?= e(date('Y-m-d H:i:s')) ?></b></div>
      </div>
      <div class="card-bd" style="padding-top:0">
        <p class="muted" style="margin:0;font-size:12.5px;line-height:1.8">
          站点密钥已按运维要求从控制台移除，改由服务器本地文件保存。
        </p>
      </div>
    </div>

    <div class="card">
      <div class="card-hd">
        <h2>最近注册</h2>
        <a class="more" href="<?= e(url('admin/users.php')) ?>">用户管理 →</a>
      </div>
      <table class="topics">
        <tbody>
        <?php foreach ($newUsers as $u): ?>
          <tr>
            <td style="width:62px"><?= avatar_html($u, 's40') ?></td>
            <td>
              <div class="tcell">
                <div style="min-width:0">
                  <a class="ttitle" href="<?= e(url('profile.php?uid=' . (int) $u['uid'])) ?>"><?= e($u['username']) ?></a>
                  <div class="tmeta">
                    <span>UID <?= (int) $u['uid'] ?></span>
                    <span class="sep">·</span>
                    <span><?= e($u['email']) ?></span>
                  </div>
                </div>
              </div>
            </td>
            <td class="tlast hide-s">
              <?php if ((int) $u['isadmin'] === 1): ?><span class="tag r">管理员</span><?php else: ?><span class="tag">会员</span><?php endif; ?>
            </td>
            <td class="tlast hide-s"><?= e(date('Y-m-d H:i', strtotime($u['created_at']))) ?></td>
          </tr>
        <?php endforeach; ?>
        </tbody>
      </table>
    </div>

    <div class="card">
      <div class="card-hd">
        <h2>最新主题</h2>
        <a class="more" href="<?= e(url('admin/posts.php')) ?>">帖子管理 →</a>
      </div>
      <table class="topics">
        <tbody>
        <?php foreach ($recentThreads as $t): ?>
          <tr>
            <td style="width:62px"><div class="ticon">帖</div></td>
            <td>
              <div class="tcell">
                <div style="min-width:0">
                  <a class="ttitle" href="<?= e(url('thread.php?tid=' . (int) $t['tid'])) ?>"><?= e($t['title']) ?></a>
                  <div class="tmeta">
                    <a href="<?= e(url('profile.php?uid=' . (int) $t['uid'])) ?>"><?= e($t['username']) ?></a>
                    <span class="sep">·</span><span><?= e($t['created_at']) ?></span>
                  </div>
                </div>
              </div>
            </td>
          </tr>
        <?php endforeach; ?>
        </tbody>
      </table>
    </div>

  </main>

  <aside class="side">
    <div class="card">
      <div class="me-card">
        <?= avatar_html($me, 's96') ?>
        <div class="n"><?= e($me['username']) ?></div>
        <div class="r">管理员 · UID <?= (int) $me['uid'] ?></div>
      </div>
    </div>

    <div class="card">
      <div class="card-hd"><h3>快捷操作</h3></div>
      <ul class="slist">
        <li><a href="<?= e(url('admin/users.php')) ?>"><span class="dot" style="background:#3B82F6"></span>管理用户</a></li>
        <li><a href="<?= e(url('admin/posts.php')) ?>"><span class="dot" style="background:#10B981"></span>管理帖子</a></li>
        <li><a href="<?= e(url('admin/boards.php')) ?>"><span class="dot" style="background:#F59E0B"></span>管理版块</a></li>
      </ul>
    </div>
  </aside>
</div>

<?php page_footer(); ?>
