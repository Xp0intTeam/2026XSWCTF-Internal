<?php
/**
 * 管理后台 · 版块管理
 */
require __DIR__ . '/../../app/bootstrap.php';

require_admin();

$icons = array(
    'chat'   => '讨论',
    'help'   => '问答',
    'share'  => '分享',
    'shield' => '管理',
);

$tones = array(
    ''  => '蓝色',
    'g' => '绿色',
    'o' => '橙色',
    'p' => '紫色',
);

/* ---------------- 操作 ---------------- */

if ($_SERVER['REQUEST_METHOD'] === 'POST') {
    csrf_check();

    $action = input_str('action');

    if ($action === 'create') {
        $name = input_str('name');
        if ($name === '') {
            flash_set('err', '版块名称不能为空。');
        } else {
            db_exec(
                'INSERT INTO boards (name, description, icon, tone, moderator, sort_order)
                 VALUES (?, ?, ?, ?, ?, ?)',
                array(
                    $name,
                    input_str('description'),
                    isset($icons[input_str('icon')]) ? input_str('icon') : 'chat',
                    input_str('tone'),
                    input_str('moderator'),
                    input_int('sort_order', 99),
                )
            );
            flash_set('ok', '版块已创建。');
        }
    } elseif ($action === 'update') {
        $fid = input_int('fid', 0);
        if (!db_val('SELECT fid FROM boards WHERE fid = ?', array($fid))) {
            flash_set('err', '版块不存在。');
        } else {
            db_exec(
                'UPDATE boards SET name = ?, description = ?, icon = ?, tone = ?, moderator = ? WHERE fid = ?',
                array(
                    input_str('name'),
                    input_str('description'),
                    isset($icons[input_str('icon')]) ? input_str('icon') : 'chat',
                    input_str('tone'),
                    input_str('moderator'),
                    $fid,
                )
            );
            flash_set('ok', '版块已更新。');
        }
    } elseif ($action === 'delete') {
        $fid = input_int('fid', 0);
        $n   = (int) db_val('SELECT COUNT(*) FROM threads WHERE fid = ?', array($fid), 0);
        if ($n > 0) {
            flash_set('err', '该版块下还有 ' . $n . ' 个主题，不能删除。');
        } else {
            db_exec('DELETE FROM boards WHERE fid = ?', array($fid));
            flash_set('ok', '版块已删除。');
        }
    } else {
        flash_set('err', '未知操作。');
    }

    redirect(url('admin/boards.php'));
}

$boards = db_all('SELECT * FROM boards ORDER BY sort_order, fid');

page_header('版块管理', '');
?>

<div class="layout">
  <main class="main">

    <?= admin_nav('boards') ?>

    <div class="card">
      <div class="card-hd"><h2>新建版块</h2></div>
      <div class="card-bd">
        <form action="<?= e(url('admin/boards.php')) ?>" method="post">
          <?= csrf_field() ?>
          <input type="hidden" name="action" value="create">

          <div style="display:flex;gap:14px;flex-wrap:wrap">
            <div class="field" style="flex:2;min-width:200px">
              <label for="name">版块名称</label>
              <input class="input" type="text" id="name" name="name" maxlength="64" required>
            </div>
            <div class="field" style="flex:1;min-width:130px">
              <label for="icon">图标</label>
              <select class="select" id="icon" name="icon">
                <?php foreach ($icons as $k => $v): ?>
                  <option value="<?= e($k) ?>"><?= e($v) ?></option>
                <?php endforeach; ?>
              </select>
            </div>
            <div class="field" style="flex:1;min-width:110px">
              <label for="tone">配色</label>
              <select class="select" id="tone" name="tone">
                <?php foreach ($tones as $k => $v): ?>
                  <option value="<?= e($k) ?>"><?= e($v) ?></option>
                <?php endforeach; ?>
              </select>
            </div>
          </div>

          <div class="field">
            <label for="description">简介</label>
            <input class="input" type="text" id="description" name="description" maxlength="255">
          </div>

          <div style="display:flex;gap:14px;flex-wrap:wrap">
            <div class="field" style="flex:2;min-width:200px">
              <label for="moderator">版主 <span class="hint">用逗号分隔</span></label>
              <input class="input" type="text" id="moderator" name="moderator" maxlength="64">
            </div>
            <div class="field" style="flex:1;min-width:110px">
              <label for="sort_order">排序</label>
              <input class="input" type="number" id="sort_order" name="sort_order" value="99">
            </div>
          </div>

          <button type="submit" class="btn">创建版块</button>
        </form>
      </div>
    </div>

    <?php foreach ($boards as $b): ?>
      <div class="card">
        <div class="card-hd">
          <h2><?= e($b['name']) ?></h2>
          <span class="more">
            <?= (int) db_val('SELECT COUNT(*) FROM threads WHERE fid = ?', array((int) $b['fid']), 0) ?> 个主题
          </span>
        </div>
        <div class="card-bd">
          <form action="<?= e(url('admin/boards.php')) ?>" method="post">
            <?= csrf_field() ?>
            <input type="hidden" name="action" value="update">
            <input type="hidden" name="fid" value="<?= (int) $b['fid'] ?>">

            <div style="display:flex;gap:14px;flex-wrap:wrap">
              <div class="field" style="flex:2;min-width:200px">
                <label>名称</label>
                <input class="input" type="text" name="name" maxlength="64" value="<?= e($b['name']) ?>" required>
              </div>
              <div class="field" style="flex:1;min-width:130px">
                <label>图标</label>
                <select class="select" name="icon">
                  <?php foreach ($icons as $k => $v): ?>
                    <option value="<?= e($k) ?>"<?= $b['icon'] === $k ? ' selected' : '' ?>><?= e($v) ?></option>
                  <?php endforeach; ?>
                </select>
              </div>
              <div class="field" style="flex:1;min-width:110px">
                <label>配色</label>
                <select class="select" name="tone">
                  <?php foreach ($tones as $k => $v): ?>
                    <option value="<?= e($k) ?>"<?= (string) $b['tone'] === (string) $k ? ' selected' : '' ?>><?= e($v) ?></option>
                  <?php endforeach; ?>
                </select>
              </div>
            </div>

            <div class="field">
              <label>简介</label>
              <input class="input" type="text" name="description" maxlength="255" value="<?= e($b['description']) ?>">
            </div>

            <div class="field">
              <label>版主</label>
              <input class="input" type="text" name="moderator" maxlength="64" value="<?= e($b['moderator']) ?>">
            </div>

            <div style="display:flex;gap:9px">
              <button type="submit" class="btn">保存</button>
              <button type="submit" class="btn ghost" name="action" value="delete"
                      onclick="return confirm('确定删除这个版块？')">删除版块</button>
            </div>
          </form>
        </div>
      </div>
    <?php endforeach; ?>

  </main>

  <aside class="side">
    <div class="card">
      <div class="card-hd"><h3>说明</h3></div>
      <div class="card-bd" style="padding-top:12px">
        <p class="muted" style="margin:0;font-size:12.5px;line-height:1.8">
          版块下有主题时不允许删除，先把主题移走或删掉。
        </p>
      </div>
    </div>
  </aside>
</div>

<?php page_footer(); ?>
