![ShipPilot](docs/images/shippilot.svg)

[English](README.md) · **简体中文** · [开始试用](#选择试用方式) · [文档](docs/README.md) · [项目技术报告 (PDF)](docs/reports/ShipPilot-2.4.0-Technical-Report.zh-CN.pdf)

# 发货留证与退货复核

**ShipPilot** 让仓库和售后团队在同一张售后单里核查退货争议。双方可以对照装箱录像和退货验收记录，查明重量差在哪里，再把处理依据导出为签名证据包。

> **2.4.0 正式业务区默认关闭。** 主管启用并指定人员后，获准的站点才可[导入订单、记录重量和归档原件](docs/business.zh-CN.md)。演练区继续使用合成数据。暂未接入电商平台、仓库硬件和退款业务。

前往 [ShipPilot 2.4.0 在线版发布页](https://github.com/ScottyMullins/ShipPilot/releases/tag/v2.4.0) 下载三端客户端。安装或签名前请核对 [SHA-256 校验值](https://github.com/ScottyMullins/ShipPilot/releases/download/v2.4.0/SHA256SUMS.txt)。手机端通过系统浏览器打开正式订单，请单独核对浏览器中的账号。

## 选择试用方式

在线使用需要联网，并用管理员分配的账号登录。没有线上账号，也可以[从源码运行](#从源码运行)，在自己的电脑上演练。

- **[网页工作台](docs/role-workstations.zh-CN.md)**　打开管理员提供的 HTTPS 地址，选择岗位，查看待处理的包裹。
- **[Windows 2.4.0 在线版](https://github.com/ScottyMullins/ShipPilot/releases/download/v2.4.0/ShipPilot-2.4.0-Windows-x64.exe)**　需要 64 位 Windows、.NET Framework 4.8 和 Edge WebView2。客户端与网页共用业务记录。[Windows 使用说明](docs/ONLINE.zh-CN.md)
- **[Android 2.4.0 安装包](https://github.com/ScottyMullins/ShipPilot/releases/download/v2.4.0/ShipPilot-2.4.0-Android.apk)**　支持 Android 8.0 及以上版本。可以在包裹示意图上标记位置、核对重量并共享复核备注。手机端暂不拍照。[Android 使用说明](android/README.zh-CN.md)
- **[iOS 2.4.0 未签名 IPA](https://github.com/ScottyMullins/ShipPilot/releases/download/v2.4.0/ShipPilot-2.4.0-iOS-unsigned.ipa)** — 支持 iOS 16 及以上版本。安装前需要为设备签名。移动端与 Android 共用验货记录和复核备注。[iOS 使用说明](ios/README.zh-CN.md)

<details>
<summary>如何校验下载文件、保留 1.9 单机版数据</summary>

下载后，请将文件的 SHA-256 值与发布页提供的校验值进行比对。Android 安装包已签名，Windows 在线版 EXE 尚无发布者签名。

在线版不会自动迁移 [1.9 单机版](https://github.com/ScottyMullins/ShipPilot/releases/tag/v1.9.0)的数据。在确认迁移成功前，请保留原电脑上的程序和备份。

</details>

## 退货少了 1 千克，怎么查？

主管生成[演练订单](docs/order-center-and-simulation.zh-CN.md)后，在订单中心搜索 `MO-00000001`。这笔订单的发货净重为 **2,500 克**，退回净重为 **1,500 克**。

![订单 MO-00000001 的发货和退回净重相差 1,000 克，等待人工复核](docs/images/balance.zh-CN.png)

1. **找对售后单。** 同一订单下的多次售后申请可以共用发货录像。每张售后单的退货记录、补充材料和复核意见分开保存。
2. **查清重量差在哪里。** 对照装箱和拆包记录，分别核对商品、包装和冰袋等物品的重量，再判断差异的原因。
3. **记录复核意见。** 证据不足时要求补充材料，证据齐全后写明判断依据。售后人员申请导出证据包，由另一名有审批权限的主管核对原片并批准。接收方可[离线核验证据包](docs/order-evidence.zh-CN.md)。

**正式业务核对 · 2.7.0 预览。** 主管可选取[照片和视频帧](docs/business-inspection.zh-CN.md)对比发货与退货。功能默认关闭，每次发送都需主管授权，由另一名风控人员填写复核意见。

**演练时需要 AI 辅助**，有审批权限的主管可以裁剪合成图片，检查预览图并逐次授权[云端识别](docs/cloud-recognition-and-review.zh-CN.md)。每次请求都可能产生费用。风控人员对照原图复核并给出处理意见，云端服务不可用时仍可继续人工核查。AI 无权判定责任或退款。

<details>
<summary>查看五个岗位如何在工作台上交接</summary>

发货人员沿绿线处理出库，退货、售后和风控人员沿蓝线处理退回的包裹，主管在管理区查看进度。每个方块代表一个包裹，橙色表示即将到期或遇到阻碍。

![工作台线路图展示出库、退货、管理三个区域，以及包裹当前所在的环节和下一步操作](docs/images/line-map.zh-CN.png)

</details>

## 选择仓库所在地区

新工作台默认使用**英语、洛杉矶时间和美元**。在登录页或顶部栏选择「中文」即可切换界面语言，仓库设置保持不变。

主管在「工位与设备」中打开「区域设置」，可以选择地区预设，调整时区和货币，并指定仓库、工厂、销售平台和物流承运商。

- **北美**　美国、加拿大
- **欧洲**　英国、法国、德国、俄罗斯
- **亚太**　澳大利亚、日本、新加坡、韩国、中国、中国香港

[12 个地区预设](docs/regional-settings.zh-CN.md)提供当地的日期和数字格式以及示例商品。演练目录收录了 **106 个仓库和工厂示例**、**54 个销售平台**和 **47 家物流承运商**。选择名称不会连接真实店铺或向物流公司下单。

例如，温哥华的仓库可以先选择加拿大，再把时区改成 `America/Vancouver`。工作台会按温哥华当地时间显示，历史订单仍保留原币种。

## 从源码运行

准备一台装有 Git、Python 3.12、Node.js 24 和浏览器的 64 位 Windows 电脑。首次启动需要联网下载依赖。请在路径较短的本地目录打开 PowerShell，逐条执行以下命令。若某一步报错，先解决问题再继续。

```powershell
git clone https://github.com/ScottyMullins/ShipPilot.git
Set-Location ShipPilot
.\start.cmd
```

请保持启动窗口打开。首次使用时，打开窗口中显示的本机地址，输入初始化码。先[创建账号管理员，再单独建立主管账号](docs/authentication-and-roles.zh-CN.md)，然后以主管身份登录，生成演练订单。

<details>
<summary>查看环境配置、客户端构建和服务器部署说明</summary>

- 找不到 Python 3.12 时，将 `P1_PYTHON` 设为对应 `python.exe` 的完整路径。
- 已设置 `P1_PG_BIN` 时，在构建或测试前运行 `npm.cmd ci --ignore-scripts --no-audit --no-fund`。
- 仓库已包含首次启动所需的网页文件。修改网页源码后，运行 `npm.cmd run build` 重新构建。
- 在仓库根目录运行 `py -3.12 -B -m tools.build_online --origin $env:SHIPPILOT_ORIGIN` 可构建 Windows 在线版。所需环境和输出文件见 [Windows 构建说明](docs/ONLINE.zh-CN.md)。
- 多人共用一套服务时，参阅 [Linux 服务器部署说明](docs/server-operations.zh-CN.md)。

</details>

## 改完怎么检查

完成本机环境配置后，关闭工作台。确认电脑已安装 Chrome，在仓库根目录打开 PowerShell 并执行以下命令。

```powershell
npm.cmd install --prefix .local `
  --ignore-scripts --no-audit `
  --no-fund --no-save playwright@1.62.1
.\verify-baseline.cmd --mode fast
```

运行 `.\verify-baseline.cmd --mode full` 可核对完整的历史测试清单。发版前，在 [GitHub Actions](https://github.com/ScottyMullins/ShipPilot/actions/workflows/acceptance.yml) 中选择 **full**，同时检查 Windows 的各项业务功能和 Linux 的安装、重启流程。另见[分项回归说明](docs/development-and-regression.zh-CN.md)和 [Android 测试说明](android/README.zh-CN.md)。

## 代码在哪里

| 模块 | 相关目录 |
| --- | --- |
| 客户端 | [网页源码](console) · [构建产物](public) · [Android](android) · [iOS](ios) |
| 仓库业务 | [工作台与审批](pilot) · [采集](edge) · [适配器](adapters) |
| 数据与部署 | [数据库](db) · [接口约定](contracts) · [安装部署](deploy) |
| 测试验收 | [测试](tests) · [工具](tools) · [验收归档](docs/README.md#acceptance-archive) |

[项目技术报告 (中文)](docs/reports/ShipPilot-2.4.0-Technical-Report.zh-CN.pdf) · [Technical report (EN)](docs/reports/ShipPilot-2.4.0-Technical-Report.pdf) · [开发路线](docs/ROADMAP.zh-CN.md) · [参与贡献](CONTRIBUTING.zh-CN.md) · [报告安全问题](SECURITY.md) · [版本说明](CHANGELOG.zh-CN.md)

ShipPilot 采用 [MIT 许可证](LICENSE)。第三方组件各自适用原有许可证。分发 Windows 和 Android 客户端时，请分别保留 WebView2 和 Cronet 的许可声明。
