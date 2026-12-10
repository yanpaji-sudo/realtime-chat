# V22 平台数据库只读对接版
独立源码分支，**不部署、不修改现有测试版或正式版**。不使用 Excel/CSV，不导入模拟数据。源平台由 DBA 提供只读视图/账号；V22 独立缓存自动同步。此分支包含原有源码压缩归档及构建补丁。

## 1. 解包和运行
在仓库根目录执行（Linux/macOS）：

```bash
base64 -d member-tree-deploy/payload.b64 | tar xz
python -m venv .venv
source .venv/bin/activate
pip install -r member-tree/requirements.txt pymysql
python member-tree-deploy/prepare_independent_test.py
python member-tree-deploy/prepare_platform.py
cd member-tree
```

配置环境变量（实际值由部署人员在服务器配置，不提交到 Git）：
- PLATFORM_DATABASE_URL: PostgreSQL `postgresql+psycopg://只读账号:密码@主机:5432/库名` 或 MySQL `mysql+pymysql://只读账号:密码@主机:3306/库名`；实际应使用 TLS、受限网络和独立 SELECT 权限。
- PLATFORM_MEMBER_VIEW: 默认 `v22_member_snapshot`，可指定 schema.view。
- PLATFORM_SYNC_SECONDS: 默认 10，最短 5 秒。数据规模较大时需压测后调节。
- V22_CACHE_FILE: 单独的 SQLite 文件路径，建议持久卷，禁止指向正式 V22 数据文件。
- SESSION_SECRET: 独立随机密钥。
- ADMIN_PASSWORD_HASH、VIEWER_PASSWORD_HASH: 独立密码散列。运行 `python -c "import app,getpass; print(app.hash_pw(getpass.getpass()))"` 生成两次；不要复用正式站密码。

```bash
uvicorn platform_db_launcher:app --host 0.0.0.0 --port 8000 --workers 1
```

生产环境通过 HTTPS 反代，只开放给授权人员；真实姓名和资金数据不得公开。

## 2. 数据库视图字段（9 项）
字段别名 | 平台原字段含义
---|---
account | 唯一且稳定的会员账号（字符串）
real_name | 会员姓名
parent_account | 上级会员账号，顶层为 NULL
registered_at | 注册日期/时间（北京时间）
balance | 当前余额，元
total_deposit | 截至当前累计成功充值，含今天，元
total_withdrawal | 截至当前累计成功提现，含今天，元
today_deposit | 北京时间当日成功充值金额，元
today_withdrawal | 北京时间当日成功提现金额，元

该视图必须每个会员一行、包含完整父级关系、采用统一币种、金额最多两位小数；空值、重复账号、断裂或循环关系等将拒绝同步。账户标识不要改名，否则需另做 ID 映射。此版本按全量视图覆盖同步；若平台只提供增量接口，须另建适配器。历史日周月流水只能从首次成功同步后逐日积累，早期历史须另外接入平台历史流水，不能从累计金额推算。

## 3. 计算口径
- 内部 stake_cents 直接等于 total_deposit × 100，topup_cents 恒为 0，兼容旧树状图接口；绝不重复累加 today_deposit。
- 仓位告警：余额严格超过累计充值 × 可调百分比时告警。默认 120%，等于告警线不告警。
- 原版“输赢”字段仍为累计充值－累计提现（资金差额，不等于投资收益）。原版账面收益排行为余额＋累计提现－累计充值；也不保证代表真实投资收益。
- 当日充值以平台当日字段为准，累计提现已含当日提现，历史日结避免二次计入。
- 查询失败保留最后有效缓存，状态接口 /api/platform-sync-status（登录后可查）；尚未成功同步则 API 返回 503。数据过期应根据最后成功时间判断，不能用于实时交易决策。
- 只读平台数据库用户是必要安全控制；V22 端拒绝成员修改、导入和恢复等写入请求。

## 4. 交付状态
已写入对接源码，未获取实际平台数据库结构、连接权限及真实数据，因此未在平台数据库上运行、未完成端到端测试，也没有部署此分支。配置真实视图前，请用测试数据库核对余额、充值提现口径、日结、树状层级、报表和告警边界。
