"""Create the offline Windows package and its corresponding-source archive."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tomllib
import zipfile

VERSION = "0.2.5"
HOST_REV = "8e5f39f6ee0468a7e29260d57b5390d7d01207e8"
ICED_REV = "7dea84044e22dca45a2934f95c77bc8bb07c4707"


def digest(path):
    result=hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda:stream.read(1024*1024),b""):result.update(chunk)
    return result.hexdigest()


def zip_tree(folder, output):
    with zipfile.ZipFile(output,"w",zipfile.ZIP_DEFLATED,compresslevel=6,strict_timestamps=False) as archive:
        for file in sorted(folder.rglob("*")):
            if file.is_file(): archive.write(file,file.relative_to(folder).as_posix())
    with zipfile.ZipFile(output) as archive:
        if archive.testzip(): raise ValueError("Corrupt package: "+str(output))


def main():
    p=argparse.ArgumentParser()
    p.add_argument("--host-workspace",type=Path,required=True)
    p.add_argument("--host-exe",type=Path,required=True)
    p.add_argument("--native-dll",type=Path,required=True)
    p.add_argument("--native-build",type=Path,required=True)
    p.add_argument("--library-archive",type=Path,action="append",required=True)
    p.add_argument("--python-archive",type=Path,required=True)
    p.add_argument("--dxc-archive",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--registry-root",type=Path,default=Path.home()/".cargo/registry/src")
    p.add_argument("--runtime-only",action="store_true",help="Stage an installer for isolated tests")
    p.add_argument("--source-only",action="store_true",help="Rebuild source for an existing staged runtime")
    a=p.parse_args();repo=Path(__file__).resolve().parents[1];out=a.output.resolve();out.mkdir(parents=True,exist_ok=True)
    stage=out/f"OpenCAD-Symbol-Library-{VERSION}-Windows-x64"
    host=a.host_workspace/f"OpenCADStudio-{HOST_REV}"
    runtime=out/(stage.name+".zip")
    if a.source_only:
        if not runtime.is_file() or not (stage/"payload.json").is_file():
            raise FileNotFoundError("Stage a runtime before --source-only")
    else:
        if stage.exists(): raise FileExistsError("Use a fresh output/staging directory")
        stage.mkdir();print("Staging",stage,flush=True)
        shutil.copy2(repo/"bundle/install_bundle.py",stage/"install_bundle.py")
        cmd=(repo/"bundle/Install.cmd").read_text(encoding="utf-8").replace("\n","\r\n")
        (stage/"一键安装.cmd").write_bytes(cmd.encode("utf-8"))
        shutil.copy2(repo/"bundle/README.zh-CN.md",stage/"使用说明.md")
        shutil.copytree(repo/"native",stage/"native",ignore=shutil.ignore_patterns("target","__pycache__","*.pyc","Cargo.lock"))
        shutil.copytree(repo/"src/opencad_autotag",stage/"native/python/opencad_autotag",ignore=shutil.ignore_patterns("__pycache__","*.pyc"))
        shutil.copy2(repo/"LICENSE",stage/"native/python/LICENSE")
        shutil.copy2(a.native_dll,stage/"native/opencad_symbol_library.dll")
        (stage/"host").mkdir();shutil.copy2(a.host_exe,stage/"host/OpenCADStudio.exe")
        licenses=stage/"licenses";licenses.mkdir()
        host=a.host_workspace/f"OpenCADStudio-{HOST_REV}"
        for item in host.glob("LICENSE*"): shutil.copy2(item,licenses/("OpenCAD-"+item.name))
        with zipfile.ZipFile(a.dxc_archive) as archive:
            for name in ["bin/x64/dxcompiler.dll","bin/x64/dxil.dll"]:
                (stage/"host"/Path(name).name).write_bytes(archive.read(name))
            for name in archive.namelist():
                if Path(name).name.lower().startswith("license"):
                    (licenses/("DXC-"+Path(name).name)).write_bytes(archive.read(name))
        with zipfile.ZipFile(a.python_archive) as archive:
            archive.extractall(stage/"python")  # Official PSF archive only.
        # The patched Rust host links the MSVC runtime dynamically. Ship the
        # official redistributable DLLs beside it, not just beside Python.
        for name in ["vcruntime140.dll","vcruntime140_1.dll"]:
            shutil.copy2(stage/"python"/name,stage/"host"/name)
        (stage/"libraries").mkdir();libraries=[]
        for package in a.library_archive:
            with zipfile.ZipFile(package) as archive:
                metadata=json.loads(archive.read("manifest.json"))
            kind="qet" if metadata["count"]==9028 else "pid"
            shutil.copy2(package,stage/"libraries"/package.name)
            libraries.append({"kind":kind,"count":metadata["count"],"archive":"libraries/"+package.name})
        if sorted(x["count"] for x in libraries)!=[296,9028]: raise ValueError("Need both complete libraries")
        payload={"version":VERSION,"host_commit":HOST_REV,"iced_commit":ICED_REV,"libraries":libraries,
                 "third_party":{"python":{"version":"3.12.10","archive_sha256":digest(a.python_archive),
                     "url":"https://www.python.org/ftp/python/3.12.10/python-3.12.10-embed-amd64.zip"},
                     "dxc":{"version":"v1.7.2308","archive_sha256":digest(a.dxc_archive),
                     "url":"https://github.com/microsoft/DirectXShaderCompiler/releases/tag/v1.7.2308"}},"sha256":{}}
        for file in sorted(stage.rglob("*")):
            if file.is_file(): payload["sha256"][file.relative_to(stage).as_posix()]=digest(file)
        (stage/"payload.json").write_text(json.dumps(payload,ensure_ascii=False,indent=2),encoding="utf-8")
        runtime=out/(stage.name+".zip");zip_tree(stage,runtime);print("Runtime ZIP",runtime.stat().st_size,flush=True)
        if a.runtime_only: return

    # Include modified projects, pinned Git dependencies and every registry
    # source in the lockfiles, so the corresponding source is self-contained.
    source=out/f"OpenCAD-Symbol-Library-{VERSION}-Corresponding-Source.zip"
    dev=a.native_build.parent
    dependency_roots={
        str(dev/"opencaddocument-663bc3a1a2075f939eadafd7fb16683de39a473f").replace("\\","/"):
            "host/deps/HakanSeven12_opencaddocument-663bc3a1a2075f939eadafd7fb16683de39a473f",
        str(dev/"acadrust-14f7da106cdd20fac94ffbdc238e3012bbe4a553").replace("\\","/"):
            "host/deps/hakanaktt_acadrust-14f7da106cdd20fac94ffbdc238e3012bbe4a553",
    }
    def source_bytes(file,name):
        data=file.read_bytes()
        if file.name=="Cargo.toml":
            text=data.decode("utf-8")
            def relative(match):
                path=match.group(1).replace("\\","/")
                if path.startswith(a.host_workspace.as_posix()+"/"):
                    mapped="host/"+path[len(a.host_workspace.as_posix())+1:]
                elif path in dependency_roots: mapped=dependency_roots[path]
                else: return match.group(0)
                return 'path = "'+os.path.relpath(mapped,str(Path(name).parent)).replace("\\","/")+'"'
            text=re.sub(r'path\s*=\s*"([^"]+)"',relative,text)
            if name=="plugin/native/Cargo.toml":
                text=text.replace('git = "https://github.com/HakanSeven12/OpenCADStudio", rev = "'+HOST_REV+'"','path = "../../native-sdk"')
            data=text.encode("utf-8")
        return data
    def allowed(file,base):
        rel=file.relative_to(base)
        return file.is_file() and not any(x in {"target",".git","__pycache__","node_modules"} for x in rel.parts) and not file.name.endswith((".bak",".pyc"))
    with zipfile.ZipFile(source,"w",zipfile.ZIP_DEFLATED,compresslevel=6,strict_timestamps=False) as archive:
        for base,prefix in [(host,"host/"+host.name),(a.host_workspace/"deps","host/deps"),(dev/"sdk","native-sdk")]:
            count=0
            for file in sorted(base.rglob("*")):
                if not allowed(file,base): continue
                name=prefix+"/"+file.relative_to(base).as_posix()
                archive.writestr(name,source_bytes(file,name));count+=1
            print("Source",prefix,count,"files",flush=True)
        names=subprocess.check_output(["git","-C",str(repo),"ls-files"],text=True).splitlines()
        for rel in names:
            file=repo/rel
            if file.is_file(): archive.writestr("plugin/"+rel,source_bytes(file,"plugin/"+rel))
        archive.write(a.native_build/"Cargo.lock","plugin/native/Cargo.lock")
        archive.write(dev/"Cargo.host.lock","Cargo.host.lock")
        registry={}
        for lock in [host/"Cargo.lock",a.native_build/"Cargo.lock"]:
            for package in tomllib.loads(lock.read_text(encoding="utf-8"))["package"]:
                if package.get("source","").startswith("registry+"):
                    registry[(package["name"],package["version"])]=package
        for (name,version),package in sorted(registry.items()):
            candidates=list(a.registry_root.glob("*/"+name+"-"+version))
            if not candidates: raise FileNotFoundError("Fetch the locked source first: "+name+"-"+version)
            base=candidates[0]
            checksum_file=base/".cargo-checksum.json"
            if checksum_file.exists():
                checksum=json.loads(checksum_file.read_text(encoding="utf-8"))
                if checksum.get("package")!=package["checksum"]: raise ValueError("Registry checksum mismatch: "+name)
            file_checksums={}
            for file in sorted(base.rglob("*")):
                if file.is_file() and file.name not in {".cargo-ok",".cargo-checksum.json"}:
                    relative=file.relative_to(base).as_posix()
                    archive.write(file,"vendor/"+name+"-"+version+"/"+relative)
                    file_checksums[relative]=digest(file)
            # Recent Cargo caches omit this file; vendored directory sources
            # need it, including each file hash and the original lock checksum.
            archive.writestr("vendor/"+name+"-"+version+"/.cargo-checksum.json",
                             json.dumps({"files":file_checksums,"package":package["checksum"]},sort_keys=True))
        archive.writestr(".cargo/config.toml",'[source.crates-io]\nreplace-with = "vendored-sources"\n[source.vendored-sources]\ndirectory = "vendor"\n')
        print("Vendored registry sources",len(registry),flush=True)
        readme=f'''# Corresponding source / 对应源码 {VERSION}

Host: OpenCADStudio {HOST_REV}; iced: {ICED_REV}.
All pinned Git dependencies, modified sources, registry crates, their licenses, and Cargo locks are included.
The vendored-sources configuration supports offline Cargo builds. No private configurations or drawings are included.

Windows prerequisites: Rust MSVC toolchain, Visual Studio C++ build tools and Windows SDK.
The tested host uses the dev profile with OpenCADStudio and ocs_plugin_api explicitly optimized at level 2.
Run Build-Source.cmd. Host output is under host/{host.name}/target/debug;
plugin output is under plugin/native/target/release. The official DXC and Python binaries
are unmodified third-party runtime dependencies; their licenses and upstream links are in the runtime package.

Source directories preserve GPL/MIT/Apache and other original dependency licenses.
Project: https://github.com/fhqfnyy/opencad-symbol-autotag
'''
        archive.writestr("README.md",readme)
        script=f'''@echo off
set RUST_MIN_STACK=67108864
set SOURCE_ROOT=%~dp0
cd /d "%SOURCE_ROOT%host\\{host.name}"
cargo rustc --offline --bin OpenCADStudio -- -C link-arg=/STACK:16777216
if errorlevel 1 exit /b 1
cd /d "%SOURCE_ROOT%plugin"
cargo build --offline --release --manifest-path native/Cargo.toml
'''
        archive.writestr("Build-Source.cmd",script.replace("\n","\r\n"))
    with zipfile.ZipFile(source) as archive:
        if archive.testzip(): raise ValueError("Corrupt source archive")
    (out/"SHA256SUMS.txt").write_text("".join(digest(f)+"  "+f.name+"\n" for f in [runtime,source]),encoding="utf-8")
    print("Source ZIP",source.stat().st_size,flush=True)


if __name__=="__main__": main()
