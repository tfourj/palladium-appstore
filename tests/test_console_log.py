import io
import os
import sys
import types
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))

from palladium_appstore import log as log_module  # noqa: E402
from palladium_appstore.patches import console_log  # noqa: E402


def reset_applied(test):
    for name, value in (("_applied", []), ("_applied_reported", False)):
        patcher = mock.patch.object(log_module, name, value)
        patcher.start()
        test.addCleanup(patcher.stop)


class LogTests(unittest.TestCase):
    def setUp(self):
        reset_applied(self)
        log_module.take_pending()
        self.addCleanup(log_module.take_pending)

    def log_outside_flow(self, *messages):
        stdout = io.StringIO()
        with mock.patch.object(sys, "stdout", stdout), mock.patch.object(log_module, "_startup_stdout", stdout):
            for message in messages:
                log_module.log(message)
        return stdout.getvalue()

    def test_keeps_messages_logged_outside_a_flow(self):
        printed = self.log_outside_flow("first", "second")

        self.assertEqual(printed, "[palladium-appstore] first\n[palladium-appstore] second\n")
        self.assertEqual(log_module.take_pending(), ["[palladium-appstore] first", "[palladium-appstore] second"])
        self.assertEqual(log_module.take_pending(), [])

    def test_keeps_messages_when_startup_stdout_is_system_log(self):
        system_log = io.StringIO()
        startup_stdout = mock.patch.object(log_module, "_startup_stdout", system_log)
        with mock.patch.object(sys, "stdout", system_log), startup_stdout:
            self.assertIsNot(sys.stdout, sys.__stdout__)
            log_module.log("applied console-log")
        self.assertEqual(log_module.take_pending(), ["[palladium-appstore] applied console-log"])

    def test_skips_messages_logged_inside_a_flow(self):
        with mock.patch.object(sys, "stdout", io.StringIO()):
            log_module.log("inside")
        self.assertEqual(log_module.take_pending(), [])

    def test_reports_applied_patches_in_one_line(self):
        system_log = io.StringIO()
        with mock.patch.object(log_module, "_startup_stdout", system_log):
            for name in ("version-compare", "self-update", "version-compare"):
                log_module.log_applied(name)
            self.assertEqual(log_module.take_pending(), [
                "[palladium-appstore] applied 2 patches: version-compare, self-update",
            ])
            self.assertEqual(log_module.take_pending(), [])
        summary = "[palladium-appstore] applied 2 patches: version-compare, self-update\n"
        self.assertEqual(system_log.getvalue(), summary)

    def test_logs_patches_applied_after_summary(self):
        log_module.log_applied("console-log")
        with mock.patch.object(log_module, "_startup_stdout", io.StringIO()):
            log_module.take_pending()
        stdout = io.StringIO()
        with mock.patch.object(sys, "stdout", stdout):
            log_module.log_applied("title-length")
        self.assertEqual(stdout.getvalue(), "[palladium-appstore] applied title-length\n")

    def test_waits_for_applied_patches(self):
        self.assertEqual(log_module.take_pending(), [])
        log_module.log_applied("console-log")
        with mock.patch.object(log_module, "_startup_stdout", io.StringIO()):
            self.assertEqual(log_module.take_pending(), ["[palladium-appstore] applied 1 patch: console-log"])

    def test_caps_pending_messages(self):
        self.log_outside_flow(*(str(index) for index in range(log_module.MAX_PENDING + 5)))
        self.assertEqual(len(log_module.take_pending()), log_module.MAX_PENDING)


class ConsoleLogPatchTests(unittest.TestCase):
    def setUp(self):
        reset_applied(self)
        log_module.take_pending()
        self.addCleanup(log_module.take_pending)
        self.streams = []

        def open_live_log_stream(live_fd_value):
            if live_fd_value is None:
                return None
            stream = io.StringIO()
            self.streams.append(stream)
            return stream

        self.module = types.ModuleType(console_log.MODULE)
        self.module.open_live_log_stream = open_live_log_stream
        self.assertTrue(console_log.apply(self.module))

    def add_pending(self, *messages):
        stdout = io.StringIO()
        with mock.patch.object(sys, "stdout", stdout), mock.patch.object(log_module, "_startup_stdout", stdout):
            for message in messages:
                log_module.log(message)

    def test_writes_pending_messages_to_next_flow_once(self):
        self.add_pending("applied version-compare")

        self.module.open_live_log_stream(3)
        self.module.open_live_log_stream(3)

        self.assertEqual(self.streams[0].getvalue(), "[palladium-appstore] applied version-compare\n")
        self.assertEqual(self.streams[1].getvalue(), "")

    def test_keeps_messages_without_live_stream(self):
        self.add_pending("applied version-compare")

        self.assertIsNone(self.module.open_live_log_stream(None))
        self.module.open_live_log_stream(3)

        self.assertEqual(self.streams[0].getvalue(), "[palladium-appstore] applied version-compare\n")

    def test_skips_unknown_layout(self):
        self.assertFalse(console_log.apply(types.ModuleType(console_log.MODULE)))


if __name__ == "__main__":
    unittest.main()
