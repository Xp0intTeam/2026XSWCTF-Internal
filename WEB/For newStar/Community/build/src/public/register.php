<?php
/**
 * 注册
 */
require __DIR__ . '/../app/bootstrap.php';

if (is_logged_in()) {
    redirect(url('index.php'));
}

$error = '';
$username = '';
$email    = '';

if ($_SERVER['REQUEST_METHOD'] === 'POST') {
    csrf_check();

    $username  = input_str('username');
    $email     = input_str('email');
    $password  = isset($_POST['password'])  && is_string($_POST['password'])  ? $_POST['password']  : '';
    $password2 = isset($_POST['password2']) && is_string($_POST['password2']) ? $_POST['password2'] : '';

    if (empty($_POST['agree'])) {
        $error = '请先阅读并同意用户协议。';
    } else {
        $r = do_register($username, $email, $password, $password2);
        if (is_int($r)) {
            flash_set('ok', '注册成功，欢迎加入。');
            redirect(url('index.php'));
        }
        $error = $r;
    }
}

page_header('注册');
?>

<div class="authpage">
  <div class="authbox" style="max-width:440px">

    <a class="brand" href="<?= e(url('index.php')) ?>"><span class="mark">星</span><?= e(app_config('site', 'name')) ?></a>
    <p class="slogan">注册一个账号，加入讨论</p>

    <div class="card">
      <div class="card-bd">

        <?php if ($error): ?>
          <div class="notice err"><?= e($error) ?></div>
        <?php endif; ?>

        <form action="<?= e(url('register.php')) ?>" method="post">
          <?= csrf_field() ?>

          <div class="field">
            <label for="username">用户名 <span class="hint">3-16 位字母、数字或下划线</span></label>
            <input class="input" type="text" id="username" name="username" maxlength="16"
                   value="<?= e($username) ?>" placeholder="给自己起个名字" required autofocus>
          </div>

          <div class="field">
            <label for="email">邮箱 <span class="hint">用于找回密码，不会公开</span></label>
            <input class="input" type="email" id="email" name="email"
                   value="<?= e($email) ?>" placeholder="you@example.com" required>
          </div>

          <div class="field">
            <label for="password">密码 <span class="hint">至少 8 位</span></label>
            <input class="input" type="password" id="password" name="password"
                   placeholder="设置登录密码" minlength="8" required>
          </div>

          <div class="field">
            <label for="password2">确认密码</label>
            <input class="input" type="password" id="password2" name="password2"
                   placeholder="再输入一次" required>
          </div>

          <div class="field" style="margin-bottom:20px">
            <label style="display:flex;align-items:flex-start;gap:7px;font-weight:400;font-size:13.5px;color:var(--ink-3);margin:0">
              <input type="checkbox" name="agree" value="1" required style="margin-top:3px">
              <span>我已阅读并同意<a href="#" style="color:var(--primary)">用户协议</a>和<a href="#" style="color:var(--primary)">隐私政策</a></span>
            </label>
          </div>

          <button type="submit" class="btn block">注 册</button>
        </form>

      </div>
    </div>

    <p class="authfoot">已经有账号了？<a href="<?= e(url('login.php')) ?>">直接登录</a></p>

  </div>
</div>

<?php page_footer(); ?>
