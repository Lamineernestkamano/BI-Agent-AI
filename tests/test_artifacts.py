import tempfile
import unittest
from pathlib import Path

from biai_core.adapters.local.artifacts import LocalArtifactStore
from biai_core.contracts.artifacts import ArtifactStore, StoredArtifact


class TestLocalArtifactStore(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name) / "artifacts"
        self.store = LocalArtifactStore(self.root)

    def test_roundtrip_is_isolated_by_workspace(self):
        self.assertIsInstance(self.store, ArtifactStore)
        first = self.store.write_bytes("ws-a", "datasets/d1/data.bin", b"alpha")
        self.store.write_bytes("ws-b", "datasets/d1/data.bin", b"beta")
        self.assertEqual(first, StoredArtifact("ws-a", "datasets/d1/data.bin", 5))
        self.assertEqual(self.store.read_bytes("ws-a", "datasets/d1/data.bin"), b"alpha")
        self.assertEqual(self.store.read_bytes("ws-b", "datasets/d1/data.bin"), b"beta")
        self.assertTrue(self.store.exists("ws-a", "datasets/d1/data.bin"))

    def test_write_is_atomic_and_overwrites_without_leftovers(self):
        self.store.write_bytes("ws", "table.bin", b"old")
        result = self.store.write_bytes("ws", "table.bin", b"new-content")
        self.assertEqual(self.store.read_bytes("ws", "table.bin"), b"new-content")
        self.assertEqual(result.size_bytes, 11)
        files = [path.name for path in (self.root / "ws").rglob("*") if path.is_file()]
        self.assertEqual(files, ["table.bin"])

    def test_rejects_workspace_and_key_traversal(self):
        bad_workspaces = ("", "../ws", "ws/sub", "ws\\sub", "C:ws", "a" * 65)
        bad_keys = ("", "/abs", "../escape", "a/../../b", "a\\b", "C:evil", "a//b", ".hidden", "a/")
        for workspace_id in bad_workspaces:
            with self.subTest(workspace=workspace_id, op="write"), self.assertRaises(ValueError):
                self.store.write_bytes(workspace_id, "valid.bin", b"x")
            with self.subTest(workspace=workspace_id, op="read"), self.assertRaises(ValueError):
                self.store.read_bytes(workspace_id, "valid.bin")
            with self.subTest(workspace=workspace_id, op="exists"), self.assertRaises(ValueError):
                self.store.exists(workspace_id, "valid.bin")
        for key in bad_keys:
            with self.subTest(key=key, op="write"), self.assertRaises(ValueError):
                self.store.write_bytes("ws", key, b"x")
            with self.subTest(key=key, op="read"), self.assertRaises(ValueError):
                self.store.read_bytes("ws", key)
            with self.subTest(key=key, op="exists"), self.assertRaises(ValueError):
                self.store.exists("ws", key)
        self.assertEqual([path for path in self.root.rglob("*") if path.is_file()], [])
        self.assertFalse((self.root.parent / "escape").exists())

    def test_missing_key_reads_raise_file_not_found(self):
        with self.assertRaises(FileNotFoundError):
            self.store.read_bytes("ws", "missing.bin")
        self.assertFalse(self.store.exists("ws", "missing.bin"))
