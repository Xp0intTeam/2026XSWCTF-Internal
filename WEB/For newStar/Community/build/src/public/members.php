<?php
/**
 * 会员列表
 */
require __DIR__ . '/../app/bootstrap.php';

$page = current_page();
$per  = 30;

$total = (int) db_val('SELECT COUNT(*) FROM users', array(), 0);

$users = db_all(
    'SELECT uid, username, photohash, phototype, isadmin, created_at, last_seen, bio,
            (SELECT COUNT(*) FROM threads t WHERE t.uid = users.uid) AS n_threads,
            (SELECT COUNT(*) FROM posts p WHERE p.uid = users.uid)   AS n_posts
       FROM users
      ORDER BY uid ASC
      LIMIT ' . $per . ' OFFSET ' . (($page - 1) * $per)
);

page_header('会员列表', 'members');
?>

<div class="layout">
  <main class="main">

    <div class="crumb">
      <a href="<?= e(url('index.php')) ?>">首页</a><span class="sep">/</span><span>会员列表</span>
    </div>

    <div class="card">
      <div class="toolbar">
        <span style="font-size:14px">共 <b><?= $total ?></b> 位会员</span>
        <span class="sp"></span>
        <a class="btn sm ghost" href="<?= e(url('search.php?type=user')) ?>">搜索用户</a>
      </div>

      <table class="topics">
        <thead>
          <tr>
            <th colspan="2">会员</th>
            <th class="c hide-s" style="width:88px">主题</th>
            <th class="c hide-s" style="width:88px">回复</th>
            <th class="hide-s" style="width:150px">注册时间</th>
          </tr>
        </thead>
        <tbody>
        <?php foreach ($users as $u): ?>
          <tr>
            <td style="width:56px">
              <a href="<?= e(url('profile.php?uid=' . (int) $u['uid'])) ?>"><?= avatar_html($u, 's40') ?></a>
            </td>
            <td>
              <div class="tcell">
                <div style="min-width:0">
                  <a class="ttitle" href="<?= e(url('profile.php?uid=' . (int) $u['uid'])) ?>"><?= e($u['username']) ?></a>
                  <div class="tmeta">
                    <?php if ((int) $u['isadmin'] === 1): ?>
                      <span class="tag r">管理员</span>
                    <?php else: ?>
                      <span class="tag">会员</span>
                    <?php endif; ?>
                    <span class="sep">·</span>
                    <span>UID <?= (int) $u['uid'] ?></span>
                    <?php if (!empty($u['bio'])): ?>
                      <span class="sep">·</span><span><?= e($u['bio']) ?></span>
                    <?php endif; ?>
                  </div>
                </div>
              </div>
            </td>
            <td class="tnum hide-s"><?= (int) $u['n_threads'] ?></td>
            <td class="tnum hide-s"><?= (int) $u['n_posts'] ?></td>
            <td class="tlast hide-s"><?= e(date('Y-m-d', strtotime($u['created_at']))) ?></td>
          </tr>
        <?php endforeach; ?>
        </tbody>
      </table>

      <?= pager_html($page, $total, $per, 'members.php?page=%d') ?>
    </div>

  </main>

  <aside class="side">
    <div class="card">
      <div class="card-hd"><h3>会员统计</h3></div>
      <div class="statlist">
        <div><span>会员总数</span><b><?= $total ?></b></div>
        <div><span>管理员</span><b><?= (int) db_val('SELECT COUNT(*) FROM users WHERE isadmin = 1', array(), 0) ?></b></div>
        <div><span>今日新增</span><b><?= (int) db_val('SELECT COUNT(*) FROM users WHERE created_at >= ?', array(date('Y-m-d') . ' 00:00:00'), 0) ?></b></div>
      </div>
    </div>
  </aside>
</div>

<?php page_footer(); ?>
