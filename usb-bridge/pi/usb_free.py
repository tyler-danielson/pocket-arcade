#!/usr/bin/env python3
"""USB Free's small Linux control plane. USB traffic is handled by kernel USB/IP."""
from __future__ import annotations

import argparse
import contextlib
import ipaddress
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
from typing import Any

SCHEMA_VERSION = 1
SYSFS = Path("/sys/bus/usb/devices")
CONFIG = Path("/etc/usb-free/server.json")
STATE_DIR = Path("/run/usb-free")
MATCH_BUSID = Path("/sys/bus/usb/drivers/usbip-host/match_busid")
BUSID = re.compile(r"[1-9][0-9]*-[1-9][0-9]*(?:\.[1-9][0-9]*)*")
USB_ID = re.compile(r"[0-9a-fA-F]{4}:[0-9a-fA-F]{4}")
SERIAL = re.compile(r"[A-Za-z0-9_.:-]{1,256}")
FIREWALL_COMMENT = "USB Free managed firewall (schema 1)"


class ControlError(Exception):
    def __init__(self, code: str, message: str):
        self.code = code
        super().__init__(message)


def read_text(path: Path) -> str | None:
    try:
        return path.read_text(encoding="utf-8", errors="replace").strip() or None
    except (FileNotFoundError, PermissionError, OSError):
        return None


def driver_name(path: Path) -> str | None:
    try:
        return (path / "driver").resolve(strict=True).name
    except (FileNotFoundError, OSError):
        return None


def find_program(name: str) -> str:
    # sudo's secure_path normally includes these, but login-less SSH shells needn't.
    for directory in ("/usr/sbin", "/usr/bin", "/sbin", "/bin"):
        candidate = Path(directory) / name
        if candidate.is_file() and os.access(candidate, os.X_OK):
            return str(candidate)
    found = shutil.which(name)
    if found:
        return found
    raise ControlError("missing_dependency", f"{name} is not installed; run the Pi setup preflight.")


def run(command: list[str], *, timeout: int = 20, check: bool = True,
        input_text: str | None = None) -> subprocess.CompletedProcess[str]:
    try:
        result = subprocess.run(command, capture_output=True, text=True,
                                timeout=timeout, input=input_text, check=False)
    except subprocess.TimeoutExpired as exc:
        raise ControlError("command_timeout", "Command timed out; inspect the device state before retrying.") from exc
    except OSError as exc:
        raise ControlError("command_failed", str(exc)) from exc
    if check and result.returncode:
        detail = (result.stderr.strip() or result.stdout.strip())[-2000:]
        raise ControlError("command_failed", f"{Path(command[0]).name} exited {result.returncode}: {detail}")
    return result


def require_linux() -> None:
    if sys.platform != "linux":
        raise ControlError("unsupported_host", "Run this helper on the Linux Raspberry Pi, not on Windows.")


def require_root() -> None:
    require_linux()
    if os.geteuid() != 0:
        raise ControlError("requires_root", "This operation needs sudo on the Pi.")


def mounted_usb_blocks(device: Path, block_root: Path = Path("/sys/class/block"),
                       mountinfo: Path = Path("/proc/self/mountinfo")) -> tuple[list[str], bool]:
    """Include device-mapper holders, not just a directly mounted USB partition."""
    try:
        mounted = {line.split()[2] for line in mountinfo.read_text().splitlines() if len(line.split()) >= 3}
        root = device.resolve()
        blocks = list(block_root.iterdir())
    except OSError:
        return [], False
    result: set[str] = set()
    visited: set[str] = set()

    def inspect(block: Path) -> None:
        if block.name in visited:
            return
        visited.add(block.name)
        dev = read_text(block / "dev")
        if dev in mounted:
            result.add(block.name)
        try:
            for holder in (block / "holders").iterdir():
                inspect(block_root / holder.name)
        except FileNotFoundError:
            pass

    try:
        for block in blocks:
            if block.resolve().is_relative_to(root):
                inspect(block)
    except (OSError, ValueError):
        return sorted(result), False
    return sorted(result), True


