<?php
/**
 * 登录态与权限
 */

/**
 * 当前登录用户。
 *
 * 每次都从数据库重新读一遍 —— 用户资料随时可能被改动，
 * 缓存进 session 会出现"改了资料但页面还是旧的"这种问题。
 *
 * @param bool $reload 强制重新查询
 * @return array|null
 */
function current_user($reload = false)
{
    static $user   = null;
    static $loaded = false;

    if ($loaded && !$reload) {
        return $user;
    }
    $loaded = true;

    $uid = isset($_SESSION['uid']) ? (int) $_SESSION['uid'] : 0;
    if ($uid <= 0) {
        $user = null;
        return $user;
    }

    $user = db_one('SELECT * FROM users WHERE uid = ?', array($uid));
    if ($user === null) {
        // 账号被删了，顺手清掉会话
        unset($_SESSION['uid']);
    }
    return $user;
}

/** 是否已登录 */
function is_logged_in()
{
    return current_user() !== null;
}

/** 是否管理员 */
function is_admin()
{
    $u = current_user();
    return $u !== null && (int) $u['isadmin'] === 1;
}

/** 要求登录，否则跳登录页 */
function require_login()
{
    if (!is_logged_in()) {
        flash_set('err', '请先登录。');
        redirect(url('login.php?redirect=' . urlencode($_SERVER['REQUEST_URI'])));
    }
}

/** 要求管理员，否则 403 */
function require_admin()
{
    require_login();
    if (!is_admin()) {
        http_response_code(403);
        page_header('无权访问');
        echo '<div class="card"><div class="empty">'
           . '<div class="big">403</div>'
           . '这个页面只有管理员可以访问。'
           . '</div></div>';
        page_footer();
        exit;
    }
}

/**
 * 校验账号密码，成功则写入会话
 *
 * @return array|string 成功返回用户数组，失败返回错误信息
 */
function do_login($username, $password)
{
    $user = db_one('SELECT * FROM users WHERE username = ?', array($username));
    if ($user === null) {
        return '用户名或密码错误。';
    }
    if (!password_verify($password, $user['password'])) {
        return '用户名或密码错误。';
    }

    // 换一次会话 ID，防固定会话
    session_regenerate_id(true);
    $_SESSION['uid'] = (int) $user['uid'];

    db_exec('UPDATE users SET last_seen = ? WHERE uid = ?', array(now(), (int) $user['uid']));
    current_user(true);

    return $user;
}

/** 退出登录 */
function do_logout()
{
    $_SESSION = array();
    if (ini_get('session.use_cookies')) {
        $p = session_get_cookie_params();
        setcookie(session_name(), '', time() - 42000, $p['path'], $p['domain'], $p['secure'], $p['httponly']);
    }
    session_destroy();
}

/**
 * 注册新用户
 *
 * @return int|string 成功返回 uid，失败返回错误信息
 */
function do_register($username, $email, $password, $password2)
{
    if (!preg_match('/^[A-Za-z0-9_]{3,16}$/', $username)) {
        return '用户名只能是 3-16 位的字母、数字或下划线。';
    }
    if (!filter_var($email, FILTER_VALIDATE_EMAIL)) {
        return '邮箱格式不正确。';
    }
    if (strlen($password) < 8) {
        return '密码至少 8 位。';
    }
    if ($password !== $password2) {
        return '两次输入的密码不一致。';
    }
    if (db_val('SELECT uid FROM users WHERE username = ?', array($username))) {
        return '这个用户名已经被注册了。';
    }
    if (db_val('SELECT uid FROM users WHERE email = ?', array($email))) {
        return '这个邮箱已经被注册了。';
    }

    db_exec(
        'INSERT INTO users (username, email, password, bio, signature, isadmin, created_at, last_seen)
         VALUES (?, ?, ?, ?, ?, 0, ?, ?)',
        array($username, $email, password_hash($password, PASSWORD_DEFAULT), '', '', now(), now())
    );

    $uid = db_last_id();
    session_regenerate_id(true);
    $_SESSION['uid'] = $uid;

    return $uid;
}
