<?php
/**
 * 应用入口。每个页面第一行 require 它。
 */

declare(strict_types=1);

// 调试开关：DEBUG=1 时把警告直接打到页面上。
// 默认关闭 —— 线上环境里 PHP 警告会泄露服务器路径。
$debug = in_array(strtolower((string) getenv('DEBUG')), array('1', 'true', 'on'), true);
ini_set('display_errors', $debug ? '1' : '0');
ini_set('log_errors', '1');
error_reporting($debug ? E_ALL : (E_ALL & ~E_DEPRECATED & ~E_NOTICE & ~E_WARNING));

mb_internal_encoding('UTF-8');
date_default_timezone_set('Asia/Shanghai');

require_once __DIR__ . '/helpers.php';
require_once __DIR__ . '/db.php';
require_once __DIR__ . '/auth.php';
require_once __DIR__ . '/avatar.php';
require_once __DIR__ . '/assets.php';
require_once __DIR__ . '/settings.php';
require_once __DIR__ . '/install.php';

// 会话
if (session_status() !== PHP_SESSION_ACTIVE) {
    session_set_cookie_params(array(
        'httponly' => true,
        'samesite' => 'Lax',
    ));
    session_start();
}

// 第一次访问自动建库
if (!db_tables_exist()) {
    db_install(false);
}

/* =========================================================================
   页面骨架。放在这里是为了每个页面只写业务逻辑。
   ========================================================================= */

/**
 * 页面头部
 *
 * @param string $title    浏览器标题
 * @param string $nav      当前高亮的导航项：index / forum / members
 */
function page_header($title = '', $nav = '')
{
    $me   = current_user();
    $site = app_config('site', 'name');
    $full = $title === '' ? $site : $title . ' - ' . $site;

    ?><!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title><?= e($full) ?></title>
<link rel="stylesheet" href="<?= e(url('css/style.css')) ?>">
</head>
<body>

<header class="topbar">
  <div class="wrap">
    <a class="brand" href="<?= e(url('index.php')) ?>"><span class="mark">星</span><?= e($site) ?></a>
    <nav class="nav">
      <a href="<?= e(url('index.php')) ?>"<?= $nav === 'index' ? ' class="on"' : '' ?>>首页</a>
      <a href="<?= e(url('forum.php?fid=1')) ?>"<?= $nav === 'forum' ? ' class="on"' : '' ?>>综合讨论区</a>
      <a href="<?= e(url('forum.php?fid=2')) ?>">技术问答</a>
      <a href="<?= e(url('members.php')) ?>"<?= $nav === 'members' ? ' class="on"' : '' ?>>会员</a>
    </nav>

    <form class="topsearch" action="<?= e(url('search.php')) ?>" method="get">
      <svg width="14" height="14" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="2">
        <circle cx="7" cy="7" r="5"/><path d="M11 11l4 4" stroke-linecap="round"/>
      </svg>
      <input type="search" name="q" placeholder="搜索主题…" value="<?= e(input_str('q')) ?>">
    </form>

    <div class="topuser">
      <?php if ($me): ?>
        <?php if (is_admin()): ?>
          <a class="btn sm ghost" href="<?= e(url('admin/index.php')) ?>">管理后台</a>
        <?php endif; ?>
        <a class="uname" href="<?= e(url('profile.php?uid=' . (int) $me['uid'])) ?>"><?= e($me['username']) ?></a>
        <a href="<?= e(url('profile.php?uid=' . (int) $me['uid'])) ?>"><?= avatar_html($me, 's24') ?></a>
      <?php else: ?>
        <a class="btn sm" href="<?= e(url('login.php')) ?>">登录</a>
        <a class="btn sm ghost" href="<?= e(url('register.php')) ?>">注册</a>
      <?php endif; ?>
    </div>
  </div>
</header>

<div class="wrap">
<?php
    render_flash();
}

