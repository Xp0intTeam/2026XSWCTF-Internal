<?php
/**
 * 搜索
 */
require __DIR__ . '/../app/bootstrap.php';

$q      = input_str('q');
$author = input_str('author');
$fid    = input_int('fid', 0);
$type   = input_str('type', 'all');
$page   = current_page();
$per    = (int) app_config('site', 'per_page');

$where = array();
$args  = array();

if ($q !== '') {
    $where[] = '(t.title LIKE ? OR t.content LIKE ?)';
    $args[]  = '%' . $q . '%';
    $args[]  = '%' . $q . '%';
}
if ($author !== '') {
    $where[] = 'u.username = ?';
    $args[]  = $author;
}
if ($fid > 0) {
    $where[] = 't.fid = ?';
    $args[]  = $fid;
}

$whereSql = $where ? ('WHERE ' . implode(' AND ', $where)) : '';

$hasQuery = ($q !== '' || $author !== '' || $fid > 0);

$total   = 0;
$threads = array();
$users   = array();

if ($hasQuery) {
    if ($type === 'user') {
        $like  = $q !== '' ? '%' . $q . '%' : '%';
        $users = db_all(
            'SELECT uid, username, photohash, phototype, isadmin, created_at, bio
               FROM users WHERE username LIKE ? ORDER BY uid ASC LIMIT 50',
            array($like)
        );
    } else {
        $total = (int) db_val(
            "SELECT COUNT(*) FROM threads t LEFT JOIN users u ON u.uid = t.uid $whereSql",
            $args, 0
        );
        $threads = db_all(
            "SELECT t.tid, t.title, t.content, t.created_at, t.last_at, t.fid, t.is_essence,
                    u.uid, u.username, u.photohash, u.phototype,
                    b.name AS board_name,
                    (SELECT COUNT(*) FROM posts p WHERE p.tid = t.tid) AS replies
               FROM threads t
               LEFT JOIN users  u ON u.uid = t.uid
               LEFT JOIN boards b ON b.fid = t.fid
              $whereSql
              ORDER BY t.last_at DESC
              LIMIT $per OFFSET " . (($page - 1) * $per),
            $args
        );
    }
}

$boards = db_all('SELECT fid, name FROM boards ORDER BY sort_order, fid');

page_header($q !== '' ? '搜索：' . $q : '搜索', 'forum');
?>

