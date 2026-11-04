<?php
/**
 * 站点公告模板 · 简洁
 *
 * 可用变量：$notice（公告正文，后台「站点外观」里填）
 */
?>
<div class="notice" style="padding:8px 14px;font-size:13.5px;background:#FAFBFC;border-color:#E5E7EB;color:#4B5563">
  <?= e($notice) ?>
</div>