def get_device(busid: str, sysfs: Path = SYSFS) -> dict[str, Any]:
    if not BUSID.fullmatch(busid):
        raise ControlError("invalid_busid", "A bus ID must look like 1-1.2; root hubs and interface IDs are not accepted.")
    path = sysfs / busid
    vendor, product_id = read_text(path / "idVendor"), read_text(path / "idProduct")
    if not vendor or not product_id:
        raise ControlError("device_missing", f"USB device {busid} is no longer present.")
    interfaces = sorted(sysfs.glob(busid + ":*"))
    interface_details = [{
        "class": read_text(item / "bInterfaceClass"),
        "subclass": read_text(item / "bInterfaceSubClass"),
        "protocol": read_text(item / "bInterfaceProtocol"),
        "driver": driver_name(item),
    } for item in interfaces]
    classes = sorted({item["class"] for item in interface_details if item["class"]})
    device_class = read_text(path / "bDeviceClass")
    actual_driver = driver_name(path)
    blocks: list[str] = []
    sensitive: list[str] = []
    if device_class == "09" or "09" in classes:
        blocks.append("USB hubs cannot be shared; select a device below the hub.")
    if any((item / "net").is_dir() for item in interfaces) or any(
        item["driver"] in {"smsc95xx", "lan78xx", "cdc_ether", "cdc_ncm", "rndis_host", "r8152", "asix", "ax88179_178a"}
        for item in interface_details
    ) or "e0" in classes:
        blocks.append("Network/communications interfaces are protected; sharing could disconnect the Pi.")
    storage = device_class == "08" or "08" in classes
    mounted: list[str] = []
    if storage:
        mounted, assessed = mounted_usb_blocks(path)
        if mounted:
            blocks.append("Storage has mounted filesystems: " + ", ".join(mounted))
        elif not assessed:
            blocks.append("Storage mount state could not be verified.")
        else:
            sensitive.append("USB storage will become unavailable to the Pi.")
    if any(item["class"] == "03" and item["subclass"] == "01" and item["protocol"] in {"01", "02"}
           for item in interface_details):
        sensitive.append("This device includes a boot keyboard/mouse interface used for local input.")
    adb_interface = any(item["class"] == "ff" and item["subclass"] == "42" and item["protocol"] == "01"
                        for item in interface_details)
    if adb_interface:
        blocks.append("Android ADB interfaces use the local ADB-over-SSH workflow in USB Free.")
    usbip_status = read_text(path / "usbip_status")
    return {
        "busid": busid, "vendor_id": vendor.lower(), "product_id": product_id.lower(),
        "manufacturer": read_text(path / "manufacturer"), "product": read_text(path / "product"),
        "serial": read_text(path / "serial"), "device_class": device_class,
        "interface_classes": classes, "driver": actual_driver,
        "bound_to_usbip": actual_driver == "usbip-host", "usbip_status": usbip_status,
        "shareable": not blocks, "share_block_reasons": blocks,
        "requires_sensitive_confirmation": bool(sensitive), "sensitive_reasons": sensitive,
        "adb_interface": adb_interface, "devnum": read_text(path / "devnum"),
    }


def inventory(sysfs: Path = SYSFS) -> list[dict[str, Any]]:
    if not sysfs.is_dir():
        raise ControlError("missing_sysfs", "Linux USB sysfs is unavailable.")
    devices = []
    for path in sorted(sysfs.iterdir(), key=lambda p: p.name):
        if BUSID.fullmatch(path.name):
            try:
                devices.append(get_device(path.name, sysfs))
            except ControlError as exc:
                if exc.code != "device_missing":
                    raise
    return devices


@contextlib.contextmanager
def state_lock():
    import fcntl
    STATE_DIR.mkdir(mode=0o700, exist_ok=True)
    state_metadata = STATE_DIR.stat()
    if STATE_DIR.is_symlink() or state_metadata.st_uid != 0 or state_metadata.st_mode & 0o022:
        raise ControlError("unsafe_state_directory", "The runtime state directory must be root-owned and not writable by other users.")
    with (STATE_DIR / "control.lock").open("a", encoding="utf-8") as handle:
        fcntl.flock(handle, fcntl.LOCK_EX)
        yield


def load_shares() -> dict[str, Any]:
    path = STATE_DIR / "shares.json"
    if not path.exists():
        return {}
    try:
        value = json.loads(path.read_text())
        if not isinstance(value, dict):
            raise ValueError("not an object")
        return value
    except (ValueError, OSError) as exc:
        raise ControlError("invalid_state", "USB Free's runtime share record is unreadable; inspect it before continuing.") from exc


