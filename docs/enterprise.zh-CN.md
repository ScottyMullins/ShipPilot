# 为一家客户部署独立站点

[English](enterprise.md) · [正式业务](business.zh-CN.md) · [三端构建](client-release.md) · [原件存储](original-storage.zh-CN.md)

2.5.0 候选版本适用于一家企业、一个店铺和一个仓库。每套站点使用独立主机或隔离的虚拟机，分别保存账号、订单、原件、签名身份、快照和核验记录。安装时绑定域名、企业、店铺、仓库、地区、主管账号和随机站点编号。原有站点沿用旧登录方式，演练目录不能直接改作客户站。

Windows 和网页可以进入正式工作台。企业版手机应用会打开系统浏览器，登录和退出都在浏览器中完成。本次不接入仓库设备和电商平台，不调用付费模型。签名能够校验经办人提交的原件和记录，无法证明画面对应某件真实包裹。

## 首次部署

准备专用服务账号、加密磁盘、获准访问的内网网段、可信 HTTPS 证书和准确的系统时间。将账号管理员与业务主管分开。站点配置和成品安装包都只在客户授权范围内分发。

在新主机上按[安装脚本](../deploy/hosting/install)准备程序，暂不执行初始化。由主机管理员进入发布目录，先配置独立站点，再初始化。下例按企业、店铺、仓库、主管账号、地区和网段排列。示例网段仅供文档使用，执行时换成实际批准的值。

```bash
bash deploy/hosting/prepare-enterprise NORTH STORE1 WEST lead01 US 192.0.2.0/24
deploy/hosting/control init
```

准备脚本只接受首次安装的默认配置，并保留本机健康检查入口。防火墙也应限制访问范围。先在本机验证服务，再通过原有反向代理启用 HTTPS。不要把密码、验证器设置密钥或迁移密钥写入命令、日志、截图或工单。

## 绑定验证器并开放业务区

在发布目录使用服务账号打开私密终端，确认已加载服务需要的 PostgreSQL 和媒体工具路径。先保存站点编号和签名公钥指纹，交由客户分别核对，再为初始管理员绑定验证器。

```bash
.venv/bin/python -B -m tools.enterprise status
.venv/bin/python -B -m tools.enterprise enroll shipadmin
```

当面核验人员身份。本人在验证器中录入终端显示的设置密钥，选择按时间生成、SHA-1、六位数、30 秒，在终端输入一次动态码确认。登录时要等下一枚新码。关闭私密终端，另行交付初始口令，首次进入后修改并妥善处理初始凭据文件。交付前另建第二个管理员，验证两人都能登录。

1. **创建主管。** 使用配置中指定的账号创建主管并绑定验证器。具备账号管理、业务管理或审批权限的人员必须绑定。其他岗位可选，绑定后每次登录也要输入动态码。
2. **确认业务人员。** 员工先修改临时密码。指定主管在“正式业务 → 访问设置”中逐人授权。用未获授权的账号实际核对查询、写入和下载均被拒绝。
3. **更换验证器。** 丢失时先停用账号。当面核实身份后，在受控条件下恢复账号并执行 `enroll 登录名 --replace`。绑定后原会话失效，正式区权限需要主管重新核对。
4. **人员离职。** 在账号管理中停用并查验安全记录。仅结束会话仍可能再次登录。指定主管的账号代码属于站点绑定信息，停用前需要先安排受控交接。

本机运维人员具有受信任的管理能力。不要共享系统账号或在录屏时配置验证器。

## 验证、备份与资料交还

从独立交接记录取得站点编号和签名公钥指纹。执行 `python -m tools.check_business 文件 --fingerprint 指纹 --sha256 文件摘要 --site-id 站点编号` 离线验证。旧包和演练包不能通过指定客户站点的核验。

维护前阻止新请求，确认没有人员在操作，停止这套站点的服务。下表命令接在 `python -B -m tools.enterprise` 后执行。使用位于数据目录以外的私密绝对路径。密钥文件与加密包分开保管，已有密钥文件不会被覆盖。

| 操作 | 验收方法 |
| --- | --- |
| `drill` | 在隔离目录实际恢复新快照，核对记录和原件。 |
| `export --site-id ID --output RECORDS --key-file KEY` | 打印的编号对应加密子目录。包内有订单、记录历史、全部已封存原件和摘要，包含已排除但留存的原件，交付前应确认范围。未完成上传、登录凭据和签名私钥不会进入资料包。 |
| `read-export --site-id ID --input RECORDS/PACKAGE_ID --key-file KEY --output NEW_FOLDER` | 核对逐行 JSON 和原件。解包结果是明文，应限制目录权限。 |
| `transfer --site-id ID --output TRANSFERS --key-file OTHER_KEY` | 整站迁移包包含账号和签名状态，只交给指定迁移人员。 |
| `retire --site-id ID --output FINAL --key-file FINAL_KEY` | 经客户批准后再次输入完整站点编号。核验最终迁移包后停用原站，原数据保留。 |

## 在新主机恢复

安装相同程序版本和 PostgreSQL 主版本，通过可信渠道同步原站配置并重新配置代理凭据，保持目标服务停止。不要初始化新站点。在受保护磁盘上准备服务账号可写的暂存目录，恢复目标子目录须尚不存在。

```bash
.venv/bin/python -B -m tools.enterprise --root /private/stage/new restore \
  --input /private/transfers/PACKAGE_ID --key-file /protected/OTHER_KEY \
  --site-id ID --fingerprint PIN --admin VERIFIED_ADMIN
```

确认原管理员仍获授权，在私密终端设置新密码。工具会核对加密包、数据库、站点和签名指纹，撤销旧会话，清除原验证器，停用其他人员，并关闭正式业务入口。首次启动前将恢复后的完整目录在同一磁盘上移到空闲的服务数据路径，禁止合并新旧目录。首次启动时会绑定新的快照位置。

重新绑定管理员，复核岗位，为回岗人员重置口令、绑定验证器和重新授权。完成恢复演练，并抽取原站证据包核对签名。切换期间保持源站隔离，避免两个副本同时写入。核验失败时保持新站离线。新站还没有写入且旧站未退役时，可恢复旧站服务。出现新写入后应先核对两边的记录。

## 构建客户专用客户端

在独立、干净的 Windows 构建目录中准备[三端构建环境](client-release.md)、离线 Gradle 缓存、Android 构建工具和同一版 iOS 验收通过的未签名模板。

```powershell
python -B -m tools.customer_clients --config PRIVATE_PROFILE --template TEMPLATE_IPA --template-sha256 DIGEST --aapt AAPT_EXE --out NEW_PRIVATE_FOLDER
```

核对三端版本、绑定网址和客户专用移动端应用编号。产物尚未签名，摘要对应签名前的文件。签名后重新计算摘要，并在批准的终端上实际试装。不要把客户专用安装包上传到公开发布页。

在准备好的 Windows 项目根目录运行 `python -B -m tools.verify_enterprise --reports artifacts/enterprise-new`，按[固定清单](../tests/baseline/v2.5.0.json)执行合成数据、独立数据库和本机 HTTPS 验收。客户现场网络、人员身份、资料保留期限和异机恢复仍需分别验收。