<div class="layout">
  <main class="main">

    <div class="crumb">
      <a href="<?= e(url('index.php')) ?>">首页</a><span class="sep">/</span><span>搜索结果</span>
    </div>

    <div class="card">
      <div class="toolbar">
        <span style="font-size:14px">
          <?php if ($hasQuery): ?>
            <?php if ($q !== ''): ?>搜索 <b style="color:var(--primary)"><?= e($q) ?></b><?php endif; ?>
            <?php if ($author !== ''): ?>作者 <b style="color:var(--primary)"><?= e($author) ?></b><?php endif; ?>
            <?php if ($type !== 'user'): ?>，共找到 <b><?= $total ?></b> 个主题<?php endif; ?>
          <?php else: ?>
            输入关键词开始搜索
          <?php endif; ?>
        </span>
        <span class="sp"></span>
        <div class="tabs">
          <a href="<?= e(url('search.php?q=' . urlencode($q) . '&author=' . urlencode($author) . '&fid=' . $fid . '&type=all')) ?>"<?= $type !== 'user' ? ' class="on"' : '' ?>>主题</a>
          <a href="<?= e(url('search.php?q=' . urlencode($q) . '&type=user')) ?>"<?= $type === 'user' ? ' class="on"' : '' ?>>用户</a>
        </div>
      </div>

      <?php if ($type === 'user'): ?>

        <?php if (!$users): ?>
          <div class="empty">
            <div class="big">¯\_(ツ)_/¯</div>
            没有找到匹配的用户
          </div>
        <?php else: ?>
          <table class="topics">
            <tbody>
            <?php foreach ($users as $u): ?>
              <tr>
                <td style="width:62px"><?= avatar_html($u, 's40') ?></td>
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
                        <span><?= e(date('Y-m-d', strtotime($u['created_at']))) ?> 加入</span>
                        <?php if (!empty($u['bio'])): ?>
                          <span class="sep">·</span><span><?= e($u['bio']) ?></span>
                        <?php endif; ?>
                      </div>
                    </div>
                  </div>
                </td>
              </tr>
            <?php endforeach; ?>
            </tbody>
          </table>
        <?php endif; ?>

      <?php elseif (!$hasQuery): ?>

        <div class="empty"><div class="big">🔍</div>在上方输入关键词，或者用右侧的搜索选项</div>

      <?php elseif (!$threads): ?>

        <div class="empty">
          <div class="big">¯\_(ツ)_/¯</div>
          没有找到相关的主题<br>
          <span style="font-size:13px">换个关键词试试，或者 <a href="<?= e(url('new-thread.php')) ?>" style="color:var(--primary)">发个新帖问问</a></span>
        </div>

      <?php else: ?>

        <table class="topics">
          <tbody>
          <?php foreach ($threads as $t): ?>
            <tr>
              <td style="width:62px"><div class="ticon"><?= $t['is_essence'] ? '精' : '帖' ?></div></td>
              <td>
                <div class="tcell">
                  <div style="min-width:0">
                    <a class="ttitle" href="<?= e(url('thread.php?tid=' . (int) $t['tid'])) ?>"><?= e($t['title']) ?></a>
                    <div class="tmeta">
                      <a href="<?= e(url('forum.php?fid=' . (int) $t['fid'])) ?>"><?= e($t['board_name']) ?></a>
                      <span class="sep">·</span>
                      <a href="<?= e(url('profile.php?uid=' . (int) $t['uid'])) ?>"><?= e($t['username']) ?></a>
                      <span class="sep">·</span><span><?= e(fmt_time($t['created_at'])) ?></span>
                    </div>
                  </div>
                </div>
              </td>
              <td class="tnum hide-s"><?= (int) $t['replies'] ?><small>回复</small></td>
              <td class="tlast hide-s"><?= e(fmt_time($t['last_at'])) ?></td>
            </tr>
          <?php endforeach; ?>
          </tbody>
        </table>

        <?= pager_html($page, $total, $per,
              'search.php?q=' . urlencode($q) . '&author=' . urlencode($author) . '&fid=' . $fid . '&type=' . $type . '&page=%d') ?>

      <?php endif; ?>
    </div>

  </main>

  <aside class="side">
    <div class="card">
      <div class="card-hd"><h3>搜索选项</h3></div>
      <div class="card-bd" style="padding-top:14px">
        <form action="<?= e(url('search.php')) ?>" method="get">
          <div class="field" style="margin-bottom:12px">
            <label for="q" style="font-size:13px">关键词</label>
            <input class="input" type="text" id="q" name="q" value="<?= e($q) ?>" placeholder="标题或正文">
          </div>
          <div class="field" style="margin-bottom:12px">
            <label for="fid" style="font-size:13px">版块</label>
            <select class="select" id="fid" name="fid">
              <option value="0">全部版块</option>
              <?php foreach ($boards as $b): ?>
                <option value="<?= (int) $b['fid'] ?>"<?= (int) $b['fid'] === $fid ? ' selected' : '' ?>><?= e($b['name']) ?></option>
              <?php endforeach; ?>
            </select>
          </div>
          <div class="field" style="margin-bottom:16px">
            <label for="author" style="font-size:13px">作者</label>
            <input class="input" type="text" id="author" name="author" value="<?= e($author) ?>" placeholder="留空表示不限">
          </div>
          <button type="submit" class="btn block">搜 索</button>
        </form>
      </div>
    </div>

    <div class="card">
      <div class="card-hd"><h3>热门搜索</h3></div>
      <div class="card-bd" style="padding-top:12px;display:flex;flex-wrap:wrap;gap:7px">
        <?php foreach (array('nginx', 'PHP', '数据库', '编码', '上传', '模板引擎') as $kw): ?>
          <a class="tag n" href="<?= e(url('search.php?q=' . urlencode($kw))) ?>"><?= e($kw) ?></a>
        <?php endforeach; ?>
      </div>
    </div>
  </aside>
</div>

<?php page_footer(); ?>
