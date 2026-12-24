# Zed 文件关联改造 · 交接与回滚记录

- 目标：把"原本由记事本打开"的扩展名改为默认用 Zed 打开
- 本机：Windows 11 专业版 10.0.26100（build 26100）
- Zed：1.33.0+stable.34，`C:\Users\<用户名>\AppData\Local\Programs\Zed\Zed.exe`（用户级安装，非 Program Files）
- 授权范围（用户当次选定）：只抢回记事本当前接管的类型；采用"先备份 → 能做的先做 → 剩下的继续问"的混合式；不做不可逆操作
- 脱敏说明：正文用 `<用户名>` 代替账户名；`.reg` 备份文件内保留原始绝对路径（否则无法还原），仅存本机 D 盘，不外发

---

## 一、改动前的真实状态（现采，非推测）

判定"归谁"的依据不是 `assoc`，而是三处实读：

1. `HKCU\Software\Microsoft\Windows\CurrentVersion\Explorer\FileExts\<ext>\UserChoice` 的 ProgId（真正决定双击行为）
2. `HKLM\SOFTWARE\Classes\<ext>` 的默认 ProgId（无 UserChoice 时的回落）
3. 记事本自己的 `AppxManifest.xml` 声明的 FileType

`.txt` 的 UserChoice 早已被写成 `Zed.txt`，**实测双击 `.txt` 确实拉起 Zed**（对照实验已验证，见第三节）。所以用户原以为"txt 用记事本打开"这一条实际已不成立。

记事本（`Microsoft.WindowsNotepad_11.2609.11.0_x64__8wekyb3d8bbwe`）自己声明支持的类型：
`.inf .ini .ps1 .psd1 .psm1 .scp .log .wtx .txt`，另加一条 `*`（即"任何文件都愿意接"，这是它在"打开方式"里当默认推荐的原因）。

被解析出的 AppX ProgId → 真实应用（逐个查 `shell\open\command` 得到，不按名字猜）：

| AppX ProgId | 实际命令 | 当前接管的后缀 |
|---|---|---|
| AppXhk4des8gf2xat3wtyzc5q06ny78jhkqx | Notepad.exe | `.ini` |
| AppX4ztfk9wxr86nxmzzq47px0nh0e58b8fw | Notepad.exe | `.log` |
| AppXkv2jqn1pq8ajm0p5dhgqde7aafykkrrn | Notepad.exe | `.json`、`.html` |
| AppXxf01pj590w7z9mxmyv3nx0a9ewj3e51g | Notepad.exe | `.ps1` |
| AppXc9vj55m1n3559gcjff0scsqeket80zp7 | Notepad.exe | `.psd1` |
| AppX1b0e9ytcwx0wcmvkdey0h6af04t1ta3z | Notepad.exe | `.psm1` |
| AppXqj98qxeaynz6dv4459ayz6bnqxbyaqcs | （图标来自 Microsoft.ZuneMusic） | `.ts` |

要点：`.ts` 看着像"记事本/类型不明"，实际归**媒体播放器**（MPEG-TS 语义），不是记事本，已排除。

其它非记事本归属（全部未动）：`.md`→VSCodium.md、`.csv`→GridCraft.TextData、`.htm/.xhtml/.xml/.svg`→MSEdgeHTM、`.py`→Python.File、`.reg`→regfile、`.rt`→PotPlayerMini64.rt。

规模数据：FileExts 共 546 个扩展名键，其中 417 个没有 UserChoice；Zed 安装时注册了 143 个 `Zed.<ext>` ProgId（`HKCU\Software\Classes`，用户级，无需管理员）。

---

## 二、本次实际做的改动（全部 HKCU，无管理员，无删除用户数据）

