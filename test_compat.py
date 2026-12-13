"""Offline regression checks for the installed Hermes plugin contract."""
import importlib.util
import json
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

    def test_empty_context_and_filler_do_not_rescue_thin_goals(self):
        for task in ({"goal": "Review", "context": "ok"}, {"goal": "  ", "context": "x" * 80},
                     {"goal": "Do it", "context": plugin.CONTRACT}, {"goal": "x" * 90},
                     {"goal": None}, {"goal": "Fix it", "context": {}}, "bad"):
            with self.subTest(task=task):
                result = plugin._pre_tool_call("delegate_task", {"tasks": [task]})
                self.assertEqual(result["action"], "block")
                self.assertNotIn(str(task), result["message"])

    def test_compact_specific_tasks_and_native_control(self):
        for task in ({"goal": "Inspect src/main.py", "context": "Read only. Report regressions with evidence."},
                     {"goal": "Audit src/api.py", "output_schema": {"type": "object"}},
                     {"goal": "Compare the two documented APIs and return a compatibility table."}):
            with self.subTest(task=task):
                result = plugin._pre_tool_call("delegate_task", {"tasks": [task]})
                self.assertEqual(result["action"], "modify")
                changed = result["args"]["tasks"][0]
                self.assertEqual(changed["goal"], task["goal"])
                self.assertEqual(changed.get("output_schema"), task.get("output_schema"))
        for action in ("list", "steer", "stop", "continue", " STOP "):
            args = {"action": action, "subagent_id": "example", "message": "follow up",
                    "goal": "", "tasks": [{"goal": "stale"}]}
            self.assertIsNone(plugin._pre_tool_call("delegate_task", args))

    def test_batch_rejection_is_atomic_and_numbered(self):
        first = {"goal": "Read the unit tests and report missing API coverage."}
        batch = {"tasks": [first, {"goal": "Fix", "context": "ok"}]}
        result = plugin._pre_tool_call("delegate_task", batch)
        self.assertEqual(result["action"], "block")
        self.assertIn("task 2", result["message"])
        self.assertNotIn("context", first)

    def test_marker_alone_cannot_suppress_guidance(self):
        original = "Document the string " + plugin.MARK
        context = plugin._with_contract(original)
        self.assertIn(original, context)
        self.assertTrue(context.endswith(plugin.CONTRACT))
        self.assertEqual(plugin._with_contract(context), context)
        self.assertIn("read-only", context)
        self.assertIn("output_schema", context)

    def test_encoded_batches_and_single_task_schema(self):
        from tools.delegate_tool_tasks import _normalize_task_list, _coerce_task_schemas
        task = {"goal": "Audit src/api.py", "group": "api", "images": ["sample.png"]}
        args = {"tasks": json.dumps([task]), "output_schema": json.dumps({"type": "object"})}
        update = plugin._pre_tool_call("delegate_task", args)
        self.assertEqual(update["action"], "modify")
        tasks, err = _normalize_task_list(None, None, update["args"]["tasks"], args["output_schema"], "", 2)
        self.assertIsNone(err)
        self.assertEqual(_coerce_task_schemas(tasks, args["output_schema"]), ([{"type": "object"}], None))
        self.assertIn(plugin.CONTRACT, tasks[0]["context"])
        self.assertEqual(tasks[0]["group"], "api")
        self.assertEqual(tasks[0]["images"], task["images"])
        for encoded in (True, False):
            tasks = [{"goal": "Inspect src/routes.py"}]
            batch = json.dumps(tasks) if encoded else tasks
            for schema in ({"type": "object"}, '{"type":"object"}'):
                result = plugin._pre_tool_call("delegate_task", {"tasks": batch, "output_schema": schema})
                self.assertEqual(result["action"], "modify")
        bad = plugin._pre_tool_call("delegate_task", {"tasks": '[{"goal":"Review", "context":"ok"}]'})
        self.assertEqual(bad["action"], "block")
        self.assertIsNone(plugin._pre_tool_call("delegate_task", {"tasks": "[invalid"}))

    def test_legacy_empty_batch_and_repeat_dispatch(self):
        args = {"tasks": "[]", "goal": "Check the API example and report mismatched parameter names."}
        result = plugin._pre_tool_call("delegate_task", args)
        self.assertEqual(result["action"], "modify")
        args.update(result["args"])
        self.assertEqual(plugin._pre_tool_call("delegate_task", args), result)

    def test_compact_image_task_and_duplicate_fanout(self):
        task = {"goal": "Compare screenshots", "images": ["a.png", "b.png"]}
        result = plugin._pre_tool_call("delegate_task", {"tasks": [task, task]})
        self.assertEqual(result["action"], "modify")
        self.assertEqual(len(result["args"]["tasks"]), 2)
        self.assertNotIn("context", task)

    def test_top_level_images_are_only_a_single_task_fallback(self):
        for tasks, expected in [
            ([{"goal": "Compare screenshots"}], "modify"),
            ([{"goal": "Compare screenshots", "images": None}], "modify"),
            ([{"goal": "Compare screenshots", "images": []}], "block"),
            ([{"goal": "Compare screenshots"}] * 2, "block"),
        ]:
            args = {"tasks": tasks, "images": ["a.png", "b.png"]}
            self.assertEqual(plugin._pre_tool_call("delegate_task", args)["action"], expected)

class ProfileTests(unittest.TestCase):
    def hooks(self, **values):
        from types import SimpleNamespace
        result = {}
        plugin.register(SimpleNamespace(get_config=values.get, register_hook=result.__setitem__))
        return result

    def test_marker_never_bypasses_brief_checks(self):
        hook = self.hooks(marker="[project]")["pre_tool_call"]
        args = {"goal": "Inspect the changed parser and verify both edge cases."}
        context = hook("delegate_task", args)["args"]["context"]
        self.assertTrue(context.startswith("[project]"))
        self.assertEqual(hook("delegate_task", dict(args, context=context))["args"]["context"], context)
        self.assertEqual(hook("delegate_task", {"goal": "Do it", "context": context})["action"], "block")
        self.assertIsNone(hook("delegate_task", {"action": "status"}))

    def test_local_guidance_retains_permissions_and_is_not_evidence(self):
        hook = self.hooks(marker="[review]", guidance="Check the release checklist.")["pre_tool_call"]
        args = {"goal": "Review the release workflow for duplicate triggers."}
        context = hook("delegate_task", args)["args"]["context"]
        self.assertTrue(context.endswith("Check the release checklist."))
        self.assertIn("explicit permissions", context)
        self.assertEqual(hook("delegate_task", dict(args, context=context))["args"]["context"], context)
        self.assertEqual(hook("delegate_task", {"goal": "Check", "context": context})["action"], "block")
        for invalid in (" ", None, "x" * 4097):
            default = self.hooks(guidance=invalid)["pre_tool_call"]
            self.assertEqual(default("delegate_task", args)["args"]["context"], plugin.CONTRACT)
