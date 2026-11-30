import hashlib
import importlib.util
import json
import os
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import zipfile

spec = importlib.util.spec_from_file_location("bundle_installer", Path(__file__).resolve().parents[1] / "bundle/install_bundle.py")
installer = importlib.util.module_from_spec(spec)
spec.loader.exec_module(installer)


class BundleInstallTests(unittest.TestCase):
    def test_reinstall_reuses_identical_interpreter_files(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory); source=root/"source"; target=root/"target"
            source.mkdir(); target.mkdir()
            (source/"python312.dll").write_bytes(b"same runtime")
            (target/"python312.dll").write_bytes(b"same runtime")
            with patch.object(installer.shutil,"copy2") as copy:
                installer.copy_runtime(source,target)
                copy.assert_not_called()

    def test_archive_paths_cannot_escape_destination(self):
        with tempfile.TemporaryDirectory() as directory:
            for name in ["../escape", "C:/escape", "/absolute", "a/../../escape", "a\\escape"]:
                with self.subTest(name=name), self.assertRaises(ValueError):
                    installer.safe_target(Path(directory), name)

    def test_modified_library_is_preserved_before_any_extraction(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory); library=root/"library"; library.mkdir()
            existing=library/"pump.dxf"; existing.write_bytes(b"user drawing")
            with zipfile.ZipFile(root/"symbols.zip","w") as archive:
                archive.writestr("metadata.txt","not installed on failure")
                archive.writestr("图形库/pump.dxf",b"package drawing")
            with self.assertRaises(ValueError):
                installer.unpack_libraries(root,{"libraries":[{"kind":"pid","archive":"symbols.zip"}]},library,root/"data")
            self.assertEqual(existing.read_bytes(),b"user drawing")
            self.assertFalse((root/"data").exists())

    def test_payload_corruption_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory); file=root/"runtime.dll"; file.write_bytes(b"expected")
            (root/"payload.json").write_text(json.dumps({"sha256":{"runtime.dll":hashlib.sha256(b"expected").hexdigest()},"libraries":[]}),encoding="utf-8")
            installer.verify_payload(root)
            file.write_bytes(b"changed")
            with self.assertRaises(ValueError): installer.verify_payload(root)

    @unittest.skipUnless(os.name == "nt", "Windows installer preflight")
    def test_running_cad_blocks_install_before_backups_or_writes(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory); host=root/"host"; host.mkdir(); (host/"OpenCADStudio.exe").write_bytes(b"fixture")
            args=SimpleNamespace(host_dir=host,library_dir=root/"library",settings_dir=root/"settings",data_dir=root/"data",dry_run=False)
            with patch.object(installer,"verify_payload",return_value={}), patch.object(installer.subprocess,"run",return_value=SimpleNamespace(stdout="OpenCADStudio 2026.47\n")), patch.object(installer,"running_opencad",return_value=[123]):
                with self.assertRaises(RuntimeError): installer.install(args)
            self.assertFalse(args.data_dir.exists())
            self.assertFalse(args.library_dir.exists())

    @unittest.skipUnless(os.name == "nt", "Windows installer preflight")
    def test_other_host_version_is_preserved(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory); (root/"OpenCADStudio.exe").write_bytes(b"fixture")
            args=SimpleNamespace(host_dir=root,library_dir=root/"library",data_dir=root/"data",dry_run=False)
            with patch.object(installer,"verify_payload",return_value={}), patch.object(installer.subprocess,"run",return_value=SimpleNamespace(stdout="OpenCADStudio 2026.48\n")):
                with self.assertRaises(ValueError): installer.install(args)
            self.assertEqual((root/"OpenCADStudio.exe").read_bytes(),b"fixture")


if __name__=="__main__": unittest.main()
