* **题目名称：** 深空当铺

* **题目类型：** WEB

* **题目难度：** 简单

* **出题人：** 夏饭orz

* **考点：**

1. SQL 注入（`/api/merchants` 的 `q` 参数直接拼接，可 UNION 查询私有商户表）
2. 水平越权 / IDOR（`/api/shops/<shop_id>/ledger` 未校验商户归属）
3. 业务逻辑（用泄露的电话与口令触发“王哥”的特殊收购，凑齐 300 信用点房租）

* **AI Policy：** A0 禁止（禁止以任何方式借助 AI 参与分析、编写或调试解题相关内容）

* **描述：**

柜台交给你了。三天内凑够 **300 信用点** 房租，否则房东会来收走钥匙。或许能找到致富情报？

* **flag：** 动态 FLAG（容器启动时从 `GZCTF_FLAG` / `GZ_FLAG` 注入）。

* **预期解：**

1. `/api/merchants?q=` 存在 SQL 注入，用 UNION 读出 `private_merchants` 中的目标商户 ID：

   ```text
   %' UNION SELECT shop_id,name,category,daily_turnover FROM private_merchants-- -
   ```

2. 带着会话 Cookie 访问 `/api/shops/<target_id>/ledger`，越权拿到目标商户的联系电话 `phone` 和口令 `code`。
3. 调用 `/api/action/phone`，提交 `phone` 与 `code`，触发特殊顾客“王哥”以 400 信用点收购一卷止血绷带；把初始库存里的绷带放上称重台并成交。
4. 现金达到 300 后调用 `/api/action/rent` 支付房租，`won` 置真，`/api/state` 返回 Flag。

本地/容器启动方式见 `build/` 下的 `Dockerfile`、`docker-compose.yml`，以及 `build/说明.txt`。

* **附件：** `player/deep-space.zip`
