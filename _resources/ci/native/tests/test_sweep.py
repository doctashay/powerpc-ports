import importlib.util
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("inventory", ROOT / "inventory.py")
inventory = importlib.util.module_from_spec(spec)
spec.loader.exec_module(inventory)


class InventoryTests(unittest.TestCase):
    def test_only_tracked_portfiles_are_selected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            subprocess.run(["git", "init", "-q", directory], check=True)
            for name in ["archivers/zlib/Portfile", "graphics/libpng/Portfile",
                         "_resources/fixtures/nested/Portfile", "local/untracked/Portfile"]:
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("PortSystem 1.0\n")
            subprocess.run(["git", "add", "archivers", "graphics", "_resources"], cwd=root, check=True)
            self.assertEqual(inventory.port_directories(root), ["archivers/zlib", "graphics/libpng"])

    def test_unknown_or_traversing_selections_fail(self):
        for selection in ["../Portfile", "archivers/no-such-port", ""]:
            with self.assertRaises(ValueError):
                inventory.select_ports(["archivers/zlib"], selection)

    def test_all_and_explicit_selection(self):
        ports = ["archivers/zlib", "graphics/libpng"]
        self.assertEqual(inventory.select_ports(ports, "all"), ports)
        self.assertEqual(inventory.select_ports(ports, "graphics/libpng,graphics/libpng"), ports[1:])


class IndexTests(unittest.TestCase):
    def execute_tcl(self, arguments):
        executable = shutil.which("tclsh")
        if executable:
            result = subprocess.run([executable, str(ROOT / "index-ports.tcl"), *map(str, arguments)],
                                    text=True, capture_output=True)
            if result.returncode:
                raise RuntimeError(result.stderr)
        else:
            import tkinter
            interpreter = tkinter.Tcl()
            interpreter.setvar("argv", interpreter.call("list", *map(str, arguments)))
            try:
                interpreter.call("source", str(ROOT / "index-ports.tcl"))
            except tkinter.TclError as error:
                raise RuntimeError(str(error)) from error
            finally:
                interpreter.eval('foreach channel [chan names] {if {$channel ni {stdin stdout stderr}} {close $channel}}')

    def run_index(self, directory, content):
        root = Path(directory)
        (root / "PortIndex").write_text(content, encoding="utf-8", newline="\n")
        (root / "expected.txt").write_text("archivers/zlib\ngraphics/libpng\n")
        self.execute_tcl([root / "PortIndex", root / "expected.txt", root / "ports.tsv", root / "missing.txt"])
        return (root / "ports.tsv").read_text(), (root / "missing.txt").read_text()

    @staticmethod
    def record(name, directory, extra=""):
        body = f"name {name} portdir {directory} description {{Unicode café\ntext}} {extra}".strip()
        return f"{name} {len(body) + 1}\n{body}\n"

    def test_subports_unicode_and_missing_portfiles(self):
        content = self.record("zlib", "archivers/zlib") + self.record("minizip", "archivers/zlib")
        content += self.record("unrelated", "devel/other")
        with tempfile.TemporaryDirectory() as directory:
            ports, missing = self.run_index(directory, content)
            self.assertEqual(ports, "minizip\tarchivers/zlib\nzlib\tarchivers/zlib\n")
            self.assertEqual(missing, "graphics/libpng\n")

    def test_truncated_index_is_not_a_partial_pass(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(RuntimeError):
                self.run_index(directory, "zlib 1000\nname zlib\n")

    def test_duplicate_and_unsafe_names_fail(self):
        record = self.record("zlib", "archivers/zlib")
        for content in [record + record, self.record("--help", "archivers/zlib")]:
            with tempfile.TemporaryDirectory() as directory:
                with self.assertRaises(RuntimeError):
                    self.run_index(directory, content)


if __name__ == "__main__":
    unittest.main()
