"""Control-plane boundary tests. These do not simulate a successful hardware attach."""
import contextlib
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace
import subprocess
import tempfile
import unittest
from unittest.mock import patch, Mock

SPEC = importlib.util.spec_from_file_location("usb_free", Path(__file__).resolve().parents[1] / "usb_free.py")
usb_free = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(usb_free)


class FakeSysfs:
    """Uses portable fixture names (Windows cannot create ':' interface names)."""
    def __init__(self, root):
        self.root = root
        self.interfaces = []

    def __truediv__(self, name):
        return self.root / name

    def glob(self, pattern):
        return self.interfaces

    def is_dir(self):
        return self.root.is_dir()

    def iterdir(self):
        return self.root.iterdir()


class InventoryTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.sysfs = FakeSysfs(self.root)
        self.device = self.root / "1-1.3"
        self.device.mkdir()
        for name, value in {"idVendor": "045e", "idProduct": "02ea", "bDeviceClass": "00",
                            "manufacturer": "Microsoft", "product": "Xbox Controller", "serial": "PAD123", "devnum": "7"}.items():
            (self.device / name).write_text(value, encoding="utf-8")
        self.driver = patch.object(usb_free, "driver_name", return_value="xpad")
        self.driver.start()
        self.addCleanup(self.driver.stop)

    def interface(self, cls, subclass="00", protocol="00"):
        path = self.root / ("interface" + str(len(self.sysfs.interfaces)))
        path.mkdir()
        for key, value in {"bInterfaceClass": cls, "bInterfaceSubClass": subclass, "bInterfaceProtocol": protocol}.items():
            (path / key).write_text(value)
        self.sysfs.interfaces.append(path)
        return path

    def test_game_controller_inventory_preserves_identity(self):
        self.interface("ff")
        result = usb_free.inventory(self.sysfs)
        self.assertEqual(len(result), 1)
        self.assertEqual((result[0]["busid"], result[0]["vendor_id"], result[0]["product_id"]), ("1-1.3", "045e", "02ea"))
        self.assertTrue(result[0]["shareable"])
        self.assertFalse(result[0]["requires_sensitive_confirmation"])

    def test_root_hub_and_traversal_ids_are_rejected(self):
        for value in ("usb1", "1-1:1.0", "../1-1", "1-1;reboot", "-1", "0-0"):
            with self.subTest(value=value), self.assertRaises(usb_free.ControlError) as caught:
                usb_free.get_device(value, self.sysfs)
            self.assertEqual(caught.exception.code, "invalid_busid")

    def test_hub_is_not_shareable(self):
        (self.device / "bDeviceClass").write_text("09")
        self.assertFalse(usb_free.get_device("1-1.3", self.sysfs)["shareable"])

    def test_network_interface_is_not_shareable(self):
        (self.interface("ff") / "net").mkdir()
        self.assertFalse(usb_free.get_device("1-1.3", self.sysfs)["shareable"])

    def test_serial_cdc_is_not_blanket_blocked_as_networking(self):
        self.interface("02", "02", "01")
        self.interface("0a")
        self.assertTrue(usb_free.get_device("1-1.3", self.sysfs)["shareable"])

    def test_arcade_boot_keyboard_needs_explicit_sensitive_flag(self):
        self.interface("03", "01", "01")
        result = usb_free.get_device("1-1.3", self.sysfs)
        self.assertTrue(result["shareable"])
        self.assertTrue(result["requires_sensitive_confirmation"])

    def test_adb_interface_uses_local_adb_workflow(self):
        self.interface("ff", "42", "01")
        result = usb_free.get_device("1-1.3", self.sysfs)
        self.assertFalse(result["shareable"])
        self.assertTrue(result["adb_interface"])

    def test_mounted_or_unassessed_storage_is_blocked(self):
        self.interface("08")
        for result in ((["sda1"], True), ([], False)):
            with patch.object(usb_free, "mounted_usb_blocks", return_value=result):
                self.assertFalse(usb_free.get_device("1-1.3", self.sysfs)["shareable"])
        with patch.object(usb_free, "mounted_usb_blocks", return_value=([], True)):
            self.assertTrue(usb_free.get_device("1-1.3", self.sysfs)["requires_sensitive_confirmation"])


