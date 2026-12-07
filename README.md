# Minecraft Name Sniper

A lightweight, terminal-only Minecraft Java profile monitor for Python 3.12+.
It uses the public Mojang profile lookup API and never attempts to change a
Minecraft username.

> **Availability limitation:** profile lookup confirms whether a profile is
> returned for a name. The public lookup does not confirm whether a name that
> has no returned profile is actually available to claim. The application
> therefore reports **NOT FOUND** and explicitly labels availability
> unconfirmed; it does not use unofficial availability endpoints or account
> credentials.

## Requirements

- Python 3.12 or newer
- Internet access
- `rich` (installed from `requirements.txt`)

## Install and run

From this directory, in Windows Terminal, PowerShell, Command Prompt, or another
terminal:

```powershell
py -3.12 -m pip install -r requirements.txt
py -3.12 main.py
```

On systems where `python` points to Python 3.12+, use:

```text
python -m pip install -r requirements.txt
python main.py
```

The first run creates `config.json` if it is missing, creates the `logs`
directory, and starts monitoring. Press **Ctrl+C** to stop cleanly.

## Configure

Edit `config.json` directly or run the interactive terminal setup:

```text
python main.py --configure
```

The configuration supports the interval presets 30 seconds, 1, 2, 5, and 10
minutes, plus a custom interval from 30 seconds through 24 hours.

```json
{
    "target_username": "Example",
    "interval": 120,
    "interval_unit": "seconds",
    "preferences": {
        "color": true,
        "show_logo": true
    }
}
```

`interval_unit` must be `seconds` or `minutes`. Minecraft Java usernames must
be 3–16 letters, numbers, or underscores. The animated extruded R can be hidden
with `"show_logo": false`.

## Dashboard and logs

The dashboard displays the profile lookup result, request status, check count,
last-check timestamp, and countdown to the next request. The R animation is
rendered by the terminal dashboard without starting a separate busy worker.
Each check (including errors) is recorded in `logs/application.log`.

When no profile is returned, the terminal sounds an alert and offers to open
Minecraft's official profile page. This is only a prompt to verify or attempt
a change manually: **NOT FOUND does not mean available**, and the application
does not submit a name change or handle account credentials. Declining the
prompt returns to monitoring. The alert is shown once until a profile is
found again.

Clear the saved activity log before starting:

```text
python main.py --clear-log
```

The configured minimum interval is 30 seconds. On HTTP 429 responses, the
monitor also honors a valid `Retry-After` delay if it is longer. Network,
timeout, API, and rate-limit errors are shown in the dashboard and monitoring
continues after the configured delay.

No Microsoft or Minecraft access tokens are collected or stored. The app uses
only public profile lookup and does not automate authenticated name changes.
