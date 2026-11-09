<?php
/**
 * 头像图片生成
 *
 * 用 GD 现场画：渐变底 + 中央字母，先画 16x16 再放大 4 倍，
 * 得到干净的像素风方块。这样仓库里不用存任何二进制素材。
 */

/**
 * 生成一个字母头像，返回 PNG 二进制内容
 *
 * @param string $letter 单个字符
 * @param array  $from   起始 RGB array(r,g,b)
 * @param array  $to     结束 RGB array(r,g,b)
 * @param int    $size   输出边长
 * @return string PNG bytes
 */
function make_letter_avatar($letter, $from, $to, $size = 64)
{
    $small = 16;

    $im = imagecreatetruecolor($small, $small);

    // 竖向渐变
    for ($y = 0; $y < $small; $y++) {
        $t = $y / ($small - 1);
        $r = (int) round($from[0] + ($to[0] - $from[0]) * $t);
        $g = (int) round($from[1] + ($to[1] - $from[1]) * $t);
        $b = (int) round($from[2] + ($to[2] - $from[2]) * $t);
        $c = imagecolorallocate($im, $r, $g, $b);
        imageline($im, 0, $y, $small - 1, $y, $c);
    }

    // 字母（内置位图字体 5 号，9x15）
    $white = imagecolorallocate($im, 255, 255, 255);
    $w     = imagefontwidth(5);
    $h     = imagefontheight(5);
    $x     = (int) (($small - $w) / 2);
    $y     = (int) (($small - $h) / 2);
    imagestring($im, 5, $x, $y, $letter, $white);

    // 最近邻放大，保持像素感
    $big = imagecreatetruecolor($size, $size);
    imagecopyresized($big, $im, 0, 0, 0, 0, $size, $size, $small, $small);

    ob_start();
    imagepng($big);
    $bytes = ob_get_clean();

    imagedestroy($im);
    imagedestroy($big);

    return $bytes;
}

/**
 * 把头像写进上传目录，文件名取自内容 md5
 *
 * @return array array('photohash' => ..., 'phototype' => 'png', 'path' => ...)
 */
function store_avatar_blob($bytes)
{
    $cfg  = app_config('upload');
    $hash = md5($bytes);

    if (!is_dir($cfg['dir'])) {
        mkdir($cfg['dir'], 0777, true);
    }

    $name = $hash . '.png';
    file_put_contents($cfg['dir'] . '/' . $name, $bytes);

    return array(
        'photohash' => $hash,
        'phototype' => 'png',
        'path'      => 'uploads/avatars/' . $name,
    );
}
