<?php
/**
 * 数据库访问层
 *
 * 全局只有一份 PDO 连接。所有查询都走预处理语句。
 */

/**
 * 取 PDO 连接（单例）
 *
 * @return PDO
 */
function db()
{
    static $pdo = null;
    if ($pdo !== null) {
        return $pdo;
    }

    $cfg = app_config('db');

    if ($cfg['driver'] === 'mysql') {
        $dsn = 'mysql:host=' . $cfg['host'] . ';port=' . $cfg['port']
             . ';dbname=' . $cfg['name'] . ';charset=utf8mb4';
        $pdo = new PDO($dsn, $cfg['user'], $cfg['pass'], array(
            PDO::ATTR_ERRMODE            => PDO::ERRMODE_EXCEPTION,
            PDO::ATTR_DEFAULT_FETCH_MODE => PDO::FETCH_ASSOC,
            PDO::ATTR_EMULATE_PREPARES   => false,
        ));
    } else {
        $dir = dirname($cfg['sqlite_path']);
        if (!is_dir($dir)) {
            mkdir($dir, 0777, true);
        }
        $pdo = new PDO('sqlite:' . $cfg['sqlite_path'], null, null, array(
            PDO::ATTR_ERRMODE            => PDO::ERRMODE_EXCEPTION,
            PDO::ATTR_DEFAULT_FETCH_MODE => PDO::FETCH_ASSOC,
        ));
        // 让 LEFT JOIN / 外键行为更接近 MySQL，并发写也不容易锁死
        $pdo->exec('PRAGMA foreign_keys = ON');
        $pdo->exec('PRAGMA journal_mode = WAL');
        $pdo->exec('PRAGMA busy_timeout = 5000');
    }

    return $pdo;
}

/** 当前驱动名 */
function db_driver()
{
    return app_config('db', 'driver');
}

/**
 * 查询多行
 * @return array
 */
function db_all($sql, $args = array())
{
    $st = db()->prepare($sql);
    $st->execute($args);
    return $st->fetchAll();
}

/**
 * 查询单行，没有则返回 null
 * @return array|null
 */
function db_one($sql, $args = array())
{
    $st = db()->prepare($sql);
    $st->execute($args);
    $row = $st->fetch();
    return $row === false ? null : $row;
}

/**
 * 查询单个值，没有则返回 $default
 */
function db_val($sql, $args = array(), $default = null)
{
    $st = db()->prepare($sql);
    $st->execute($args);
    $v = $st->fetchColumn();
    return $v === false ? $default : $v;
}

/**
 * 执行写操作，返回受影响行数
 */
function db_exec($sql, $args = array())
{
    $st = db()->prepare($sql);
    $st->execute($args);
    return $st->rowCount();
}

/** 最近一次 INSERT 的自增 ID */
function db_last_id()
{
    return (int) db()->lastInsertId();
}