class MutationTests(unittest.TestCase):
    def setUp(self):
        self.device = {"busid": "1-1.3", "vendor_id": "045e", "product_id": "02ea", "serial": "PAD123", "devnum": "7",
                       "bound_to_usbip": False, "share_block_reasons": [], "requires_sensitive_confirmation": False, "sensitive_reasons": []}
        self.stack = contextlib.ExitStack()
        self.addCleanup(self.stack.close)
        self.stack.enter_context(patch.object(usb_free, "require_root"))
        self.stack.enter_context(patch.object(usb_free, "state_lock", side_effect=contextlib.nullcontext))
        self.stack.enter_context(patch.object(usb_free, "load_shares", return_value={}))
        self.save = self.stack.enter_context(patch.object(usb_free, "save_shares"))
        self.stack.enter_context(patch.object(usb_free, "find_program", side_effect=lambda name: "/usr/bin/" + name))
        self.run = self.stack.enter_context(patch.object(usb_free, "run", return_value=subprocess.CompletedProcess([], 0, "", "")))
        self.device_call = self.stack.enter_context(patch.object(usb_free, "get_device", return_value=self.device))

    def test_identity_mismatch_never_binds(self):
        with self.assertRaises(usb_free.ControlError) as caught:
            usb_free.share("1-1.3", "ffff:ffff", False)
        self.assertEqual(caught.exception.code, "device_changed")
        self.assertFalse(any("bind" in call.args[0] for call in self.run.call_args_list))

    def test_sensitive_device_requires_explicit_flag(self):
        self.device["requires_sensitive_confirmation"] = True
        self.device["sensitive_reasons"] = ["Local keyboard"]
        with self.assertRaises(usb_free.ControlError) as caught:
            usb_free.share("1-1.3", "045e:02ea", False)
        self.assertEqual(caught.exception.code, "sensitive_device")
        self.save.assert_not_called()

    def test_protected_device_cannot_be_overridden(self):
        self.device["share_block_reasons"] = ["Network interface"]
        with self.assertRaises(usb_free.ControlError) as caught:
            usb_free.share("1-1.3", "045e:02ea", True)
        self.assertEqual(caught.exception.code, "unsafe_device")

    def test_success_binds_only_named_device_and_records_identity(self):
        after = {**self.device, "bound_to_usbip": True}
        self.device_call.side_effect = [self.device, after]
        usb_free.share("1-1.3", "045e:02ea", False)
        self.run.assert_any_call(["/usr/bin/usbip", "bind", "--busid", "1-1.3"])
        self.save.assert_called_once_with({"1-1.3": {"vendor_id": "045e", "product_id": "02ea", "serial": "PAD123", "devnum": "7"}})

    def test_device_replaced_during_bind_is_not_reported_as_success(self):
        self.device_call.side_effect = [self.device, {**self.device, "bound_to_usbip": True, "devnum": "8"}]
        with self.assertRaises(usb_free.ControlError) as caught:
            usb_free.share("1-1.3", "045e:02ea", False)
        self.assertEqual(caught.exception.code, "verification_failed")
        self.save.assert_called_once_with({"1-1.3": usb_free.fingerprint(self.device)})

    def test_bind_timeout_keeps_precommitted_cleanup_record(self):
        self.run.side_effect = [subprocess.CompletedProcess([], 0, "", ""), usb_free.ControlError("command_timeout", "timeout")]
        with self.assertRaises(usb_free.ControlError):
            usb_free.share("1-1.3", "045e:02ea", False)
        self.save.assert_called_once_with({"1-1.3": usb_free.fingerprint(self.device)})

    def test_unplug_replug_still_requires_opt_in_for_generic_share(self):
        old = {**usb_free.fingerprint(self.device), "devnum": "6"}
        with patch.object(usb_free, "load_shares", return_value={"1-1.3": old}):
            with self.assertRaises(usb_free.ControlError) as caught:
                usb_free.share("1-1.3", "045e:02ea", False)
        self.assertEqual(caught.exception.code, "port_cleanup_pending")
        self.save.assert_not_called()
        self.assertFalse(any("bind" in call.args[0] for call in self.run.call_args_list))

    def test_configured_replug_updates_generation_and_binds_current_encoder(self):
        old = {**usb_free.fingerprint(self.device), "devnum": "6"}
        self.device_call.side_effect = [self.device, {**self.device, "bound_to_usbip": True}]
        with patch.object(usb_free, "load_shares", return_value={"1-1.3": old}), patch.object(usb_free, "clear_owned_match") as clear:
            usb_free.share("1-1.3", "045e:02ea", False, allow_replug=True)
        self.run.assert_any_call(["/usr/bin/usbip", "bind", "--busid", "1-1.3"])
        self.save.assert_called_once_with({"1-1.3": usb_free.fingerprint(self.device)})
        clear.assert_not_called()

    def test_replug_does_not_replace_different_model_or_serial(self):
        for field, value in (("vendor_id", "ffff"), ("product_id", "ffff"), ("serial", "OTHER")):
            old = {**usb_free.fingerprint(self.device), "devnum": "6", field: value}
            with self.subTest(field=field), patch.object(usb_free, "load_shares", return_value={"1-1.3": old}):
                with self.assertRaises(usb_free.ControlError) as caught:
                    usb_free.share("1-1.3", "045e:02ea", False, allow_replug=True)
                self.assertEqual(caught.exception.code, "port_cleanup_pending")
        self.save.assert_not_called()

    def test_replug_checks_current_device_policy_before_adopting_bound_device(self):
        old = {**usb_free.fingerprint(self.device), "devnum": "6"}
        self.device["bound_to_usbip"] = True
        self.device["share_block_reasons"] = ["Network interface"]
        with patch.object(usb_free, "load_shares", return_value={"1-1.3": old}):
            with self.assertRaises(usb_free.ControlError) as caught:
                usb_free.share("1-1.3", "045e:02ea", False, allow_replug=True)
        self.assertEqual(caught.exception.code, "unsafe_device")
        self.save.assert_not_called()

    def test_replug_requires_sensitive_confirmation(self):
        old = {**usb_free.fingerprint(self.device), "devnum": "6"}
        self.device["requires_sensitive_confirmation"] = True
        self.device["sensitive_reasons"] = ["Local keyboard"]
        with patch.object(usb_free, "load_shares", return_value={"1-1.3": old}):
            with self.assertRaises(usb_free.ControlError) as caught:
                usb_free.share("1-1.3", "045e:02ea", False, allow_replug=True)
        self.assertEqual(caught.exception.code, "sensitive_device")
        self.save.assert_not_called()

    def test_replug_without_serial_can_adopt_already_exported_encoder(self):
        self.device["serial"] = None
        self.device["bound_to_usbip"] = True
        old = {**usb_free.fingerprint(self.device), "devnum": "6"}
        with patch.object(usb_free, "load_shares", return_value={"1-1.3": old}):
            result = usb_free.share("1-1.3", "045e:02ea", False, allow_replug=True)
        self.assertTrue(result["already_shared"])
        self.assertTrue(result["reconnected"])
        self.save.assert_called_once_with({"1-1.3": usb_free.fingerprint(self.device)})
        self.assertFalse(any("bind" in call.args[0] for call in self.run.call_args_list))

    def test_replug_bind_failure_keeps_current_cleanup_record(self):
        old = {**usb_free.fingerprint(self.device), "devnum": "6"}
        self.run.side_effect = [subprocess.CompletedProcess([], 0, "", ""), usb_free.ControlError("command_timeout", "timeout")]
        with patch.object(usb_free, "load_shares", return_value={"1-1.3": old}):
            with self.assertRaises(usb_free.ControlError) as caught:
                usb_free.share("1-1.3", "045e:02ea", False, allow_replug=True)
        self.assertEqual(caught.exception.code, "command_timeout")
        self.save.assert_called_once_with({"1-1.3": usb_free.fingerprint(self.device)})

    def test_absent_device_retains_record_when_kernel_keeps_match(self):
        record = {"1-1.3": usb_free.fingerprint(self.device)}
        with patch.object(usb_free, "load_shares", return_value=record), patch.object(usb_free, "get_device", side_effect=usb_free.ControlError("device_missing", "unplugged")), patch.object(usb_free, "clear_owned_match", side_effect=usb_free.ControlError("port_cleanup_pending", "still matched")):
            with self.assertRaises(usb_free.ControlError) as caught:
                usb_free.release_managed()
        self.assertEqual(caught.exception.code, "release_failed")
        self.save.assert_called_once_with(record)
        self.assertIn("1-1.3", record)
        self.run.assert_not_called()

    def test_replaced_device_is_not_detached_and_record_is_retained(self):
        record = {"1-1.3": usb_free.fingerprint(self.device)}
        changed = {**self.device, "devnum": "8", "bound_to_usbip": True}
        with patch.object(usb_free, "load_shares", return_value=record), patch.object(usb_free, "get_device", return_value=changed):
            with self.assertRaises(usb_free.ControlError) as caught:
                usb_free.release_managed()
        self.assertEqual(caught.exception.code, "release_failed")
        self.assertIn("1-1.3", record)
        self.run.assert_not_called()

    def test_successful_release_verifies_match_cleanup_before_forgetting(self):
        record = {"1-1.3": usb_free.fingerprint(self.device)}
        with patch.object(usb_free, "load_shares", return_value=record), patch.object(usb_free, "get_device", side_effect=[{**self.device, "bound_to_usbip": True}, self.device]), patch.object(usb_free, "clear_owned_match") as clear:
            result = usb_free.release_managed()
        self.assertEqual(result["released"], ["1-1.3"])
        clear.assert_called_once_with("1-1.3")
        self.save.assert_called_once_with({})


