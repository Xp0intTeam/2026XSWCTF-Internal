<?php
/**
 * 登录
 */
require __DIR__ . '/../app/bootstrap.php';

if (is_logged_in()) {
    redirect(url('index.php'));
}

$error = '';
$username = '';

/** 只允许跳回站内，防开放重定向 */
function safe_redirect($to, $fallback)
{
    $to = (string) $to;
    if ($to === '' || $to[0] !== '/' || (isset($to[1]) && $to[1] === '/')) {
        return $fallback;
    }
    if (strpos($to, "\n") !== false || strpos($to, "\r") !== false) {
        return $fallback;
    }
    return $to;
}

$redirect = isset($_REQUEST['redirect']) ? (string) $_REQUEST['redirect'] : '';

if ($_SERVER['REQUEST_METHOD'] === 'POST') {
    csrf_check();

    $username = input_str('username');
    $password = isset($_POST['password']) && is_string($_POST['password']) ? $_POST['password'] : '';

    if ($username === '' || $password === '') {
        $error = '请填写用户名和密码。';
    } else {
        $r = do_login($username, $password);
        if (is_array($r)) {
            flash_set('ok', '欢迎回来，' . $r['username'] . '。');
            redirect(safe_redirect($redirect, url('index.php')));
        }
        $error = $r;
    }
}

page_header('登录');
?>

<div class="authpage">
  <div class="authbox">

    <a class="brand" href="<?= e(url('index.php')) ?>"><span class="mark">星</span><?= e(app_config('site', 'name')) ?></a>
    <p class="slogan"><?= e(app_config('site', 'slogan')) ?></p>

    <div class="card">
      <div class="card-bd">

        <?php if ($error): ?>
          <div class="notice err"><?= e($error) ?></div>
        <?php endif; ?>

        <form action="<?= e(url('login.php')) ?>" method="post">
          <?= csrf_field() ?>
          <input type="hidden" name="redirect" value="<?= e($redirect) ?>">

          <div class="field">
            <label for="username">用户名</label>
            <input class="input" type="text" id="username" name="username"
                   value="<?= e($username) ?>" placeholder="请输入用户名"
                   autocomplete="username" required autofocus>
          </div>

          <div class="field">
            <label for="password">密码</label>
            <input class="input" type="password" id="password" name="password"
                   placeholder="请输入密码" autocomplete="current-password" required>
          </div>

          <div class="field" style="display:flex;align-items:center;justify-content:space-between;margin-bottom:20px">
            <label style="display:flex;align-items:center;gap:6px;font-weight:400;font-size:13.5px;color:var(--ink-3);margin:0">
              <input type="checkbox" name="remember" value="1"> 记住我
            </label>
            <a href="#" style="font-size:13px;color:var(--primary)">忘记密码？</a>
          </div>

          <button type="submit" class="btn block">登 录</button>
        </form>

      </div>
    </div>

    <p class="authfoot">还没有账号？<a href="<?= e(url('register.php')) ?>">立即注册</a></p>

  </div>
</div>

<?php page_footer(); ?>
