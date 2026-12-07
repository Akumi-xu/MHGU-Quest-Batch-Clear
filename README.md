# 任务柜台批量完成 / MHGU Quest Batch Clear

[下载 / Download](https://github.com/Akumi-xu/MHGU-Quest-Batch-Clear/releases/download/v1.0.0-Recomp/Quest-Batch-Clear_v1.0.0-Recomp.zip) · [发布页 / Release](https://github.com/Akumi-xu/MHGU-Quest-Batch-Clear/releases/tag/v1.0.0-Recomp)

## 中文

在 GU 原生任务列表按 Y 勾选或取消，可跨页多选。按 A 打开原生确认框，确认后登记通关，把可直接入箱的主目标报酬送入道具箱。金钱、龙历院点和猎人点数保持原值。结算后用游戏菜单保存。

解压到 Recomp 的 `mods/MHGU_Quest_Batch_Clear/`，让 `romfs/` 位于该目录下，然后重启。升级时覆盖旧版插件。卸载时移除该 MOD 目录并重启，已保存的记录和道具仍会保留。插件独立运行。若未生效，在 Recomp 的 `log.txt` 中查看 `[quest-batch]`。

Windows Recomp 0.21.7、Forge 2.0.0、60 fps 单人村柜台已验证跨页选择、撤销、原生接取和保存读回。联机、手机版、特殊许可、活动任务及满箱未实测。

## English

Press Y on the native quest list to select or deselect quests across pages. Press A to open the game's confirmation dialog. Confirm to mark the selected quests cleared and send eligible main-objective item rewards to the item box. Zenny, Wycademy points and Hunter Rank points stay unchanged. Use the in-game menu to save.

Extract into Recomp's `mods/MHGU_Quest_Batch_Clear/` so it contains `romfs/`, then restart. To update, overwrite the previous plugin. To uninstall, remove the mod directory and restart. Saved clears and items persist. The plugin is standalone. If it does not load, look for `[quest-batch]` in Recomp's `log.txt`.

Verified on Windows Recomp 0.21.7 with Forge 2.0.0 at 60 fps in the solo Village counter, including cross-page selection, cancellation, normal acceptance and save reload. Multiplayer, mobile, Special Permit quests, event quests and full inventory were not playtested.

## 构建 / Build

使用 Python 3.13 和 ARM GNU Toolchain 15.2.1。把 `arm-none-eabi-gcc` 加入 PATH，或用 `ARM_CC` 指向编译器，然后运行 `python build.py`。
Use Python 3.13 and ARM GNU Toolchain 15.2.1. Put `arm-none-eabi-gcc` on PATH or set `ARM_CC` to its path and run `python build.py`.

输出 / Output: `build/romfs/nativeNX/plugins/quest_batch_clear.nro`. [开发与实测记录 / Implementation and verification](开发与实测.md)

作者 / Author: Akumi-xu. 基于 Recomp 和 Forge，复用 GU Native MOD Menu 的 NRO 构建工具。使用 OpenAI Codex 辅助实现和测试。 Built for Recomp and Forge with the GU Native MOD Menu NRO build tools. Implementation and testing assisted by OpenAI Codex.
