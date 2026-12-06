"""界面文字（中文 / English）。

用法：  from i18n import t, set_lang
        t("key", name="...")
游戏内容（特点、国家、位置名称）不在这里，运行时从玩家本机的游戏文本读取。
"""
from __future__ import annotations


LANGS = {"zh": "中文", "en": "English"}
GAME_LANG_FILE = {"zh": "zh-Hans.json", "en": "en.json"}

STRINGS: dict[str, dict[str, str]] = {
    # ---- 窗口 / 顶部 ----
    "app.title": {"zh": "President FC 存档修改器", "en": "President FC Save Editor"},
    "app.subtitle": {"zh": "修改球员、主教练、资金、设施、球场与主席经验 · 写入前自动备份",
                     "en": "Edit players, head coach, money, facilities, stadium and president XP · automatic backup before every write"},
    "app.unsaved_suffix": {"zh": "  · 未保存", "en": "  · unsaved"},
    "top.language": {"zh": "语言", "en": "Language"},
    "top.save": {"zh": "存档", "en": "Save"},
    "top.open": {"zh": "打开", "en": "Open"},
    "top.refresh": {"zh": "刷新", "en": "Refresh"},
    "top.browse": {"zh": "浏览…", "en": "Browse…"},
    "top.no_saves": {"zh": "未找到存档", "en": "No saves found"},
    "top.save_label": {"zh": "{file}   [{team} · {date}]", "en": "{file}   [{team} · {date}]"},
    "info.loaded": {"zh": "{team} · 游戏日期 {date} · 职业球员 {pros} · 青训 {youth}",
                    "en": "{team} · game date {date} · {pros} pros · {youth} academy players"},

    # ---- 筛选 ----
    "filter.mine": {"zh": "仅我的俱乐部", "en": "My club only"},
    "filter.search": {"zh": "搜索姓名或俱乐部", "en": "Search name or club"},
    "filter.apply": {"zh": "筛选", "en": "Filter"},
    "filter.count": {"zh": "共 {n} 人", "en": "{n} players"},
    "filter.truncated": {"zh": "（仅显示前 {max} 人，请用搜索缩小范围）",
                         "en": " (showing first {max}; refine the search)"},
    "tab.youth": {"zh": "青训球员", "en": "Academy"},
    "tab.pro": {"zh": "职业球员", "en": "Professionals"},

    # ---- 表头 ----
    "col.name": {"zh": "姓名", "en": "Name"},
    "col.age": {"zh": "年龄", "en": "Age"},
    "col.pos": {"zh": "位置", "en": "Pos"},
    "col.nat": {"zh": "国籍", "en": "Nation"},
    "col.club": {"zh": "俱乐部", "en": "Club"},
    "col.abi": {"zh": "能力", "en": "ABI"},
    "col.pot": {"zh": "潜力", "en": "POT"},
    "col.t": {"zh": "真实T", "en": "True T"},
    "col.tr": {"zh": "显示T", "en": "Shown T"},
    "col.k": {"zh": "真实K", "en": "True K"},
    "col.kr": {"zh": "显示K", "en": "Shown K"},
    "col.traits": {"zh": "特点", "en": "Traits"},
    "col.wage": {"zh": "年薪 €", "en": "Wage €/yr"},
    "col.con": {"zh": "合同到期", "en": "Contract"},
    "list.sep": {"zh": "、", "en": ", "},

    # ---- 编辑面板 ----
    "panel.empty": {"zh": "在左侧选择一名球员", "en": "Select a player on the left"},
    "panel.empty_hint": {"zh": "先在上方选择存档并点击“打开”",
                         "en": "Pick a save above and click “Open” first"},
    "panel.meta": {"zh": "{nat} · {birth}（{age} 岁）· {club} · ID {id}",
                   "en": "{nat} · born {birth} (age {age}) · {club} · ID {id}"},
    "badge.abi": {"zh": "能力", "en": "Ability"},
    "badge.pot": {"zh": "潜力", "en": "Potential"},
    "badge.talent": {"zh": "天赋", "en": "Talent"},
    "sec.ability": {"zh": "能力与潜力", "en": "Ability & potential"},
    "sec.talent": {"zh": "天赋评分 · T 少年 1–15 / K 儿童 1–12",
                   "en": "Talent grades · T (teen) 1–15 / K (kid) 1–12"},
    "sec.body": {"zh": "位置与身体", "en": "Position & physique"},
    "sec.contract": {"zh": "合同", "en": "Contract"},
    "sec.traits": {"zh": "特点（{n} 个 · 只能替换，不能增减）",
                   "en": "Traits ({n} · can be replaced, not added or removed)"},
    "f.abi": {"zh": "当前能力", "en": "Current ability"},
    "f.pot_youth": {"zh": "潜力（隐藏）", "en": "Potential (hidden)"},
    "f.pot_pro": {"zh": "潜力", "en": "Potential"},
    "h.pot_youth": {"zh": "转职业后保留", "en": "kept when he turns pro"},
    "h.pot_pro": {"zh": "游戏里显示为球探估计区间", "en": "shown in game as a scout range"},
    "f.t_true": {"zh": "真实 T 档", "en": "True T grade"},
    "f.t_lo": {"zh": "显示 T 下限", "en": "Shown T min"},
    "f.t_hi": {"zh": "显示 T 上限", "en": "Shown T max"},
    "f.k_true": {"zh": "真实 K 档", "en": "True K grade"},
    "f.k_lo": {"zh": "显示 K 下限", "en": "Shown K min"},
    "f.k_hi": {"zh": "显示 K 上限", "en": "Shown K max"},
    "btn.collapse": {"zh": "显示区间收窄为真实值", "en": "Set shown ranges to true grade"},
    "f.pos": {"zh": "主位置", "en": "Main position"},
    "f.pos2": {"zh": "副位置：{list}（暂不可改）", "en": "Secondary: {list} (not editable yet)"},
    "f.h_now": {"zh": "现在身高 cm", "en": "Height now (cm)"},
    "f.w_now": {"zh": "现在体重 kg", "en": "Weight now (kg)"},
    "f.h_adult": {"zh": "成年身高 cm", "en": "Adult height (cm)"},
    "f.w_adult": {"zh": "成年体重 kg", "en": "Adult weight (kg)"},
    "f.h": {"zh": "身高 cm", "en": "Height (cm)"},
    "f.w": {"zh": "体重 kg", "en": "Weight (kg)"},
    "f.wage": {"zh": "周薪 €", "en": "Weekly wage €"},
    "h.wage": {"zh": "≈ 年薪 €{yearly}", "en": "≈ €{yearly} per year"},
    "f.contract": {"zh": "合同到期", "en": "Contract ends"},
    "h.contract": {"zh": "YYYY-MM-DD（{earliest} 至 {latest}）",
                   "en": "YYYY-MM-DD ({earliest} to {latest})"},
    "f.birth": {"zh": "出生日期", "en": "Date of birth"},
    "h.birth": {"zh": "YYYY-MM-DD（{earliest} 至 {latest}，即 {age_lo}–{age_hi} 岁）",
                "en": "YYYY-MM-DD ({earliest} to {latest}, age {age_lo}–{age_hi})"},
    "n.scout": {"zh": "游戏内显示的潜力（球探报告）：{lo}–{hi}",
                "en": "Potential shown in game (scout report): {lo}–{hi}"},
    "n.scout_beyond": {"zh": "游戏内显示的潜力（球探报告）：超过 {cap}，球探看不清",
                       "en": "Potential shown in game (scout report): above {cap}, beyond the scouts' view"},
    "n.scout_sync": {"zh": "修改潜力时会同步球探报告：区间宽 10 并包含新潜力；"
                           "超过 {cap} 时游戏只显示“超出球探上限”。",
                     "en": "Changing potential also updates the scout report: a 10-point range around "
                           "the new value, or “beyond the scouts' limit” above {cap}."},
    "n.scout_none": {"zh": "该球员没有球探报告，游戏内显示的潜力可能不会随修改变化。",
                     "en": "This player has no scout report, so the potential shown in game may not change."},
    "traits.none": {"zh": "该球员没有特点", "en": "This player has no traits"},
    "btn.apply": {"zh": "应用修改", "en": "Apply changes"},
    "btn.revert": {"zh": "还原", "en": "Revert"},
    "panel.apply_hint": {"zh": "“应用修改”只改内存中的数据；点右下角“保存到存档”才会写入文件。",
                         "en": "“Apply changes” only edits the loaded copy. "
                               "Click “Write to save” (bottom right) to write the file."},

    # ---- 底部 ----
    "status.pick": {"zh": "请选择存档并点击“打开”。", "en": "Choose a save and click “Open”."},
    "status.loading": {"zh": "正在读取 {file} …", "en": "Reading {file} …"},
    "status.loaded": {"zh": "已打开：{path}", "en": "Opened: {path}"},
    "status.load_failed": {"zh": "读取失败。", "en": "Could not read the save."},
    "status.no_change": {"zh": "没有变化。", "en": "Nothing changed."},
    "status.edited": {"zh": "已修改 {name}（{n} 项，尚未保存）",
                      "en": "Edited {name} (changes: {n}; not written yet)"},
    "status.saved": {"zh": "已写入存档。原档备份在 {dir}", "en": "Written. Original backed up to {dir}"},
    "bottom.backup_hint": {"zh": "写入前自动备份原档到 backups 文件夹",
                           "en": "The original is backed up to the backups folder first"},
    "btn.save": {"zh": "保存到存档", "en": "Write to save"},

    # ---- 对话框 ----
    "dlg.unsaved.title": {"zh": "未保存的修改", "en": "Unsaved changes"},
    "dlg.unsaved.switch": {"zh": "当前存档有未保存的修改，确定放弃并打开其他存档？",
                           "en": "This save has unsaved changes. Discard them and open another save?"},
    "dlg.unsaved.quit": {"zh": "有未保存的修改，确定退出？",
                         "en": "You have unsaved changes. Quit anyway?"},
    "dlg.load_failed": {"zh": "读取失败", "en": "Could not read save"},
    "dlg.bad_input": {"zh": "输入有误", "en": "Invalid input"},
    "dlg.confirm": {"zh": "请确认", "en": "Please confirm"},
    "dlg.confirm_body": {"zh": "{list}。\n仍然应用吗？", "en": "{list}.\nApply anyway?"},
    "dlg.edit_failed": {"zh": "修改失败", "en": "Edit failed"},
    "dlg.save.title": {"zh": "保存到存档", "en": "Write to save"},
    "dlg.save.body": {"zh": "将写入：\n{path}\n\n原档会先备份到：\n{backup}",
                      "en": "This will write:\n{path}\n\nThe original is first backed up to:\n{backup}"},
    "dlg.save.running": {"zh": "\n\n⚠ 检测到游戏正在运行：保存后请在游戏里回到主菜单并重新读取这个存档；"
                               "读档前不要在游戏里存档，否则修改会被覆盖。",
                         "en": "\n\n⚠ The game is running. After writing, go back to the main menu and load "
                               "this save again. Do not save in game before that, or your edits are overwritten."},
    "dlg.save_failed": {"zh": "保存失败", "en": "Write failed"},
    "dlg.saved.title": {"zh": "保存成功", "en": "Done"},
    "dlg.saved.body": {"zh": "已写入存档。\n原档备份：{dir}", "en": "The save was written.\nBackup: {dir}"},
    "dlg.file_type": {"zh": "President FC 存档", "en": "President FC save"},

    # ---- 校验 ----
    "v.int": {"zh": "{label} 必须是整数", "en": "{label} must be a whole number"},
    "v.range": {"zh": "{label} 必须在 {lo}–{hi} 之间", "en": "{label} must be between {lo} and {hi}"},
    "v.pick_pos": {"zh": "请选择主位置", "en": "Choose a main position"},
    "v.pick_trait": {"zh": "请为每个特点选择一项", "en": "Choose a value for every trait"},
    "v.wage_num": {"zh": "周薪必须是数字", "en": "Wage must be a number"},
    "v.wage_range": {"zh": "周薪超出范围", "en": "Wage is out of range"},
    "v.date": {"zh": "合同到期日期格式应为 YYYY-MM-DD", "en": "Contract date must be YYYY-MM-DD"},
    "v.birth_date": {"zh": "出生日期格式应为 YYYY-MM-DD", "en": "Date of birth must be YYYY-MM-DD"},
    "v.birth_range": {"zh": "出生日期必须在 {earliest} 至 {latest} 之间",
                      "en": "Date of birth must be between {earliest} and {latest}"},
    "w.t_out": {"zh": "真实 T 档不在显示区间内", "en": "true T grade is outside the shown range"},
    "w.k_out": {"zh": "真实 K 档不在显示区间内", "en": "true K grade is outside the shown range"},
    "w.h_adult": {"zh": "现在身高大于成年身高", "en": "current height is above adult height"},
    "w.contract_past": {"zh": "合同到期日早于当前游戏日期", "en": "contract ends before the current game date"},
    "w.trait_dup": {"zh": "特点有重复", "en": "a trait is listed twice"},
    "w.abi_gt_pot": {"zh": "能力高于潜力", "en": "ability is higher than potential"},
    "w.join": {"zh": "；", "en": "; "},

    # ---- 核心模块错误（SaveError.key）----
    "err.not_save": {"zh": "不是 President FC 存档（缺少 PRES 标识）",
                     "en": "Not a President FC save (missing PRES header)"},
    "err.gzip_header": {"zh": "存档压缩段头损坏（位置 {pos}）", "en": "Damaged compression block header (at {pos})"},
    "err.no_ps": {"zh": "存档压缩格式和已知版本不同，可能是游戏更新导致",
                  "en": "Unknown compression layout; the game may have changed its save format"},
    "err.crc": {"zh": "第 {n} 段 CRC 校验失败，存档可能已损坏",
                "en": "Block {n} failed its CRC check; the save may be damaged"},
    "err.identity": {"zh": "{name} 的记录位置校验失败，请重新打开存档",
                     "en": "Record check failed for {name}; reopen the save"},
    "err.field": {"zh": "字段 {field} 不允许修改", "en": "Field {field} cannot be edited"},
    "err.youth_height": {"zh": "青训球员当前身高必须在 {lo} 到 {hi} 厘米之间",
                         "en": "Youth height must be between {lo} and {hi} cm"},
    "err.contract_range": {"zh": "合同到期日必须在 {earliest} 至 {latest} 之间",
                           "en": "Contract end date must be between {earliest} and {latest}"},
    "err.birth_range": {"zh": "出生日期必须在 {earliest} 至 {latest} 之间",
                        "en": "Date of birth must be between {earliest} and {latest}"},
    "err.trait_count": {"zh": "特点数量不能改变（只能替换现有特点）",
                        "en": "The number of traits cannot change (replace existing ones only)"},
    "err.no_changes": {"zh": "没有任何修改", "en": "There are no changes to write"},
    "err.changed_on_disk": {"zh": "存档在打开后已被改写，请重新打开再修改",
                            "en": "This save changed after you opened it. Reopen it and edit again"},
    "err.meta_changed": {"zh": "存档配套的 .meta 文件已被改动或移除，请重新打开存档再修改。",
                         "en": "The companion .meta file changed or was removed. Reopen the save and try again."},
    "err.meta_rolled_back": {"zh": "无法更新 .meta，已恢复原存档。备份在 {backup}。",
                             "en": "The .meta could not be updated. The original save was restored. Backup: {backup}."},
    "err.meta_rollback": {"zh": "无法更新 .meta 或自动恢复存档。请关闭游戏，再从 {backup} 恢复原档及 .meta。",
                          "en": "The .meta update and automatic restore failed. Close the game and restore the save and .meta from {backup}."},
    "err.verify": {"zh": "重新压缩后校验失败，已取消写入", "en": "Verification after recompression failed; nothing was written"},
    "err.unknown_version": {"zh": "这个存档的格式版本（{schema}）还没有经过验证，为保护存档只能查看，不能修改。",
                            "en": "Save schema {schema} has not been verified. "
                                  "To protect your save it is read-only."},

    # ---- 版本检查 / 路径 ----
    "ro.banner": {"zh": "只读模式：存档格式版本 {schema} 未经验证（可能是游戏更新导致）。可以查看，但不能修改或写入。",
                  "en": "Read-only: save schema {schema} is not verified (the game may have been updated). "
                        "You can browse but not edit or write."},
    "ro.banner_struct": {"zh": "只读模式：存档内容解析结果异常，为保护存档已禁止写入。",
                         "en": "Read-only: the save did not parse as expected, so writing is disabled."},
    "ro.dialog_title": {"zh": "存档格式未验证", "en": "Unverified save format"},
    "ro.dialog_body": {"zh": "这个存档的格式版本是 {schema}，修改器已验证的版本为 {known}。\n\n"
                             "通常是游戏更新改变了存档格式。为避免损坏存档，本次以只读方式打开。\n"
                             "请等待修改器更新。",
                       "en": "This save uses schema {schema}. The editor supports these schemas: {known}.\n\n"
                             "Usually a game update changed the save format. To avoid damaging the save "
                             "it is opened read-only.\nPlease wait for an editor update."},
    "top.game_dir": {"zh": "游戏目录…", "en": "Game folder…"},
    "top.backups": {"zh": "备份文件夹", "en": "Backups"},
    "gd.missing": {"zh": "未找到游戏目录：特点、国家、位置将显示英文内部名。点“游戏目录…”手动指定。",
                   "en": "Game folder not found: traits, nations and positions show internal names. "
                         "Use “Game folder…” to set it."},
    "gd.pick_title": {"zh": "选择 President FC 游戏目录（含 President_Data 的文件夹）",
                      "en": "Choose the President FC folder (the one containing President_Data)"},
    "gd.invalid": {"zh": "这个文件夹里没有 President_Data，不是游戏目录。",
                   "en": "That folder has no President_Data, so it is not the game folder."},
    "about.version": {"zh": "版本 {v}", "en": "v{v}"},

    # ---- 俱乐部与主席 ----
    "btn.club": {"zh": "俱乐部与主席…", "en": "Club & president…"},
    "club.meta": {"zh": "主席 {president} · 存档记录 {level} 级 · 游戏日期 {date}",
                  "en": "President {president} · level {level} when saved · game date {date}"},
    "club.missing": {"zh": "没能在存档里唯一定位到你的俱乐部记录，这部分不能修改。",
                     "en": "Your club's record could not be located reliably, so this part cannot be edited."},
    "president.missing": {"zh": "没能在存档里唯一定位到主席记录，这部分不能修改。",
                          "en": "The president's record could not be located reliably, so this part cannot be edited."},
    "sec.money": {"zh": "资金", "en": "Money"},
    "f.money": {"zh": "俱乐部资金（€）", "en": "Club money (€)"},
    "h.money": {"zh": "0 – {max}", "en": "0 – {max}"},
    "n.money": {"zh": "读档列表里显示的资金也会一起更新。",
                "en": "The money shown in the game's load list is updated too."},
    "sec.facilities": {"zh": "设施等级", "en": "Facility levels"},
    "fac.training": {"zh": "训练", "en": "Training"},
    "fac.fitness": {"zh": "体能", "en": "Fitness"},
    "fac.academy": {"zh": "青训营", "en": "Academy"},
    "fac.medical": {"zh": "医疗", "en": "Medical"},
    "fac.scouting": {"zh": "球探", "en": "Scouting"},
    "fac.commercial": {"zh": "商务", "en": "Commercial"},
    "n.facilities": {"zh": "等级 {lo}–{hi}。正在施工的设施完工时，游戏会把等级设为施工目标，覆盖这里的修改。"
                           "设施等级越高，每周维护费越高。",
                     "en": "Levels {lo}–{hi}. When a facility's upgrade completes, the game sets it to the "
                           "upgrade's target level, replacing your edit. Higher levels cost more weekly upkeep."},
    "sec.president": {"zh": "主席经验与技能点", "en": "President XP & skill points"},
    "f.xp": {"zh": "主席经验", "en": "President XP"},
    "n.xp": {"zh": "游戏按经验计算主席等级，技能点 = 等级 − 1。加经验后进游戏升级，"
                   "再在技能树里自己解锁技能。参考：8 级需要 3,889 经验。",
             "en": "The game works out the president's level from XP, and skill points = level − 1. "
                   "Add XP, then unlock skills yourself in the skill tree in game. "
                   "For reference, level 8 needs 3,889 XP."},
    "w.xp_lower": {"zh": "新的经验比当前低。已经解锁的技能不会被收回，可能出现技能点为负。确定吗？",
                   "en": "The new XP is lower than the current XP. Skills you already unlocked are not "
                         "removed, so skill points may go negative. Continue?"},
    "v.money_num": {"zh": "资金必须是数字", "en": "Money must be a number"},
    "err.club_missing": {"zh": "没有找到俱乐部记录", "en": "Club record not found"},
    "err.president_missing": {"zh": "没有找到主席记录", "en": "President record not found"},
    "err.money_range": {"zh": "资金必须在 {lo} 到 {hi} 欧元之间", "en": "Money must be between €{lo} and €{hi}"},
    "err.facility_range": {"zh": "设施等级必须在 {lo} 到 {hi} 之间",
                           "en": "Facility levels must be between {lo} and {hi}"},
    "err.xp_range": {"zh": "经验必须在 {lo} 到 {hi} 之间", "en": "XP must be between {lo} and {hi}"},

    # ---- 球场与施工 ----
    "sec.stadium": {"zh": "球场与施工", "en": "Stadium & construction"},
    "f.stadium_cap": {"zh": "球场容量", "en": "Stadium capacity"},
    "h.cap": {"zh": "{lo}–{hi}（×{step}）", "en": "{lo}–{hi} (×{step})"},
    "n.stadium_cap": {"zh": "读档列表里显示的容量也会一起更新。",
                      "en": "The capacity shown in the game's load list is updated too."},
    "cons.unknown": {"zh": "没能识别施工记录，施工时间不能修改。",
                     "en": "The construction record could not be read, so it cannot be edited."},
    "cons.none": {"zh": "当前没有正在进行的施工。", "en": "No construction is in progress."},
    "cons.stadium": {"zh": "球场扩建到 {target} 座", "en": "stadium expansion to {target} seats"},
    "cons.facility": {"zh": "{name}升到 Lv{target}", "en": "{name} to Lv{target}"},
    "cons.current": {"zh": "正在施工：{what}，{date} 完工（花费 €{cost}）。",
                     "en": "In progress: {what}, completes {date} (cost €{cost})."},
    "f.cons_days": {"zh": "剩余天数", "en": "Days remaining"},
    "h.cons_days": {"zh": "1 = 明天完工", "en": "1 = tomorrow"},
    "f.cons_target": {"zh": "扩建目标容量", "en": "Expansion target capacity"},
    "n.cons_stadium": {"zh": "完工时游戏会把球场容量设为扩建目标，覆盖上面的“球场容量”。",
                       "en": "When the expansion completes, the game sets the stadium capacity to the target, "
                             "replacing the capacity above."},
    "n.cons_facility": {"zh": "完工时游戏会把该设施设为施工目标等级。",
                        "en": "When the upgrade completes, the game sets the facility to the target level."},
    "v.cap_step": {"zh": "{label}必须是 {step} 的倍数", "en": "{label} must be a multiple of {step}"},
    "err.cap_range": {"zh": "球场容量必须在 {lo} 到 {hi} 之间，且是 {step} 的倍数",
                      "en": "Stadium capacity must be between {lo} and {hi} and a multiple of {step}"},
    "err.no_construction": {"zh": "没有可修改的施工项目", "en": "There is no construction to edit"},
    "err.cons_days": {"zh": "剩余天数必须在 {lo} 到 {hi} 之间", "en": "Days remaining must be between {lo} and {hi}"},
    "err.cons_target_capacity": {"zh": "扩建目标容量必须大于当前球场容量", "en": "The expansion target must exceed the current stadium capacity"},

    # ---- 主教练 ----
    "sec.manager": {"zh": "主教练", "en": "Head coach"},
    "manager.name": {"zh": "{name}", "en": "{name}"},
    "manager.missing": {"zh": "没能在存档里唯一定位到你的主教练（可能暂时没有主教练），这部分不能修改。",
                        "en": "Your head coach could not be located reliably (you may have none right now), "
                              "so this part cannot be edited."},
    "f.mgr_abi": {"zh": "能力", "en": "Ability"},
    "f.mgr_pot": {"zh": "潜力", "en": "Potential"},
    "n.manager": {"zh": "特质只能替换，不能增减。能力不能高于潜力。",
                  "en": "Traits can be replaced but not added or removed. Ability cannot exceed potential."},
    "v.mgr_abi_gt_pot": {"zh": "主教练的能力不能高于潜力", "en": "The head coach's ability cannot exceed potential"},
    "err.manager_missing": {"zh": "没有找到主教练记录", "en": "Head coach record not found"},
    "err.mgr_range": {"zh": "主教练能力和潜力必须在 {lo} 到 {hi} 之间",
                      "en": "Head coach ability and potential must be between {lo} and {hi}"},

    # ---- 特质说明 ----
    "top.guide": {"zh": "特质说明", "en": "Trait guide"},
    "guide.title": {"zh": "特质说明（游戏原文）", "en": "Trait guide (game text)"},
    "guide.note": {"zh": "名称和说明直接取自本机游戏的中文语言文件，原样显示，修改器不对效果做任何推测或补充。",
                   "en": "Names and descriptions are read from the game's own English language file on this PC and "
                         "shown as written. The editor does not guess at or add to their effects."},
    "guide.no_game": {"zh": "没有找到游戏目录，无法读取特质说明。请先用“游戏目录…”指定 President FC 的安装位置。",
                      "en": "The game folder was not found, so the trait texts cannot be read. "
                            "Set it with “Game folder…” first."},
    "guide.tab_coach": {"zh": "教练特质", "en": "Coach traits"},
    "guide.tab_player": {"zh": "球员特点", "en": "Player traits"},
    "guide.search": {"zh": "搜索", "en": "Search"},
    "guide.count": {"zh": "{n} 项", "en": "{n} shown"},
    "guide.col_name": {"zh": "名称", "en": "Name"},
    "guide.desc": {"zh": "游戏内说明", "en": "In-game description"},
    "guide.num": {"zh": "编号 {num}", "en": "Number {num}"},
    "guide.no_desc": {"zh": "（游戏文件中没有说明）", "en": "(no description in the game files)"},
}

_lang = "zh"


def default_lang() -> str:
    """首次启动（还没有保存过语言选择）时使用英文。"""
    return "en"


def set_lang(lang: str):
    global _lang
    _lang = lang if lang in LANGS else "en"


def get_lang() -> str:
    return _lang


def t(key: str, **kw) -> str:
    entry = STRINGS.get(key)
    if entry is None:
        return key
    s = entry.get(_lang) or entry.get("en") or key
    return s.format(**kw) if kw else s
