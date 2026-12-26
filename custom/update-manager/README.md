# Sub2API 官方更新审阅器（第一阶段）

本工具独立于官方源码与插件运行时，仅检查固定的官方公开 GitHub 源：Wei-Shaw/sub2api。默认基线由同目录的 upstream.lock.json 记录为 v0.2.32 / `998890b2d8841464191cea06a297b27d39adb2f6`。不安装任何组件，不需要令牌，不执行下载的代码，不修改官方文件，不自动部署。

- `python3 update_manager.py`：检查官方最新稳定发布，生成 JSON 变更审阅清单，包含 update_available、update_message 和官方比较链接，供未来的提醒或 UI 使用。
- `python3 update_manager.py --select plugin-contract --select plugin-host`：仅选中指定模块的候选文件，仍然只生成审阅方案。
- `python3 update_manager.py --local-repo /path/to/official/clone`：使用已存在且 HEAD 等于锁定基线、并已包含两个提交的官方 Git 克隆完整比对；本工具不负责获取或切换 Git 版本。GitHub compare 文件返回最多 300 项，达到上限标记为不完整。
- `python3 update_manager.py --fixture-dir fixtures --select plugin-contract`：离线读取三个 JSON 合成测试样例（不是实际 v0.2.33 发布），不联网。
- `python3 -m unittest discover -v`：离线单元测试。

## 审阅而不是盲目选择性升级

模块分组根据文件路径推断，改名同时归入原路径和新路径所属模块。分组不是依赖图，也不是官方承诺的可独立安装模块。官方核心升级需要人工批准、完整版本兼容审阅、备份及数据库迁移与回滚演练；插件合同或宿主变更要在 staging 进行插件签名、安装、停用、恢复和兼容性测试。DIY 模块和自身插件包仍与上游子模块分开，不因本工具而被覆盖。

实际批准并完成新版本升级后，应在单独的审阅提交中更新 upstream.lock.json 中的 tag 与 commit，避免误用或标签漂移；在线检查首先校验官方锁定标签是否仍指向记录的提交。

工具不提供第三方访问凭据、改写供应商网络流量、绕开限额或认证的功能。下一阶段如需 UI 可将 JSON 作为独立管理界面数据源；批准、构建、验收及实际升级应另行设计。