class AdbTests(unittest.TestCase):
    def test_inventory_preserves_unauthorized_and_permissions_states(self):
        result = usb_free.parse_adb_devices("List of devices attached\nABC unauthorized usb:1-1.3 transport_id:1\nDEF device usb:1-1.4 product:bike model:Tablet device:bike transport_id:2\nGHI no permissions (user in plugdev group)\n")
        self.assertEqual([item["state"] for item in result], ["unauthorized", "device", "no_permissions"])
        self.assertEqual(result[1]["model"], "Tablet")
        self.assertEqual(result[1]["details"]["usb"], "1-1.4")

    def test_remote_adb_override_is_refused(self):
        with patch.dict(usb_free.os.environ, {"ADB_SERVER_SOCKET": "tcp:other:5037"}):
            with self.assertRaises(usb_free.ControlError) as caught:
                usb_free.adb_devices()
        self.assertEqual(caught.exception.code, "adb_remote_server")

    def test_inventory_uses_localhost_for_fresh_adb_daemon_startup(self):
        with patch.dict(usb_free.os.environ, {}, clear=True), patch.object(usb_free, "find_program", return_value="/usr/bin/adb"), patch.object(usb_free, "inventory", return_value=[]), patch.object(usb_free, "run", return_value=subprocess.CompletedProcess([], 0, "List of devices attached\n", "")) as run:
            self.assertEqual(usb_free.adb_devices(), [])
            run.assert_called_once_with(["/usr/bin/adb", "-H", "localhost", "-P", "5037", "devices", "-l"])

    def test_apk_install_requires_authorized_local_unexported_serial(self):
        with tempfile.TemporaryDirectory() as directory:
            apk = Path(directory) / "app.apk"
            apk.write_bytes(b"fixture")
            for state, exported, local, code in [
                ("unauthorized", False, True, "adb_not_authorized"),
                ("device", True, True, "adb_exported"),
                ("device", False, False, "adb_not_local_usb"),
            ]:
                with patch.object(usb_free, "adb_devices", return_value=[{"serial": "ABC", "state": state, "bound_to_usbip": exported, "local_usb": local}]), self.assertRaises(usb_free.ControlError) as caught:
                    usb_free.adb_install("ABC", str(apk))
                self.assertEqual(caught.exception.code, code)

    def test_apk_install_uses_selected_serial_without_replacement_flags(self):
        with tempfile.TemporaryDirectory() as directory:
            apk = Path(directory) / "my app.apk"
            apk.write_bytes(b"fixture")
            with patch.object(usb_free, "adb_devices", return_value=[{"serial": "ABC", "state": "device", "bound_to_usbip": False, "local_usb": True}]), patch.object(usb_free, "find_program", return_value="/usr/bin/adb"), patch.object(usb_free, "run", return_value=subprocess.CompletedProcess([], 0, "Success\n", "")) as run:
                result = usb_free.adb_install("ABC", str(apk))
                self.assertEqual(result["serial"], "ABC")
                self.assertEqual(run.call_args.args[0], ["/usr/bin/adb", "-H", "localhost", "-P", "5037", "-s", "ABC", "install", str(apk)])


