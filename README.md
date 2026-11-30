# OpenCAD Symbol AutoTag

[![Tests](https://github.com/fhqfnyy/opencad-symbol-autotag/actions/workflows/tests.yml/badge.svg)](https://github.com/fhqfnyy/opencad-symbol-autotag/actions/workflows/tests.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

**插入 CAD 符号后，自动生成 M1、KM1、P1、V1 等“文字符号＋编号”。**

新增 [OpenCAD 内部树形图库插件](native/README.md)：分类树、图标列表；点击符号名称即进入原生插入预览，在绘图区点击一次放置并自动编号。使用配套的 9324 个中文 QET / ISO10628 符号。

**Windows 推荐下载 [0.2.5 完整安装包](https://github.com/fhqfnyy/opencad-symbol-autotag/releases/tag/native-v0.2.5)**：包含两套图库、专用 Python、独立滚动和卡顿修复所需的兼容宿主。全部解压，保存并关闭 OpenCAD，再运行 `一键安装.cmd`。[安装说明与备份](bundle/README.zh-CN.md)。下文的源码安装方式用于单独部署 Python 编号服务。

An open-source Windows extension for **Open CAD Studio** that assigns per-drawing,
per-prefix identifiers to newly inserted block references. Chinese management UI;
no cloud service required.

## 功能

- 电动机 M、接触器 KM、热继电器 FR、断路器 QF、泵 P、阀门 V 等前缀可配置。
- 每张图、每个前缀分别递增；复制元件产生新编号；读取现有编号继续编排。
- 编号保存在真实块属性中，随块移动、旋转、缩放，随 DWG/DXF 保存。
- 首次接入一张图只建立基线，保留已有元件和手动编号；之后新插入的元件触发编号。
- 中文窗口可搜索元件、批量调整前缀、启用或暂停自动编号。
- 图库准备工具处理副本，保留矢量几何、原比例和连接位置，避免覆盖源库。

自动编号引擎通过 OpenCAD 官方本机自动化接口在后台运行。可选的 `native/` Rust DLL 提供软件内部停靠面板，使用 GPL-3.0-only；Python 引擎仍为 MIT。

## 环境

- Windows 10/11，Python **3.10+**（管理窗口需要 Tkinter，通常随 python.org 安装包提供）。
- Open CAD Studio **2026.47** 已在开发环境验证；其他版本需要支持
  `query`、`state`、`set_properties` 和本机 JSONL 自动化会话。
- 在 OpenCAD 中启用本机自动化/MCP；连接保持在 `127.0.0.1`，使用会话原有令牌。
- 不要同时运行两个不同的自动编号程序来操作同一张图。

## 安装

下载 [Releases](https://github.com/fhqfnyy/opencad-symbol-autotag/releases) 的源码包并解压，
在该目录打开 PowerShell：

```powershell
.\scripts\install.ps1
```

脚本创建当前用户的隔离 Python 环境，安装 DXF 处理依赖，加入 Windows 登录启动项，
并在开始菜单中添加 **OpenCAD Symbol AutoTag → Manage numbering**。
无需管理员权限。若系统限制脚本运行，请按所在组织的 PowerShell 脚本策略执行。

命令行程序位于：

```powershell
$cli = "$env:LOCALAPPDATA\OpenCADSymbolAutoTag\app\.venv\Scripts\python.exe"
& $cli -m opencad_autotag --version
```

## 准备你的图库

输入应为“每个 DXF 一个符号”的目录。一个文件可以只有一个 INSERT，或包含该符号的普通图元。
整张符号总览图请先拆分；程序不会猜测图纸中的符号边界。

```powershell
& $cli -m opencad_autotag prepare-library "D:\CAD\Symbols" "D:\CAD\Symbols-AutoTag"
& $cli -m opencad_autotag manage
```

输出目录必须新建或为空，且不能和源目录相同或互相嵌套。默认规则文件为空时可以直接准备；
已有非空规则时请使用另一份配置，避免覆盖：

```powershell
& $cli -m opencad_autotag --config "D:\CAD\other-rules.json" prepare-library "D:\CAD\Other" "D:\CAD\Other-AutoTag"
```

自定义配置需要用同一个 `--config` 启动 `run` 和 `manage`；默认登录启动项只读取默认配置。
多套图库可以先合并到同一个源目录，或手动合并规则的 `items`，确保图块名称不重复。

在 OpenCAD 的 **Libraries** 中选择新输出目录，结束正在进行的放置命令（通常按 **Esc**），
即可看到编号。首次使用建议新建图纸；旧图中已经导入的同名块需重新定义，才会拥有新的属性。
如果安装时 OpenCAD 已经打开，先让后台服务接入当前图纸，再开始插入元件。

**0.1.1 修复说明：** 输出采用模型空间中的普通图元和 ATTDEF，不再将一个 INSERT 包进文件。
OpenCAD 图库面板会以文件名建立外层图块；旧结构会造成首次点击的块名冲突，或使 P&ID 编号藏在内层。
输出文件名现与规则的规范块名一致。0.1.0 用户请重新准备图库副本，并切换到新输出目录；
修改插件代码本身不会自动重写之前生成的 DXF。

## 编号行为

| 场景 | 结果 |
| --- | --- |
| 连续插入两台电动机、一台泵 | M1、M2、P1 |
| 复制已存在的 M1 | 新元件获得 M3，原元件仍为 M1 |
| 图内已有 M20 | 后续新电动机使用 M21 |
| 新建另一张图 | 重新从 M1、P1 开始 |
| 保存并重开 | 保留编号，再读取图内最大号续编 |
| 无法确定元件类型 | 默认 Z，可在管理窗口修改 |

名称关键词只是可修改的初始建议，**不是 IEC/ISO 代号认证或完整的电气器件关联系统**。
关联的线圈、触点、设备位号需要用户按项目规则设置；本插件不会自动推断跨页关联。

自动编号是插入后的独立属性编辑步骤。撤销可能先撤销编号、再撤销插入；服务不会强行重写
刚被撤销的编号。程序不自动保存图纸，请看到编号后再保存。
同一图纸被多个 OpenCAD 进程同时编辑的情况不提供跨进程编号锁。

## 配置、暂停和卸载

默认规则：`%LOCALAPPDATA%\OpenCADSymbolAutoTag\data\rules.json`。
格式见 [examples/rules.example.json](examples/rules.example.json)。`excluded_roots`
用于排除源库、输出库等符号原型文件；不要把实际绘图目录也加入排除列表。

```powershell
& $cli -m opencad_autotag pause
& $cli -m opencad_autotag resume
.\scripts\uninstall.ps1
```

卸载会停止该安装的服务、移除登录启动项和安装环境，保留规则与已准备的图库副本。
重新安装后可用管理窗口恢复启用。已经写入图纸的属性无需插件也可查看、编辑。

## 开发和验证

```powershell
python -m pip install ".[library]"
python -m unittest discover -s tests -v
```

测试包含编号隔离、复制去重、手动编号、接入基线、撤销、忙碌状态、并发快照检查、
DXF 源文件保护、块基点与旋转缩放。CI 在 Windows/Linux、Python 3.10/3.12 上运行；
Linux 仅验证核心逻辑和 DXF 工具，不代表后台服务已支持 Linux。

有本机 OpenCAD 时可以运行可选的原生 DWG 往返测试：

```powershell
$env:OPENCAD_EXE = "D:\Program Files\Open CAD Studio\OpenCADStudio.exe"
python -m unittest discover -s tests -v
```

首次本机定制版曾对 9,324 个图块完成保存重开和属性检查，并在 GUI 面板点击插入验证了
自动标号。开源版另有独立的合成图形测试；第三方符号全集和用户图纸不随程序源码包分发。

配套的 **9,028 个 QET 中文符号和 296 个 P&ID 中文符号**现已按各自许可证作为独立附件提供：
[中文图库下载及使用说明](libraries/README.md)。它们不属于 MIT 程序源码包。

## 协议与许可

代码采用 [MIT](LICENSE)。项目独立开发，与 Open CAD Studio 官方没有隶属关系。
参考接口：[OpenCAD 官方 Automation API](https://github.com/HakanSeven12/OpenCADStudio/blob/main/docs/automation/API-SPEC.md)。
QElectroTech、ISO 图集或其他符号文件遵循各自来源许可证；本仓库不重新授权这些文件，图库独立分发。
没有运行日志、图纸、令牌或个人配置随源码上传。
