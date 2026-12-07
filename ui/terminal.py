import asyncio
import time
import webbrowser
from collections import deque
from typing import Any

from rich import box
from rich.columns import Columns
from rich.console import Console, Group
from rich.live import Live
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from core.availability import CheckResult
from ui.animation import spinning_r

OFFICIAL_PROFILE_URL = "https://www.minecraft.net/en-us/msaprofile/mygames/editprofile"

PRESETS = [
    ("30 seconds", 30),
    ("1 minute", 60),
    ("2 minutes", 120),
    ("5 minutes", 300),
    ("10 minutes", 600),
]


def choose_interval(current_seconds: int) -> int:
    print("\nChecking interval:")
    for index, (label, _) in enumerate(PRESETS, start=1):
        print(f"  {index}. {label}")
    print("  6. Custom interval")
    default_choice = next(
        (str(index) for index, (_, seconds) in enumerate(PRESETS, start=1)
         if seconds == current_seconds),
        "6",
    )
    while True:
        choice = input(f"Choose [1–6, default {default_choice}]: ").strip()
        choice = choice or default_choice
        if choice in ("1", "2", "3", "4", "5"):
            return PRESETS[int(choice) - 1][1]
        if choice == "6":
            while True:
                raw = input("Custom interval (30 seconds to 24 hours): ").strip()
                try:
                    seconds = int(raw)
                except ValueError:
                    print("Enter a whole number of seconds.")
                    continue
                if 30 <= seconds <= 86400:
                    return seconds
                print("Choose between 30 and 86400 seconds.")
        print("Choose one of the listed options.")


class Dashboard:
    def __init__(self, config: dict[str, Any], show_logo: bool):
        self.username = config["target_username"]
        self.interval_seconds = config["interval_seconds"]
        self.show_logo = show_logo
        self.status = "STARTING"
        self.last_result: CheckResult | None = None
        self.total_checks = 0
        self.next_check = time.monotonic()
        self.history: deque[CheckResult] = deque(maxlen=8)
    def update(self, result: CheckResult | None, total_checks: int, next_check: float):
        self.total_checks = total_checks
        self.next_check = next_check
        if result:
            self.last_result = result
            self.status = "MONITORING"
            self.history.appendleft(result)

    def render(self, frame: int):
        header_items = []
        if self.show_logo:
            header_items.append(spinning_r(frame))
        heading = Text("MINECRAFT NAME SNIPER", style="bold #d8e6ff")
        header_items.append(heading)
        header = Panel(
            Columns(header_items, expand=False, padding=(0, 1)),
            border_style="#174b91",
            box=box.ROUNDED,
            padding=(0, 1),
        )

        availability = self.last_result.status if self.last_result else "WAITING"
        result_style = {
            "PROFILE FOUND": "bold red",
            "NOT FOUND": "bold yellow",
            "RATE LIMITED": "bold yellow",
            "ERROR": "bold red",
            "API ERROR": "bold red",
            "TIMEOUT": "bold red",
            "CONNECTION ERROR": "bold red",
        }.get(availability, "bold #71b7ff")
        target = Table.grid(padding=(0, 2))
        target.add_column(style="dim")
        target.add_column()
        target.add_row("APPLICATION", "Minecraft Name Sniper")
        target.add_row("STATUS", self.status)
        target.add_row("TARGET", self.username)
        target.add_row("PROFILE LOOKUP", Text(availability, style=result_style))
        if self.last_result:
            target.add_row("REQUEST", self.last_result.request_status)
            target.add_row("DETAIL", self.last_result.message)

        remaining = max(0, int(self.next_check - time.monotonic() + 0.999))
        monitoring = Table.grid(padding=(0, 2))
        monitoring.add_column(style="dim")
        monitoring.add_column(style="bold")
        monitoring.add_row("INTERVAL", format_interval(self.interval_seconds))
        monitoring.add_row("NEXT CHECK", format_interval(remaining))
        monitoring.add_row("TOTAL CHECKS", str(self.total_checks))
        last_checked = (
            self.last_result.checked_at.strftime("%Y-%m-%d %H:%M:%S %Z")
            if self.last_result
            else "—"
        )
        monitoring.add_row("LAST CHECK", last_checked)

        activity = Table(
            "TIME", "USERNAME", "RESULT", "REQUEST",
            box=box.SIMPLE, expand=True, border_style="#174b91",
        )
        if not self.history:
            activity.add_row("—", self.username, "Waiting for first check", "—")
        for result in self.history:
            style = "red" if result.status in ("ERROR", "API ERROR", "TIMEOUT", "CONNECTION ERROR") else "white"
            activity.add_row(
                result.checked_at.strftime("%H:%M:%S"),
                result.username,
                Text(result.status, style=style),
                result.request_status,
            )

        return Group(
            header,
            Columns(
                [
                    Panel(target, title="APPLICATION / TARGET", border_style="#174b91"),
                    Panel(monitoring, title="MONITORING", border_style="#174b91"),
                ],
                equal=True,
                expand=True,
            ),
            Panel(activity, title="ACTIVITY LOG", border_style="#174b91"),
            Text(
                "Ctrl+C to stop  •  python main.py --configure to change settings  •  "
                "python main.py --clear-log to clear saved activity",
                style="dim",
                justify="center",
            ),
        )


