<?php
/**
 * 首页：版块列表 + 最新主题
 */
require __DIR__ . '/../app/bootstrap.php';

$tonestyle = array(
    '' => '',
    'g' => 'background:#ECFDF5;color:#059669',
    'o' => 'background:#FFF7ED;color:#C2410C',
    'p' => 'background:#F5F3FF;color:#7C3AED',
);

/* ---------------- 版块（带统计） ---------------- */

$boards = db_all('SELECT * FROM boards ORDER BY sort_order, fid');

foreach ($boards as $i => $b) {
    $fid = (int) $b['fid'];

    $boards[$i]['n_threads'] = (int) db_val('SELECT COUNT(*) FROM threads WHERE fid = ?', array($fid), 0);
    $boards[$i]['n_posts']   = (int) db_val(
        'SELECT COUNT(*) FROM posts p JOIN threads t ON t.tid = p.tid WHERE t.fid = ?', array($fid), 0
    );
    $boards[$i]['n_today']   = (int) db_val(
        'SELECT COUNT(*) FROM threads WHERE fid = ? AND created_at >= ?',
        array($fid, date('Y-m-d') . ' 00:00:00'), 0
    );
    $boards[$i]['last'] = db_one(
        'SELECT t.tid, t.title, t.last_at, u.uid, u.username
           FROM threads t
           LEFT JOIN users u ON u.uid = t.last_uid
          WHERE t.fid = ?
          ORDER BY t.last_at DESC
          LIMIT 1',
        array($fid)
    );
}

/* ---------------- 最新主题 ---------------- */

$latest = db_all(
    'SELECT t.tid, t.title, t.created_at, t.last_at, t.is_pinned, t.is_essence,
            t.views, t.fid,
            u.uid, u.username, u.photohash, u.phototype,
            b.name AS board_name,
            (SELECT COUNT(*) FROM posts p WHERE p.tid = t.tid) AS replies
       FROM threads t
       LEFT JOIN users  u ON u.uid = t.uid
       LEFT JOIN boards b ON b.fid = t.fid
      ORDER BY t.is_pinned DESC, t.last_at DESC
      LIMIT 6'
);

/* ---------------- 统计 / 在线 ---------------- */

$stat = array(
    'threads' => (int) db_val('SELECT COUNT(*) FROM threads', array(), 0),
    'posts'   => (int) db_val('SELECT COUNT(*) FROM posts', array(), 0),
    'users'   => (int) db_val('SELECT COUNT(*) FROM users', array(), 0),
    'today'   => (int) db_val('SELECT COUNT(*) FROM posts WHERE created_at >= ?',
                              array(date('Y-m-d') . ' 00:00:00'), 0)
             + (int) db_val('SELECT COUNT(*) FROM threads WHERE created_at >= ?',
                            array(date('Y-m-d') . ' 00:00:00'), 0),
    'newest'  => db_one('SELECT uid, username FROM users ORDER BY uid DESC LIMIT 1'),
);

$online = db_all(
    'SELECT uid, username, photohash, phototype FROM users WHERE last_seen >= ? ORDER BY last_seen DESC LIMIT 12',
    array(date('Y-m-d H:i:s', time() - 900))
);

$me = current_user();

page_header('首页', 'index');
?>

