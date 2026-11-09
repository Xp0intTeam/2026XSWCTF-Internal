<?php
/**
 * 帖子详情
 */
require __DIR__ . '/../app/bootstrap.php';

$tid = input_int('tid', 0);
$page = current_page();
$per  = (int) app_config('site', 'per_page');

$thread = db_one(
    'SELECT t.*, u.username, u.uid AS author_uid, u.photohash, u.phototype, u.isadmin,
            u.bio, u.signature, u.created_at AS author_joined,
            b.name AS board_name, b.fid
       FROM threads t
       LEFT JOIN users  u ON u.uid = t.uid
       LEFT JOIN boards b ON b.fid = t.fid
      WHERE t.tid = ?',
    array($tid)
);

if ($thread === null) {
    http_response_code(404);
    page_header('主题不存在');
    echo '<div class="card"><div class="empty"><div class="big">404</div>这个主题不存在或已被删除。</div></div>';
    page_footer();
    exit;
}

// 浏览量 +1
db_exec('UPDATE threads SET views = views + 1 WHERE tid = ?', array($tid));

/* ---------------- 回复 ---------------- */

$totalReplies = (int) db_val('SELECT COUNT(*) FROM posts WHERE tid = ?', array($tid), 0);

$replies = db_all(
    'SELECT p.*, u.username, u.uid AS author_uid, u.photohash, u.phototype, u.isadmin,
            u.bio, u.signature, u.created_at AS author_joined
       FROM posts p
       LEFT JOIN users u ON u.uid = p.uid
      WHERE p.tid = ?
      ORDER BY p.pid ASC
      LIMIT ' . $per . ' OFFSET ' . (($page - 1) * $per),
    array($tid)
);

page_header($thread['title'], 'forum');
?>

