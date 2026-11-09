<?php
/**
 * 版块主题列表
 */
require __DIR__ . '/../app/bootstrap.php';

$fid   = input_int('fid', 0);
$sort  = input_str('sort', 'new');
$page  = current_page();
$per   = (int) app_config('site', 'per_page');

$board = null;
if ($fid > 0) {
    $board = db_one('SELECT * FROM boards WHERE fid = ?', array($fid));
    if ($board === null) {
        http_response_code(404);
        page_header('版块不存在');
        echo '<div class="card"><div class="empty"><div class="big">404</div>没有这个版块。</div></div>';
        page_footer();
        exit;
    }
}

/* ---------------- 排序 ---------------- */

$where = array();
$args  = array();

if ($board) {
    $where[] = 't.fid = ?';
    $args[]  = $fid;
}
if ($sort === 'essence') {
    $where[] = 't.is_essence = 1';
}

$whereSql = $where ? ('WHERE ' . implode(' AND ', $where)) : '';

switch ($sort) {
    case 'hot':
        $orderSql = 't.is_pinned DESC, replies DESC, t.last_at DESC';
        break;
    case 'essence':
        $orderSql = 't.last_at DESC';
        break;
    default:
        $sort     = 'new';
        $orderSql = 't.is_pinned DESC, t.last_at DESC';
}

$total = (int) db_val("SELECT COUNT(*) FROM threads t $whereSql", $args, 0);

$threads = db_all(
    "SELECT t.tid, t.fid, t.title, t.created_at, t.last_at, t.is_pinned, t.is_locked, t.is_essence,
            t.views,
            u.uid, u.username, u.photohash, u.phototype,
            lu.username AS last_username, lu.uid AS last_uid,
            b.name AS board_name,
            (SELECT COUNT(*) FROM posts p WHERE p.tid = t.tid) AS replies
       FROM threads t
       LEFT JOIN users  u  ON u.uid  = t.uid
       LEFT JOIN users  lu ON lu.uid = t.last_uid
       LEFT JOIN boards b  ON b.fid  = t.fid
      $whereSql
      ORDER BY $orderSql
      LIMIT $per OFFSET " . (($page - 1) * $per),
    $args
);

/* ---------------- 侧栏 ---------------- */

$active = db_all(
    'SELECT u.uid, u.username, u.photohash, u.phototype, COUNT(p.pid) AS n
       FROM posts p JOIN users u ON u.uid = p.uid
      GROUP BY u.uid, u.username, u.photohash, u.phototype
      ORDER BY n DESC LIMIT 5'
);

$title = $board ? $board['name'] : '全部主题';

page_header($title, 'forum');
?>

