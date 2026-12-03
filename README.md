# VMware Workstation for Linux 简体中文界面：教程 + 一键脚本

把 VMware Workstation Pro（Linux 版）的界面变成简体中文。
官方不提供中文语言包，这里通过替换它的字符串字典文件实现，不动二进制、不动许可证、可一键回滚。

实测环境：Arch/Omarchy，AUR 包 `vmware-workstation` 26H1u1-4（Workstation 25H2），内核 7.2.x。
原理通用，其他发行版把路径当参数看即可。

---

## 1. 三条命令搞完

```bash
git clone https://github.com/DPeak0/vmware-zh-cn.git ~/vmware-zh-cn   # 或者直接拷贝整个目录
cd ~/vmware-zh-cn
./install.sh --status        # 先看现状：装了没、字典多少条、有没有备份
sudo ./install.sh            # 安装（自动备份原文件，装完自校验）
sudo ./install.sh --restore  # 后悔了，一条命令还原英文
```

装完**完全退出 VMware**（不是关窗口，托盘也要退）再打开，界面就是中文。

前提：你的桌面会话 locale 必须是 `zh_CN.UTF-8`，否则 VMware 根本不会去读 `zh_CN` 目录。
检查 `echo $LANG`；Omarchy 用户在设置里选中文语言即可（会写进 `~/.config/uwsm/env.d/`）：

```
$ echo $LANG
zh_CN.UTF-8
```

---

## 2. 原理：字典是纯文本，改它不需要逆向

VMware 把每条界面字符串都编进了二进制，形式是：

```
@&!*@*@(button.cancel)Cancel\x00
```

运行时它按“当前 locale”去找 `messages/<locale>/vmware.vmsg`；这个文件是纯文本的键值表，找到就用表里的译文替换掉二进制里的英文：

```
button.cancel = "取消"
menu.file = "文件(_F)"
```

关键点：

- **字典只影响界面文案**，语法解析、许可证、虚拟化功能一律不受影响。
- **字典整份是“全有或全无”**：只要有一行格式坏了，VMware 会静默放弃整份字典，界面整体退回英文——这不会报错，只会让你以为“没生效”。
- 字典里**没有的 key 会自动回落到英文**，所以翻译不全是安全的，译错才危险。
- VMware 升级后可能用包里的原版文件覆盖 `zh_CN/vmware.vmsg`，**重跑一次 `sudo ./install.sh` 即可**（新版本新增的字符串仍是英文，见第 6 节）。

路径（Arch AUR 包）：字典在 `/usr/lib/vmware/messages/zh_CN/vmware.vmsg`，程序入口 `/usr/lib/vmware/bin/vmware → appLoader`。

---

## 3. 字典格式规则（自己加词条必须遵守）

| 规则 | 说明 |
|---|---|
| 一行一条 | `key = "译文"`，key 含字母数字和 `. _ - [ ]` |
| UTF-8 无 BOM | 带 BOM 或非法 UTF-8 → 整份加载失败 |
| 不能有真实换行 | 多行文案用 `\|0A` 表示换行 |
| 不能有真实双引号 | 用 `\|22`；竖线本身写 `\|7C` |
| 占位符必须原样保留 | `%s`、`%d`、`%1$s`、`%ld` 数量与顺序和英文一致，否则运行时会显示错乱甚至崩溃 |
| 字面百分号 | 英文里写 `%%` 的，译文也要 `%%` |
| 助记符下划线 | 英文 `_Cancel` → 中文 `取消(_C)`，括号里放快捷键字母 |

官方原版文件用的是 CRLF 换行，脚本两种都接受；我们生成的版本用 LF，实测同样可以加载。

---

## 4. 目录结构

```
~/vmware-zh-cn/
├── install.sh                 # 安装 / 回滚 / 状态 / 校验，一个脚本全包
├── data/
│   ├── zh_CN.vmsg             # 字典本体（9160 条，就是会被装进系统的文件）
│   └── todo.tsv               # 待译清单（342 条主机层告警文案，界面基本看不到）
└── tools/
    ├── scan-missing.py        # 扫二进制里的 key，比对字典，报覆盖率 / 生成待译清单 / 校验占位符
    ├── apply-todo.py          # 把填好的 todo.tsv 合并回字典，坏条目自动拦下
    └── fix-placeholders.py    # 按参数位置比对 %s/%ld 类型，能修的直接改写
```

---

## 5. 命令参考

```
sudo ./install.sh            安装/更新：校验字典 → 备份现有文件 → 写入 → sha256 复核
sudo ./install.sh --restore  回滚到最近一次备份（会先给当前文件再存一份 before-restore）
     ./install.sh --status   查看：当前字典行数/sha、可用备份列表（不需要 root）
     ./install.sh --verify   只校验 data/zh_CN.vmsg 格式，不碰系统
     ./install.sh --dry-run  只打印将要做什么
     ./install.sh --help     帮助
```

`--restore` 会找 `vmware.vmsg.bak.*` 里最新的那份。备份名带时间戳，所以多次安装可以逐级回退。

想给别的机器用，把整个目录拷过去（或 `tar czf vmware-zh-cn.tar.gz -C ~ vmware-zh-cn`）：

```bash
tar czf vmware-zh-cn.tar.gz -C ~ vmware-zh-cn . && scp vmware-zh-cn.tar.gz otherhost:
```

前提是对方也是同一大版本的 VMware；版本差异只会导致新字符串仍是英文，不会崩。

---

## 6. 想翻译更多：扩展流程（VMware 升级后也走这套）