def save_shares(shares: dict[str, Any]) -> None:
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=STATE_DIR, delete=False) as stream:
        temporary = Path(stream.name)
        json.dump(shares, stream, sort_keys=True)
        stream.flush()
        os.fsync(stream.fileno())
    try:
        os.replace(temporary, STATE_DIR / "shares.json")
    finally:
        temporary.unlink(missing_ok=True)


def fingerprint(device: dict[str, Any]) -> dict[str, Any]:
    return {key: device[key] for key in ("vendor_id", "product_id", "serial", "devnum")}


def kernel_matches() -> set[str]:
    try:
        return set(MATCH_BUSID.read_text(encoding="ascii").split())
    except FileNotFoundError:
        # The driver was unloaded or the machine rebooted: there is no match table.
        return set()
    except OSError as exc:
        raise ControlError("cleanup_unverified", "Cannot read usbip-host's match table; ownership records were retained.") from exc


def clear_owned_match(busid: str) -> None:
    if not BUSID.fullmatch(busid):
        raise ControlError("invalid_state", "An invalid bus ID exists in the runtime ownership record.")
    if busid not in kernel_matches():
        return
    try:
        # Linux's sysfs interface takes the command without a trailing newline.
        MATCH_BUSID.write_text("del " + busid, encoding="ascii")
    except OSError as exc:
        raise ControlError("port_cleanup_pending", f"Cannot clear retained USB/IP port {busid}; reconnect the device and explicitly unshare it, or reboot the Pi.") from exc
    if busid in kernel_matches():
        # Some kernels return success for an absent device's ADDED match while
        # retaining it. Never mistake write success for a completed cleanup.
        raise ControlError("port_cleanup_pending", f"usbip-host still retains port {busid}. Reconnect the device and run sudo usb-free unshare {busid}, or reboot the Pi. Keep this port reserved until cleared.")


def share(busid: str, expected: str, allow_sensitive: bool, allow_replug: bool = False) -> dict[str, Any]:
    require_root()
    if not USB_ID.fullmatch(expected):
        raise ControlError("invalid_identity", "--expected must be a USB VID:PID such as 045e:02ea.")
    if run([find_program("systemctl"), "is-active", "--quiet", "usb-free.service"], check=False).returncode:
        raise ControlError("service_inactive", "Start usb-free.service after configuring the Windows client IP.")
    with state_lock():
        shares = load_shares()
        before = get_device(busid)
        observed = before["vendor_id"] + ":" + before["product_id"]
        if observed != expected.lower():
            raise ControlError("device_changed", f"{busid} is {observed}, not {expected.lower()}; refresh the device list.")
        changed = busid in shares and fingerprint(before) != shares[busid]
        if changed:
            saved = shares[busid]
            # Cabinet ports opt in to reconnecting the same model/serial after
            # USB enumeration assigns it a new device number. Generic sharing
            # keeps its strict generation check. Devices without serial numbers
            # are identified by their reserved physical port and VID:PID.
            same_identity = isinstance(saved, dict) and all(
                key in saved and saved[key] == before[key]
                for key in ("vendor_id", "product_id", "serial"))
            if not (allow_replug and same_identity and saved.get("devnum")
                    and before["devnum"] and saved["devnum"] != before["devnum"]):
                raise ControlError("port_cleanup_pending", f"Port {busid} changed while shared; explicitly unshare the current port before selecting a device again.")
        if before["bound_to_usbip"] and not changed:
            return {"action": "share", "already_shared": True, "device": before}
        if before["share_block_reasons"]:
            raise ControlError("unsafe_device", " ".join(before["share_block_reasons"]))
        if before["requires_sensitive_confirmation"] and not allow_sensitive:
            raise ControlError("sensitive_device", " ".join(before["sensitive_reasons"]) + " Rerun only after reviewing, with --allow-sensitive.")
        # Record the intent before the kernel mutation. A timeout, disconnect,
        # or partial bind must not leave an owned port with no cleanup record.
        shares[busid] = fingerprint(before)
        save_shares(shares)
        if before["bound_to_usbip"]:
            return {"action": "share", "already_shared": True, "reconnected": True, "device": before}
        # Reuse an owned retained match when reconnecting. Clearing an ADDED
        # match first can fail on this kernel; usbip bind handles an existing
        # match and rebinds only the selected device.
        run([find_program("usbip"), "bind", "--busid", busid])
        after = get_device(busid)
        if not after["bound_to_usbip"] or fingerprint(after) != fingerprint(before):
            raise ControlError("verification_failed", "The selected device changed or binding was not verified. Inspect the device before retrying.")
        return {"action": "share", "already_shared": False, "reconnected": changed, "device": after}