<div class="layout">
  <main class="main">

    <div class="crumb">
      <a href="<?= e(url('index.php')) ?>">首页</a><span class="sep">/</span>
      <a href="<?= e(url('forum.php?fid=' . (int) $thread['fid'])) ?>"><?= e($thread['board_name']) ?></a><span class="sep">/</span>
      <span><?= e($thread['title']) ?></span>
    </div>

    <div class="card">
      <div class="thread-hd">
        <h1><?= e($thread['title']) ?></h1>
        <div class="tmeta" style="margin-top:9px">
          <?php if ($thread['is_pinned']): ?><span class="tag o">置顶</span><?php endif; ?>
          <?php if ($thread['is_essence']): ?><span class="tag g">精华</span><?php endif; ?>
          <?php if ($thread['is_locked']): ?><span class="tag n">已锁定</span><?php endif; ?>
          <a href="<?= e(url('profile.php?uid=' . (int) $thread['author_uid'])) ?>"><?= e($thread['username']) ?></a>
          <span class="sep">·</span><span>发表于 <?= e(fmt_time($thread['created_at'])) ?></span>
          <span class="sep">·</span><span><?= (int) $thread['views'] ?> 次查看</span>
          <span class="sep">·</span><span><?= $totalReplies ?> 条回复</span>
        </div>
        <div class="postactions">
          <a class="btn sm ghost" href="#">收藏</a>
          <a class="btn sm ghost" href="#">分享</a>
          <a class="btn sm ghost" href="#">举报</a>
        </div>
      </div>
    </div>

    <div class="card">

      <?php
      /** 渲染一层楼的作者栏 */
      function render_author($row, $isOp)
      {
          $u = array(
              'uid'        => $row['author_uid'],
              'username'   => $row['username'],
              'photohash'  => $row['photohash'],
              'phototype'  => $row['phototype'],
          );
          $posts = (int) db_val('SELECT COUNT(*) FROM posts WHERE uid = ?', array((int) $row['author_uid']), 0);
          ?>
          <div class="pauthor">
            <?= avatar_html($u, 's40') ?>
            <a class="pname" href="<?= e(url('profile.php?uid=' . (int) $row['author_uid'])) ?>"><?= e($row['username']) ?></a>
            <?php if ((int) $row['isadmin'] === 1): ?>
              <div class="prole admin">管理员</div>
            <?php elseif ($isOp): ?>
              <div class="prole">楼主</div>
            <?php else: ?>
              <div class="prole">会员</div>
            <?php endif; ?>
            <div class="pstat">
              <div>帖子：<b><?= $posts ?></b></div>
              <div>注册：<b><?= e(date('Y-m-d', strtotime($row['author_joined']))) ?></b></div>
            </div>
          </div>
          <?php
      }
      ?>

      <!-- 楼主 -->
      <div class="post" id="post-1">
        <?php render_author($thread, true); ?>
        <div class="pbody">
          <div class="phead">
            <span class="floor">#1</span>
            <span class="when"><?= e(fmt_time($thread['created_at'])) ?></span>
          </div>
          <div class="pcontent"><?= render_content($thread['content']) ?></div>
          <?php if (!empty($thread['signature'])): ?>
            <div class="psig"><?= e($thread['signature']) ?></div>
          <?php endif; ?>
          <div class="pfoot">
            <a href="#reply">回复</a>
            <a href="#" data-quote="<?= (int) $thread['author_uid'] ?>">引用</a>
            <a href="#">举报</a>
          </div>
        </div>
      </div>

      <!-- 回复 -->
      <?php foreach ($replies as $i => $r): ?>
        <div class="post" id="post-<?= (int) $r['pid'] ?>">
          <?php render_author($r, false); ?>
          <div class="pbody">
            <div class="phead">
              <span class="floor">#<?= ($page - 1) * $per + $i + 2 ?></span>
              <span class="when"><?= e(fmt_time($r['created_at'])) ?></span>
            </div>
            <div class="pcontent"><?= render_content($r['content']) ?></div>
            <?php if (!empty($r['signature'])): ?>
              <div class="psig"><?= e($r['signature']) ?></div>
            <?php endif; ?>
            <div class="pfoot">
              <a href="#reply">回复</a>
              <a href="#" data-quote="<?= (int) $r['author_uid'] ?>">引用</a>
              <a href="#">举报</a>
            </div>
          </div>
        </div>
      <?php endforeach; ?>

      <?php if (!$replies && $page === 1): ?>
        <div class="empty" style="padding:36px 20px">
          <div class="big">💬</div>
          还没有人回复，来说两句吧
        </div>
      <?php endif; ?>

    </div>

    <?= pager_html($page, $totalReplies, $per, 'thread.php?tid=' . $tid . '&page=%d') ?>

    <!-- 回复框 -->
    <div class="card" style="margin-top:16px" id="reply">
      <div class="card-hd">
        <h3>发表回复</h3>
        <?php if (is_logged_in()): ?>
          <span class="more">以 <?= e(current_user()['username']) ?> 的身份回复</span>
        <?php endif; ?>
      </div>
      <div class="card-bd">
        <?php if ($thread['is_locked']): ?>
          <div class="notice err">该主题已被锁定，无法回复。</div>
        <?php elseif (!is_logged_in()): ?>
          <div class="notice">
            需要<a href="<?= e(url('login.php?redirect=' . urlencode(url('thread.php?tid=' . $tid)))) ?>">登录</a>后才能回复。
          </div>
        <?php else: ?>
          <form class="editor" action="<?= e(url('reply.php')) ?>" method="post">
            <?= csrf_field() ?>
            <input type="hidden" name="tid" value="<?= $tid ?>">

            <div class="editor-tools">
              <button type="button" data-wrap="**" title="加粗"><b>B</b></button>
              <button type="button" data-wrap="*" title="斜体"><i>I</i></button>
              <button type="button" data-wrap="&gt; " data-line="1" title="引用">&ldquo;</button>
            </div>

            <textarea class="textarea" name="content" id="content"
                      style="min-height:160px" placeholder="说点什么…" required></textarea>

            <div class="editor-foot">
              <label style="display:flex;align-items:center;gap:6px;font-size:13px;color:var(--ink-3);font-weight:400">
                <input type="checkbox" name="notify" value="1"> 有人回复时通知我
              </label>
              <span class="sp"></span>
              <button type="submit" class="btn">发表回复</button>
            </div>
          </form>
        <?php endif; ?>
      </div>
    </div>

  </main>

  <aside class="side">
    <?php $me = current_user(); if ($me): ?>
      <div class="card">
        <div class="me-card">
          <?= avatar_html($me, 's96') ?>
          <div class="n"><?= e($me['username']) ?></div>
          <div class="r"><?= is_admin() ? '管理员' : '普通会员' ?></div>
          <a class="btn block ghost" href="<?= e(url('new-thread.php')) ?>" style="margin-top:14px">发表新主题</a>
        </div>
      </div>
    <?php endif; ?>

    <div class="card">
      <div class="card-hd"><h3>关于本帖</h3></div>
      <div class="statlist">
        <div><span>作者</span>
          <a href="<?= e(url('profile.php?uid=' . (int) $thread['author_uid'])) ?>" style="color:var(--primary)"><?= e($thread['username']) ?></a>
        </div>
        <div><span>版块</span>
          <a href="<?= e(url('forum.php?fid=' . (int) $thread['fid'])) ?>" style="color:var(--primary)"><?= e($thread['board_name']) ?></a>
        </div>
        <div><span>发布时间</span><b><?= e(fmt_time($thread['created_at'])) ?></b></div>
        <div><span>回复数</span><b><?= $totalReplies ?></b></div>
        <div><span>查看数</span><b><?= (int) $thread['views'] + 1 ?></b></div>
      </div>
    </div>

    <?php
    $related = db_all(
        'SELECT tid, title FROM threads WHERE fid = ? AND tid <> ? ORDER BY last_at DESC LIMIT 5',
        array((int) $thread['fid'], $tid)
    );
    if ($related):
    ?>
      <div class="card">
        <div class="card-hd"><h3>相关主题</h3></div>
        <ul class="slist">
          <?php foreach ($related as $r): ?>
            <li><a href="<?= e(url('thread.php?tid=' . (int) $r['tid'])) ?>">
              <span class="dot" style="background:#3B82F6"></span><?= e($r['title']) ?>
            </a></li>
          <?php endforeach; ?>
        </ul>
      </div>
    <?php endif; ?>
  </aside>
</div>

<?php page_footer(); ?>
