# DUAL AI V1.0 云端构建说明

本分支为全新原生 Android DUAL AI V1.0 的构建入口。旧版 V9 工程仅保留在原有分支；本构建工作流从上传的全新源码 ZIP 解压后构建，不把旧版源码当作 V1.0 代码基础。

## 需要上传的唯一文件

将 ChatGPT 提供的文件：

`DUAL_AI_V1.0_第三阶段_离线导入与模型治理加固版源码.zip`

上传到本分支仓库根目录，文件名保持完全一致，然后提交到 `dual-v1.0-rebuild` 分支。

## 自动构建

上传提交后，GitHub Actions 会自动：
1. 配置 JDK 17 和 Android SDK；
2. 安装 Android 35 / Build Tools 35；
3. 使用 Gradle 8.11.1 解压全新工程；
4. 运行 `:app:testDebugUnitTest`；
5. 运行 `:app:assembleDebug`；
6. 上传 Debug APK 和测试报告作为 Actions Artifact。

工作流：`.github/workflows/build-dual-v1.yml`

## 重要说明

- 构建产物是 Debug 测试 APK，不是正式签名发布版。
- 如果测试或构建失败，先查看 Actions 日志，不要把失败包安装到主力设备。
- 这条流水线只验证 Android 构建；真实联网、相机 OCR、不同品牌手机仍需真机验收。
- 不要把签名密钥、密码、彩票购买记录或个人备份提交到仓库。


构建流水线修复记录：SDK 许可证接受步骤已调整，避免 sdkmanager 正常提前退出时被 yes 命令的 Broken pipe 误判为失败。

重新触发 V1.0 Android 云端构建。

编译修复说明：首次 Android CI 暴露了 Kotlin 字符串模板变量边界和 TicketDao 缺少批量保存、去重查询、预算汇总及按 ID 删除方法的问题。流水线现在会在运行单元测试前应用对应修复；修复仍需通过完整 CI 复测。

模型注数按钮字符串模板修复已扩展为全局替换，继续运行完整 Android 编译与测试。

CI 流水线脚本已重建，重新执行 Android 单元测试和 Debug APK 编译。

CI 现在使用独立、可复查的 scripts/patch_android_sources.py 修复首轮编译发现的 Kotlin 字符串模板和 Room DAO 缺失方法，然后重新运行测试。

执行 V1.0 功能源码核查：追踪开奖记录展示、系统相机调用、冷热号入口和自定义选号设置的实际实现位置，再修复后重新验收。

进一步检查导航入口、开奖展示、冷热号统计算法与离线 OCR 的实际接口，准备恢复自定义选号页并改用系统相机。

核查自定义选号所需的票据数据结构、保存事务、号码球组件和 FileProvider 配置，确保修复不是只增加空白页面。


V1.0 Alpha 03 修复范围：
- 首页展示最新开奖号码；未核验数据醒目标记且不进入模型/回测/判奖。
- OCR 拍照改为调用手机系统相机，使用 FileProvider 保存完整分辨率图片。
- 恢复冷热号统计页面，展示近20/50/100期频次、遗漏和历史偏差，明确不是预测概率。
- 恢复自定义手动选号页，支持双色球/大乐透点选、固定号/弃号约束、去重、预算保护并保存到本地购买记录。
- 底部导航精简为首页/选号/数据/记录/设置；选号内含智能/自定义，数据内含冷热/概率/模型。

Alpha03 安装安全：测试包使用独立 applicationId（com.dualai.app.debug.alpha03），可与 Alpha02 并存，不会覆盖或清除旧版数据。首次 Alpha03 构建生成专用测试签名密钥并作为单独的 90 天 Actions Artifact 保存；该密钥只用于 Alpha 测试包，绝不用于正式发布。后续构建应从首次 Alpha03 的 signing-key artifact 恢复同一密钥，以支持覆盖升级。

后续 Alpha03/Alpha04 测试构建从首次 Alpha03 运行 51687074616 的 `dual-ai-v1-debug-signing-key` Artifact 恢复同一 debug keystore，确保同一测试包 applicationId 可以覆盖升级。该密钥 Artifact 保留90天，正式发布前必须另建私有发布签名密钥，不能复用测试密钥。

构建还会打印 debug keystore 与 APK 签名证书指纹，验证它们一致，防止出现无法覆盖升级的签名漂移。
