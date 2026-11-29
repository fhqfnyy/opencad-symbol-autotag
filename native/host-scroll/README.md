# 单面板内的双栏滚动支持

分类树和符号浏览始终属于 `ocsl_library` 一个原生停靠面板。两栏各有一个限定高度的滚动容器，滚轮按鼠标所在的栏处理。没有第二个窗口或第二个停靠面板。

OpenCAD 2026.47 / API 28 的原始渲染器会在整个表单外包一个滚动区，不能单凭插件 DLL 实现局部滚动。本目录补丁针对官方源代码提交 `8e5f39f6ee0468a7e29260d57b5390d7d01207e8`，只改变原生表单面板的布局：当表单的唯一顶层控件是包含多个 Column 的 Row 时，每个 Column 独立滚动，外层不再滚动。其余面板保留原来的渲染路径。

## 构建

从官方仓库取得上述提交，在源代码根目录应用 `split-scroll.patch`，然后按 OpenCAD 官方 Windows 构建步骤运行：

```powershell
git apply split-scroll.patch
cargo build --release --bin OpenCADStudio
```

如果 Windows 构建提示 wgpu-hal 的 ID3D12Device 类型不一致，应在 Cargo.lock 的 gpu-allocator 0.28.0 依赖项中将 `windows 0.58.0` 统一为 `windows 0.62.2`（该版本符合它的依赖范围）；保留其他库需要的 Windows 版本。也可以直接运行 `cargo build`，本仓库的 `dev` profile 已设置 `opt-level = 2`。

### Windows 上的 dxcompiler.dll 依赖（实测）

自编译的宿主通过 `LoadLibrary` 加载 `dxcompiler.dll`。如果可执行文件所在目录没有该文件，Windows 会按 PATH 顺序去其他软件的安装目录里找。实测 PATH 中的 `dxcompiler.dll 1.8.2505.0` 在启动后触发 **非法指令崩溃（退出码 132，异常 `c000001d`，故障模块 dxcompiler.dll）**，界面根本不会出现。

解决办法：把一个兼容的旧版本（实测 `1.7.2308.0` 可用）复制到 `OpenCADStudio.exe` 同一目录，DLL 搜索优先级高于 PATH；也可设置 `WGPU_BACKEND=dx12` 明确后端。启动日志出现 `[gpu] backend: dx12 (...)` 并成功加载插件，即表示该问题已排除。

## 验证结果（2026-11-29）

在 2026.47 补丁版宿主 + 插件 0.2.4 上实测：分类树展开到超出面板高度后，滚轮停在左栏滚动只改变左栏内容（右栏 0 像素变化）；滚轮停在右栏滚动只改变右栏内容（左栏内容不变，仅鼠标悬停高亮行变化）。两栏始终共享同一个标题、停靠位置和 `OCSL_LIBRARY` 入口。

部署到已安装的 OpenCAD 时，把构建出的 `OpenCADStudio.exe` 与兼容的 `dxcompiler.dll` 一起放入安装目录；原版 exe 建议重命名保留为 `.bak`。运行中的实例不受影响，重新启动软件后生效。

保留原版程序的备份，使用构建后的程序加载本插件。无需修改 DXF、符号索引、自动编号服务或 API 的序列化格式。单独更新 DLL 不会给未打补丁的宿主增加双栏滚动能力。

补丁代码按 OpenCAD 项目的 GPL-3.0 许可提供。
