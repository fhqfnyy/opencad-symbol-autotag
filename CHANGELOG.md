# Changelog

## 0.2.4 (native)

- Keep the category tree and symbol gallery in one docked panel; reject the two-panel split.
- Add the host renderer patch (`native/host-scroll/split-scroll.patch`) for per-column scrolling.
- Document the Windows `dxcompiler.dll` startup crash and its fix for self-built hosts.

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