def unshare(busid: str) -> dict[str, Any]:
    require_root()
    with state_lock():
        shares = load_shares()
        try:
            device = get_device(busid)
        except ControlError as exc:
            if exc.code != "device_missing" or busid not in shares:
                raise
            device = None
        was_shared = device is not None and device["bound_to_usbip"]
        if was_shared:
            run([find_program("usbip"), "unbind", "--busid", busid])
            try:
                if get_device(busid)["bound_to_usbip"]:
                    raise ControlError("verification_failed", "The device still reports usbip-host after unbind.")
            except ControlError as exc:
                if exc.code != "device_missing":
                    raise
        clear_owned_match(busid)
        shares.pop(busid, None)
        save_shares(shares)
        return {"action": "unshare", "busid": busid, "was_shared": was_shared}


def release_managed() -> dict[str, Any]:
    require_root()
    released, cleared_ports, failed = [], [], []
    with state_lock():
        shares = load_shares()
        for busid, saved in list(shares.items()):
            try:
                try:
                    device = get_device(busid)
                except ControlError as exc:
                    if exc.code != "device_missing":
                        raise
                    device = None
                if device is not None and fingerprint(device) != saved and (device["bound_to_usbip"] or busid in kernel_matches()):
                    raise ControlError("port_cleanup_pending", f"The device at shared port {busid} changed. Explicitly run sudo usb-free unshare {busid} to return that port to local use, or reboot the Pi.")
                if device is not None and device["bound_to_usbip"]:
                    run([find_program("usbip"), "unbind", "--busid", busid])
                    try:
                        if get_device(busid)["bound_to_usbip"]:
                            raise ControlError("verification_failed", "The device remains bound.")
                    except ControlError as exc:
                        if exc.code != "device_missing":
                            raise
                    released.append(busid)
                clear_owned_match(busid)
                cleared_ports.append(busid)
                shares.pop(busid)
            except ControlError as exc:
                failed.append({"busid": busid, "message": str(exc)})
        save_shares(shares)
    if failed:
        raise ControlError("release_failed", json.dumps({"released": released, "cleared_ports": cleared_ports, "failed": failed}))
    return {"released": released, "cleared_ports": cleared_ports}


def parse_adb_devices(text: str) -> list[dict[str, Any]]:
    devices = []
    for line in text.splitlines():
        if not line.strip() or line.startswith("List of devices attached") or line.startswith("*"):
            continue
        parts = line.split()
        if len(parts) < 2:
            continue
        details = {}
        for token in parts[2:]:
            if ":" in token:
                key, value = token.split(":", 1)
                details[key] = value
        state = "no_permissions" if parts[1:3] == ["no", "permissions"] else parts[1]
        devices.append({"serial": parts[0], "state": state, "details": details,
                        "model": details.get("model"), "product": details.get("product"), "device": details.get("device")})
    return devices


def adb_devices() -> list[dict[str, Any]]:
    # Never pass -a, tcpip, connect, or an externally selected ADB_SERVER_SOCKET.
    # Fail rather than allow environment variables to redirect operations elsewhere.
    if any(os.environ.get(key) for key in ("ADB_SERVER_SOCKET", "ANDROID_ADB_SERVER_ADDRESS", "ANDROID_ADB_SERVER_PORT")):
        raise ControlError("adb_remote_server", "Unset ADB server overrides; this workflow uses the Pi's local loopback ADB server.")
    # AOSP treats the literal hostname "localhost" as local for daemon autostart;
    # 127.0.0.1 is treated as a remote server by several shipped ADB versions.
    result = run([find_program("adb"), "-H", "localhost", "-P", "5037", "devices", "-l"])
    result_devices = parse_adb_devices(result.stdout)
    local = inventory()
    for device in result_devices:
        matching = [item for item in local if item["serial"] == device["serial"] or item["busid"] == device["details"].get("usb")]
        device["bound_to_usbip"] = any(item["bound_to_usbip"] for item in matching)
        device["local_usb"] = bool(matching)
        if device["state"] == "unauthorized":
            device["remediation"] = "Unlock the Tablet touchscreen and approve this Pi's USB debugging key."
        elif device["state"] != "device":
            device["remediation"] = "Check the USB data cable, tablet state, and local udev permissions."
    return result_devices


