"""Regression tests for desktop toolchain selection without installed vendor JDKs."""

from contextlib import redirect_stdout
from io import StringIO
from itertools import islice
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import java_tools


class JavaDiscoveryTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.configured = self.write_java("JAVA_HOME")
        self.path1 = self.write_java("PATH-1")
        self.path2 = self.write_java("PATH-2")

    def write_java(self, directory):
        executable = java_tools.java_in(self.root / directory)
        executable.parent.mkdir(parents=True)
        executable.touch()
        return executable

    def test_scan_all_path_entries_after_java_home(self):
        with patch.dict(os.environ, {"JAVA_HOME": f'"{self.root / "JAVA_HOME"}"'}):
            with patch.object(os, "get_exec_path", return_value=[
                str(self.path1.parent), str(self.path2.parent),
            ]):
                candidates = list(islice(java_tools.java_candidates(None), 3))
        self.assertEqual(candidates, [
            (self.configured, "JAVA_HOME"), (self.path1, "PATH"), (self.path2, "PATH"),
        ])

    def test_explicit_home_uses_mac_bundle_layout_without_falling_back(self):
        java = self.write_java("Temurin.jdk/Contents/Home")
        self.assertEqual(list(java_tools.java_candidates(self.root / "Temurin.jdk")), [
            (java, "--jdk-home"),
        ])

    def test_deduplicates_failed_installation_and_accepts_newer_jdk(self):
        candidates = [
            (self.configured, "JAVA_HOME"),
            (self.configured, "PATH"),
            (self.path1, "PATH"),
            (self.path2, "PATH"),
        ]
        selected = object()
        logs = StringIO()
        with patch.object(java_tools, "java_candidates", return_value=iter(candidates)):
            with patch.object(java_tools, "java_identity", side_effect=[
                (self.configured.parent.parent, 21, "21.0.13"),
                (self.path1.parent.parent, 30, "30-ea"),
                (self.path2.parent.parent, 17, "17.0.19"),
            ]):
                with patch.object(java_tools, "probe_jdk", side_effect=[
                    subprocess.TimeoutExpired("javac", 20), selected,
                ]) as probe, redirect_stdout(logs):
                    result = next(java_tools.discover_jdks())
        self.assertIs(result, selected)
        self.assertEqual(probe.call_count, 2)
        probe.assert_called_with(self.path1.parent.parent, 30, "30-ea", "PATH")
        self.assertIn("Incompatible Java candidate", logs.getvalue())

    def test_version_filter_leaves_only_requested_candidate_for_probing(self):
        candidates = [(self.configured, "JAVA_HOME"), (self.path1, "PATH")]
        selected = object()
        with patch.object(java_tools, "java_candidates", return_value=iter(candidates)):
            with patch.object(java_tools, "java_identity", side_effect=[
                (self.configured.parent.parent, 21, "21.0.13"),
                (self.path1.parent.parent, 26, "26.0.2"),
            ]):
                with patch.object(java_tools, "probe_jdk", return_value=selected) as probe:
                    with redirect_stdout(StringIO()):
                        result = next(java_tools.discover_jdks(java_version=26))
        self.assertIs(result, selected)
        probe.assert_called_once_with(self.path1.parent.parent, 26, "26.0.2", "PATH")

    def test_compiler_module_fallback_uses_the_same_java(self):
        home = self.configured.parent.parent
        compiler = java_tools.compiler_for(home, self.configured, {"jdk.compiler"})
        self.assertEqual(compiler, (self.configured, "-m", "jdk.compiler/com.sun.tools.javac.Main"))

    def test_compiler_symlink_to_another_installation_is_not_used(self):
        home = self.configured.parent.parent
        compiler = self.path1.parent / java_tools.executable_name("javac")
        compiler.touch()
        try:
            (self.configured.parent / compiler.name).symlink_to(compiler)
        except OSError as exc:
            self.skipTest(f"symlinks are unavailable: {exc}")
        self.assertIsNone(java_tools.tool_in(home, "javac"))


if __name__ == "__main__":
    unittest.main()
