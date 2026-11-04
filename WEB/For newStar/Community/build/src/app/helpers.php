<?php
/**
 * 通用小工具
 */

/**
 * 读取配置。app_config('upload', 'dir')
 */
function app_config($key = null, $sub = null)
{
    static $cfg = null;
    if ($cfg === null) {
        $cfg = require __DIR__ . '/config.php';
    }
    if ($key === null) {
        return $cfg;
    }
    if (!isset($cfg[$key])) {
        return null;
    }
    if ($sub === null) {
        return $cfg[$key];
    }
    return isset($cfg[$key][$sub]) ? $cfg[$key][$sub] : null;
}

/**
 * HTML 转义。所有输出到页面的用户数据都必须过这一层。
 */
function e($s)
{
    return htmlspecialchars((string) $s, ENT_QUOTES | ENT_SUBSTITUTE, 'UTF-8');
}

/** 302 跳转并结束 */
function redirect($url)
{
    header('Location: ' . $url);
    exit;
}

/**
 * 当前请求的站点根路径。装在子目录里也能用。
 */
function base_url()
{
    static $base = null;
    if ($base === null) {
        $dir = str_replace('\\', '/', dirname($_SERVER['SCRIPT_NAME']));
        // public/admin/xxx.php -> 去掉 /admin
        $dir = preg_replace('#/admin$#', '', $dir);
        $base = rtrim($dir, '/');
    }
    return $base;
}

/** 生成站内链接 */
function url($path)
{
    return base_url() . '/' . ltrim($path, '/');
}

/* ---------------- 一次性提示消息 ---------------- */

function flash_set($type, $msg)
{
    $_SESSION['flash'] = array('type' => $type, 'msg' => $msg);
}

function flash_get()
{
    if (empty($_SESSION['flash'])) {
        return null;
    }
    $f = $_SESSION['flash'];
    unset($_SESSION['flash']);
    return $f;
}

/* ---------------- 时间 ---------------- */

/** 统一用字符串存时间，SQLite / MySQL 行为一致 */
function now()
{
    return date('Y-m-d H:i:s');
}

/** 相对时间："3 小时前" */
function fmt_time($ts)
{
    if (!$ts) {
        return '';
    }
    $t = strtotime($ts);
    if ($t === false) {
        return $ts;
    }
    $d = time() - $t;
    if ($d < 60) {
        return '刚刚';
    }
    if ($d < 3600) {
        return floor($d / 60) . ' 分钟前';
    }
    if ($d < 86400) {
        return floor($d / 3600) . ' 小时前';
    }
    if ($d < 86400 * 7) {
        return floor($d / 86400) . ' 天前';
    }
    if ($d < 86400 * 30) {
        return floor($d / 86400 / 7) . ' 周前';
    }
    return date('Y-m-d', $t);
}

/* ---------------- 头像 ---------------- */

/**
 * 头像图片地址。没有设置头像时返回 null（页面回退成首字母色块）。
 */
function avatar_src($user)
{
    if (empty($user) || empty($user['photohash'])) {
        return null;
    }
    $ext = $user['phototype'] ? $user['phototype'] : 'png';
    return url('uploads/avatars/' . $user['photohash'] . '.' . $ext);
}

/** 首字母 */
function initial($name)
{
    $name = trim((string) $name);
    if ($name === '') {
        return '?';
    }
    return mb_strtoupper(mb_substr($name, 0, 1, 'UTF-8'), 'UTF-8');
}

/** 按 uid 稳定分配一个渐变色，让首字母头像不单调 */
function avatar_tone($uid)
{
    $tones = array('', 'g2', 'g3', 'g4', 'g5');
    return $tones[((int) $uid) % count($tones)];
}

/**
 * 渲染一个头像（有图用图，没图用首字母）
 *
 * @param array|null $user
 * @param string     $size   s24 | s40 | s96
 */
function avatar_html($user, $size = 's40')
{
    $src = avatar_src($user);
    if ($src) {
        return '<span class="avatar ' . $size . '" style="background:none">'
             . '<img src="' . e($src) . '" alt="" style="width:100%;height:100%;object-fit:cover">'
             . '</span>';
    }
    $uid   = $user ? (int) $user['uid'] : 0;
    $name  = $user ? $user['username'] : '?';
    return '<span class="avatar ' . $size . ' ' . avatar_tone($uid) . '">'
         . e(initial($name)) . '</span>';
}

/* ---------------- 分页 ---------------- */

/**
 * 分页条
 *
 * @param int    $page    当前页
 * @param int    $total   总条数
 * @param int    $per     每页条数
 * @param string $pattern 形如 'forum.php?fid=1&page=%d'
 */
function pager_html($page, $total, $per, $pattern)
{
    $pages = (int) ceil($total / max(1, $per));
    if ($pages <= 1) {
        return '';
    }

    $out = '<div class="pager">';

    if ($page > 1) {
        $out .= '<a href="' . e(sprintf($pattern, $page - 1)) . '">上一页</a>';
    }

    $start = max(1, $page - 2);
    $end   = min($pages, $start + 4);
    $start = max(1, $end - 4);

    if ($start > 1) {
        $out .= '<a href="' . e(sprintf($pattern, 1)) . '">1</a>';
        if ($start > 2) {
            $out .= '<span class="gap">…</span>';
        }
    }

    for ($i = $start; $i <= $end; $i++) {
        if ($i === $page) {
            $out .= '<span class="on">' . $i . '</span>';
        } else {
            $out .= '<a href="' . e(sprintf($pattern, $i)) . '">' . $i . '</a>';
        }
    }

    if ($end < $pages) {
        if ($end < $pages - 1) {
            $out .= '<span class="gap">…</span>';
        }
        $out .= '<a href="' . e(sprintf($pattern, $pages)) . '">' . $pages . '</a>';
    }

    if ($page < $pages) {
        $out .= '<a href="' . e(sprintf($pattern, $page + 1)) . '">下一页</a>';
    }

    return $out . '</div>';
}

/** 取整数 GET/POST 参数 */
function input_int($key, $default = 0)
{
    if (!isset($_REQUEST[$key])) {
        return $default;
    }
    return (int) $_REQUEST[$key];
}

/** 取字符串参数并去掉首尾空白 */
function input_str($key, $default = '')
{
    if (!isset($_REQUEST[$key]) || !is_string($_REQUEST[$key])) {
        return $default;
    }
    return trim($_REQUEST[$key]);
}

/**
 * 当前页
 */
function current_page()
{
    $p = input_int('page', 1);
    return $p < 1 ? 1 : $p;
}

/** CSRF token */
function csrf_token()
{
    if (empty($_SESSION['csrf'])) {
        $_SESSION['csrf'] = bin2hex(random_bytes(16));
    }
    return $_SESSION['csrf'];
}

function csrf_field()
{
    return '<input type="hidden" name="_token" value="' . e(csrf_token()) . '">';
}

function csrf_check()
{
    $t = isset($_POST['_token']) ? (string) $_POST['_token'] : '';
    if ($t === '' || empty($_SESSION['csrf']) || !hash_equals($_SESSION['csrf'], $t)) {
        http_response_code(400);
        exit('请求已过期，请返回重试。');
    }
}
