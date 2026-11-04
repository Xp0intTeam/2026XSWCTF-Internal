<?php
/**
 * 建表 + 灌初始数据
 *
 * 命令行手动重装：php app/install.php --force
 * 首次访问时 bootstrap 会自动调用一次。
 */

require_once __DIR__ . '/helpers.php';
require_once __DIR__ . '/db.php';
require_once __DIR__ . '/avatar.php';

/** 表是否已经建好 */
function db_tables_exist()
{
    try {
        if (db_driver() === 'mysql') {
            $r = db()->query("SHOW TABLES LIKE 'users'")->fetchAll();
            return count($r) > 0;
        }
        $r = db()->query("SELECT name FROM sqlite_master WHERE type='table' AND name='users'")->fetchAll();
        return count($r) > 0;
    } catch (Exception $e) {
        return false;
    }
}

/** 建表语句执行失败时忽略（多半是索引已存在） */
function db_try($sql)
{
    try {
        db()->exec($sql);
    } catch (Exception $e) {
        // 忽略
    }
}

/** 各表的 DDL */
function db_schema()
{
    $mysql = (db_driver() === 'mysql');
    $pk    = $mysql ? 'INT NOT NULL AUTO_INCREMENT PRIMARY KEY' : 'INTEGER PRIMARY KEY AUTOINCREMENT';
    $tail  = $mysql ? ' ENGINE=InnoDB DEFAULT CHARSET=utf8mb4' : '';

    return array(
        "CREATE TABLE IF NOT EXISTS users (
            uid        $pk,
            username   VARCHAR(32)  NOT NULL UNIQUE,
            email      VARCHAR(128) NOT NULL UNIQUE,
            password   VARCHAR(255) NOT NULL,
            bio        TEXT,
            signature  TEXT,
            location   VARCHAR(64),
            website    VARCHAR(128),
            photohash  VARCHAR(32),
            phototype  VARCHAR(64),
            isadmin    INT NOT NULL DEFAULT 0,
            created_at VARCHAR(32) NOT NULL,
            last_seen  VARCHAR(32)
        )$tail",

        "CREATE TABLE IF NOT EXISTS avatars (
            aid        $pk,
            photohash  VARCHAR(32)  NOT NULL,
            phototype  VARCHAR(64)  NOT NULL,
            uid        INT NOT NULL,
            path       VARCHAR(255) NOT NULL,
            created_at VARCHAR(32) NOT NULL
        )$tail",

        "CREATE TABLE IF NOT EXISTS boards (
            fid         $pk,
            name        VARCHAR(64)  NOT NULL,
            description VARCHAR(255),
            icon        VARCHAR(16),
            tone        VARCHAR(16),
            moderator   VARCHAR(64),
            sort_order  INT NOT NULL DEFAULT 0
        )$tail",

        "CREATE TABLE IF NOT EXISTS threads (
            tid        $pk,
            fid        INT NOT NULL,
            uid        INT NOT NULL,
            title      VARCHAR(160) NOT NULL,
            content    TEXT NOT NULL,
            is_pinned  INT NOT NULL DEFAULT 0,
            is_locked  INT NOT NULL DEFAULT 0,
            is_essence INT NOT NULL DEFAULT 0,
            views      INT NOT NULL DEFAULT 0,
            created_at VARCHAR(32) NOT NULL,
            last_uid   INT,
            last_at    VARCHAR(32)
        )$tail",

        "CREATE TABLE IF NOT EXISTS posts (
            pid        $pk,
            tid        INT NOT NULL,
            uid        INT NOT NULL,
            content    TEXT NOT NULL,
            created_at VARCHAR(32) NOT NULL
        )$tail",

        "CREATE TABLE IF NOT EXISTS settings (
            skey   VARCHAR(64) NOT NULL UNIQUE,
            svalue TEXT
        )$tail",
    );
}

