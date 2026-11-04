<?php
/**
 * 退出登录
 */
require __DIR__ . '/../app/bootstrap.php';

do_logout();

session_start();
flash_set('ok', '已退出登录。');

redirect(url('index.php'));