def format_interval(seconds: int) -> str:
    minutes, remainder = divmod(seconds, 60)
    if minutes and remainder:
        return f"{minutes}m {remainder}s"
    if minutes:
        return f"{minutes}m"
    return f"{remainder}s"


async def run_dashboard(config, logger, monitor, console: Console):
    dashboard = Dashboard(config, config["preferences"]["show_logo"])
    started = time.monotonic()
    not_found_alerted = False

    async def animate(live: Live):
        while True:
            frame = int((time.monotonic() - started) * 8) % 32
            live.update(dashboard.render(frame), refresh=True)
            await asyncio.sleep(0.125)

    with Live(
        dashboard.render(0),
        console=console,
        refresh_per_second=8,
        screen=True,
        transient=False,
    ) as live:
        animation_task = asyncio.create_task(animate(live))
        try:
            async for result, total_checks, next_check in monitor:
                dashboard.update(result, total_checks, next_check)
                live.update(dashboard.render(int((time.monotonic() - started) * 8) % 32))
                if result and result.status == "NOT FOUND" and not not_found_alerted:
                    not_found_alerted = True
                    logger.info(
                        "Manual action alert shown for username=%s; lookup does not confirm availability",
                        result.username,
                    )
                    live.stop()
                    try:
                        console.print(
                            "\a[bold yellow]No public profile was found for "
                            f"{result.username}.[/bold yellow]"
                        )
                        console.print(
                            "[yellow]This does not confirm the name is available. "
                            "Minecraft must verify it.[/yellow]"
                        )
                        answer = input(
                            "Open Minecraft's official profile page to check or "
                            "attempt the change manually? [y/N]: "
                        ).strip().lower()
                        if answer in {"y", "yes"}:
                            try:
                                opened = webbrowser.open(OFFICIAL_PROFILE_URL, new=2)
                            except OSError as error:
                                opened = False
                                logger.warning("Could not open official profile page: %s", error)
                            if opened:
                                console.print(
                                    "[green]Opened Minecraft's official page. "
                                    "Review and submit any change there.[/green]"
                                )
                                logger.info("Opened official Minecraft profile page")
                            else:
                                console.print(
                                    "[yellow]Could not open a browser. Visit: "
                                    f"{OFFICIAL_PROFILE_URL}[/yellow]"
                                )
                                logger.warning(
                                    "Could not open official profile page; displayed URL"
                                )
                    finally:
                        live.start()
                elif result and result.status == "PROFILE FOUND":
                    not_found_alerted = False
        finally:
            animation_task.cancel()
            try:
                await animation_task
            except asyncio.CancelledError:
                pass
