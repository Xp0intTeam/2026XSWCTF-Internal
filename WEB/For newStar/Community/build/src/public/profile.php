<?php
/**
 * 用户资料页
 */
require __DIR__ . '/../app/bootstrap.php';

$uid  = input_int('uid', 0);
$user = db_one('SELECT * FROM users WHERE uid = ?', array($uid));

if ($user === null) {
    http_response_code(404);
    page_header('用户不存在');
    echo '<div class="card"><div class="empty"><div class="big">404</div>没有这个用户。</div></div>';
    page_footer();
    exit;
}

$isMe = is_logged_in() && (int) current_user()['uid'] === (int) $user['uid'];

/* ---------------- 数据 ---------------- */

$nThreads = (int) db_val('SELECT COUNT(*) FROM threads WHERE uid = ?', array($uid), 0);
$nPosts   = (int) db_val('SELECT COUNT(*) FROM posts WHERE uid = ?', array($uid), 0);
$joined   = date('Y-m-d', strtotime($user['created_at']));

$threads = db_all(
    'SELECT t.tid, t.title, t.created_at, t.fid, b.name AS board_name,
            (SELECT COUNT(*) FROM posts p WHERE p.tid = t.tid) AS replies
       FROM threads t
       LEFT JOIN boards b ON b.fid = t.fid
      WHERE t.uid = ?
      ORDER BY t.created_at DESC
      LIMIT 6',
    array($uid)
);

$recentPosts = db_all(
    'SELECT p.pid, p.content, p.created_at, p.tid, t.title
       FROM posts p
       LEFT JOIN threads t ON t.tid = p.tid
      WHERE p.uid = ?
      ORDER BY p.pid DESC
      LIMIT 5',
    array($uid)
);

page_header($user['username'] . ' 的个人资料', 'members');
?>

