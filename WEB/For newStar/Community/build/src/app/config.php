<?php
/**
 * 站点配置
 *
 * 默认用 SQLite —— 零配置、单文件、整个站一个容器就能跑。
 * 想换 MySQL：设置 DB_DRIVER=mysql 以及下面的 DB_* 环境变量，再跑一次 install.php。
 */

return array(

    'db' => array(
        'driver'      => getenv('DB_DRIVER') ? getenv('DB_DRIVER') : 'sqlite',
        'sqlite_path' => getenv('DB_PATH')   ? getenv('DB_PATH')   : __DIR__ . '/data/forum.db',
        'host'        => getenv('DB_HOST')   ? getenv('DB_HOST')   : '127.0.0.1',
        'port'        => getenv('DB_PORT')   ? getenv('DB_PORT')   : '3306',
        'name'        => getenv('DB_NAME')   ? getenv('DB_NAME')   : 'forum',
        'user'        => getenv('DB_USER')   ? getenv('DB_USER')   : 'forum',
        'pass'        => getenv('DB_PASS')   ? getenv('DB_PASS')   : 'forum',
    ),

    'upload' => array(
        'dir'       => dirname(__DIR__) . '/public/uploads/avatars',
        'url'       => '/uploads/avatars',
        'max_bytes' => 512 * 1024,
        // 允许的头像类型：MIME => 扩展名
        'types'     => array(
            'image/png'  => 'png',
            'image/jpeg' => 'jpg',
            'image/gif'  => 'gif',
            'image/webp' => 'webp',
        ),
    ),

    'site' => array(
        'name'     => '星辰社区',
        'slogan'   => '一个安静的技术讨论区',
        'per_page' => 20,
    ),

);
