// node src/selftest.js —— 构建产物无浏览器冒烟测试(需 node >= 14)
// 用极简 DOM 桩直接执行 player/safe.html 里的混淆脚本,覆盖三条路径:
//   错误密码 → ACCESS DENIED;假钥匙 → 嘲讽;正确密码(flag)→ 开锁并展示输入本身。
'use strict';
const fs = require('fs');
const path = require('path');
const assert = require('assert');

const FLAG = 'XSWCTF{h3ll0_j4v4scr1pt_w0rld}';

const html = fs.readFileSync(path.join(__dirname, '..', 'player', 'safe.html'), 'utf8');
const m = html.match(/<script>\r?\n([\s\S]*?)\r?\n<\/script>/);
assert(m, '找不到 <script> 块');

// ---- 极简 DOM 桩(覆盖脚本用到的全部宿主 API) ----
const els = {};
function el(id) {
  if (!els[id]) {
    els[id] = {
      value: '', textContent: '', hidden: true, disabled: false,
      handlers: {},
      classList: { add() {}, remove() {} },
      addEventListener(ev, fn) { this.handlers[ev] = fn; },
    };
  }
  return els[id];
}
global.document = {
  getElementById: el,
  body: { classList: { add() {}, remove() {} } },
};
global.performance = { now: () => 0 };
global.setInterval = () => 0;   // 反调试守卫不启动(node 无 inspector,debugger 本也是 no-op)
global.setTimeout = () => 0;
global.window = global;

// ---- 执行混淆后的脚本 ----
new Function(m[1])();

const display = els['status-display'];
const input = els['safe-input'];
const click = () => els['unlock-btn'].handlers['click']();

// 1) 错误密码 → 拒绝
input.value = 'wrong-key';
click();
assert(/DENIED/.test(display.textContent), '错误密码应 DENIED');
console.log('[+] 错误密码 -> %s', display.textContent);

// 2) 假钥匙(base64 陷阱)→ 嘲讽
input.value = 'XSWCTF{th1s_1s_4_f4ke_key}';
click();
assert(/玩具钥匙/.test(display.textContent), '假钥匙应被嘲讽');
console.log('[+] 假钥匙   -> %s', display.textContent);

// 3) 正确密码 → 开锁,展示输入本身(即 flag)
input.value = FLAG;
click();
assert.strictEqual(els['flag-text'].textContent, FLAG, '开锁后应展示输入本身');
assert.strictEqual(els['success-box'].hidden, false, 'success-box 应显示');
assert.strictEqual(input.disabled, true, '输入框应锁定');
console.log('[+] 正确密码 -> %s', display.textContent);

console.log('[+] selftest OK: 三条路径全部通过');
