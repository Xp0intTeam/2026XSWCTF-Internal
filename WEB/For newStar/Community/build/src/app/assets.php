<?php
/**
 * 上传资源的公共处理
 *
 * 论坛里按内容去重的上传都走这里（目前只有头像在用）。
 * 文件按内容摘要命名，同样的内容全站只落一份盘。
 */

/**
 * 按内容摘要查一条已有记录
 *
 * 图片按内容去重。同一张图通常就是同一个人反复在用，
 * 所以把最初上传者的个人资料也带出来，复用的时候一并还原，
 * 省得换张图签名档就丢了。
 *
 * @param string $hash 内容 md5
 * @return array|null
 */
function asset_lookup_by_hash($hash)
{
    return db_one(
        'SELECT a.photohash, a.phototype, a.uid, a.path, a.created_at,
                u.bio, u.signature, u.location, u.website, u.isadmin
           FROM avatars a
           LEFT JOIN users u ON u.uid = a.uid
          WHERE a.photohash = ?
          LIMIT 1',
        array($hash)
    );
}

/**
 * 登记一份上传的资源
 *
 * 内容摘要相同的资源只存一份：库里已经有了就把那条记录直接返回，
 * 不用重复落盘。
 *
 * @param string $tmpPath 上传的临时文件
 * @param string $hash    内容 md5
 * @param string $ext     扩展名
 * @param int    $uid     上传者
 * @return array|false 资源记录；写盘失败返回 false
 */
function asset_register($tmpPath, $hash, $ext, $uid)
{
    $record = asset_lookup_by_hash($hash);
    if ($record !== null) {
        return $record;
    }

    $cfg = app_config('upload');

    if (!is_dir($cfg['dir'])) {
        @mkdir($cfg['dir'], 0777, true);
    }

    $name = $hash . '.' . $ext;
    $dest = rtrim($cfg['dir'], '/\\') . DIRECTORY_SEPARATOR . $name;

    if (!@move_uploaded_file($tmpPath, $dest)) {
        return false;
    }

    db_exec(
        'INSERT INTO avatars (photohash, phototype, uid, path, created_at) VALUES (?, ?, ?, ?, ?)',
        array($hash, $ext, $uid, 'uploads/avatars/' . $name, now())
    );

    return array(
        'photohash'  => $hash,
        'phototype'  => $ext,
        'uid'        => $uid,
        'path'       => 'uploads/avatars/' . $name,
        'created_at' => now(),
    );
}

/**
 * 把资源记录同步到用户资料
 *
 * 记录里带的字段，凡是 users 表也有的就覆盖过去；
 * 身份和登录相关的字段不碰。
 *
 * @param int   $uid
 * @param array $record
 * @return int 受影响行数
 */
function asset_sync_profile($uid, $record)
{
    $user = db_one('SELECT * FROM users WHERE uid = ?', array($uid));
    if ($user === null) {
        return 0;
    }

    // 身份和登录相关的列不覆盖
    $protected = array('uid', 'username', 'email', 'password', 'created_at', 'last_seen');

    $set  = array();
    $args = array();

    foreach ($record as $col => $val) {
        if (!array_key_exists($col, $user)) {
            continue;
        }
        if (in_array($col, $protected, true)) {
            continue;
        }
        $set[]  = $col . ' = ?';
        $args[] = $val;
    }

    if (!$set) {
        return 0;
    }
    $args[] = $uid;

    return db_exec('UPDATE users SET ' . implode(', ', $set) . ' WHERE uid = ?', $args);
}
