# 任务柜台批量完成 / MHGU Quest Batch Clear

**v1.1.0-Recomp** · [下载安装包 / Download ZIP](https://github.com/Akumi-xu/MHGU-Quest-Batch-Clear/releases/download/v1.1.0-Recomp/Quest-Batch-Clear_v1.1.0-Recomp.zip) · [发布说明 / Release notes](https://github.com/Akumi-xu/MHGU-Quest-Batch-Clear/releases/tag/v1.1.0-Recomp)

## 中文

在 GU 原生任务列表按 Y 勾选或取消，可跨页多选。按 A 打开原生确认框，确认后登记通关，把可直接入箱的主目标报酬送入道具箱。金钱、龙历院点和猎人点数保持原值。结算后用游戏菜单保存。

旧版 v1.0.0 会登记单个任务通关，但可能漏掉整组通关标记，影响依赖整组进度的解锁。v1.1.0 会为普通任务补齐整组登记。剧情、关键、紧急、委托、已识别的解锁前置和特殊任务会弹出原生提示，请走原版结算。村下位或村上位全清所需的最后一项也受保护，判定会计入跨页勾选。

安装前关闭游戏。升级时先移出所有旧版 MOD 目录，再解压到 Recomp 的 `mods/MHGU_Quest_Batch_Clear/`，让 `romfs/` 位于该目录下。重启后可在 `log.txt` 中查找 `[quest-batch]`。插件独立运行。卸载时移除该 MOD 目录并重启，已保存的记录和道具仍会保留。

升级不会自动改写旧档。用 [副本补救工具](repair_copy.py) 检查旧档，默认只读，指定 `--output` 后只写到新目录。它只补已全部通关的普通任务组标记。详见[补救步骤](#旧存档补救--save-recovery)。

已在 Windows Recomp 0.21.7、Forge 2.0.0、60 fps 的单人村柜台验证任务拦截、跨页最后一项保护、普通任务组保存及读档。一个有 27 个缺失标记的存档经补救后已成功读档，并逐位核对。手机版、联机和自定义任务未实测。奖章及 NPC 后续对话未逐项复测。

## English

Press Y on the native quest list to select or deselect quests across pages. Press A to open the game's confirmation dialog. Confirm to mark the selected quests cleared and send eligible main-objective item rewards to the item box. Zenny, Wycademy points and Hunter Rank points stay unchanged. Use the in-game menu to save.

v1.0.0 recorded individual clears but could miss quest-set completion flags, which some unlocks depend on. v1.1.0 records completed sets for ordinary quests. The native menu directs you to clear story, key, urgent, request, known unlock prerequisite, and special quests through normal play. It also protects the final quest needed to finish all ordinary low-rank or high-rank Village quests, including when the other quests are selected on different pages.

Close the game before installation. When upgrading, remove all older copies of the mod from `mods`, then extract into Recomp's `mods/MHGU_Quest_Batch_Clear/` so it contains `romfs/`. Restart and look for `[quest-batch]` in `log.txt` if needed. The plugin is standalone. To uninstall, remove the mod directory and restart. Saved clears and items persist.

Updating does not repair old saves automatically. The [save recovery tool](repair_copy.py) audits by default and writes only to a new folder when you pass `--output`. It restores markers only for ordinary quest sets whose members are already cleared. See [recovery steps](#旧存档补救--save-recovery).

Quest protection, cross-page protection for the final quest, and ordinary set completion were tested at the solo Village counter on Windows Recomp 0.21.7 with Forge 2.0.0 at 60 fps. A save with 27 missing markers was repaired and reloaded, and all 27 markers matched. Mobile, multiplayer, and custom quests were not playtested. Individual awards and follow-up NPC conversations were not retested.

## 旧存档补救 / Save recovery

将 `SOURCE_SAVE_FOLDER` 换成包含 `system` 和 `system_backup` 的存档目录，将 `NEW_COPY_FOLDER` 换成尚不存在的目录。第一条只检查，第二条写新副本。先备份正式档，再用副本读档确认。默认检查第一角色，其他角色用 `--slot 2` 或 `--slot 3`。

Replace `SOURCE_SAVE_FOLDER` with the directory containing `system` and `system_backup`. Use a path that does not exist for `NEW_COPY_FOLDER`. The first command audits, the second writes a new copy. Back up your live save and verify the copy in-game first. Slot 1 is the default. Use `--slot 2` or `--slot 3` for another character.

```sh
python repair_copy.py "SOURCE_SAVE_FOLDER"
python repair_copy.py "SOURCE_SAVE_FOLDER" --output "NEW_COPY_FOLDER"
```

## 构建 / Build

使用 Python 3.13 和 ARM GNU Toolchain 15.2.1。把 `arm-none-eabi-gcc` 加入 PATH，或用 `ARM_CC` 指向编译器，然后运行 `python build.py`。
Use Python 3.13 and ARM GNU Toolchain 15.2.1. Put `arm-none-eabi-gcc` on PATH or set `ARM_CC` to its path and run `python build.py`.

输出 / Output: `build/romfs/nativeNX/plugins/quest_batch_clear.nro`. 构建使用随源码提供的 `progression.inc`。如需重新生成，可用自有 GU 1.4.0 RomFS 运行 `python make_progression.py "ROMFS_FOLDER"`。 / The build uses the bundled `progression.inc`. To regenerate it, run `python make_progression.py "ROMFS_FOLDER"` with your own GU 1.4.0 RomFS. [开发与实测记录 / Implementation and verification](开发与实测.md)

作者 / Author: Akumi-xu. 基于 Recomp 和 Forge，复用 GU Native MOD Menu 的 NRO 构建工具。使用 OpenAI Codex 辅助实现和测试。 Built for Recomp and Forge with the GU Native MOD Menu NRO build tools. Implementation and testing assisted by OpenAI Codex.

存档结构和原版任务组对照参考 / Save layout and quest-set reference: [Scrimas/MHGU-Save-editor](https://github.com/Scrimas/MHGU-Save-editor/blob/5b239f8315f39e8e5ccf4eebb7ee4714da9993af/docs/05-quests.md)。
