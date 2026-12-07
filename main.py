import argparse
import asyncio
import copy
import json
import logging
import re
import sys
from pathlib import Path
from typing import Any

from rich.console import Console
from rich.text import Text

from core.monitor import run_monitor
from ui.terminal import choose_interval, run_dashboard

ROOT = Path(__file__).resolve().parent
CONFIG_PATH = ROOT / "config.json"
LOG_PATH = ROOT / "logs" / "application.log"
DEFAULT_CONFIG = {
    "target_username": "Example",
    "interval": 120,
    "interval_unit": "seconds",
    "preferences": {
        "color": True,
        "show_logo": True,
    },
}
USERNAME_PATTERN = re.compile(r"^[A-Za-z0-9_]{3,16}$")
MAX_INTERVAL_SECONDS = 24 * 60 * 60


def load_config() -> dict[str, Any]:
    if not CONFIG_PATH.exists():
        CONFIG_PATH.write_text(
            json.dumps(DEFAULT_CONFIG, indent=4) + "\n", encoding="utf-8"
        )
    try:
        config = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise ValueError(f"Could not read config.json: {error}") from error
    if not isinstance(config, dict):
        raise ValueError("config.json must contain a JSON object.")

    username = config.get("target_username")
    if not isinstance(username, str) or not USERNAME_PATTERN.fullmatch(username):
        raise ValueError(
            "target_username must be 3–16 characters containing only "
            "letters, numbers, or underscores."
        )

    interval = config.get("interval")
    if isinstance(interval, bool) or not isinstance(interval, int):
        raise ValueError("interval must be a whole number.")
    unit = config.get("interval_unit")
    if unit not in ("seconds", "minutes"):
        raise ValueError('interval_unit must be "seconds" or "minutes".')
    interval_seconds = interval * (60 if unit == "minutes" else 1)
    if interval_seconds < 30 or interval_seconds > MAX_INTERVAL_SECONDS:
        raise ValueError("The checking interval must be between 30 seconds and 24 hours.")

    preferences = config.get("preferences", {})
    if not isinstance(preferences, dict):
        raise ValueError("preferences must be a JSON object.")
    for key in ("color", "show_logo"):
        if key in preferences and not isinstance(preferences[key], bool):
            raise ValueError(f"preferences.{key} must be true or false.")

    config["preferences"] = {
        "color": preferences.get("color", True),
        "show_logo": preferences.get("show_logo", True),
    }
    config["interval_seconds"] = interval_seconds
    return config


def configure() -> None:
    try:
        config = load_config()
    except ValueError as error:
        config = copy.deepcopy(DEFAULT_CONFIG)
        Console().print(
            f"[yellow]Existing configuration is invalid ({error}); "
            "using defaults for this setup.[/yellow]"
        )
    console = Console()
    console.print("[bold]Minecraft Name Sniper configuration[/bold]")
    while True:
        username = input(f"Target username [{config['target_username']}]: ").strip()
        username = username or config["target_username"]
        if USERNAME_PATTERN.fullmatch(username):
            config["target_username"] = username
            break
        console.print("[red]Use 3–16 letters, numbers, or underscores.[/red]")

    seconds = choose_interval(config["interval_seconds"])
    if seconds % 60 == 0:
        config["interval"] = seconds // 60
        config["interval_unit"] = "minutes"
    else:
        config["interval"] = seconds
        config["interval_unit"] = "seconds"
    config.pop("interval_seconds", None)
    CONFIG_PATH.write_text(json.dumps(config, indent=4) + "\n", encoding="utf-8")
    console.print(f"[green]Saved configuration to {CONFIG_PATH.name}.[/green]")


def setup_logging(clear: bool) -> logging.Logger:
    LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger("minecraft_name_sniper")
    logger.setLevel(logging.INFO)
    logger.handlers.clear()
    handler = logging.FileHandler(LOG_PATH, mode="w" if clear else "a", encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    logger.addHandler(handler)
    return logger


async def main() -> int:
    parser = argparse.ArgumentParser(description="Terminal Minecraft username monitor")
    parser.add_argument(
        "--configure", action="store_true", help="Configure the target and interval"
    )
    parser.add_argument(
        "--clear-log", action="store_true", help="Clear the saved activity log before starting"
    )
    args = parser.parse_args()
    console = Console()

    try:
        if args.configure:
            configure()
            return 0
        config = load_config()
        console = Console(
            color_system="auto" if config["preferences"]["color"] else None
        )
        logger = setup_logging(args.clear_log)
        if args.clear_log:
            console.print("[dim]Saved activity log cleared.[/dim]")
        await run_dashboard(
            config,
            logger,
            run_monitor(
                config["target_username"],
                config["interval_seconds"],
                logger,
            ),
            console,
        )
    except (ValueError, OSError) as error:
        console.print(Text(f"Configuration error: {error}", style="bold red"))
        console.print("Run [bold]python main.py --configure[/bold] to update settings.")
        return 2
    except KeyboardInterrupt:
        console.print("\n[bold blue]Monitoring stopped.[/bold blue]")
    except Exception:
        logging.getLogger("minecraft_name_sniper").exception(
            "Unexpected application error"
        )
        console.print(
            "\n[bold red]Unexpected application error.[/bold red] "
            "See logs/application.log for details."
        )
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
