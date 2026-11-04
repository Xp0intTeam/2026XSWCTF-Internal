<?php
/**
 * 管理后台 · 帖子管理
 */
require __DIR__ . '/../../app/bootstrap.php';

require_admin();

/* ---------------- 操作 ---------------- */

if ($_SERVER['REQUEST_METHOD'] === 'POST') {
    csrf_check();

    $action = input_str('action');
    $tid    = input_int('tid', 0);
    $thread = db_one('SELECT * FROM threads WHERE tid = ?', array($tid));

    if ($thread === null) {
        flash_set('err', '主题不存在。');
    } else {
        switch ($action) {
            case 'pin':
                db_exec('UPDATE threads SET is_pinned = 1 - is_pinned WHERE tid = ?', array($tid));
                flash_set('ok', '置顶状态已切换。');
                break;
            case 'lock':
                db_exec('UPDATE threads SET is_locked = 1 - is_locked WHERE tid = ?', array($tid));
                flash_set('ok', '锁定状态已切换。');
                break;
            case 'essence':
                db_exec('UPDATE threads SET is_essence = 1 - is_essence WHERE tid = ?', array($tid));
                flash_set('ok', '精华状态已切换。');
                break;
            case 'delete':
                db_exec('DELETE FROM posts   WHERE tid = ?', array($tid));
                db_exec('DELETE FROM threads WHERE tid = ?', array($tid));
                flash_set('ok', '主题及其回复已删除。');
                break;
            default:
                flash_set('err', '未知操作。');
        }
    }

    redirect(url('admin/posts.php'));
}

/* ---------------- 列表 ---------------- */

$page = current_page();
$per  = 20;

$total = (int) db_val('SELECT COUNT(*) FROM threads', array(), 0);

$threads = db_all(
    'SELECT t.*, u.username, b.name AS board_name,
            (SELECT COUNT(*) FROM posts p WHERE p.tid = t.tid) AS replies
       FROM threads t
       LEFT JOIN users  u ON u.uid = t.uid
       LEFT JOIN boards b ON b.fid = t.fid
      ORDER BY t.is_pinned DESC, t.last_at DESC
      LIMIT ' . $per . ' OFFSET ' . (($page - 1) * $per)
);

page_header('帖子管理', '');
?>

<div class="layout">
  <main class="main">

    <?= admin_nav('posts') ?>

    <div class="card">
      <div class="toolbar">
        <span style="font-size:14px">共 <b><?= $total ?></b> 个主题</span>
      </div>

      <table class="topics">
        <thead>
          <tr>
            <th>主题</th>
            <th class="c hide-s" style="width:70px">回复</th>
            <th style="width:300px">操作</th>
          </tr>
        </thead>
        <tbody>
        <?php foreach ($threads as $t): ?>
          <tr>
            <td>
              <div class="tcell">
                <div class="ticon<?= $t['is_pinned'] ? ' pin' : ($t['is_essence'] ? ' done' : '') ?>">
                  <?= $t['is_pinned'] ? '顶' : ($t['is_locked'] ? '锁' : ($t['is_essence'] ? '精' : '帖')) ?>
                </div>
                <div style="min-width:0">
                  <a class="ttitle" href="<?= e(url('thread.php?tid=' . (int) $t['tid'])) ?>"><?= e($t['title']) ?></a>
                  <div class="tmeta">
                    <a href="<?= e(url('profile.php?uid=' . (int) $t['uid'])) ?>"><?= e($t['username']) ?></a>
                    <span class="sep">·</span>
                    <a href="<?= e(url('forum.php?fid=' . (int) $t['fid'])) ?>"><?= e($t['board_name']) ?></a>
                    <span class="sep">·</span><span><?= e($t['created_at']) ?></span>
                    <span class="sep">·</span><span><?= (int) $t['views'] ?> 查看</span>
                  </div>
                </div>
              </div>
            </td>
            <td class="tnum hide-s"><?= (int) $t['replies'] ?></td>
            <td>
              <form action="<?= e(url('admin/posts.php')) ?>" method="post" style="display:flex;gap:6px;flex-wrap:wrap">
                <?= csrf_field() ?>
                <input type="hidden" name="tid" value="<?= (int) $t['tid'] ?>">
                <button class="btn sm ghost" name="action" value="pin"><?= $t['is_pinned'] ? '取消置顶' : '置顶' ?></button>
                <button class="btn sm ghost" name="action" value="essence"><?= $t['is_essence'] ? '取消精华' : '加精' ?></button>
                <button class="btn sm ghost" name="action" value="lock"><?= $t['is_locked'] ? '解锁' : '锁定' ?></button>
                <button class="btn sm ghost" name="action" value="delete"
                        onclick="return confirm('确定删除该主题及其全部回复？')">删除</button>
              </form>
            </td>
          </tr>
        <?php endforeach; ?>
        </tbody>
      </table>

      <?= pager_html($page, $total, $per, 'admin/posts.php?page=%d') ?>
    </div>

  </main>

  <aside class="side">
    <div class="card">
      <div class="card-hd"><h3>说明</h3></div>
      <div class="card-bd" style="padding-top:12px">
        <p class="muted" style="margin:0;font-size:12.5px;line-height:1.8">
          置顶的主题会排在版块最前面；锁定的主题不能再回复；精华主题会带一个绿色标记。
        </p>
      </div>
    </div>
  </aside>
</div>

<?php page_footer(); ?>
