# Laptop Battery Checker

Small command-line software to check your laptop battery life.

## Usage

```bash
python3 battery_checker.py
```

Watch mode (updates every 10 seconds):

```bash
python3 battery_checker.py --watch 10
```

## What it shows

- Current battery percent
- Charging/discharging state
- Estimated remaining time (or time to full when charging, when available)
- Low battery warning when below 15%

## Compatibility

The script tries multiple providers in this order:

1. `psutil` (if installed)
2. Linux `upower` command (if available)
3. Linux `/sys/class/power_supply/BAT*` fallback

If none are available, it exits with an error message.
