"""Offline regression checks for the installed Hermes plugin contract."""
import importlib.util
from pathlib import Path
import unittest
from unittest.mock import patch
import tempfile
import os

spec = importlib.util.spec_from_file_location("compat_plugin", Path(__file__).with_name("__init__.py"))
plugin = importlib.util.module_from_spec(spec)
spec.loader.exec_module(plugin)

class CompatibilityTests(unittest.TestCase):
    def test_thin_delegation_is_blocked(self):
        self.assertEqual(plugin._pre_tool_call("delegate_task", {"goal": "Fix it"})["action"], "block")
    def test_single_and_parallel_briefs_are_preserved_and_idempotent(self):
        task = {"goal": "Verify all local unit tests and report failures", "context": "Only read the repository"}
        one = plugin._pre_tool_call("delegate_task", task)
        self.assertEqual(one["action"], "modify")
        self.assertIn(task["context"], one["args"]["context"])
        self.assertEqual(plugin._with_contract(one["args"]["context"]), one["args"]["context"])
        batch = plugin._pre_tool_call("delegate_task", {"tasks": [task]})
        self.assertEqual(batch["args"]["tasks"][0]["goal"], task["goal"])
        self.assertIn(plugin.MARK, batch["args"]["tasks"][0]["context"])
        self.assertIsNone(plugin._pre_tool_call("terminal", task))