def adb_install(serial: str, apk: str) -> dict[str, Any]:
    if not SERIAL.fullmatch(serial):
        raise ControlError("invalid_serial", "The selected ADB serial contains unsupported characters.")
    path = Path(apk)
    if not path.is_absolute() or not path.is_file() or path.suffix.lower() != ".apk":
        raise ControlError("invalid_apk", "--apk must name an existing absolute .apk path on the Pi.")
    if path.stat().st_size == 0:
        raise ControlError("invalid_apk", "The APK is empty.")
    selected = next((item for item in adb_devices() if item["serial"] == serial), None)
    if selected is None:
        raise ControlError("adb_device_missing", "The selected ADB serial is not present; run adb-list again.")
    if selected["bound_to_usbip"]:
        raise ControlError("adb_exported", "Unshare this device from USB/IP before using local ADB.")
    if not selected["local_usb"]:
        raise ControlError("adb_not_local_usb", "This ADB serial was not matched to a USB device physically connected to the Pi.")
    if selected["state"] != "device":
        raise ControlError("adb_not_authorized", f"The selected device is {selected['state']}; authorize the Pi on the touchscreen first.")
    # No -r, -d, or -g: replacing an app, downgrading, or granting all permissions is not implicit.
    result = run([find_program("adb"), "-H", "localhost", "-P", "5037", "-s", serial, "install", str(path)], timeout=300)
    if not any(line.strip() == "Success" for line in result.stdout.splitlines()):
        raise ControlError("adb_install_unconfirmed", "ADB did not report Success: " + result.stdout[-2000:])
    return {"action": "adb-install", "serial": serial, "apk": str(path), "output": result.stdout.strip()}


def load_config() -> dict[str, Any]:
    try:
        metadata = CONFIG.stat()
        if metadata.st_uid != 0 or metadata.st_mode & 0o022:
            raise ValueError("configuration must be root-owned and not group/world writable")
        config = json.loads(CONFIG.read_text())
        ip = ipaddress.IPv4Address(config["client_ipv4"])
        if ip.is_unspecified or ip.is_multicast or ip.is_loopback:
            raise ValueError("client_ipv4 must name the Windows PC")
        port = config.get("port", 3240)
        if not isinstance(port, int) or not 1024 <= port <= 65535:
            raise ValueError("invalid port")
        return {**config, "client_ipv4": str(ip), "port": port}
    except (KeyError, ValueError, OSError) as exc:
        raise ControlError("invalid_config", f"Check {CONFIG}: {exc}") from exc


def firewall_rules(config: dict[str, Any], replace: bool) -> str:
    prefix = "delete table inet usb_free\n" if replace else ""
    return prefix + f'''table inet usb_free {{
 comment "{FIREWALL_COMMENT}"
 chain input {{
  type filter hook input priority -10; policy accept;
  iifname "lo" tcp dport {config["port"]} accept
  ip saddr {config["client_ipv4"]} tcp dport {config["port"]} accept
  tcp dport {config["port"]} reject with tcp reset
 }}
}}
'''


def firewall(action: str) -> dict[str, Any]:
    require_root()
    nft = find_program("nft")
    tables = run([nft, "--json", "list", "tables"])
    exists = any(item.get("table", {}).get("family") == "inet" and item.get("table", {}).get("name") == "usb_free"
                 for item in json.loads(tables.stdout).get("nftables", []))
    if exists:
        detail = json.loads(run([nft, "--json", "list", "table", "inet", "usb_free"]).stdout)
        owned = any(item.get("table", {}).get("comment") == FIREWALL_COMMENT for item in detail.get("nftables", []))
        if not owned:
            raise ControlError("firewall_conflict", "An unrelated inet usb_free table already exists; it was not changed.")
    if action == "remove":
        if exists:
            run([nft, "delete", "table", "inet", "usb_free"])
        return {"action": "firewall-remove"}
    config = load_config()
    rules = firewall_rules(config, exists)
    run([nft, "--check", "--file", "-"], input_text=rules)
    run([nft, "--file", "-"], input_text=rules)
    return {"action": "firewall-apply", "client_ipv4": config["client_ipv4"], "port": config["port"]}