<div class="layout">
  <main class="main">

    <div class="crumb">
      <a href="<?= e(url('index.php')) ?>">首页</a>
      <?php if ($board): ?><span class="sep">/</span><a href="<?= e(url('forum.php?fid=' . $fid)) ?>"><?= e($board['name']) ?></a><?php endif; ?>
    </div>

    <div class="card">
      <div class="toolbar">
        <div class="tabs">
          <a href="<?= e(url('forum.php?fid=' . $fid . '&sort=new')) ?>"<?= $sort === 'new' ? ' class="on"' : '' ?>>最新</a>
          <a href="<?= e(url('forum.php?fid=' . $fid . '&sort=hot')) ?>"<?= $sort === 'hot' ? ' class="on"' : '' ?>>热门</a>
          <a href="<?= e(url('forum.php?fid=' . $fid . '&sort=essence')) ?>"<?= $sort === 'essence' ? ' class="on"' : '' ?>>精华</a>
        </div>
        <span class="count">共 <?= $total ?> 个主题</span>
        <span class="sp"></span>
        <?php if (is_logged_in()): ?>
          <a class="btn sm" href="<?= e(url('new-thread.php' . ($board ? '?fid=' . $fid : ''))) ?>">发表主题</a>
        <?php else: ?>
          <a class="btn sm ghost" href="<?= e(url('login.php')) ?>">登录后发帖</a>
        <?php endif; ?>
      </div>

      <?php if (!$threads): ?>
        <div class="empty">
          <div class="big">¯\_(ツ)_/¯</div>
          这个版块还没有主题<br>
          <span style="font-size:13px">来做第一个发帖的人吧</span>
        </div>
      <?php else: ?>
      <table class="topics">
        <thead>
          <tr>
            <th style="width:62px"></th>
            <th>主题</th>
            <th class="c hide-s" style="width:96px">回复 / 查看</th>
            <th class="hide-s" style="width:170px">最后回复</th>
          </tr>
        </thead>
        <tbody>
        <?php foreach ($threads as $t): ?>
          <tr>
            <td>
              <?php if ($t['is_pinned']): ?>
                <div class="ticon pin">顶</div>
              <?php elseif ($t['is_locked']): ?>
                <div class="ticon">锁</div>
              <?php elseif ($t['is_essence']): ?>
                <div class="ticon done">精</div>
              <?php elseif ((int) $t['replies'] >= 20): ?>
                <div class="ticon hot">热</div>
              <?php else: ?>
                <div class="ticon">新</div>
              <?php endif; ?>
            </td>
            <td>
              <div class="tcell">
                <div style="min-width:0">
                  <a class="ttitle" href="<?= e(url('thread.php?tid=' . (int) $t['tid'])) ?>"><?= e($t['title']) ?></a>
                  <div class="tmeta">
                    <a href="<?= e(url('profile.php?uid=' . (int) $t['uid'])) ?>"><?= e($t['username']) ?></a>
                    <span class="sep">·</span>
                    <span><?= e(fmt_time($t['created_at'])) ?></span>
                    <?php if (!$board): ?>
                      <span class="sep">·</span>
                      <a href="<?= e(url('forum.php?fid=' . (int) $t['fid'])) ?>"><?= e($t['board_name']) ?></a>
                    <?php endif; ?>
                    <?php if ($t['is_essence']): ?>
                      <span class="sep">·</span><span class="tag g">精华</span>
                    <?php endif; ?>
                    <?php if ($t['is_locked']): ?>
                      <span class="sep">·</span><span class="tag n">已锁定</span>
                    <?php endif; ?>
                  </div>
                </div>
              </div>
            </td>
            <td class="tnum hide-s"><?= (int) $t['replies'] ?><small>回复 · <?= (int) $t['views'] ?> 查看</small></td>
            <td class="tlast hide-s">
              <?php if ($t['last_uid']): ?>
                <a href="<?= e(url('profile.php?uid=' . (int) $t['last_uid'])) ?>"><?= e($t['last_username']) ?></a><br>
              <?php endif; ?>
              <?= e(fmt_time($t['last_at'])) ?>
            </td>
          </tr>
        <?php endforeach; ?>
        </tbody>
      </table>

      <?= pager_html($page, $total, $per, 'forum.php?fid=' . $fid . '&sort=' . $sort . '&page=%d') ?>
      <?php endif; ?>
    </div>

  </main>

  <aside class="side">
    <?php if ($board): ?>
      <div class="card">
        <div class="card-hd"><h3><?= e($board['name']) ?></h3></div>
        <div class="statlist">
          <?php if ($board['moderator']): ?>
            <div><span>版主</span><b><?= e($board['moderator']) ?></b></div>
          <?php endif; ?>
          <div><span>主题数</span><b><?= (int) db_val('SELECT COUNT(*) FROM threads WHERE fid = ?', array($fid), 0) ?></b></div>
          <div><span>帖数</span><b><?= (int) db_val('SELECT COUNT(*) FROM posts p JOIN threads t ON t.tid = p.tid WHERE t.fid = ?', array($fid), 0) ?></b></div>
        </div>
        <div class="card-bd" style="padding-top:0">
          <p class="muted" style="margin:0;font-size:13px;line-height:1.75"><?= e($board['description']) ?></p>
        </div>
      </div>
    <?php endif; ?>

    <div class="card">
      <div class="card-hd"><h3>活跃用户</h3></div>
      <div class="card-bd" style="padding-top:12px">
        <div style="display:flex;flex-direction:column;gap:11px">
          <?php foreach ($active as $a): ?>
            <a href="<?= e(url('profile.php?uid=' . (int) $a['uid'])) ?>" style="display:flex;align-items:center;gap:9px">
              <?= avatar_html($a, 's24') ?>
              <span style="font-size:13.5px;font-weight:500"><?= e($a['username']) ?></span>
              <span class="muted" style="margin-left:auto;font-size:12px"><?= (int) $a['n'] ?> 帖</span>
            </a>
          <?php endforeach; ?>
          <?php if (!$active): ?><span class="muted" style="font-size:13px">暂无数据</span><?php endif; ?>
        </div>
      </div>
    </div>
  </aside>
</div>

<?php page_footer(); ?>
