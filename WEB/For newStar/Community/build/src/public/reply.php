<?php
/**
 * 提交回复
 */
require __DIR__ . '/../app/bootstrap.php';

require_login();

if ($_SERVER['REQUEST_METHOD'] !== 'POST') {
    redirect(url('index.php'));
}
csrf_check();

$tid     = input_int('tid', 0);
$content = isset($_POST['content']) && is_string($_POST['content']) ? trim($_POST['content']) : '';

$thread = db_one('SELECT tid, is_locked FROM threads WHERE tid = ?', array($tid));
if ($thread === null) {
    flash_set('err', '主题不存在。');
    redirect(url('index.php'));
}
if ((int) $thread['is_locked'] === 1) {
    flash_set('err', '该主题已被锁定，无法回复。');
    redirect(url('thread.php?tid=' . $tid));
}
if ($content === '') {
    flash_set('err', '回复内容不能为空。');
    redirect(url('thread.php?tid=' . $tid));
}
if (mb_strlen($content, 'UTF-8') > 20000) {
    flash_set('err', '回复内容太长了。');
    redirect(url('thread.php?tid=' . $tid));
}

$uid = (int) current_user()['uid'];

db_exec(
    'INSERT INTO posts (tid, uid, content, created_at) VALUES (?, ?, ?, ?)',
    array($tid, $uid, $content, now())
);

// 更新主题的最后回复
db_exec('UPDATE threads SET last_uid = ?, last_at = ? WHERE tid = ?', array($uid, now(), $tid));

// 跳到最后一页
$per   = (int) app_config('site', 'per_page');
$total = (int) db_val('SELECT COUNT(*) FROM posts WHERE tid = ?', array($tid), 0);
$last  = max(1, (int) ceil($total / $per));

flash_set('ok', '回复成功。');
redirect(url('thread.php?tid=' . $tid . '&page=' . $last . '#post-' . db_last_id()));