<div class="layout">
  <main class="main">

    <?php render_notice(); ?>

    <div class="card">
      <div class="grouphd">技术交流</div>
      <table class="boards">
        <thead>
          <tr>
            <th>版块</th>
            <th class="c" style="width:82px">主题</th>
            <th class="c" style="width:82px">帖数</th>
            <th class="c hide-s" style="width:82px">今日</th>
            <th class="hide-s" style="width:210px">最后发表</th>
          </tr>
        </thead>
        <tbody>
        <?php foreach ($boards as $b): ?>
          <tr>
            <td>
              <div class="bcell">
                <div class="bicon"<?= $tonestyle[$b['tone']] !== '' ? ' style="' . $tonestyle[$b['tone']] . '"' : '' ?>>
                  <?= board_icon_svg($b['icon']) ?>
                </div>
                <div>
                  <a class="bname" href="<?= e(url('forum.php?fid=' . (int) $b['fid'])) ?>"><?= e($b['name']) ?></a>
                  <div class="bdesc"><?= e($b['description']) ?></div>
                  <?php if ($b['moderator']): ?>
                    <div class="bsub">版主：<?= e($b['moderator']) ?></div>
                  <?php endif; ?>
                </div>
              </div>
            </td>
            <td class="bnum"><?= $b['n_threads'] ?></td>
            <td class="bnum"><?= $b['n_posts'] ?></td>
            <td class="bnum hide-s"><small><?= $b['n_today'] ?></small></td>
            <td class="blast hide-s">
              <?php if ($b['last']): ?>
                <a class="t" href="<?= e(url('thread.php?tid=' . (int) $b['last']['tid'])) ?>"><?= e($b['last']['title']) ?></a>
                <?= e(fmt_time($b['last']['last_at'])) ?> by
                <a href="<?= e(url('profile.php?uid=' . (int) $b['last']['uid'])) ?>"><?= e($b['last']['username']) ?></a>
              <?php else: ?>
                <span class="muted">暂无主题</span>
              <?php endif; ?>
            </td>
          </tr>
        <?php endforeach; ?>
        </tbody>
      </table>
    </div>

    <div class="card">
      <div class="card-hd">
        <h2>最新主题</h2>
        <a class="more" href="<?= e(url('forum.php?fid=0')) ?>">全部主题 →</a>
      </div>
      <table class="topics">
        <tbody>
        <?php foreach ($latest as $t): ?>
          <tr>
            <td style="width:62px">
              <?php if ($t['is_pinned']): ?>
                <div class="ticon pin">顶</div>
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
                    <a href="<?= e(url('forum.php?fid=' . (int) $t['fid'])) ?>"><?= e($t['board_name']) ?></a>
                    <span class="sep">·</span>
                    <a href="<?= e(url('profile.php?uid=' . (int) $t['uid'])) ?>"><?= e($t['username']) ?></a>
                    <span class="sep">·</span>
                    <span><?= e(fmt_time($t['created_at'])) ?></span>
                  </div>
                </div>
              </div>
            </td>
            <td class="tnum hide-s"><?= (int) $t['replies'] ?><small>回复</small></td>
            <td class="tnum hide-s"><?= (int) $t['views'] ?><small>查看</small></td>
            <td class="tlast hide-s"><?= e(fmt_time($t['last_at'])) ?></td>
          </tr>
        <?php endforeach; ?>
        </tbody>
      </table>
    </div>

  </main>

  <aside class="side">
    <?php if ($me): ?>
      <div class="card">
        <div class="me-card">
          <?= avatar_html($me, 's96') ?>
          <div class="n"><?= e($me['username']) ?></div>
          <div class="r"><?= is_admin() ? '管理员' : '普通会员' ?> · <?= e(date('Y-m-d', strtotime($me['created_at']))) ?> 加入</div>
          <div class="grid">
            <div><b><?= (int) db_val('SELECT COUNT(*) FROM threads WHERE uid = ?', array((int) $me['uid']), 0) ?></b>主题</div>
            <div><b><?= (int) db_val('SELECT COUNT(*) FROM posts WHERE uid = ?', array((int) $me['uid']), 0) ?></b>回复</div>
            <div><b><?= (int) $me['uid'] ?></b>UID</div>
          </div>
          <a class="btn block" href="<?= e(url('new-thread.php')) ?>" style="margin-top:14px">发表新主题</a>
          <a class="btn block ghost" href="<?= e(url('settings.php')) ?>" style="margin-top:8px">账号设置</a>
        </div>
      </div>
    <?php else: ?>
      <div class="card">
        <div class="card-bd">
          <div style="font-size:14.5px;font-weight:700;margin-bottom:5px">加入<?= e(app_config('site', 'name')) ?></div>
          <p class="muted" style="margin:0 0 14px;font-size:13px">注册后可以发帖、回复和设置个人资料。</p>
          <a class="btn block" href="<?= e(url('register.php')) ?>" style="margin-bottom:8px">免费注册</a>
          <a class="btn block ghost" href="<?= e(url('login.php')) ?>">已有账号，登录</a>
        </div>
      </div>
    <?php endif; ?>

    <div class="card">
      <div class="card-hd"><h3>论坛统计</h3></div>
      <div class="statlist">
        <div><span>主题总数</span><b><?= $stat['threads'] ?></b></div>
        <div><span>帖子总数</span><b><?= $stat['posts'] ?></b></div>
        <div><span>会员总数</span><b><?= $stat['users'] ?></b></div>
        <div><span>今日发帖</span><b><?= $stat['today'] ?></b></div>
        <?php if ($stat['newest']): ?>
          <div><span>最新会员</span>
            <a href="<?= e(url('profile.php?uid=' . (int) $stat['newest']['uid'])) ?>" style="color:var(--primary)"><?= e($stat['newest']['username']) ?></a>
          </div>
        <?php endif; ?>
      </div>
    </div>

    <div class="card">
      <div class="card-hd"><h3>在线用户</h3><span class="more"><?= count($online) ?> 人</span></div>
      <div class="card-bd" style="padding-top:12px;font-size:13px;color:var(--ink-3)">
        最近 15 分钟内有活动的会员
        <div style="margin-top:9px;display:flex;gap:7px;flex-wrap:wrap">
          <?php foreach ($online as $o): ?>
            <a href="<?= e(url('profile.php?uid=' . (int) $o['uid'])) ?>" title="<?= e($o['username']) ?>"><?= avatar_html($o, 's24') ?></a>
          <?php endforeach; ?>
          <?php if (!$online): ?><span class="muted">暂时没人</span><?php endif; ?>
        </div>
      </div>
    </div>
  </aside>
</div>

<?php page_footer(); ?>