/** 普通索引 */
function db_indexes()
{
    return array(
        'CREATE INDEX IF NOT EXISTS idx_avatars_hash ON avatars (photohash)',
        'CREATE INDEX IF NOT EXISTS idx_threads_fid  ON threads (fid)',
        'CREATE INDEX IF NOT EXISTS idx_threads_last ON threads (last_at)',
        'CREATE INDEX IF NOT EXISTS idx_posts_tid    ON posts (tid)',
    );
}

/**
 * 安装 / 重装
 *
 * @param bool $force 先删表再重建
 * @return array 安装结果（含 admin 密码，只在 CLI 打印）
 */
function db_install($force = false)
{
    if ($force) {
        foreach (array('posts', 'threads', 'boards', 'avatars', 'users', 'settings') as $t) {
            db_try('DROP TABLE IF EXISTS ' . $t);
        }
    }

    foreach (db_schema() as $sql) {
        db()->exec($sql);
    }

    // MySQL 不支持 CREATE INDEX IF NOT EXISTS，失败就算了
    foreach (db_indexes() as $sql) {
        db_try($sql);
    }

    // 已经有数据就不重复灌
    if ((int) db_val('SELECT COUNT(*) FROM users', array(), 0) > 0 && !$force) {
        return array('fresh' => false);
    }

    $adminPass = getenv('ADMIN_PASSWORD');
    if (!$adminPass) {
        $adminPass = bin2hex(random_bytes(9));
    }

    /* ---------------- 用户 ---------------- */

    $users = array(
        array('admin',    'admin@xingchen.tech', $adminPass,      1,
              '星辰社区的站长。有事站内信。', '保持简洁。', '2023-01-18 09:00:00'),
        array('la0yu',    'la0yu@xingchen.tech', bin2hex(random_bytes(8)), 0,
              '平时写点运维脚本，偶尔折腾老系统。', '—— 慢慢来，比较快。', '2024-09-02 14:20:00'),
        array('root_kit', 'root@example.com',    bin2hex(random_bytes(8)), 0,
              '折腾编译器和内核，偶尔写点 C。', 'Keep it simple.', '2025-06-30 21:40:00'),
        array('p0lar',    'p0lar@example.com',   bin2hex(random_bytes(8)), 0,
              '前端切图仔。', '', '2025-11-02 16:12:00'),
        array('ha1l0',    'ha1l0@example.com',   bin2hex(random_bytes(8)), 0,
              '刚入行，多多指教。', '', '2026-03-11 10:05:00'),
    );

    foreach ($users as $u) {
        db_exec(
            'INSERT INTO users (username, email, password, isadmin, bio, signature, created_at, last_seen)
             VALUES (?, ?, ?, ?, ?, ?, ?, ?)',
            array($u[0], $u[1], password_hash($u[2], PASSWORD_DEFAULT), $u[3], $u[4], $u[5], $u[6], $u[6])
        );
    }

    // 用户名 -> uid，后面灌帖子要用
    $uid = array();
    foreach (db_all('SELECT uid, username FROM users') as $r) {
        $uid[$r['username']] = (int) $r['uid'];
    }

    /* ---------------- 内置头像 ---------------- */

    // 给几个老用户预置头像。头像按内容 md5 命名，同一张图只存一份。
    $builtin = array(
        array('admin',    'A', array(30, 41, 59),   array(49, 46, 129)),
        array('la0yu',    'L', array(5, 150, 105),  array(4, 120, 87)),
        array('root_kit', 'R', array(124, 58, 237), array(99, 102, 241)),
    );

    foreach ($builtin as $b) {
        $name = $b[0];
        $blob = make_letter_avatar($b[1], $b[2], $b[3]);
        $info = store_avatar_blob($blob);

        db_exec(
            'INSERT INTO avatars (photohash, phototype, uid, path, created_at) VALUES (?, ?, ?, ?, ?)',
            array($info['photohash'], $info['phototype'], $uid[$name], $info['path'], now())
        );
        db_exec(
            'UPDATE users SET photohash = ?, phototype = ? WHERE uid = ?',
            array($info['photohash'], $info['phototype'], $uid[$name])
        );
    }

    /* ---------------- 版块 ---------------- */

    $boards = array(
        array('综合讨论区', '随便聊，技术、日常、灌水都可以', 'chat',   '',         'admin, la0yu', 1),
        array('技术问答',   '提问前先搜索，问题解决后记得改标题', 'help',   'g',        'la0yu',        2),
        array('资源分享',   '工具、脚本、文档，禁止发布侵权内容', 'share',  'o',        'p0lar',        3),
        array('站务管理',   '版规、投诉、意见建议',           'shield', 'p',        'admin',        4),
    );
    foreach ($boards as $b) {
        db_exec(
            'INSERT INTO boards (name, description, icon, tone, moderator, sort_order) VALUES (?, ?, ?, ?, ?, ?)',
            $b
        );
    }

    /* ---------------- 主题与回复 ---------------- */

    $t = function ($days, $hours = 0) {
        return date('Y-m-d H:i:s', time() - $days * 86400 - $hours * 3600);
    };

    $threads = array(
        array(4, 'admin', '论坛总版规（2026 修订版）',
            "请大家自觉遵守以下几条：\n\n"
          . "1. 禁止发布广告、推广链接和与本社区无关的内容；\n"
          . "2. 禁止在昵称、个性签名中放置外部链接；\n"
          . "3. 提问请写清楚环境和复现步骤，不要只贴一句「报错了」；\n"
          . "4. 问题解决后请把标题改成「已解决」。\n\n"
          . "违规内容会被直接删除，情节严重封号处理。",
            1, 0, 0, 1, 9),
        array(1, 'la0yu', '关于最近服务变慢的几个猜测',
            "这两天晚高峰明显卡，尤其是 20:00 到 22:00 这一段，翻页要等三四秒。\n\n"
          . "我抓了下时间线，发现静态资源走的都是同一台机器。怀疑是反代那边配置有问题，proxy_cache 好像根本没生效。\n\n"
          . "另外后台的慢查询日志里堆了一堆这种：\n\n"
          . "    SELECT * FROM posts WHERE title LIKE '%关键词%' ORDER BY id DESC;\n\n"
          . "没有索引，全表扫，量大了肯定扛不住。有人遇到过类似的情况吗？",
            0, 0, 0, 0, 0),
        array(2, 'ha1l0', '求助：老系统迁移，数据库编码问题',
            "原来那套是 GBK 的库，导出来之后中文全乱了。\n\n"
          . "试过 iconv -f GBK -t UTF-8，部分字段还是花屏。有没有人踩过这个坑？",
            0, 0, 0, 0, 0),
        array(2, 'p0lar', '【已解决】附件上传总是失败',
            "换了个浏览器就好了，应该是某个插件在拦截 multipart 请求。\n\n"
          . "把方法记一下，免得后面的人再踩：先把插件全禁掉，再一个一个开回来定位。",
            0, 0, 1, 0, 16),
        array(3, 'la0yu', '分享一个自己写的日志分析小工具',
            "用 Go 写的，单文件，直接丢到服务器上就能跑。\n\n"
          . "主要功能是按状态码聚合、按 UA 归类，顺便把慢请求挑出来。\n"
          . "源码在个人主页那个仓库里，欢迎提 issue。",
            0, 0, 0, 0, 0),
        array(1, 'root_kit', '为什么现代框架都在抛弃模板引擎',
            "我的看法是：模板引擎把「视图」和「逻辑」强行分开了，但实际项目里两者本来就纠缠在一起。\n\n"
          . "与其发明一门半吊子的小语言，不如直接用宿主语言写。\n"
          . "当然服务端渲染该用还是得用，只是没必要额外套一层语法。",
            0, 0, 0, 0, 0),
    );

    foreach ($threads as $i => $th) {
        $created = $t($th[8], $i * 3);
        db_exec(
            'INSERT INTO threads (fid, uid, title, content, is_pinned, is_locked, is_essence,
                                  views, created_at, last_uid, last_at)
             VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)',
            array(
                $th[0], $uid[$th[1]], $th[2], $th[3],
                $th[4], $th[5], $th[6],
                rand(20, 900), $created, $uid[$th[1]], $created,
            )
        );
    }

    // 主题标题 -> tid
    $tid = array();
    foreach (db_all('SELECT tid, title FROM threads') as $r) {
        $tid[$r['title']] = (int) $r['tid'];
    }

    $replies = array(
        array('关于最近服务变慢的几个猜测', 'admin', 1, 2,
            "确实，这台机器配置本来就不高，之前一直没做优化。\n\n"
          . "我已经把反代的缓存开起来了，晚点再看效果。索引的事下周处理。"),
        array('关于最近服务变慢的几个猜测', 'root_kit', 1, 1,
            "顺便提一句，搜索那个 LIKE 拼接最好也改成参数化，不然以后加功能容易出事。"),
        array('关于最近服务变慢的几个猜测', 'ha1l0', 0, 0,
            "同感，我这边晚上也是卡得不行。"),
        array('论坛总版规（2026 修订版）', 'la0yu', 3, 8,
            "收到。签名档那条我这就去改。"),
        array('求助：老系统迁移，数据库编码问题', 'root_kit', 0, 0,
            "试下先 mysqldump --default-character-set=gbk，再用 --default-character-set=utf8mb4 导入。\n"
          . "中间别用文本编辑器打开，很容易二次损坏。"),
        array('【已解决】附件上传总是失败', 'ha1l0', 0, 3,
            "谢谢，果然是插件的问题。"),
        array('为什么现代框架都在抛弃模板引擎', 'la0yu', 2, 0,
            "模板引擎最大的价值其实是让设计师也能改页面，纯写代码的话确实没必要。"),
    );

    foreach ($replies as $i => $rp) {
        $created = $t($rp[3], $i);
        db_exec(
            'INSERT INTO posts (tid, uid, content, created_at) VALUES (?, ?, ?, ?)',
            array($tid[$rp[0]], $uid[$rp[1]], $rp[4], $created)
        );
        db_exec(
            'UPDATE threads SET last_uid = ?, last_at = ? WHERE tid = ?',
            array($uid[$rp[1]], $created, $tid[$rp[0]])
        );
    }

    /* ---------------- 站点设置 ---------------- */

    db_exec('INSERT INTO settings (skey, svalue) VALUES (?, ?)',
            array('template', 'classic.php'));
    db_exec('INSERT INTO settings (skey, svalue) VALUES (?, ?)',
            array('notice', '欢迎来到星辰社区。发帖前请先阅读版规，提问时请写清环境与复现步骤。'));

    return array(
        'fresh'      => true,
        'admin_pass' => $adminPass,
        'users'      => count($users),
        'threads'    => count($threads),
        'posts'      => count($replies),
    );
}

/* ---------------- 命令行入口 ---------------- */

if (PHP_SAPI === 'cli' && isset($argv[0]) && realpath($argv[0]) === realpath(__FILE__)) {
    $force = in_array('--force', $argv, true);

    echo "驱动: " . db_driver() . "\n";
    if (db_driver() !== 'mysql') {
        echo "数据库文件: " . app_config('db', 'sqlite_path') . "\n";
    }
    $r = db_install($force);

    echo $r['fresh'] ? "安装完成。\n" : "数据库已存在，未做改动（要重装加 --force）。\n";
    if (!empty($r['admin_pass'])) {
        echo "admin 账号密码: " . $r['admin_pass'] . "\n";
        echo "（只有这里会显示一次，请自行保存）\n";
    }
}
