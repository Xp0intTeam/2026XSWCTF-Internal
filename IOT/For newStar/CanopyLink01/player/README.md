# CanopyLink 01：温室网关维护口

一台温室网关开放了 Modbus/TCP 服务。你需要取得维护寄存器中的动态令牌并在平台提交。厂商留下了一份 OTA 更新包，里面有寄存器摘录、工厂验收记录和诊断组件。

## 起步

平台会给出 `HOST:PORT`。先用 Python 3 运行随包附带的普通读数客户端：

```bash
py -3 modbus_starter.py HOST PORT       # Windows
python3 modbus_starter.py HOST PORT     # Linux / macOS
```

再解压 `CanopyLink01-update.tar.gz`，对照正常读数研究固件文件。Windows 可用资源管理器或 7-Zip；Linux/macOS 可用 `tar -xzf CanopyLink01-update.tar.gz`。

`modbus_starter.py` 中的 `request_pdu()` 与 `read_registers()` 可复用，不必从零编写 Modbus/TCP 收发。认证失败不会锁死设备；连接断开或维护窗口过期后可重连重试。

只需这一个平台端口。无需扫描外网或爆破。