/** 页面尾部 */
function page_footer()
{
    ?>
</div>

<footer class="footer">
  <div class="wrap">
    <span>© 2026 <?= e(app_config('site', 'name')) ?></span>
    <a href="<?= e(url('index.php')) ?>">首页</a>
    <a href="<?= e(url('members.php')) ?>">会员列表</a>
    <a href="#">用户协议</a>
    <a href="#">隐私政策</a>
    <span class="r">GMT+8, <?= e(date('Y-m-d H:i')) ?></span>
  </div>
</footer>

<script src="<?= e(url('js/app.js')) ?>"></script>
</body>
</html>
<?php
}

/** 渲染一条提示消息 */
function render_flash()
{
    $f = flash_get();
    if (!$f) {
        return;
    }
    $cls = $f['type'] === 'ok' ? 'notice ok' : ($f['type'] === 'err' ? 'notice err' : 'notice');
    echo '<div class="' . $cls . '">' . e($f['msg']) . '</div>';
}

/**
 * 版块图标（内联 SVG，不依赖图标库）
 */
function board_icon_svg($key)
{
    switch ($key) {
        case 'help':
            return '<svg width="20" height="20" viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.7">'
                 . '<circle cx="10" cy="10" r="7"/><path d="M7.6 7.8a2.5 2.5 0 113.4 2.3c-.6.3-1 .8-1 1.4v.3" stroke-linecap="round"/>'
                 . '<circle cx="10" cy="14.3" r=".8" fill="currentColor" stroke="none"/></svg>';
        case 'share':
            return '<svg width="20" height="20" viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.7">'
                 . '<path d="M4 4h12v8H9l-5 4V4z" stroke-linejoin="round"/>'
                 . '<path d="M7 7h6M7 9.5h4" stroke-linecap="round"/></svg>';
        case 'shield':
            return '<svg width="20" height="20" viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.7">'
                 . '<path d="M10 2.5l6 2.5v5c0 3.4-2.4 6.2-6 7.5-3.6-1.3-6-4.1-6-7.5V5l6-2.5z" stroke-linejoin="round"/></svg>';
        default:
            return '<svg width="20" height="20" viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.7">'
                 . '<path d="M3 5h14v9H7l-4 3V5z" stroke-linejoin="round"/></svg>';
    }
}

/**
 * 后台导航条
 */
function admin_nav($current)
{
    $items = array(
        'index'  => array('index.php',  '站点概况'),
        'users'  => array('users.php',  '用户管理'),
        'posts'  => array('posts.php',  '帖子管理'),
        'boards' => array('boards.php', '版块管理'),
        'theme'  => array('theme.php',  '站点外观'),
    );

    $out = '<div class="card"><div class="toolbar"><div class="tabs">';
    foreach ($items as $k => $it) {
        $out .= '<a href="' . e(url('admin/' . $it[0])) . '"'
              . ($k === $current ? ' class="on"' : '') . '>' . e($it[1]) . '</a>';
    }
    $out .= '</div><span class="sp"></span>'
          . '<a class="btn sm ghost" href="' . e(url('index.php')) . '">返回前台</a>'
          . '</div></div>';

    return $out;
}

/**
 * 渲染首页公告
 *
 * 后台「站点外观」里选的模板文件名存在 settings 表里，这里按名字 include 进来。
 * 模板目录：templates/，可用变量 $notice。
 */
function render_notice()
{
    $notice = setting('notice', '');
    if (trim((string) $notice) === '') {
        return;
    }

    $tpl  = setting('template', 'classic.php');
    $path = template_path($tpl);

    if (!is_file($path)) {
        echo '<div class="notice err">模板文件不存在：' . e($path) . '</div>';
        return;
    }
    include $path;
}

/**
 * 渲染正文。把纯文本按段落输出（论坛里没有放开 HTML，避免意外引入 XSS）。
 */
function render_content($text)
{
    $text = str_replace(array("\r\n", "\r"), "\n", (string) $text);
    $out  = '';
    foreach (explode("\n\n", $text) as $para) {
        $para = trim($para);
        if ($para === '') {
            continue;
        }
        // 四个空格开头的算代码块
        if (strpos($para, '    ') === 0) {
            $out .= '<pre><code>' . e($para) . '</code></pre>';
        } else {
            $out .= '<p>' . nl2br(e($para)) . '</p>';
        }
    }
    return $out;
}
