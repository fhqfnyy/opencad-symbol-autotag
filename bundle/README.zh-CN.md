# OpenCAD 中文专业图库完整安装包 0.2.5

适用：Windows x64、已安装 Open CAD Studio 2026.47。自带专用 Python，不需要另外安装 Python、pip 或编译工具。

1. 下载完整安装 ZIP，先全部解压到一个普通目录。
2. 保存图纸，关闭所有 OpenCAD 窗口。
3. 双击 `一键安装.cmd`。如安装目录需要管理员权限，右键以管理员身份运行。
4. 打开 OpenCAD，点击“中文专业符号图库 → 树形图库”，也可输入 `OCSL_LIBRARY`。

包含 QET 中文电气 9028 个、ISO10628 中文 P&ID 296 个符号，共 9324 个；同一面板内分类树与图库各自滚动，24/48/96 每页，原生放置和文字符号自动编号。包含大页预览缓存、主程序优化及轻量编号轮询修复。安装脚本只在安装时运行，使用图库仍在 CAD 软件内部完成。

图库优先放在已有的 `H:\常用软件\CAD\OPENCAD\图形库`；没有该目录时使用当前用户 LocalAppData 下的 `OpenCADSymbolLibrary\图形库`。检测到完整、有效的已有图库配置时，复用图块、预览和编号前缀，不重复复制。已有不同内容的同名图块会阻止覆盖。

OpenCAD 2026.47 原版接口不支持面板内独立滚动，旧渲染器也存在大页缓存问题，因此完整包会在备份后更新该版本的主程序和随附图形依赖。不会自动降级其他版本；不操作用户 DWG/DXF 图纸。不要只将 DLL 拖入插件管理器后就认为性能修复已经安装。

## 自定义目录或只检查

```bat
python\python.exe -X utf8 install_bundle.py --dry-run
python\python.exe -X utf8 install_bundle.py --host-dir "D:\Program Files\Open CAD Studio" --library-dir "H:\常用软件\CAD\OPENCAD\图形库"
```

备份位于 `%LOCALAPPDATA%\OpenCADSymbolLibrary\backups\时间戳`，安装记录为同目录上级的 `installation.json`。回退时先关闭 OpenCAD，从备份的 `host` 和 `plugin` 目录分别恢复原主程序文件和原插件目录。图库文件和图纸无需删除。

自带 Python 会复制到用户数据目录，安装完成后可以删除下载包和解压目录。后台编号会添加当前用户登录启动项；检测到原有“OpenCAD符号自动编号”服务时保留该服务，避免同时运行两套编号器。

## 校验、来源与许可

`SHA256SUMS.txt` 校验发布资产，`payload.json` 校验包内运行文件及图库压缩包。所有下载来自官方 Python、Microsoft DirectXShaderCompiler，以及本项目已有的图库版本。

- OpenCAD、原生插件和修复：GPL-3.0；Python 插入桥/编号器：MIT。
- 自带 Python、DXC 和各图库的许可证保留在 `licenses`、`python` 及图库包内。
- 同一 Release 的 `OpenCAD-Symbol-Library-0.2.5-Corresponding-Source.zip` 提供已修改宿主、iced、依赖和插件的对应源码及构建说明。
- 项目：https://github.com/fhqfnyy/opencad-symbol-autotag

空白图中 96 项页面持续接口测试中位延迟由约 268 ms 降为约 2 ms；这是主线程响应测试，不代表大型图纸的绘图帧率。