def check_readiness() -> dict[str, Any]:
    checks = [{"name": "linux", "ok": sys.platform == "linux"}, {"name": "usb_sysfs", "ok": SYSFS.is_dir()}]
    for name in ("usbip", "usbipd", "modprobe", "nft", "systemctl"):
        try:
            path = find_program(name)
            checks.append({"name": name, "ok": True, "path": path})
        except ControlError:
            checks.append({"name": name, "ok": False})
    try:
        config = load_config()
        checks.append({"name": "config", "ok": True, "client_ipv4": config["client_ipv4"], "port": config["port"]})
    except ControlError as exc:
        checks.append({"name": "config", "ok": False, "detail": str(exc)})
    if sys.platform == "linux":
        try:
            for service in ("usb-free-firewall.service", "usb-free.service"):
                active = run([find_program("systemctl"), "is-active", service], check=False)
                checks.append({"name": service, "ok": active.returncode == 0, "state": active.stdout.strip()})
            module = run([find_program("modprobe"), "--dry-run", "usbip_host"], check=False)
            checks.append({"name": "usbip_host_module", "ok": module.returncode == 0, "detail": module.stderr.strip() or None})
        except ControlError as exc:
            checks.append({"name": "service_checks", "ok": False, "detail": str(exc)})
    return {"healthy": all(item["ok"] for item in checks), "checks": checks}


def make_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    for name in ("list", "check", "adb-list", "_release-managed", "_serve"):
        command = sub.add_parser(name)
        command.add_argument("--json", action="store_true")
    command = sub.add_parser("share")
    command.add_argument("busid")
    command.add_argument("--expected", required=True)
    command.add_argument("--allow-sensitive", action="store_true")
    command.add_argument("--allow-replug", action="store_true", help="Allow a new USB device number for the same model/serial at this reserved port")
    command.add_argument("--json", action="store_true")
    command = sub.add_parser("unshare")
    command.add_argument("busid")
    command.add_argument("--json", action="store_true")
    command = sub.add_parser("adb-install")
    command.add_argument("--serial", required=True)
    command.add_argument("--apk", required=True)
    command.add_argument("--json", action="store_true")
    command = sub.add_parser("_firewall")
    command.add_argument("firewall_action", choices=("apply", "remove"))
    command.add_argument("--json", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = make_parser().parse_args(argv)
    try:
        if args.action != "check":
            require_linux()
        if args.action == "list":
            result = {"devices": inventory()}
        elif args.action == "check":
            result = check_readiness()
        elif args.action == "share":
            result = share(args.busid, args.expected, args.allow_sensitive, args.allow_replug)
        elif args.action == "unshare":
            result = unshare(args.busid)
        elif args.action == "adb-list":
            result = {"devices": adb_devices()}
        elif args.action == "adb-install":
            result = adb_install(args.serial, args.apk)
        elif args.action == "_release-managed":
            result = release_managed()
        elif args.action == "_firewall":
            result = firewall(args.firewall_action)
        elif args.action == "_serve":
            require_root()
            config = load_config()
            daemon = find_program("usbipd")
            os.execv(daemon, [daemon, "--ipv4", f"--tcp-port={config['port']}"])
            return 1
        else:
            raise AssertionError(args.action)
        response = {"schema_version": SCHEMA_VERSION, "ok": True, "error": None, **result}
        print(json.dumps(response, ensure_ascii=False, indent=None if args.json else 2))
        return 0 if result.get("healthy", True) else 1
    except (ControlError, OSError, ValueError) as exc:
        response = {"schema_version": SCHEMA_VERSION, "ok": False, "error": {
            "code": getattr(exc, "code", "os_error"), "message": str(exc)}}
        if args.json:
            print(json.dumps(response, ensure_ascii=False))
        else:
            print(f"USB Free: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
