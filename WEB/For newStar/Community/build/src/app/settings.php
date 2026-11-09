<?php
/**
 * 站点设置（键值对，存在数据库里）
 *
 * 用途：后台「站点外观」选择的模板、首页公告内容等。
 */

/** 取一项设置 */
function setting($key, $default = '')
{
    static $cache = array();

    if (array_key_exists($key, $cache)) {
        return $cache[$key];
    }

    $v = db_val('SELECT svalue FROM settings WHERE skey = ?', array($key), null);
    $cache[$key] = $v === null ? $default : $v;

    return $cache[$key];
}

/** 写一项设置 */
function setting_set($key, $value)
{
    if (db_val('SELECT skey FROM settings WHERE skey = ?', array($key))) {
        db_exec('UPDATE settings SET svalue = ? WHERE skey = ?', array($value, $key));
    } else {
        db_exec('INSERT INTO settings (skey, svalue) VALUES (?, ?)', array($key, $value));
    }
    return true;
}

/**
 * 站点模板目录
 */
function template_dir()
{
    return dirname(__DIR__) . '/templates';
}

/**
 * 模板文件路径
 *
 * 模板名只允许是 templates/ 下的文件名，这里把可能跳出目录的部分去掉。
 */
function template_path($name)
{
    $name = str_replace('../', '', $name);

    return template_dir() . '/' . $name;
}

/**
 * 可用的模板文件列表
 */
function template_list()
{
    $out = array();
    foreach (glob(template_dir() . '/*.php') as $f) {
        $out[] = basename($f);
    }
    sort($out);
    return $out;
}
