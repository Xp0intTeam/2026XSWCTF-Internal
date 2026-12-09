* **题目名称：** 我重生了，重生在删库前一分钟

* **题目类型：** MISC

* **题目难度：** 中等（Medium）

* **出题人：** 夏饭orz

* **AI Policy：** A1 受限

* **考点：**

1. SQLite WAL 历史事务视图恢复（按 WAL 帧头提交边界截断 `-wal` 旁文件还原被覆盖的修订）
2. RDP Bitmap Cache（`.bmc`）图块提取与会话筛选（提取 `D43` 恢复卡 4 段拼接 16 字节密钥，排除 `D41` 演练会话）
3. 日志时间线关联与 AES-128-GCM 解密

* **描述：**

上一世，我熬夜写完值班记录，长舒一口气点下提交。一分钟后，定时回滚脚本准时上线，带着我全部的心血原地飞升；组长拍拍我肩膀：“小伙子手速不错，重写一份吧。”这一世，我重生了！发誓要把备份刻进 DNA 里——坏消息是，我重生到了备份脚本还没写完的那一分钟，`22:18` 的回滚车轮已经轰隆隆碾过来了；好消息是，运维现场总不会把一切都擦得那么干净：有些东西明面上被覆写了，背地里还记着账；有些画面虽然关了窗口，机器却比你更念旧。趁组长还没来巡检，赶紧从现场打包回来的 `ops-47.zip` 里，把 `22:17` 那份来不及告别的值班记录打捞回来，再找找当年那台远程桌面上留下的“保命碎片”吧（日志时间均为北京时间）。

* **flag：** 静态 FLAG，见 `build/platform-flag.txt`（`flag{bfb89a36c0442160339c27cd2ae31a11}`）

* **Writeup：** 见下方。

---

## 附件与重建

下发材料为 `player/题面.md` 与附件 `player/ops-47.zip`。如需更换静态 Flag，修改 `build/platform-flag.txt` 后重新生成并验证：

```powershell
python -m pip install -r .\build\requirements.txt
python .\build\generate.py
python .\build\verify.py .\player\ops-47.zip --flag-file .\build\platform-flag.txt
```

## Writeup

### 1. 日志定位目标提交与会话

查看 `ops.log` 与 `handover.txt`：`22:17:09` 对应正式交班记录 `OPS-47 / R17 / RDP-D43`；`22:18:02` 提交的 `R18` 将该行覆盖；`RDP-D41` 为演练会话，`R16` 为预检修订。分析前先保留原始 `desk.db` 与 `desk.db-wal` 副本。

### 2. SQLite WAL 截断恢复 `R17` 视图

SQLite WAL 包含 32 字节文件头，其后每帧为「24 字节帧头 + 1 页数据」（页大小见文件头，本题为 4096 字节），帧头偏移 4 处的数据库页数非零即表示一次事务提交的末帧。按每次提交的末帧截断 WAL 旁文件并与原始 `desk.db` 配合打开，可依次得到 `R00`、`R16`、`R17`、`R18` 四个完整视图，取出第二次 WAL 提交（`R17`）的 `sealed_record` 字段（参考实现见 `build/verify.py`）。

### 3. 提取 `.bmc` 恢复卡拼接密钥

使用 [ANSSI bmc-tools](https://github.com/ANSSI-FR/bmc-tools) 或按 20 字节帧头 + 64×64 BGRX 原始位图解析 `Cache/bcache24.bmc` 与 `Cache/bcache25.bmc`：

```bash
mkdir tiles
python bmc-tools.py -s Cache -d tiles
```

筛选 `D43` 会话的 `1/4`、`2/4`、`3/4`、`4/4` 四张卡片（排除 `D41` 演练卡与背景图块），每张按先上行 4 位、再下行 4 位的顺序拼接为 32 位十六进制串，解码得 16 字节 AES 密钥。

### 4. AES-128-GCM 解密获取 Flag

按 `handover.txt` 格式将 `R17` 的 `sealed_record` 按 `.` 拆分为 `nonce_hex`（12 字节）、`ciphertext_hex`、`tag_hex`（16 字节），使用上述 16 字节密钥以 AES-128-GCM（无 AAD）解密即得 Flag。
