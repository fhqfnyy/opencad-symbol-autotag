# Changelog

## 0.1.1

- Fix first-click `Block already exists` errors when the DXF filename matches a nested definition.
- Fix missing P&ID identifiers caused by an outer file wrapper hiding inner attributes.
- Prepare palette-compatible model-space geometry plus ATTDEF, with canonical filenames.
- Add a native regression for the actual model-space-as-block import and numbering path.

## 0.1.0

- Publish the standalone Open CAD Studio automatic symbol identifier observer.
- Add per-drawing/per-prefix numbering, duplicate-copy handling and native block attributes.
- Add configurable Chinese management GUI and non-destructive DXF library preparation.
- Add per-user Windows install/uninstall scripts, tests and CI.
- Preserve existing drawings on attach; document undo and compatibility boundaries.
