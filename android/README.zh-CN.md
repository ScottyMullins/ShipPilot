# ShipPilot 安卓在线版 2.3.0

[English guide](README.md) · [下载和验收记录](https://github.com/ScottyMullins/ShipPilot/releases/tag/v2.3.0)

验货员在包裹示意图上圈出需要复核的位置。复核员用自己的账号打开同一笔退货，就能查看圈选、核对重量并保存备注。两人要选同一个数据来源，手机需要联网。

[下载签名 APK 和校验文件](https://github.com/ScottyMullins/ShipPilot/releases/tag/v2.3.0)

## 安装和登录

1. 在电脑上执行 `Get-FileHash .\ShipPilot-2.3.0-Android.apk -Algorithm SHA256`，将结果与同名 `.sha256` 文件中的摘要核对。两者不同就先停止安装。
2. 在 Android 8.0 或更高版本的手机上打开 APK。如系统要求授权，只给当前打开文件的应用授予安装权限，安装后可关闭。在线版可以与原来的离线演示版共存。
3. 打开 **ShipPilot**，点首页的 **中文**。选择**测试连接**可检查 HTTPS 登录服务能否访问，输入框里的账号和密码不会随检查发出。检查通过后，用现有 ShipPilot 账号登录。首次登录如需改密，按提示输入当前密码和新密码。
4. 登录后按岗位进入。退货岗可以验货，售后岗和风控岗可以复核，主管可以执行两项操作。仅有账号管理权限时看不到这两个入口。

## 两人核对同一笔退货

1. **找记录。** 演练时选“SIM · 模拟订单”，查看工位记录时选“DESK · 工作台”。输入完整的订单号或退货单号并搜索。当前范围是 DEMO / SHOP-A / WH1。手机不会自动生成订单，查不到时先核对来源并清空搜索条件。
2. **验货员圈选。** 打开退货单，在示意图上点一个格子或拖过几个格子，点“保存圈选”。重新打开记录，核对位置。示意图有 4 列、3 行，不能代替现场原片。
3. **复核员写备注。** 另一个账号进入相同来源，打开同一笔退货。核对发货和退货重量，填写最多 500 个字符，点“保存备注”，等页面出现“已保存到服务器”。清空后再保存会清除当前备注。只有具备复核权限的岗位能看见备注。
4. **核对已有建议。** 风控岗和主管可以读取已有的 AI 结果。刷新不会发起新的识别任务。手机端不上传照片，也不提交退款或最终裁决。交接手机前，返回首页退出登录。

## 出现异常时

- **列表加载失败**时点“刷新”。如果连接测试也失败，先检查网络以及手机的自动日期和时间设置。请保留证书验证。
- **重量暂不可用**表示系统无法得到唯一、完整、已核验且可用的整克数值。可能存在多条读数、非整克数值或证据处于保留状态。不要按零克处理。
- **保存时断网**，先重试原操作，再继续编辑。提示记录已变化时，先记下自己的修改，再加载最新内容，确认后重新保存。草稿在本机最多保留七天。用同一账号和岗位重新打开原工单即可查看。若提示存储失败，请留在当前页面，先保留修改内容。

公开安装包包含演练服务地址，登录后才能读取业务记录。AI 服务凭据由服务器保管。

安卓端使用联网和查看网络状态两项系统权限。[随包网络组件声明](app/src/main/assets/Cronet-NOTICES.txt)

## 从源码构建

使用 JDK 21、Android SDK 36 和仓库自带的 Gradle 8.14。在 `android` 目录运行以下命令。Windows 使用 `gradlew.bat`。示例地址要换成自己管理的 HTTPS 站点，只写源地址，无需路径。未设置地址时默认连接本机。发布构建需要另行签名，请把签名材料放在仓库外。

```sh
./gradlew -PapiOrigin=https://service.example.org :app:testReleaseUnitTest :app:lintRelease :app:assembleRelease
```

## 在隔离环境验收

1. 在[项目根目录](../README.zh-CN.md)准备 Python、PostgreSQL 和 ffprobe。运行 `python -B -m pytest -q tests/mobile_online.py tests/test_online_service.py`。移动端接口测试清单在 `tests/baseline/mobile-v1.json`。
2. 从根目录执行 `python -B -m tools.mobile_lab`。出现 READY 后，将 `.local/mobile-lab/mobile-lab.crt` 复制到 `android/qa/res/raw/qa_public.crt`，如有需要先建立 raw 目录。每次启动测试服务都要重新复制。这个临时证书只供本机调试。
3. 只连接一台专用安卓模拟器，执行 `adb reverse tcp:16443 tcp:16443`，再到 android 目录运行 `./gradlew -PapiOrigin=https://localhost:16443 :app:connectedDebugAndroidTest`。双账号测试只访问本机临时库。
4. 在仓库根目录创建空文件 `.local/mobile-lab/mobile-lab.stop`，或等待 30 分钟自动停止。确认服务退出并清理临时库后，删除停止标记，以便下次启动。

移动端记录独立保存在 PostgreSQL 的 `ship_mobile` 命名空间。写入请求带有版本和幂等键。发现其他人修改过记录时，先刷新，再核对，避免覆盖对方意见。升级或回退前应备份数据库并保留移动端记录。
