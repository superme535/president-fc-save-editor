# President FC Save Editor

Unofficial Windows editor for existing President FC career saves. It edits academy and professional players, club money, facility levels and president XP. The interface is available in English and Simplified Chinese.

## Windows download

Download the Windows x64 ZIP from [Releases](https://github.com/superme535/president-fc-save-editor/releases). Extract the whole folder and run `PresidentFC-SaveEditor.exe` with the adjacent `_internal` folder. If Windows reports a missing Visual C++ runtime, use Microsoft's [x64 redistributable](https://learn.microsoft.com/en-us/cpp/windows/latest-supported-vc-redist).

## Run from source

Install Python 3.13 for Windows with Tcl/Tk support. From the repository root, run:

```powershell
py -3.13 presfc_editor/editor.py
```

Use the save picker or **Browse** to open a `.sav`. Select a player, edit the fields, click **Apply changes**, then **Write to save**. If a career is open in the game, return to the main menu before editing, then reload the saved career.

With a save open, select **Club & president…** to edit up to €1 billion of club money, six facility levels (1–12), or president XP (0–10,000,000). The availability of each group depends on a unique match in the save. When club money changes, the editor also updates the amount in the companion `.sav.meta` for the game's load list.

The same panel can edit stadium capacity, the remaining time for a recognized construction project, a stadium expansion target, and the current head coach's ability, potential and existing trait slots. Stadium capacity is also synchronized with `.sav.meta`. The **Trait guide** searches coach and player traits using descriptions from the installed game language files.

## Compatibility and backups

- Writing is supported for save schema `16573` when the compression layout and parsed records pass validation. A readable save with an unverified schema or layout opens read-only.
- Professional date-of-birth changes must keep the player within ages 15–45 on the current game date and within the supported save range. Changing potential also updates the existing scout report when one is available.
- Academy current height accepts 80–220 cm. Professional contract end dates accept 2011-01-26 through 2079-07-07. A blank contract field leaves the original value unchanged.
- Each write stores the original `.sav` and its `.sav.meta` companion, when present, in a timestamped folder under `%LOCALAPPDATA%\PresidentFC-SaveEditor\backups`. To restore, close the game and copy both files from the same backup back to the original save directory.
- The editor reads localized trait names and descriptions from the player's game installation. The included `traits.json` maps numeric trait IDs to the keys used for that lookup.

## Build a Windows executable

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install "PyInstaller>=6,<7"
.\.venv\Scripts\python.exe -m PyInstaller --clean --noconfirm PresidentFC-SaveEditor.spec
```

Run `dist/PresidentFC-SaveEditor/PresidentFC-SaveEditor.exe` with its adjacent `_internal` folder.

## 中文说明

这是用于 Windows 的非官方 President FC 生涯存档修改器，支持简体中文与英文。可编辑青训和职业球员、俱乐部资金、设施等级及主席经验。

从上方 Releases 下载 Windows x64 ZIP，解压完整文件夹并运行 EXE。若系统提示缺少 Visual C++ 运行库，请安装上方链接中的微软 x64 运行库。

安装包含 Tcl/Tk 的 Python 3.13，在仓库根目录运行 `py -3.13 presfc_editor/editor.py`。打开 `.sav`，选中球员，依次点击「应用修改」和「保存到存档」。如果游戏正在运行，请先回到主菜单，写入后重新读档。

打开存档后，点「俱乐部与主席…」可编辑俱乐部资金（最高 10 亿欧元）、六项设施等级（Lv1–Lv12）与主席经验（0–10,000,000）。只有能在存档中唯一定位的项目才开放编辑。修改资金时，读档列表显示的金额也会随配套 `.sav.meta` 更新。

同一面板也可编辑球场容量、已识别施工项目的剩余时间、球场扩建目标，以及现任主教练的能力、潜力和已有特质槽位。球场容量也会同步到 `.sav.meta`。「特质指南」可查阅球员和教练特质，说明来自本机游戏语言文件。

- 当前支持写入通过压缩段和记录校验的 schema `16573` 存档。可读取的未验证格式以只读方式打开。
- 修改职业球员出生日期时，年龄须保持在游戏当日的 15–45 岁，且日期须在存档支持范围内。修改潜力时会同步已有的球探报告。
- 青训当前身高支持 80–220 厘米。职业合同日期支持 2011-01-26 至 2079-07-07，留空会保留原值。
- 每次写入前会在 `%LOCALAPPDATA%\PresidentFC-SaveEditor\backups` 下生成一份备份。恢复时先关闭游戏，再把同一备份里的 `.sav` 和配套的 `.sav.meta` 放回原目录。
- 特点名称与描述从玩家本机的游戏文件读取。Windows 打包命令见上方。

The project is distributed under the [MIT License](LICENSE) and is unaffiliated with Komochigame.
