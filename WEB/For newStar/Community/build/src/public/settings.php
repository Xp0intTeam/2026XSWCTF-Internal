<?php
/**
 * 账号设置
 *
 * 三个表单：基本资料 / 头像 / 修改密码。
 */
require __DIR__ . '/../app/bootstrap.php';

require_login();

$me      = current_user();
$uid     = (int) $me['uid'];
$error   = '';
$uptype  = '';
$upnote  = '';

/* =======================================================================
   头像上传
   ======================================================================= */

if ($_SERVER['REQUEST_METHOD'] === 'POST' && input_str('action') === 'avatar') {
    csrf_check();

    $cfg = app_config('upload');

    if (!isset($_FILES['avatar']) || !is_array($_FILES['avatar'])) {
        $error = '请选择要上传的图片。';
    } elseif ($_FILES['avatar']['error'] !== UPLOAD_ERR_OK) {
        $map = array(
            UPLOAD_ERR_INI_SIZE   => '图片超过了服务器允许的大小。',
            UPLOAD_ERR_FORM_SIZE  => '图片太大了。',
            UPLOAD_ERR_PARTIAL    => '上传中断，请重试。',
            UPLOAD_ERR_NO_FILE    => '请选择要上传的图片。',
            UPLOAD_ERR_NO_TMP_DIR => '服务器临时目录不可用。',
            UPLOAD_ERR_CANT_WRITE => '服务器写入失败。',
        );
        $code  = (int) $_FILES['avatar']['error'];
        $error = isset($map[$code]) ? $map[$code] : '上传失败，请重试。';
    } elseif ((int) $_FILES['avatar']['size'] > (int) $cfg['max_bytes']) {
        $error = '图片太大了，最大 ' . round($cfg['max_bytes'] / 1024) . ' KB。';
    } else {
        $tmp  = $_FILES['avatar']['tmp_name'];
        $info = @getimagesize($tmp);
        $mime = $info && isset($info['mime']) ? $info['mime'] : '';

        if (!isset($cfg['types'][$mime])) {
            $error = '只支持 PNG / JPEG / GIF / WebP 格式的图片。';
        } else {
            $hash   = md5_file($tmp);
            $ext    = $cfg['types'][$mime];
            $record = asset_register($tmp, $hash, $ext, $uid);

            if ($record === false) {
                $error = '保存文件失败，请检查上传目录权限。';
            } else {
                asset_sync_profile($uid, $record);
                current_user(true);
                flash_set('ok', '头像上传成功。');
                redirect(url('settings.php'));
            }
        }
    }
}

/* =======================================================================
   基本资料
   ======================================================================= */

if ($_SERVER['REQUEST_METHOD'] === 'POST' && input_str('action') === 'profile') {
    csrf_check();

    $email    = input_str('email');
    $bio      = input_str('bio');
    $signature = input_str('signature');
    $location = input_str('location');
    $website  = input_str('website');

    if (!filter_var($email, FILTER_VALIDATE_EMAIL)) {
        $error = '邮箱格式不正确。';
    } elseif (db_val('SELECT uid FROM users WHERE email = ? AND uid <> ?', array($email, $uid))) {
        $error = '这个邮箱已经被其他账号使用了。';
    } elseif (mb_strlen($bio, 'UTF-8') > 200) {
        $error = '个人简介不能超过 200 个字。';
    } elseif (mb_strlen($signature, 'UTF-8') > 200) {
        $error = '个性签名不能超过 200 个字。';
    } elseif ($website !== '' && !preg_match('#^https?://#i', $website)) {
        $error = '个人网站需要以 http:// 或 https:// 开头。';
    } else {
        db_exec(
            'UPDATE users SET email = ?, bio = ?, signature = ?, location = ?, website = ? WHERE uid = ?',
            array($email, $bio, $signature, $location, $website, $uid)
        );
        current_user(true);
        flash_set('ok', '资料已保存。');
        redirect(url('settings.php'));
    }
}

/* =======================================================================
   修改密码
   ======================================================================= */

if ($_SERVER['REQUEST_METHOD'] === 'POST' && input_str('action') === 'password') {
    csrf_check();

    $old  = isset($_POST['old_password'])  && is_string($_POST['old_password'])  ? $_POST['old_password']  : '';
    $new  = isset($_POST['new_password'])  && is_string($_POST['new_password'])  ? $_POST['new_password']  : '';
    $new2 = isset($_POST['new_password2']) && is_string($_POST['new_password2']) ? $_POST['new_password2'] : '';

    if (!password_verify($old, $me['password'])) {
        $error = '当前密码不正确。';
    } elseif (strlen($new) < 8) {
        $error = '新密码至少 8 位。';
    } elseif ($new !== $new2) {
        $error = '两次输入的新密码不一致。';
    } else {
        db_exec('UPDATE users SET password = ? WHERE uid = ?',
                array(password_hash($new, PASSWORD_DEFAULT), $uid));
        current_user(true);
        flash_set('ok', '密码已修改。');
        redirect(url('settings.php'));
    }
}

$me = current_user();
page_header('账号设置', 'members');
?>

