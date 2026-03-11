#!/usr/bin/env python3
"""Simple laptop battery health checker.

Shows battery percentage, charging state, estimated remaining time,
and can optionally watch changes over time.
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path


@dataclass
class BatteryStatus:
    percent: float
    is_plugged: bool
    secs_left: int | None


def _read_sysfs() -> BatteryStatus | None:
    """Linux fallback using /sys/class/power_supply/BAT* files."""
    power_dir = Path("/sys/class/power_supply")
    if not power_dir.exists():
        return None

    battery_dirs = sorted(p for p in power_dir.glob("BAT*") if p.is_dir())
    if not battery_dirs:
        return None

    bat = battery_dirs[0]

    def read_int(name: str) -> int | None:
        f = bat / name
        if f.exists():
            try:
                return int(f.read_text().strip())
            except ValueError:
                return None
        return None

    capacity = read_int("capacity")
    if capacity is None:
        return None

    status_f = bat / "status"
    status = status_f.read_text().strip().lower() if status_f.exists() else "unknown"
    is_plugged = status in {"charging", "full"}

    power_now = read_int("power_now") or read_int("current_now")
    energy_now = read_int("energy_now") or read_int("charge_now")
    secs_left = None

    if power_now and energy_now and power_now > 0:
        hours = energy_now / power_now
        if status == "discharging":
            secs_left = int(hours * 3600)
        elif status == "charging":
            energy_full = read_int("energy_full") or read_int("charge_full")
            if energy_full and energy_full > energy_now:
                secs_left = int(((energy_full - energy_now) / power_now) * 3600)

    return BatteryStatus(percent=float(capacity), is_plugged=is_plugged, secs_left=secs_left)


def _read_upower() -> BatteryStatus | None:
    if shutil.which("upower") is None:
        return None

    try:
        devices = subprocess.check_output(["upower", "-e"], text=True)
    except (subprocess.CalledProcessError, FileNotFoundError):
        return None

    battery_path = None
    for line in devices.splitlines():
        if "battery" in line.lower():
            battery_path = line.strip()
            break
    if not battery_path:
        return None

    try:
        info = subprocess.check_output(["upower", "-i", battery_path], text=True)
    except subprocess.CalledProcessError:
        return None

    percent = None
    state = None
    secs_left = None

    for line in info.splitlines():
        line = line.strip()
        if line.startswith("percentage:"):
            val = line.split(":", 1)[1].strip().rstrip("%")
            try:
                percent = float(val)
            except ValueError:
                pass
        elif line.startswith("state:"):
            state = line.split(":", 1)[1].strip().lower()
        elif line.startswith("time to empty:") or line.startswith("time to full:"):
            txt = line.split(":", 1)[1].strip()
            secs_left = _parse_upower_time(txt)

    if percent is None:
        return None

    return BatteryStatus(percent=percent, is_plugged=(state in {"charging", "fully-charged"}), secs_left=secs_left)


def _parse_upower_time(text: str) -> int | None:
    # Example values: "1.2 hours", "35 minutes", "2.4 hours"
    parts = text.split()
    if len(parts) < 2:
        return None
    try:
        value = float(parts[0])
    except ValueError:
        return None

    unit = parts[1].lower()
    if unit.startswith("hour"):
        return int(value * 3600)
    if unit.startswith("minute"):
        return int(value * 60)
    if unit.startswith("second"):
        return int(value)
    return None


def _read_psutil() -> BatteryStatus | None:
    try:
        import psutil  # type: ignore
    except Exception:
        return None

    battery = psutil.sensors_battery()
    if battery is None:
        return None

    secs_left = battery.secsleft if battery.secsleft >= 0 else None
    return BatteryStatus(percent=float(battery.percent), is_plugged=bool(battery.power_plugged), secs_left=secs_left)


def get_battery_status() -> BatteryStatus | None:
    """Try multiple providers from most-portable to Linux-specific."""
    for provider in (_read_psutil, _read_upower, _read_sysfs):
        status = provider()
        if status is not None:
            return status
    return None


def fmt_duration(seconds: int | None) -> str:
    if seconds is None:
        return "unknown"
    if seconds <= 0:
        return "0m"
    hours, rem = divmod(seconds, 3600)
    minutes = rem // 60
    if hours:
        return f"{hours}h {minutes}m"
    return f"{minutes}m"


def print_status(status: BatteryStatus) -> None:
    state = "Charging" if status.is_plugged else "Discharging"
    print(f"Battery: {status.percent:.1f}%")
    print(f"State:   {state}")
    print(f"ETA:     {fmt_duration(status.secs_left)}")

    if status.percent <= 15 and not status.is_plugged:
        print("⚠️  Low battery warning: plug in your charger soon.")


def main() -> int:
    parser = argparse.ArgumentParser(description="Check laptop battery status")
    parser.add_argument("--watch", type=int, metavar="SECONDS", help="Refresh repeatedly every N seconds")
    args = parser.parse_args()

    interval = args.watch

    if interval is not None and interval <= 0:
        print("--watch must be a positive number of seconds", file=sys.stderr)
        return 2

    while True:
        status = get_battery_status()
        if status is None:
            print("Could not read battery information on this system.", file=sys.stderr)
            return 1

        if interval is not None:
            os.system("clear")
        print_status(status)

        if interval is None:
            return 0

        time.sleep(interval)


if __name__ == "__main__":
    raise SystemExit(main())
