<?php
/**
 * 管理后台 · 用户管理
 */
require __DIR__ . '/../../app/bootstrap.php';

require_admin();

$me    = current_user();
$myUid = (int) $me['uid'];

/* ---------------- 操作 ---------------- */

if ($_SERVER['REQUEST_METHOD'] === 'POST') {
    csrf_check();

    $action = input_str('action');
    $uid    = input_int('uid', 0);
    $target = db_one('SELECT * FROM users WHERE uid = ?', array($uid));

    if ($target === null) {
        flash_set('err', '用户不存在。');
    } elseif ($uid === $myUid && $action !== 'edit') {
        flash_set('err', '不能对自己的账号执行这个操作。');
    } else {
        switch ($action) {
            case 'grant':
                db_exec('UPDATE users SET isadmin = 1 WHERE uid = ?', array($uid));
                flash_set('ok', $target['username'] . ' 已设为管理员。');
                break;

            case 'revoke':
                db_exec('UPDATE users SET isadmin = 0 WHERE uid = ?', array($uid));
                flash_set('ok', $target['username'] . ' 已取消管理员权限。');
                break;

            case 'delete':
                db_exec('DELETE FROM posts   WHERE uid = ?', array($uid));
                db_exec('DELETE FROM threads WHERE uid = ?', array($uid));
                db_exec('DELETE FROM users   WHERE uid = ?', array($uid));
                flash_set('ok', '用户 ' . $target['username'] . ' 及其内容已删除。');
                break;

            case 'edit':
                $email = input_str('email');
                $bio   = input_str('bio');
                if (!filter_var($email, FILTER_VALIDATE_EMAIL)) {
                    flash_set('err', '邮箱格式不正确。');
                } else {
                    db_exec('UPDATE users SET email = ?, bio = ? WHERE uid = ?', array($email, $bio, $uid));
                    flash_set('ok', '已保存。');
                }
                break;

            default:
                flash_set('err', '未知操作。');
        }
    }

    redirect(url('admin/users.php' . (input_int('page', 1) > 1 ? '?page=' . input_int('page', 1) : '')));
}

/* ---------------- 列表 ---------------- */

$page = current_page();
$per  = 20;

$total = (int) db_val('SELECT COUNT(*) FROM users', array(), 0);

$users = db_all(
    'SELECT u.*,
            (SELECT COUNT(*) FROM threads t WHERE t.uid = u.uid) AS n_threads,
            (SELECT COUNT(*) FROM posts p   WHERE p.uid = u.uid) AS n_posts
       FROM users u
      ORDER BY u.uid ASC
      LIMIT ' . $per . ' OFFSET ' . (($page - 1) * $per)
);

page_header('用户管理', '');
?>

<div class="layout">
  <main class="main">

    <?= admin_nav('users') ?>

    <div class="card">
      <div class="toolbar">
        <span style="font-size:14px">共 <b><?= $total ?></b> 位用户</span>
      </div>

      <table class="topics">
        <thead>
          <tr>
            <th colspan="2">用户</th>
            <th class="hide-s" style="width:180px">邮箱</th>
            <th class="c hide-s" style="width:70px">主题</th>
            <th class="c hide-s" style="width:70px">回复</th>
            <th style="width:230px">操作</th>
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
                    <span class="sep">·</span><span>UID <?= (int) $u['uid'] ?></span>
                    <span class="sep">·</span><span><?= e(date('Y-m-d', strtotime($u['created_at']))) ?></span>
                  </div>
                </div>
              </div>
            </td>
            <td class="tlast hide-s"><?= e($u['email']) ?></td>
            <td class="tnum hide-s"><?= (int) $u['n_threads'] ?></td>
            <td class="tnum hide-s"><?= (int) $u['n_posts'] ?></td>
            <td>
              <?php if ((int) $u['uid'] === $myUid): ?>
                <span class="muted" style="font-size:12.5px">当前账号</span>
              <?php else: ?>
                <form action="<?= e(url('admin/users.php')) ?>" method="post" style="display:flex;gap:6px;flex-wrap:wrap">
                  <?= csrf_field() ?>
                  <input type="hidden" name="uid" value="<?= (int) $u['uid'] ?>">
                  <input type="hidden" name="page" value="<?= $page ?>">
                  <?php if ((int) $u['isadmin'] === 1): ?>
                    <button class="btn sm ghost" name="action" value="revoke">取消管理</button>
                  <?php else: ?>
                    <button class="btn sm ghost" name="action" value="grant">设为管理</button>
                  <?php endif; ?>
                  <button class="btn sm ghost" name="action" value="delete"
                          onclick="return confirm('确定删除该用户及其全部帖子？此操作不可撤销。')">删除</button>
                </form>
              <?php endif; ?>
            </td>
          </tr>
        <?php endforeach; ?>
        </tbody>
      </table>

      <?= pager_html($page, $total, $per, 'admin/users.php?page=%d') ?>
    </div>

  </main>

  <aside class="side">
    <div class="card">
      <div class="card-hd"><h3>说明</h3></div>
      <div class="card-bd" style="padding-top:12px">
        <p class="muted" style="margin:0;font-size:12.5px;line-height:1.8">
          「设为管理」会把该用户的 isadmin 置为 1，之后他就能进入这个后台。<br>
          删除用户会同时清掉他发表的主题和回复。
        </p>
      </div>
    </div>
  </aside>
</div>

<?php page_footer(); ?>