<div class="layout">
  <main class="main">

    <div class="crumb">
      <a href="<?= e(url('index.php')) ?>">首页</a><span class="sep">/</span>
      <a href="<?= e(url('members.php')) ?>">会员列表</a><span class="sep">/</span>
      <span><?= e($user['username']) ?></span>
    </div>

    <div class="card">
      <div class="profile-hd">
        <?= avatar_html($user, 's96') ?>
        <div class="pf-main">
          <h1><?= e($user['username']) ?></h1>
          <div class="tmeta" style="margin-top:6px">
            <?php if ((int) $user['isadmin'] === 1): ?>
              <span class="tag r">管理员</span>
            <?php else: ?>
              <span class="tag">普通会员</span>
            <?php endif; ?>
            <span class="sep">·</span><span><?= e($joined) ?> 加入</span>
            <?php if ($user['last_seen']): ?>
              <span class="sep">·</span><span>上次活跃 <?= e(fmt_time($user['last_seen'])) ?></span>
            <?php endif; ?>
          </div>
          <?php if (!empty($user['bio'])): ?>
            <p class="pf-bio"><?= e($user['bio']) ?></p>
          <?php endif; ?>
        </div>
        <div class="pf-actions">
          <?php if ($isMe): ?>
            <a class="btn sm" href="<?= e(url('settings.php')) ?>">编辑资料</a>
          <?php else: ?>
            <a class="btn sm ghost" href="<?= e(url('search.php?author=' . urlencode($user['username']))) ?>">查看发帖</a>
          <?php endif; ?>
        </div>
      </div>

      <div class="pf-stats">
        <div><b><?= $nPosts + $nThreads ?></b><span>帖子</span></div>
        <div><b><?= $nThreads ?></b><span>主题</span></div>
        <div><b><?= $nPosts ?></b><span>回复</span></div>
        <div><b><?= (int) $user['uid'] ?></b><span>UID</span></div>
        <div><b><?= e(fmt_time($user['last_seen'] ? $user['last_seen'] : $user['created_at'])) ?></b><span>最后访问</span></div>
      </div>
    </div>

    <div class="card">
      <div class="card-hd">
        <h2>最近发表的主题</h2>
        <a class="more" href="<?= e(url('search.php?author=' . urlencode($user['username']))) ?>">全部 <?= $nThreads ?> 个主题 →</a>
      </div>
      <?php if (!$threads): ?>
        <div class="empty" style="padding:40px 20px">TA 还没有发表过主题</div>
      <?php else: ?>
        <table class="topics">
          <tbody>
          <?php foreach ($threads as $t): ?>
            <tr>
              <td style="width:62px"><div class="ticon"><?= (int) $t['replies'] >= 20 ? '热' : '帖' ?></div></td>
              <td>
                <div class="tcell">
                  <div style="min-width:0">
                    <a class="ttitle" href="<?= e(url('thread.php?tid=' . (int) $t['tid'])) ?>"><?= e($t['title']) ?></a>
                    <div class="tmeta">
                      <a href="<?= e(url('forum.php?fid=' . (int) $t['fid'])) ?>"><?= e($t['board_name']) ?></a>
                      <span class="sep">·</span><span><?= e(fmt_time($t['created_at'])) ?></span>
                    </div>
                  </div>
                </div>
              </td>
              <td class="tnum hide-s"><?= (int) $t['replies'] ?><small>回复</small></td>
            </tr>
          <?php endforeach; ?>
          </tbody>
        </table>
      <?php endif; ?>
    </div>

    <?php if ($recentPosts): ?>
      <div class="card">
        <div class="card-hd"><h2>最近回复</h2></div>
        <table class="topics">
          <tbody>
          <?php foreach ($recentPosts as $p): ?>
            <tr>
              <td style="width:62px"><div class="ticon">回</div></td>
              <td>
                <div class="tcell">
                  <div style="min-width:0">
                    <a class="ttitle" href="<?= e(url('thread.php?tid=' . (int) $p['tid'] . '#post-' . (int) $p['pid'])) ?>"><?= e($p['title']) ?></a>
                    <div class="tmeta">
                      <span><?= e(mb_substr(trim(strip_tags($p['content'])), 0, 60, 'UTF-8')) ?>…</span>
                    </div>
                  </div>
                </div>
              </td>
              <td class="tlast hide-s"><?= e(fmt_time($p['created_at'])) ?></td>
            </tr>
          <?php endforeach; ?>
          </tbody>
        </table>
      </div>
    <?php endif; ?>

    <?php if (!empty($user['signature'])): ?>
      <div class="card">
        <div class="card-hd"><h2>个性签名</h2></div>
        <div class="card-bd">
          <div class="sigbox"><?= e($user['signature']) ?></div>
        </div>
      </div>
    <?php endif; ?>

  </main>

  <aside class="side">
    <div class="card">
      <div class="card-hd"><h3>资料</h3></div>
      <div class="statlist">
        <div><span>用户 ID</span><b><?= (int) $user['uid'] ?></b></div>
        <div><span>用户组</span><b><?= (int) $user['isadmin'] === 1 ? '管理员' : '普通会员' ?></b></div>
        <?php if (!empty($user['location'])): ?>
          <div><span>所在地</span><b><?= e($user['location']) ?></b></div>
        <?php endif; ?>
        <?php if (!empty($user['website'])): ?>
          <div><span>个人网站</span><a href="<?= e($user['website']) ?>" rel="nofollow noopener" style="color:var(--primary)"><?= e($user['website']) ?></a></div>
        <?php endif; ?>
        <div><span>注册时间</span><b><?= e($joined) ?></b></div>
      </div>
    </div>

    <?php if ($isMe): ?>
      <div class="card">
        <div class="card-hd"><h3>快捷入口</h3></div>
        <ul class="slist">
          <li><a href="<?= e(url('settings.php')) ?>"><span class="dot" style="background:#3B82F6"></span>编辑资料与头像</a></li>
          <li><a href="<?= e(url('new-thread.php')) ?>"><span class="dot" style="background:#10B981"></span>发表新主题</a></li>
          <?php if (is_admin()): ?>
            <li><a href="<?= e(url('admin/index.php')) ?>"><span class="dot" style="background:#EF4444"></span>管理后台</a></li>
          <?php endif; ?>
        </ul>
      </div>
    <?php endif; ?>
  </aside>
</div>

<?php page_footer(); ?>