```bash
./tools/scan-missing.py                # 报告：二进制里有多少 key、字典覆盖多少、前 20 条未译
./tools/scan-missing.py --check-placeholders   # 核对已译条目的 %s/%ld 类型是否和英文一致
./tools/scan-missing.py --write-todo   # 生成 data/todo.tsv（key / 英文 / 空译文）
$EDITOR data/todo.tsv                  # 填第三列；换行写 |0A，引号写 |22
./tools/apply-todo.py                  # 合并 + 校验（占位符不一致、带真实引号/换行的条目会被跳过并报原因）
./tools/fix-placeholders.py            # 已有的条目光是类型不对？这个能按位置自动改写
./install.sh --verify && sudo ./install.sh
```

`apply-todo.py` 会按 key 排序重写整个字典，重复合并不会产生重复条目。
`fix-placeholders.py` 只比较“参数位置 → 类型”，所以中文调换语序（`%1$s` 放到句尾）不算问题，不会被误改。

---

## 7. 常见问题

**界面还是英文**
1. `echo $LANG` 不是 `zh_CN.UTF-8` → 改 locale 后重新登录；
2. VMware 没完全退出（托盘图标、`pgrep -x vmware` 还有进程）；
3. 字典坏了被整份丢弃 → `./install.sh --verify`，再用 `--restore` 还原排查。

**对话框底部的 Cancel / Save / Help 还是英文**
那些是 GTK 标准按钮，走系统 gettext（系统语言包），不走 VMware 字典。系统装了中文语言包就会跟着变。

**左侧树的 "My Computer" 还是英文**
那是存在你用户配置里的节点名（数据），不是界面字符串。在 VMware 里右键重命名成“我的电脑”即可，改完会留在 `~/.vmware/` 配置里。

**部分长句读着生硬**
早期是机器翻译的，可读但不地道。改法就是第 6 节：在 `data/zh_CN.vmsg` 里直接改那一行，`--verify` 后重装。

**升级 VMware 后中文没了**
包管理器的文件覆盖了字典，重跑 `sudo ./install.sh`。如果想自动化，可以写个 pacman hook（`/etc/pacman.d/hooks/`），在 `vmware-workstation` 升级后自动执行安装。

---

## 8. 我们的踩坑记录（都是真的踩过）

1. **机器译文里混进真实换行 → 整份字典失效，界面瞬间全英文。**
   vmsg 是逐行解析的，一条译文里的换行会把后面所有行的 key/value 结构顶乱。
   解决：生成阶段强制 `\n → |0A`、`" → 中文引号或 |22`，再逐行正则校验，任何一行不合规就整体拒绝写入。

2. **`%s` 被翻译吞掉 → 运行时格式串错位。**
   第一批有 4 条译文丢了占位符，被校验脚本自动弃用后手工补回。现在 `apply-todo.py` 强制比对英文/中文的占位符序列。

3. **中文里混进了 Windows 风格的 `%I64d` / `%I64u` / `%I64x`。**
   这类规格符是 Windows 版消息系统的写法，Linux 的格式化函数不认识，会打出乱码。整份字典里有 47 处，已全部改成 `%ld` / `%lu` / `%lx`。
   另外有一批条目把 64 位参数写成了 32 位（`%ld` → `%d`、`%zu` → `%u`），32 条，已按英文类型对齐——数值可能被截断，属于必须修的类型。

4. **“占位符数量不一致”这种检查口径会骗人。**
   按“数量是否相等”比对，会把 `%1$s`↔`%s`（同一参数、只是写法不同）和调换语序的中文全报成错误，一口气跳出 1262 条假警报，而真问题只有几十条。
   改成“解析成 {参数位置: 类型} 再比”之后，假警报归零，真问题暴露成 32 条。校验和修复都按这个口径做。

5. **翻译任务被 API 限流打了 5/12 批（HTTP 429）。**
   分批做完的先合并保住成果，剩下的换模型补完。教训：批量翻译要有断点，别一把梭。

6. **“覆盖率 99.9%”是个口径问题。**
   按二进制里能直接扫到的 key 算，本字典覆盖 95%（6679/7021）；早先的 99.9% 是只统计了主程序 + 已译条目的子集。
   剩下 342 条是主机层/底层运行时告警（`msg.hostPosix.*`、`msg.checkpoint.migration.*`、`msg.gai.error.*`），正常使用不会出现在界面上，所以留在 `todo.tsv` 里没译。

7. **改字典必须让 VMware 整个退出。**
   它启动时一次性加载字典并缓存，关窗口不退出进程时改动不生效。

---

## 9. 当前字典概况

| 指标 | 值 |
|---|---|
| 条目数 | 9160 |
| 文件大小 | 720 KB |
| 主窗口 / 虚拟机设置对话框 | 已全中文（实测截图确认） |
| 二进制 key 覆盖 | 6679 / 7021 = 95.1% |
| 格式校验 | 9160 行全部合规，0 异常 |
| 占位符校验 | 与英文 0 处不一致（按参数位置比类型） |
| 原版备份 | `/usr/lib/vmware/messages/zh_CN/vmware.vmsg.bak.<时间戳>` |

首次汉化来源：VMware 26H1u1-4 二进制内嵌英文 + 机器翻译 + 人工校对，逐条保留占位符校验。

---

## 10. 声明

- 本项目只替换界面文案字典（`messages/zh_CN/vmware.vmsg`），**不修改、不反编译、不附带 VMware 任何二进制或许可证内容**。
- VMware、Workstation 等名称与商标归 Broadcom/VMware 所有；本项目与厂商无关，译文由本项目维护。
- 安装脚本会改动 `/usr/lib/vmware/messages/zh_CN/` 下的一个文本文件，写前自动备份，`--restore` 可还原。使用风险自负。
- 脚本（`install.sh`、`tools/*.py`）可自由取用修改；译文欢迎提 PR 或 issue 纠错。