| # | 动作 | 数量 | 可逆性 |
|---|---|---|---|
| 1 | 全量快照 `HKCU\Software\Classes` → `HKCU_Software_Classes.reg`（34,297,962 B） | 1 | 双击导入即还原 |
| 2 | 全量快照 FileExts → `HKCU_FileExts.reg`（395,464 B） | 1 | 双击导入即还原 |
| 3 | 写入 `HKCU\Software\Classes\<ext>` 默认值 = `Zed.<ext>` | **121** | `undo_groupA.reg` |
| 4 | 新建 ProgId `Zed.conf` / `Zed.gitmodules` / `Zed.dic` / `Zed.exc`（命令与图标复制自 `Zed.txt`） | 4 | `undo_created_progids.reg` |
| 5 | 逐个导出 118 个 FileExts 子键（试点实验的前置备份） → `HKCU_FileExts_perkey\` | 118 | 单键可单独还原 |
| 6 | 删除过 `.cfg/.toml/.go` 的 FileExts 键（试点实验） | 3 | **已从第 5 项备份还原**，实测键已存在 |
| 7 | 实验键 `HKCU\Software\Classes\.cnf`、`.newext` | 2 | 已删除（也在 `undo_created_progids.reg` 内） |
| 8 | 注册 `HKCU\Software\Classes\Applications\Zed.exe`（`FriendlyAppName=Zed`、图标、open 命令、`SupportedTypes` 121 项）—— 改动前该键**不存在**，即"打开方式"列表里根本没有 Zed 这个名字 | 1 | `undo_openwith_add.reg` 末行 |
| 9 | 给 121 个后缀的 `FileExts\<ext>\OpenWithList` 追加 `Zed.exe`，并写 `OpenWithProgids\Zed.<ext>` | 121 | `undo_openwith_add.reg`（逐后缀记录所加字母与原 `MRUList`） |

第 8、9 项**不改变任何默认程序**，只让 Zed 出现在"打开方式"候选列表里（这两处不受系统哈希保护，可安全增删）。改动前这些 FileExts 键已逐个再备份到 `HKCU_FileExts_before_openwith_add\`（119 个；`.dic`、`.exc` 当时无此键，撤销件里按整键删除处理，已确认二者均无 UserChoice）。

**没有做的事**：没有改 HKLM、没有写/删任何 `UserChoice`、没有伪造系统哈希、没有卸载或改注册表权限、没有重启任何进程、没动任何用户文件。

按规则主动跳过的 26 项及原因（`apply_log.txt` 内可复读）：
- 已有 UserChoice：`.ini .log .json .html .md .py .csv .reg .svg .xml .xhtml .htm .ts .ps1 .psd1 .psm1 .txt(已是Zed)`
- HKLM 已归其它程序：`.asp(aspfile) .csproj(VisualStudio.Launcher) .css(CSSfile) .js(JSFile) .diff(unified_diff_file) .dot(Word.Template.8) .sh(sh_auto_file) .xaml(Windows.XamlDocument)`
- HKCU Classes 已被占用：`.rt(PotPlayerMini64.rt)`
- ProgId 缺 open 命令：`.code`

写入清单与每项写前的原值：`targets_manifest.csv`（121 行，`KeyExists`/`PrevValue` 两列记录原状态——117 项是"键已存在但值为空"，4 项是"键由我新建"）。

---

## 三、实测证据（不靠注册表推断，逐个真跑一次默认打开）

方法：`Invoke-Item`（等价于资源管理器双击的默认动词）+ 前后进程差集；每组测试前先确认 Zed 未在运行，只清理本次自己拉起的进程。

| 测试 | 结果 | 结论 |
|---|---|---|
| `probe.txt`（对照组） | 新进程 `Zed` | 测试装置可信；`.txt` 归 Zed 已生效 |
| `probe.cnf`（无 FileExts 键） | 新进程 `Zed` | 用户级 Classes 冷路径**能静默生效** |
| `probe.cnf` 第 2、3 次（键已被 shell 重建） | 仍是 `Zed` | 生效后不会因为键被重建而失效 |
| `probe.conf`（新建 ProgId） | 新进程 `Zed` | 第 4 项改动有效 |
| `probe.newext`（全新后缀） | 新进程 `Zed` | 同上 |
| `probe.cfg` / `probe.toml` / `probe.go` | 新进程 `OpenWith`（选择应用弹窗） | **静默失败** |
| 补发正确 `SHChangeNotify(SHCNE_ASSOCCHANGED, SHCNF_IDLIST=0)` 后再测上述三个 | 仍 `OpenWith` | 不是广播标志的问题 |
| 冷门后缀 `.eyaml .fsscript .mkdn .wxi`（从未使用过） | 全部 `OpenWith` | 排除"explorer 负缓存"这一条解释 |

过程中的两次自我纠错（如实记录，避免下一个人重踩）：
1. 第一次广播把 flags 传成 `0x01/0x04`，那是"路径格式"位，`SHCNF_IDLIST` 应为 `0` —— 所以首轮"删 FileExts 键无效"的实验当时是无效的，已用正确 flags 重做并否证。
2. 逐键备份第一次全批失败：拼接漏了反斜杠，且误用 `Substring(1)` 丢掉了扩展名的点号，正确形式是 `...\FileExts\` + `.cfg`。守卫逻辑（备份不存在就跳过删除）起了作用，没有造成无备份删除。

---

## 四、当前结论与已定方案

**已确定生效（用户级 Classes 冷路径）**：`.txt`（改动前就已生效）、`.conf`、`.gitmodules`、`.dic`、`.exc`。

**已写入但未在双击路径上生效**：其余 117 项。注册表已确认写入并逐条回读通过（`APPLIED_OK=121/121`），差别只在"该后缀此前是否已被 explorer 解析过"。

剩余假设（重启 Explorer / 注销后按冷路径重读即可静默生效）**用户已决定不再验证**，改为本人逐个手点落定。

### 用户已定的两条，后续接手者不得反向修改

1. 117 条不做批量、不重启 Explorer，由用户用"打开方式 → 始终"逐个点。
2. `.ini / .log / .json / .html / .ps1 / .psd1 / .psm1` 七个**一律保持记事本现状，不动**。已知并接受副作用：双击 `.html`、`.json` 仍进记事本，`.ts` 归媒体播放器。

### 手点标准动作（每个后缀一次，约 3 下）

右键该类型文件 → 打开方式 → 选择其他应用 → 选 Zed → 勾"始终"→ 确定。
Zed 现在会直接出现在"打开方式"的候选列表里（第 8、9 项已把它注册进去），正常不需要浏览到 exe；万一没出现，再走"在电脑上查找其他应用"，指到 `…\AppData\Local\Programs\Zed\Zed.exe`；之后同机其它后缀的列表里就会记住 Zed。
别在推荐位选 Microsoft Store 项，那会引入新的 UWP 处理器。
每点完一个后缀，系统会为它写一条带哈希的 `UserChoice = Zed.<ext>`；可以先双击确认进的是 Zed 再点下一个。

手点之后，我先前写的 `HKCU\Software\Classes\<ext>` 退化为冗余但同向的配置，**不需要清理**。

注意：`HKCU\...\FileExts\<ext>\UserChoice` 受系统 ACL 保护（拒绝标准用户删除/改写），这是第三方无法静默设默认的根因；本次没有、也不会去改它的权限。
若将来想批量处理，唯一官方批量路径是管理员跑 `dism /Online /Import-DefaultAppAssociations:<xml>`——代价是写 HKLM 策略、对所有用户生效、且策略会在每次登录后重申默认值（想手工改单个类型会被盖回来），删除该策略值才能解除。本次未采用。

---

## 五、回滚方法（三级，按需取用）

1. **只撤销本次写入的 121 个后缀映射**（回到"键存在但值为空 / 键不存在"的原状态）：
   双击 `undo_groupA.reg` → 确认导入。
2. **撤销我新建的 4 个 ProgId 与 2 个实验键**：
   双击 `undo_created_progids.reg` → 确认导入。
2b. **撤销"打开方式"候选与 `Applications\Zed.exe` 注册**（第 8、9 项）：
   双击 `undo_openwith_add.reg` → 确认导入。它会按每个后缀当初分配的字母逐个删除、把 `MRUList` 恢复成原值，并整体删除 `Applications\Zed.exe`。
3. **整体还原到改动前**（覆盖式，会连同这期间其它软件对 HKCU 关联的改动一起回滚，请确认时间窗后再用）：
   依次双击 `HKCU_Software_Classes.reg`、`HKCU_FileExts.reg`。
4. 还原后重登一次（或重启 Explorer）让界面重读关联。

复测脚本（可直接在 PowerShell 里跑，改后缀名即可复用）：`verify_live_10_durability.ps1`、`verify_live_11_notify.ps1`、`verify_live_12_exotic.ps1`；改动本体：`apply_groupA.ps1`（121 条 Classes）、`add_openwith.ps1`（打开方式候选注册）、`pilot_remove_fileexts.ps1`、`restore_and_census.ps1`；执行日志：`apply_log.txt`、`pilot_log.txt`、`openwith_log.txt`；清单：`targets_manifest.csv`、`blocked_by_fileexts.csv`。

---

## 六、遗留文件（本次自建，用完可自行处理）

- 测试文件目录：`C:\Users\<用户名>\AppData\Local\Temp\zed_assoc_test\`（`probe.cfg`、`probe.toml`、`probe.go`、`probe.conf`、`probe.cnf` 等 + `launch_probe.bat`，均为本次验证所建，无你的内容）。手点时可拿里面的 `probe.*` 当练手对象，不必翻自己的真文件。
- 备份工作目录（D 盘交接件的来源副本）：`C:\Users\<用户名>\AppData\Local\Temp\zed_assoc_backup_20261224\`
- 本目录 `关联备份\` 是权威备份，**请勿删除**，直到你自己确认不再需要回滚为止
