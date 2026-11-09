- **题目名称：** XSW的保险箱

- **题目类型：** REVERSE

- **题目难度：** 入门

- **出题人：** c_lby

- **考点：**

1. F12 开发者工具基本使用:Sources 面板看脚本、`{}` 一键美化、断点/单步(动态分析入门)

1. 前端反调试:定时器里的 `debugger` 语句,识别与绕过(Never pause here / Deactivate breakpoints)——爬虫与真实前端逆向的标配技能

1. 字符串数组 + 旋转 IIFE(obfuscator.io 风格)混淆的识别与还原:直接在控制台 dump 数组

1. XOR 的对称性:动手写解码脚本,从密文表与循环 key 恢复明文

- **描述：** 神秘组织 XSW 留下一个"前端保险箱"网页,礼物就锁在箱子里——他们说钥匙藏在他们最爱的那门语言里。

- **附件：** player/safe.html(单文件,双击即开,无需联网、无任何网络请求)

- **flag：** 静态(`XSWCTF{h3ll0_j4v4scr1pt_w0rld}`,开锁密码本身即 flag)

- **提示(平台 hint,递进):**

1. F12 打开开发者工具,Sources 面板,点左下角的 `{}` 把代码美化。

1. 定时器里有个 `debugger` 每 1.5 秒捣乱一次:右键那一行选 Never pause here(或点"停用断点"按钮)。所有字符串都被收进了顶部那个 `_0x5f3e` 数组——直接在控制台输入 `_0x5f3e` 回车,全都能看到。

1. 校验是逐字符 XOR:密文 ^ key = 明文。key 和密文表都在代码里,在控制台写个循环把密文表还原出来。

- **解题路径：**

1. 双击打开 safe.html:复古 CRT 电子锁界面,输入任意密码提示 ACCESS DENIED 并抖动。打开 F12 的瞬间,`setInterval` 里的 `debugger` 语句开始每 1.5 秒把调试器断住一次——先解决它:在断点处右键选 Never pause here,或点调试器的"停用断点"按钮。(提醒型反调试:检测到断点暂停只会在屏幕上留一句「⚠ 检测到调试器」,不阻断逻辑;不处理也能解题,只是会被反复打断)
1. Sources 面板点 `{}` 美化后通读:所有字符串收进了 `_0x5f3e` 数组并被一个 IIFE 旋转打乱(仿 obfuscator.io),取值统一走 `_0x4b1d(0x1c8 + i)`;变量函数全部重命名为 `_0x` 系,数字全部转 0x 十六进制。还原最快的办法是动态:脚本顶层变量在控制台可直接访问,输入 `_0x5f3e` 回车即可看到旋转完成后的全部字符串(也可在 `_0x4b1d` 内下断点逐个观察)
1. 从 `addEventListener(_0x4b1d(...), ...)` 的调用点顺藤摸瓜找到点击处理函数,再进校验函数(美化后直接搜 `.length!==` 即可定位密文表 `_0xdd34`):`password` 逐字符 charCode 与循环 key 异或后须与密文表逐项相等。key 就在字符串数组里,值为 `JavaScriptKey`(自报家门,呼应剧情"藏在我们最爱的语言里")
1. XOR 对称,密文 ^ key = 明文。控制台一行还原(密文表与 key 都是全局变量,可直接引用):`_0xdd34.map((b, i) => String.fromCharCode(b ^ _0xa030.charCodeAt(i % _0xa030.length))).join('')`,得到 `XSWCTF{h3ll0_j4v4scr1pt_w0rld}`;粘回输入框,转盘旋转、保险箱打开确认(开锁展示的就是输入本身)

- **出题人备注：** `src/safe.dev.html` 为明文源码,`python src/build.py` 可复现构建(确定性混淆,重跑产物一致),`node src/selftest.js` 为无浏览器冒烟测试,`exp.py` 为题解。改 flag/key:改 `build.py` 顶部配置并重跑构建,然后用其打印的新密文表同步 `exp.py` 的 TABLE、更新 README 的 flag 字段;`src/selftest.js` 顶部的 FLAG 常量也要同步
