# 和账 · 社区互助时间银行合并服务段

南园邻里团记录志愿取送书与社区物料协作的服务分钟。在纸单上相邻两趟可以汇总，时段互相覆盖时却容易重复写入。不同团支援时，收件人和数量未核实也会误计。服务用同类别工单估计合理时长并标记超界，核签员查实际分钟和收件凭据，再出不含货币的志愿时间声明。

```sh
cp .env.example .env
docker compose up -d --build --wait
docker compose exec -T backend python -m scripts.seed_demo
curl http://127.0.0.1:18662/health
docker compose down -v --remove-orphans
```

网关 18662，FastAPI 19662，PostgreSQL 18162。Python 3.11、FastAPI、scikit-learn、PostgreSQL、Redis 与 Nginx。数据库派发 worker 作业，Redis 保存心跳。OpenAPI 在 `/openapi.json`。本机在 `backend` 安装 requirements 并设置 `DATABASE_URL`、`REDIS_URL`、`JWT_SECRET`、`PROJECT_ID`，运行 API 和 `python -m core.queue_worker`。默认 `SEED_DEMO=true`。admin、operator、viewer 口令分别为 admin-wangxu-demo、operator-wangxu-demo、viewer-wangxu-demo。管理员录历史与签发，操作员登记完成时段和收件凭据，viewer 读结果。

1. 12 月 15 日为 `MEM-LIN` 登记 `WORK-A` 09:00–09:36、`WORK-B` 09:36–10:12 两趟，各 5 件。
2. worker 按同服务类别和真实参照估算 36 分钟上下，参考组含两笔异常长时。
3. 收件人员 `MEM-SU` 对应的原凭据逐项录入，少件不结分钟。
4. 收件人补认 `WORK-A` 内 09:20–09:30 的中途暂停，净时段变成 09:00–09:20 与 09:30–09:36，净 26 分钟；再补认 09:20–09:26 只按覆盖区间扣一回，不重复扣时。同一志愿者在 09:22–09:28 做的另一趟可以入账，因为已从 `WORK-A` 扣掉这段。
5. 若某趟的净时段与同人已签趟的净时段相撞，签发被拒；已签的趟不再接受补认。补认与签发同时提交时，补认先成就按新净时段核签，净时段重叠的签发失败。
6. 由独立管理员把相邻实证段签在 `TIME-728`，净分钟合计 62 分钟（`WORK-A` 26、`WORK-B` 36）；`GET /statements/TIME-728` 逐段回显净分钟、净时段和核签采用的估时依据（支撑条数、系数、参考组摘要、留一误差九成分位阈值）。
7. 另一笔净时长 120 分钟超出留一误差九成分位判界，需要填有证据的核签理由才能出单。

模型用 Theil–Sen 同时拟合服务件数和出行距离；每类别不少于 16 条，输入要在支持范围内。整趟仍按原模型估净时，超界判据取同类样本留一预测绝对误差的最近秩九成分位（`loo_error_p90_minutes`），净分钟与模型期望差值超过它就需要核签员写理由。只从真实见证段计完整分钟，趟内暂停按覆盖区间一次扣除；暂停时段另做的趟可以入账，但同一志愿者的净时段相撞就拒签。交易按成员行锁排序，补认先落库则签发读到的即新净时段。参与者和量测都是虚构。枚举与状态见迁移 010/030 与 `domain/settlement_rules.py`。许可证见 LICENSE。
