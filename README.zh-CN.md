# ShipPilot 发货留证

**拍下来，称清楚，封起来。** 包裹发出时留一次证，退回时再留一次。退货有争议，**看录像和重量说话**，不用扯皮。

[![自动测试](https://github.com/ScottyMullins/ShipPilot/actions/workflows/acceptance.yml/badge.svg)](https://github.com/ScottyMullins/ShipPilot/actions/workflows/acceptance.yml) [![许可证：MIT](https://img.shields.io/badge/license-MIT-0f7a6c)](LICENSE)

[English](README.md) · [下载 Windows 版](https://github.com/ScottyMullins/ShipPilot/releases/latest) · [开发路线](docs/ROADMAP.zh-CN.md) · [参与贡献](CONTRIBUTING.zh-CN.md) · [报告安全问题](SECURITY.md)

> [!IMPORTANT]
> **现在是软件演练版。** 订单、设备和图片都是**模拟的**，还没有接真实的摄像头、电子秤、店铺和退款。**请不要录入个人信息。**

![线路图：绿线出库，蓝线退回](docs/images/line-map.zh-CN.png)

**整个系统就是一张线路图。** 每个页面是一站，方块是停在那里等处理的包裹。**点哪一站，就进哪一步。** 橙色表示快到期。

## 一个包裹怎么走完全程

```mermaid
flowchart LR
  A[接单] --> B[装箱录像] --> C[称重] --> D[封存] --> E((客户))
  E --> F[收件] --> G[拆包复称] --> H[风控复核] --> I[第二人审批] --> J[签名证据包]
```

| 谁 | 做什么 | 留下什么 |
| --- | --- | --- |
| **发货** | 核对订单、录像、称重、封存 | **两个机位的录像和锁定的重量** |
| **退货** | 拍下拆包过程，分项称重 | **分项重量和验货结果** |
| **售后** | 关联案件，催补缺少的材料 | **一起争议对应一个案件** |
| **风控** | 对比发出和退回，给出判断 | **写明理由的处理意见** |
| **主管** | 审批、查账、交接班 | **每次审批都有第二个人** |

![会歪的天平：发出 2,500 克，退回 1,500 克](docs/images/balance.zh-CN.png)

**不用读数字，也看得出问题。** 两边差多少，天平就歪多少。

## 这些记录为什么可信

- **原件不会被覆盖。** 更正另存一条，和原记录放在一起。
- **两个人才能定。** 谁都不能批准自己提交的申请。
- **证据可以带走。** 导出的证据包带签名，**断网也能核验**。
- **AI 只帮忙看。** 它能指出哪里破损，**不能退款，也不能定责**。

## 在 Windows 上试用

1. **下载**：在[发布页](https://github.com/ScottyMullins/ShipPilot/releases/latest)下载安装包和校验文件。运行环境和数据库都在里面，不用另装。
2. **打开 `ShipPilot.exe`**，用途选**单机工作台**。程序会先检查电脑，这时还不会写入数据。
3. **启动工作台**：它会在自己的窗口里打开。用程序里显示的**初始化码**创建第一个管理员。
4. **生成模拟订单**：点**订单中心**这一站，生成后搜索 `MO-00000001`。这一单**发出 2,500 克，退回 1,500 克**。

![离线程序：启动、体检、数据与空间、备份、现场验收、交接包和版本](docs/images/program.zh-CN.png)

界面有**中文和英文**，随时能切换，正在填的内容不会丢。

> **图里是最新源码的样子。** 1.9.0 安装包还是旧界面。

## 从源码运行

需要 **64 位 Windows、Python 3.12、Node.js 24、Git 和 Chrome**。放在较短的本地路径下，哪一步报错就先停下来解决。

```powershell
git clone https://github.com/ScottyMullins/ShipPilot.git
Set-Location ShipPilot
.\prepare.cmd
npm.cmd install --prefix .local --ignore-scripts --no-audit --no-fund --no-save playwright@1.62.1
npm.cmd run build
.\start.cmd
```

**启动窗口不要关**，本机地址和初始化码都在里面。

| 遇到的情况 | 处理办法 |
| --- | --- |
| 找不到 Python 3.12 | 把 `P1_PYTHON` 设为它的 `python.exe` |
| 已经设置过 `P1_PG_BIN` | 构建前先运行 `npm.cmd ci --ignore-scripts --no-audit --no-fund` |
| 想装在 Linux 服务器上 | 看[服务器部署与运维](docs/服务器部署与运维.md) |

## 改完怎么检查

| 什么时候 | 运行什么 |
| --- | --- |
| **每次改动** | `.\verify-baseline.cmd --mode fast` |
| **发版之前** | `.\verify-baseline.cmd --mode full` |
| **只查一块** | `.\verify-orders.cmd`、`.\verify-dossier.cmd`、`.\verify-advice.cmd` 或 `.\verify-hosting.cmd` |
| **识别、样本库、语言、登录** | `.\.venv\Scripts\python.exe -B -u -m tools.verify_languages --reports artifacts/languages`（或换成 `verify_recognition`、`verify_samples`、`verify_access`） |

每个合并请求都会在 **Windows** 上跑这些检查，并在 **Linux** 上做一次全新安装。逐项结果见 [1.9.0 验收记录](docs/acceptance/1.9.0/README.md)。

## 代码在哪里

| 目录 | 内容 |
| --- | --- |
| [console](console) | 网页工作台，用 Vue 和 TypeScript 编写 |
| [public](public) | **构建好的**网页。改了 `console` 就要重新构建 |
| [pilot](pilot) | 账号、证据、审批，以及 Windows 程序 |
| [edge](edge) 和 [adapters](adapters) | 录像采集、称重和订单来源 |
| [db](db) 和 [contracts](contracts) | 数据库迁移和接口约定 |
| [deploy](deploy) | Windows 安装包和 Linux 部署 |
| [tests](tests) 和 [tools](tools) | 模拟作业、浏览器检查和发版关卡 |

## 操作手册

| 想做的事 | 看哪一篇 |
| --- | --- |
| **生成订单、核对重量** | [订单中心与模拟经营](docs/订单中心与模拟经营.md) |
| **找原片、核对证据** | [订单原片与售后证据](docs/订单原片与售后证据.md) |
| **用 AI 识别、人工复核** | [云端识别与人工复核](docs/云端识别与人工复核.md) |
| **管理样本、双人标注** | [第七阶段样本库与客户端](docs/第七阶段样本库与客户端.md) |
| **追溯早期版本** | [历史版本说明](HISTORY.md) |

旧手册保留了当时的截图和版本号，界面以现在的程序为准。

## 许可证

ShipPilot 使用 [MIT 许可证](LICENSE)。Windows 安装包里还带有 Python、PostgreSQL、ffprobe 等组件，它们**各自适用自己的许可证**，安装后可在 `licenses` 目录查看。