<div class="layout">
  <main class="main">

    <div class="crumb">
      <a href="<?= e(url('index.php')) ?>">首页</a><span class="sep">/</span>
      <a href="<?= e(url('profile.php?uid=' . $uid)) ?>"><?= e($me['username']) ?></a><span class="sep">/</span>
      <span>账号设置</span>
    </div>

    <?php if ($error): ?>
      <div class="notice err"><?= e($error) ?></div>
    <?php endif; ?>

    <!-- 头像 -->
    <div class="card">
      <div class="card-hd"><h2>头像</h2></div>
      <div class="card-bd">
        <div style="display:flex;gap:22px;align-items:flex-start;flex-wrap:wrap">

          <div style="text-align:center">
            <?= avatar_html($me, 's96') ?>
            <div class="muted" style="font-size:12px;margin-top:9px">当前头像</div>
          </div>

          <div style="flex:1;min-width:260px">
            <form action="<?= e(url('settings.php')) ?>" method="post" enctype="multipart/form-data">
              <?= csrf_field() ?>
              <input type="hidden" name="action" value="avatar">

              <div class="field">
                <label for="avatar">上传新头像 <span class="hint">PNG / JPEG / GIF / WebP，最大 <?= round(app_config('upload', 'max_bytes') / 1024) ?> KB</span></label>
                <input class="input" type="file" id="avatar" name="avatar" accept="image/*" required>
              </div>

              <button type="submit" class="btn">上传头像</button>
            </form>

            <?php if (!empty($me['photohash'])): ?>
              <div class="muted" style="font-size:12px;margin-top:14px;line-height:1.9">
                当前头像摘要：<code style="font-size:11.5px"><?= e($me['photohash']) ?></code><br>
                类型：<?= e($me['phototype']) ?>
              </div>
            <?php endif; ?>
          </div>

        </div>
      </div>
    </div>

    <!-- 基本资料 -->
    <div class="card">
      <div class="card-hd"><h2>基本资料</h2></div>
      <div class="card-bd">
        <form action="<?= e(url('settings.php')) ?>" method="post">
          <?= csrf_field() ?>
          <input type="hidden" name="action" value="profile">

          <div class="field">
            <label>用户名</label>
            <input class="input plain" type="text" value="<?= e($me['username']) ?>" disabled>
            <div class="muted" style="font-size:12px;margin-top:5px">用户名注册后不可修改。</div>
          </div>

          <div class="field">
            <label for="email">邮箱</label>
            <input class="input" type="email" id="email" name="email" value="<?= e($me['email']) ?>" required>
          </div>

          <div class="field">
            <label for="bio">个人简介 <span class="hint">最多 200 字</span></label>
            <input class="input" type="text" id="bio" name="bio" maxlength="200"
                   value="<?= e($me['bio']) ?>" placeholder="一句话介绍自己">
          </div>

          <div class="field">
            <label for="signature">个性签名 <span class="hint">最多 200 字，会显示在你的每个帖子下面</span></label>
            <input class="input" type="text" id="signature" name="signature" maxlength="200"
                   value="<?= e($me['signature']) ?>" placeholder="写点什么">
          </div>

          <div class="field">
            <label for="location">所在地</label>
            <input class="input" type="text" id="location" name="location" maxlength="64"
                   value="<?= e($me['location']) ?>" placeholder="例如：杭州">
          </div>

          <div class="field">
            <label for="website">个人网站</label>
            <input class="input" type="text" id="website" name="website" maxlength="128"
                   value="<?= e($me['website']) ?>" placeholder="https://">
          </div>

          <button type="submit" class="btn">保存资料</button>
        </form>
      </div>
    </div>

    <!-- 修改密码 -->
    <div class="card">
      <div class="card-hd"><h2>修改密码</h2></div>
      <div class="card-bd">
        <form action="<?= e(url('settings.php')) ?>" method="post">
          <?= csrf_field() ?>
          <input type="hidden" name="action" value="password">

          <div class="field">
            <label for="old_password">当前密码</label>
            <input class="input" type="password" id="old_password" name="old_password" required>
          </div>

          <div class="field">
            <label for="new_password">新密码 <span class="hint">至少 8 位</span></label>
            <input class="input" type="password" id="new_password" name="new_password" minlength="8" required>
          </div>

          <div class="field">
            <label for="new_password2">确认新密码</label>
            <input class="input" type="password" id="new_password2" name="new_password2" required>
          </div>

          <button type="submit" class="btn">修改密码</button>
        </form>
      </div>
    </div>

  </main>

  <aside class="side">
    <div class="card">
      <div class="me-card">
        <?= avatar_html($me, 's96') ?>
        <div class="n"><?= e($me['username']) ?></div>
        <div class="r"><?= is_admin() ? '管理员' : '普通会员' ?> · UID <?= $uid ?></div>
      </div>
    </div>

    <?php if (is_admin()): ?>
      <div class="card">
        <div class="card-hd"><h3>管理员</h3></div>
        <ul class="slist">
          <li><a href="<?= e(url('admin/index.php')) ?>"><span class="dot" style="background:#EF4444"></span>进入管理后台</a></li>
        </ul>
      </div>
    <?php endif; ?>
  </aside>
</div>

<?php page_footer(); ?>
