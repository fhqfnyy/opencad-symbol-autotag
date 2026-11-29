# 中文 DXF 图库下载

配套图库作为独立 Release 附件分发，不进入代码的 Git 历史。

[下载两套图库与 SHA256 校验文件](https://github.com/fhqfnyy/opencad-symbol-autotag/releases/tag/libraries-2026.11.29.2)

| 图库包 | 数量 | 来源及许可 |
| --- | ---: | --- |
| QET-Chinese-DXF-9028-20261129-stylefix.zip | 9,028 | QElectroTech 元件集合，提交 `661f5e9c`；保留完整 `ELEMENTS.LICENSE`，其中含 CC BY 3.0 和上游附加说明 |
| ISO10628-PID-Chinese-DXF-296-20261129-stylefix.zip | 296 | Steven Baltakatei Sandoval 的公开 P&ID 图集整理版；CC BY-SA 4.0 |

每个包包含：修复过首次插入问题的 DXF、中文离线检索页、SVG 预览、中文目录、来源及作者记录、
便携编号规则，以及原始来源文件。图块采用模型空间图元 + ATTDEF，匹配插件 0.1.1 及以上版本。

样式修复版让文字随块和图层变色，清除覆盖图层颜色的真彩黑色；属性使用预置默认值，使“非门”等带附加属性的符号可以一次落点完成插入。

## 使用

1. 安装自动编号插件，下载并解压图库包。
2. 各自在图库包目录执行 `install-rules.ps1`，将编号规则合并进默认配置；保留已有前缀并备份配置。
3. 在 OpenCAD **Libraries** 中选择包内的 `图形库` 目录。也可把两个包的 `01_...`、`02_...`
   文件夹复制到同一个自定义图库目录，再在 Libraries 中选择该目录。
4. 双击包内 `中文图库索引.html` 可以离线搜索、预览并打开对应 DXF。

若使用自定义编号配置，可手动指定：

```powershell
python import_rules.py --package . --config "D:\CAD\my-rules.json"
```

这些包已经准备好，不必再次执行 `prepare-library`。只复制 DXF 而不导入对应规则，插件不会知道
全部规范块名与类型前缀。第一次接入时不会修改图内原有元件；之后的插入触发编号。

## 许可边界

仓库的 MIT 许可适用于本项目程序，不替代图库许可证。
QET 包完整保留上游禁止以相关文件作为机器学习模型样本数据等原始说明，不能把它标成无条件 MIT 图库。
P&ID 包是公开绘制的图集和派生 DXF，不包含 ISO 标准正文，也不表示 ISO 认证。

QET 作者信息保存在 `manifest.json` 的原始来源字段及原始元件集合归档中。
P&ID 作者为 Steven Baltakatei Sandoval，来源为 [Wikimedia Commons 图集](https://commons.wikimedia.org/wiki/File:ISO_10628-2_2012_Symbols_Sheet_1.svg)。
修改包括中文命名分类、矢量格式转换/提取、添加编号属性及单层入库结构；修改者 `fhqfnyy`，2026-11-29。

不包含个人工程图纸、机器账号配置、会话令牌、运行日志或本机绝对路径。