class ConfigurationTests(unittest.TestCase):
    def test_kernel_match_write_success_is_not_treated_as_cleanup_success(self):
        match_file = Mock()
        match_file.read_text.side_effect = ["1-1.3\n", "1-1.3\n"]
        with patch.object(usb_free, "MATCH_BUSID", match_file), self.assertRaises(usb_free.ControlError) as caught:
            usb_free.clear_owned_match("1-1.3")
        self.assertEqual(caught.exception.code, "port_cleanup_pending")
        match_file.write_text.assert_called_once_with("del 1-1.3", encoding="ascii")

    def test_kernel_match_removal_is_verified(self):
        match_file = Mock()
        match_file.read_text.side_effect = ["1-1.3\n", "\n"]
        with patch.object(usb_free, "MATCH_BUSID", match_file):
            usb_free.clear_owned_match("1-1.3")

    def test_service_preserves_records_and_retries_cleanup_on_start(self):
        unit = (Path(__file__).resolve().parents[1] / "usb-free.service").read_text()
        self.assertIn("RuntimeDirectoryPreserve=yes", unit)
        self.assertIn("ExecStartPre=/usr/local/bin/usb-free _release-managed --json", unit)
        self.assertIn("ExecStop=/usr/local/bin/usb-free _release-managed --json", unit)

    def test_firewall_only_scopes_selected_usbip_port(self):
        rules = usb_free.firewall_rules({"client_ipv4": "192.0.2.20", "port": 3240}, True)
        self.assertIn("delete table inet usb_free", rules)
        self.assertIn("ip saddr 192.0.2.20 tcp dport 3240 accept", rules)
        self.assertIn("tcp dport 3240 reject with tcp reset", rules)
        self.assertNotIn("flush ruleset", rules)
        self.assertNotIn("5037", rules)

    def test_config_rejects_subnet_or_command_text(self):
        for address in ("192.0.2.0/24", "192.0.2.20; flush ruleset", "0.0.0.0", "127.0.0.1"):
            config = Mock()
            config.stat.return_value = SimpleNamespace(st_uid=0, st_mode=0o644)
            config.read_text.return_value = json.dumps({"client_ipv4": address})
            with patch.object(usb_free, "CONFIG", config), self.assertRaises(usb_free.ControlError) as caught:
                usb_free.load_config()
            self.assertEqual(caught.exception.code, "invalid_config")


if __name__ == "__main__":
    unittest.main()
