<?php
/**
 * 站点公告模板 · 横幅
 *
 * 可用变量：$notice（公告正文，后台「站点外观」里填）
 */
?>
<div class="notice" style="background:linear-gradient(90deg,#EFF6FF,#F5F3FF);border-color:#DBEAFE">
  <strong style="color:#1E40AF">公告</strong>
  <span style="color:#D1D5DB;margin:0 8px">|</span>
  <?= e($notice) ?>
</div>
