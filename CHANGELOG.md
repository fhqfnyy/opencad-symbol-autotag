# Changelog

## 0.2.5 (native bundle)

- Publish an offline Windows installer with private Python, both Chinese libraries, the patched host and official DXC runtime.
- Validate checksums, preserve existing libraries, back up the host/plugin, and refuse installation over a running CAD session or another host version.
- Include corresponding host, iced, native SDK, dependency and plugin sources with portable Cargo paths.

## Performance fix (2026-11-30)

- Retain SVG trees measured by layout even when their previews are clipped off screen, preventing reparsing on every frame of a large gallery page.
- Enable optimization for the native host and plugin API instead of the dev profile's package override at level 0.
- Add an opt-in compact host state for background numbering, excluding panel controls and embedded SVG previews.
- Use compact state for polling and revision/busy checks, retaining per-document numbering safeguards and the single panel's independent column scrolling.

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
