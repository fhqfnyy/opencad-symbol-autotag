# OpenCAD 内部中文树形图库插件

Windows Open CAD Studio 2026.47 / 插件 API 28。界面由宿主绘制，位于软件内部的“中文专业符号图库”选项卡和可停靠面板；不启动独立图库窗口。

- 展开分类树，按名称、块名或类型代号搜索。
- 默认每页 48 个、三列紧凑显示；可切换 24/48/96 个，选择会保留到下次启动。页内可滚动浏览。
- 分类树和符号浏览在同一个面板内左右排列；配合 [宿主局部滚动补丁](host-scroll/README.md)，两栏可用滚轮独立滑动。原版宿主只支持整个面板滚动。
- 保留分类树和符号缩略图，不再显示右侧大图预览。
- 点击缩略图下的符号名称，立即进入 OpenCAD 原生插入预览；在绘图区点击一次放置，Esc 取消。
- 预设比例 1、旋转角 0，保留库内接线点。插件在放置后直接生成 P1、M1、KM1 等编号，也支持位于“图库资料”目录内的工作图纸。后台编号服务继续负责其他插入方式及复制操作。
- 图库文件按模型空间普通图元和 ATTDEF 导入，不依赖同名内部块。
- 符号内文字继承插入块和图层颜色，清除固定真彩黑色。旧图已缓存的图库块也会在调用时修复。
- 其他属性使用默认值完成插入，避免“非门”等符号停在属性提示中；放置后仍可编辑属性。

## 安装

推荐 [0.2.5 完整安装包](https://github.com/fhqfnyy/opencad-symbol-autotag/releases/tag/native-v0.2.5)：解压后关闭 OpenCAD，双击 `一键安装.cmd`。包含专用 Python、9324 个符号和必要的宿主修复；可复用有效的现有图库。[详细说明](../bundle/README.zh-CN.md)。下面是仅部署 DLL 的手动方式。

下载并解压本仓库的原生插件安装包，同时解压配套 QET 与 ISO10628 图库包。需要 Windows Python 3.10 或更新版本，插入桥只使用标准库。

```powershell
python native/install.py --dll native/opencad_symbol_library.dll `
  --library 'D:\Libraries\QET中文电气图库\manifest.json' `
  --library 'D:\Libraries\ISO10628中文PID图库\manifest.json'
```

也兼容本机历史版的“元件清单.json”及相邻 SVG 预览目录。安装器不改写图库 DXF；配置有备份。若更新 DLL 时提示被占用，先保存并退出所有 OpenCAD 窗口，再运行安装器。

重新打开 OpenCAD，点击“中文专业符号图库 → 树形图库”，或输入 `OCSL_LIBRARY`。宿主的自动化接口需要已启用。已打开的旧窗口需在保存图纸后重新打开，才能载入新版界面。

安装目录是 `%APPDATA%\OpenCADStudio\plugins\fhqfnyy.symbol_library`。DLL、原生面板声明、SVG 缓存、配置及无窗口插入桥都位于此处。插入桥根据插件进程的父进程定位对应 OpenCAD，不将符号发送到另一软件窗口。

## 编译与许可

```powershell
cargo build --release --manifest-path native/Cargo.toml
```

SDK 固定为 OpenCAD 官方提交 `8e5f39f6ee0468a7e29260d57b5390d7d01207e8`，对应 API 28 和 acadrust `14f7da106cdd20fac94ffbdc238e3012bbe4a553`。本机验证包括 DLL 加载、分类搜索、原生插入预览、单击放置、取消及 P&ID/电气自动编号。

本目录 Rust 原生插件使用 GPL-3.0-only（见 LICENSE），与其依赖的 ocs_plugin_api 一致。Python 自动编号和插入桥仍采用仓库 MIT 许可；图库分别遵循其自身附带的来源和许可证。
