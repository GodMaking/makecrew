import unittest

from ai_company_os import BrowserRuntimeAdapter, BrowserRuntimeError


class BrowserRuntimeAdapterTests(unittest.TestCase):
    def test_lease_action_and_release_preserve_task_identity_and_evidence(self):
        calls = []

        def acquire(request):
            calls.append(("acquire", request))
            return {"leaseId": "lease-1", "tabId": "tab-1", "status": "allocated"}

        def action(lease_id, name, params):
            calls.append((name, lease_id, params))
            return {"status": "completed", "artifact_refs": ["artifacts/page.html"]}

        adapter = BrowserRuntimeAdapter(acquire_lease=acquire, browser_action=action, release_lease=lambda lease_id: {"status": "released", "leaseId": lease_id})
        lease = adapter.acquire(agent_id="RES-001", task_id="T1", domain="example.com")
        result = adapter.act(lease, "capture", format="html")
        released = adapter.release(lease)

        self.assertEqual(lease.lease_id, "lease-1")
        self.assertEqual(lease.tab_id, "tab-1")
        self.assertEqual(result["artifact_refs"], ["artifacts/page.html"])
        self.assertEqual(released["status"], "released")
        self.assertEqual(calls[0][1]["taskId"], "T1")

    def test_planned_action_is_not_accepted_as_execution_evidence(self):
        adapter = BrowserRuntimeAdapter(
            browser_action=lambda *_: {"status": "planned", "url": "https://example.com"}
        )
        lease = type("Lease", (), {"lease_id": "lease-1"})()
        with self.assertRaisesRegex(BrowserRuntimeError, "尚未执行"):
            adapter.act(lease, "navigate", url="https://example.com")

    def test_missing_runtime_is_explicit(self):
        adapter = BrowserRuntimeAdapter()
        self.assertEqual(adapter.status(), {"status": "not_configured"})
        with self.assertRaisesRegex(BrowserRuntimeError, "acquire_lease"):
            adapter.acquire(agent_id="A", task_id="T", domain="example.com")


if __name__ == "__main__":
    unittest.main()
