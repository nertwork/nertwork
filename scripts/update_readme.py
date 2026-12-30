#!/usr/bin/env python3
"""Nertwork GitHub Open Source Attribution & Profile Sync CLI (`github-oss` / `sync_github_profile.py`).

Queries live status of all upstream Open Source Pull Requests and companion Issues authored by
`@nertwork` (James Farr Gomez <james@nertwork.com>) across Home Assistant, Smart Home & Clean Energy,
Omarchy Linux / Hyprland / Quickshell, and Cloud/Network Infrastructure:

Subcommands (<150 tokens by default):
  summary     Compact <150-token summary of @nertwork merged & open upstream PRs and companion Issues
  prs         Detailed table of tracked upstream PRs (state, head SHA, issue link, comments, merge status)
  issues      Detailed status of companion upstream GitHub Issues filed by @nertwork
  comments    Show recent maintainer/bot comments & reviews on tracked PRs and Issues
  sync        Regenerate and push https://github.com/nertwork/nertwork (README.md + 6h GitHub Action)
  add         Register a new upstream PR/Issue in TRACKED_CONTRIBUTIONS (and optionally link Fixes #<issue> & push)
  ha-patches  Run ops/smarthome/tools/check_upstream_fixes.py to audit all 14 live HA patches & upstream PRs

Also embedded inside `nertwork/nertwork/scripts/update_readme.py` so GitHub Actions
(`.github/workflows/update-profile.yml`) auto-updates `https://github.com/nertwork` every 6 hours.
"""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import html
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from typing import Any
import urllib.error
import urllib.parse
import urllib.request

GITHUB_USER = "nertwork"
USER_AGENT = "nertwork-profile-sync/1.1"

# BEGIN_TRACKED_CONTRIBUTIONS
TRACKED_CONTRIBUTIONS: list[dict[str, Any]] = [
    {
        "category": "smarthome",
        "repo": "home-assistant-libs/aiowebostv",
        "pr": 778,
        "issue": None,
        "component": "LG webOS TV (`aiowebostv`)",
        "summary": "Retrieve exceptions from all initial `subscribe_tasks` on failure to prevent unretrieved task warnings on Python 3.14 (shipped in `aiowebostv==1.0.0` / HA Core `2026.11.0`).",
    },
    {
        "category": "smarthome",
        "repo": "thomluther/anker-solix-api",
        "pr": 350,
        "issue": None,
        "component": "Anker SOLIX Python API",
        "summary": "Add Solarbank PPS (`F3000` / `A1782`) Home System MQTT telemetry (`0421` `a5`/`a6`/`d8`), realtime status requests, and PV channel mapping.",
    },
    {
        "category": "smarthome",
        "repo": "thomluther/anker-solix-api",
        "pr": 351,
        "issue": None,
        "component": "Anker SOLIX Python API",
        "summary": "Add Storm Guard (`disaster_backup`) and TOU usage mode schedule support (`modify_solix_use_time`) for Solarbank PPS `A1782` (`F3000`) (incorporated upstream in `3.9.2`).",
        "manual_merge_note": "Incorporated Upstream",
    },
    {
        "category": "smarthome",
        "repo": "zabuldon/teslajsonpy",
        "pr": 524,
        "issue": None,
        "component": "Tesla JSON Python (`teslajsonpy`)",
        "summary": "Add Tesla Powerwall Storm Watch (`storm_mode_enabled`) properties and controller commands (released in `teslajsonpy==3.14.0`).",
    },
    {
        "category": "smarthome",
        "repo": "alandtse/tesla",
        "pr": 1247,
        "issue": None,
        "component": "Tesla Custom Integration (`tesla_custom`)",
        "summary": "Add Tesla Powerwall Storm Watch switch entity (`StormWatchSwitch`).",
    },
    {
        "category": "smarthome",
        "repo": "alandtse/tesla",
        "pr": 1256,
        "issue": 1255,
        "component": "Tesla Custom Integration (`tesla_custom`)",
        "summary": "Guard `teslamate.py` against empty/float MQTT payloads (`cast_int`) and validate `TeslaCarShiftState` enum options during concurrent streaming (shipped in `v3.28.1`).",
    },
    {
        "category": "smarthome",
        "repo": "home-assistant-libs/aioeagle",
        "pr": 135,
        "issue": 136,
        "component": "Rainforest EAGLE-3 / EAGLE-200 (`aioeagle`)",
        "summary": "Handle empty `<Device/>` XML responses and omitted component/variable fields in `ElectricMeter` during Zigbee HAN congestion.",
    },
    {
        "category": "smarthome",
        "repo": "jbergler/hass-ttlock",
        "pr": 367,
        "issue": 366,
        "component": "TTLock Integration (`hass-ttlock`)",
        "summary": "Extend `REVERIFY_GRACE` to locks with an online G2 Wi-Fi gateway (`gateway_online`), reset retry grace on webhook push, and restore `Lock` state on startup via `RestoreEntity`.",
    },
    {
        "category": "smarthome",
        "repo": "xZetsubou/hass-localtuya",
        "pr": 904,
        "issue": 909,
        "component": "LocalTuya Integration (`hass-localtuya`)",
        "summary": "Fix `UnboundLocalError` (`prefix`) and `AffixData` set hashability in `pytuya/parser.py` when logging unknown 4-byte header prefixes.",
    },
    {
        "category": "smarthome",
        "repo": "FunkeyFlo/ps5-mqtt",
        "pr": 704,
        "issue": 703,
        "component": "PlayStation 5 MQTT (`ps5-mqtt`)",
        "summary": "Use `takeEvery` for per-device Redux sagas (`REGISTER_DEVICE`, `UPDATE_HOME_ASSISTANT`), `continue` past transitioning consoles, and support comma-separated DDP broadcast targets (shipped in `v1.9.0`).",
    },
    {
        "category": "smarthome",
        "repo": "tsightler/ring-mqtt-ha-addon",
        "pr": 128,
        "issue": None,
        "component": "Ring-MQTT Add-on (`ring-mqtt-ha-addon`)",
        "summary": "Use `str` schema for `disarm_code` in `config.yaml` so Home Assistant Supervisor's `addon_pwned` check does not flag 4-digit keypad PINs against HaveIBeenPwned.",
    },
    {
        "category": "smarthome",
        "repo": "JeffSteinbok/hass-dreo",
        "pr": 828,
        "issue": 22,
        "component": "Dreo Smart Device Integration (`hass-dreo`)",
        "summary": "Add support for `001` MCU revision of `DR-HAP003S` Air Purifier (shipped in `v1.11.11`).",
    },
    {
        "category": "smarthome",
        "repo": "thomluther/ha-anker-solix",
        "pr": 641,
        "issue": None,
        "component": "Anker SOLIX HA Integration (`ha-anker-solix`)",
        "summary": "Use `SolixPpsBatteryStatus` enum for `SOLARBANK_PPS` `battery_status` sensor (manually merged upstream by maintainer).",
        "manual_merge_note": "Merged Manually",
    },
    {
        "category": "smarthome",
        "repo": "thomluther/ha-anker-solix",
        "pr": 643,
        "issue": None,
        "component": "Anker SOLIX HA Integration (`ha-anker-solix`)",
        "summary": "Support Storm Guard and backup usage mode entities (`select.py`, `datetime.py`) for `A1782` (`F3000`, incorporated into upstream `SB_PPS` support).",
        "manual_merge_note": "Incorporated Upstream",
    },
    {
        "category": "omarchy",
        "repo": "tmn73/omarchy-calendar",
        "pr": 46,
        "issue": None,
        "component": "Omarchy Calendar (`omarchy-calendar`)",
        "summary": "Resolve Google Calendar event `html_link` for Evolution Data Server (EDS) CalDAV sources.",
    },
    {
        "category": "omarchy",
        "repo": "meviusisback/omarchy-hw-monitor",
        "pr": 6,
        "issue": None,
        "component": "Omarchy Hardware Monitor (`omarchy-hw-monitor`)",
        "summary": "Identify browser tab domains and process roles in `proc_top` with `tmpfs` caching.",
    },
    {
        "category": "omarchy",
        "repo": "omacom/omarchy",
        "pr": 16008,
        "issue": 16006,
        "component": "Omarchy Linux (`omarchy`)",
        "summary": "Close the Quickshell network credential prompt on non-reprompting Wi-Fi connect failures (`failNetworkAction` and `wifiActionFailDelay`).",
    },
    {
        "category": "omarchy",
        "repo": "twiking/omasettings",
        "pr": 30,
        "issue": 36,
        "component": "OmaSettings (`omasettings`)",
        "summary": "Deduplicate numbered NetworkManager Wi-Fi profiles (`<SSID> 1`), clear stale interface bindings, and unescape colons in SSIDs.",
    },
    {
        "category": "infra",
        "repo": "HappyPathway/github-runner-image",
        "pr": 9,
        "issue": None,
        "component": "GitHub Actions Runner Image",
        "summary": "Add Python `venv` and workflow automation updates for self-hosted GitHub Actions runner image builds.",
    },
    {
        "category": "infra",
        "repo": "jarischaefer/docker-librenms",
        "pr": 123,
        "issue": 119,
        "component": "Docker LibreNMS (`docker-librenms`)",
        "summary": "Release version bumps (`1.68` / `1.69`) and distributed poller memcached support.",
    },
    {
        "category": "infra",
        "repo": "mrlesmithjr/ansible-frr",
        "pr": 56,
        "issue": 43,
        "component": "FRRouting Ansible Role (`ansible-frr`)",
        "summary": "Add BGP Listen Range support, OSPF distribute lists (`#28`), BGP neighbor timers (`#16`), Ubuntu 18/20 `iproute2` support (`#20`), and check-mode fixes (`#17`) across 9 merged PRs.",
    },
    {
        "category": "omarchy",
        "repo": "typecraft-dev/oma-cast",
        "pr": 88,
        "issue": 87,
        "component": "Oma-Cast Launcher (`oma-cast`)",
        "summary": "Accept numpad keys across `Qt.KeypadModifier`, navigation keysyms, and Wayland scan codes in launcher search, calculator, argument pills, and popup filter inputs.",
    },
    {
        "category": "smarthome",
        "repo": "FunkeyFlo/ps5-mqtt",
        "pr": 709,
        "issue": 708,
        "component": "PlayStation 5 MQTT (`ps5-mqtt`)",
        "summary": "Debounce single transient UDP `playactor.check` failures during out-of-band console wake, clear `transitioning` in `UPDATE_HOME_ASSISTANT`, and deduplicate offline MQTT state updates (shipped in `v1.9.1`).",
    },
    {
        "category": "smarthome",
        "repo": "apetrycki/daikinskyport",
        "pr": 164,
        "issue": 163,
        "component": "Daikin Skyport (`daikinskyport`)",
        "summary": "Scope `TARGET_TEMPERATURE` vs `TARGET_TEMPERATURE_RANGE` by active `hvac_mode` and implement `turn_on`/`turn_off` on `Thermostat` for Alexa Smart Home compatibility (shipped in `v1.2.0`).",
    },
    {
        "category": "smarthome",
        "repo": "hacs/default",
        "pr": 15430,
        "issue": None,
        "component": "HACS Default Repository (`hacs/default`)",
        "summary": "Register `nertwork/ha-sce-tou` (SCE Time-of-Use Rates & Solar Billing) in the official Home Assistant Community Store (HACS) default integration catalog.",
    },
    {
        "category": "smarthome",
        "repo": "thomluther/ha-anker-solix",
        "pr": 684,
        "issue": 683,
        "component": "Anker SOLIX HA Integration (`ha-anker-solix`)",
        "summary": "Guard MQTT `update_callback` against closed event loop during Home Assistant shutdown (closed; superseded by upstream `v3.9.2` fix).",
    },
    {
        "category": "smarthome",
        "repo": "home-assistant/core",
        "pr": 200709,
        "issue": 200708,
        "component": "LetPot Integration (`letpot`)",
        "summary": "Use explicit `is not None` check in `letpot/sensor.py` so `TemperatureUnit.FAHRENHEIT` (`IntEnum(0)`) is not treated as falsy and misreported as Celsius.",
    },
]
# END_TRACKED_CONTRIBUTIONS

PUBLISHED_PROJECTS: list[dict[str, str]] = [
    {
        "repo": "nertwork/bluepill",
        "plugin_id": "Desktop / CLI / macOS Relay (AUR: bluepill | Brew: nertwork/tap/bluepill)",
        "title": "BluePill — Native Linux/Wayland iMessage, SMS & RCS Client + macOS Relay",
        "description": "Native C++20 & Qt6/QML desktop and CLI client for Apple iMessage, RCS, and SMS on Linux (`yay -S bluepill`) + headless zero-Electron macOS `chat.db` relay daemon & Web UI (`brew install nertwork/tap/bluepill`).",
    },
    {
        "repo": "nertwork/nxtflow",
        "plugin_id": "Kubernetes / Helm / CLI / MCP (oci://ghcr.io/nertwork/charts/nxtflow)",
        "title": "Nxtflow — Multi-Protocol NetFlow v5/v9, IPFIX & sFlow v5 Observability Platform",
        "description": "Open-source multi-protocol NetFlow v5/v9, IPFIX, and sFlow v5 observability platform for Kubernetes (`standalone`, `integrated`, and `collector` Helm modes) with GoFlow2, Python DNS/Geo/NetBox enricher, Loki, Prometheus, Grafana Sankey dashboards, CLI, and FastMCP server.",
    },
    {
        "repo": "nertwork/homebrew-tap",
        "plugin_id": "macOS Homebrew Tap (nertwork/tap)",
        "title": "Nertwork Homebrew Tap (`nertwork/tap`)",
        "description": "Official macOS Homebrew Tap (`brew install nertwork/tap/bluepill`) providing universal bottles and LaunchAgent services for the BluePill headless macOS relay daemon and Web UI.",
    },
    {
        "repo": "nertwork/ha-sce-tou",
        "plugin_id": "Home Assistant HACS (Custom Integration)",
        "title": "SCE Time-of-Use (TOU) Rates & Solar Billing (`ha-sce-tou`)",
        "description": "Home Assistant HACS custom integration providing 5-decimal bill-verified Southern California Edison (SCE) TOU rates (`TOU-D-5-8PM`, `TOU-D-4-9PM`, `TOU-D-PRIME`), Regions 5–16, NEM 2.0/3.0 export credits, SCE holiday awareness, live `sce.com` tariff drift detection, and billing-cycle projection.",
    },
    {
        "repo": "nertwork/omarchy-ai-agents",
        "plugin_id": "nertwork.agents",
        "title": "Omarchy AI Agents (`nertwork.agents`)",
        "description": "Real-time status, rate-limit, and token usage bar panel for AI coding assistants (Claude Code, OpenAI Codex, GitHub Copilot, Grok, Antigravity) on Omarchy Linux / Quickshell.",
    },
    {
        "repo": "nertwork/omarchy-network-info",
        "plugin_id": "nertwork.network-info",
        "title": "Omarchy Network Intelligence (`nertwork.network-info`)",
        "description": "Unified network intelligence, public/LAN IP telemetry, Wi-Fi RSSI, and live interface bandwidth monitor for Omarchy (`omarchy-shell`).",
    },
    {
        "repo": "nertwork/omarchy-ip-info",
        "plugin_id": "nertwork.ip-info",
        "title": "Omarchy IP Telemetry Widget (`nertwork.ip-info`)",
        "description": "Compact public/LAN IP address and geo-ASN status bar widget for Omarchy (`omarchy-shell`).",
    },
    {
        "repo": "nertwork/omarchy-battery-health",
        "plugin_id": "nertwork.power",
        "title": "Omarchy Battery Health & Power (`nertwork.power`)",
        "description": "Battery health diagnostics, 80% charge threshold limiting, and real-time power draw analytics for Omarchy Linux laptops.",
    },
    {
        "repo": "nertwork/omarchy-drawer",
        "plugin_id": "nertwork.drawer",
        "title": "Omarchy Foldable Bar Drawer (`nertwork.drawer`)",
        "description": "Foldable status bar drawer container for Omarchy widgets with smooth expand/collapse animations.",
    },
    {
        "repo": "nertwork/proxmox-image",
        "plugin_id": "Infrastructure",
        "title": "Proxmox Cloud-Init Image Builder (`proxmox-image`)",
        "description": "Automated Ubuntu & Rocky Linux Cloud-Init VM template builder for Proxmox VE clusters.",
    },
    {
        "repo": "nertwork/change-acs-password",
        "plugin_id": "Network Automation",
        "title": "Cisco ACS Automation (`change-acs-password` & `acsclient`)",
        "description": "Python automation toolkit and library for managing enterprise Cisco ACS appliances.",
    },
]


def _get_github_token() -> str:
    """Resolve GitHub token from HashiCorp Vault, `gh auth token`, or environment."""
    try:
        env = dict(os.environ)
        env.pop("VAULT_NAMESPACE", None)
        env["VAULT_ADDR"] = os.environ.get("VAULT_ADDR_NERTWORK", "https://vault.nertwork.com")
        for vt in (Path.home() / ".vault-token.nertwork", Path.home() / ".vault-token"):
            if vt.exists():
                env["VAULT_TOKEN"] = vt.read_text(encoding="utf-8").strip()
                break
        proc = subprocess.run(
            ["vault", "kv", "get", "-field=token", "terraform_keys/github_token"],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
            env=env,
        )
        if proc.returncode == 0 and proc.stdout.strip():
            return proc.stdout.strip()
    except Exception:
        pass
    try:
        gh_env = {k: v for k, v in os.environ.items() if k not in ("GITHUB_TOKEN", "GH_TOKEN")}
        gh_proc = subprocess.run(
            ["gh", "auth", "token", "--hostname", "github.com"],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
            env=gh_env,
        )
        if gh_proc.returncode == 0 and gh_proc.stdout.strip():
            return gh_proc.stdout.strip()
    except Exception:
        pass
    for env_key in ("GH_TOKEN", "GITHUB_TOKEN", "PAT_TOKEN"):
        val = os.environ.get(env_key, "").strip()
        if val:
            return val
    return ""


def _gh_request(
    url: str,
    token: str,
    method: str = "GET",
    payload: dict[str, Any] | None = None,
) -> dict[str, Any]:
    headers = {
        "User-Agent": USER_AGENT,
        "Accept": "application/vnd.github.v3+json",
    }
    if token:
        headers["Authorization"] = f"token {token}"
    body = None
    if payload is not None:
        body = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=body, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=12) as resp:
            return json.loads(resp.read().decode("utf-8", errors="replace"))
    except Exception as exc:
        return {"error": str(exc)}


def _gh_get(url: str, token: str) -> dict[str, Any]:
    return _gh_request(url, token, method="GET")


DEFAULT_FEATURED_POSTS: list[dict[str, str]] = [
    {
        "title": "Introducing BluePill (v1.1.0): Native Linux/Wayland C++20 & Qt6 iMessage Client + Zero-Electron macOS Relay",
        "link": "https://www.nertwork.com/2026/11/11/introducing-bluepill-imessage-linux/",
    },
    {
        "title": "Autonomous Cloud & Infrastructure SecOps: Integrating Wazuh SIEM/XDR, HashiCorp Vault, and Agentic AI Across AWS, GCP, and Proxmox Fleets",
        "link": "https://www.nertwork.com/2026/11/10/autonomous-cloud-and-infrastructure-secops-wazuh-siem-xdr-hashicorp-vault-and-agentic-ai/",
    },
    {
        "title": "Leveraging AI for a Homelab: Declarative Proxmox VE Infrastructure with Terraform, Pulumi & GitLab CI/CD",
        "link": "https://www.nertwork.com/2026/11/10/leveraging-ai-for-a-homelab-proxmox-terraform-gitlab-pulumi/",
    },
    {
        "title": "Enforcing Network Standards Across a 1,000+ Device Fleet with Agentic AI",
        "link": "https://www.nertwork.com/2026/10/30/enforcing-network-standards-across-a-1000-device-fleet-with-agentic-ai/",
    },
]


def fetch_latest_nertwork_posts(limit: int = 5) -> list[dict[str, str]]:
    """Fetch latest published posts from www.nertwork.com REST API, falling back to curated defaults."""
    url = f"https://www.nertwork.com/wp-json/wp/v2/posts?per_page={limit}&status=publish&_fields=title,link,date"
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            items = json.loads(resp.read().decode("utf-8"))
        posts: list[dict[str, str]] = []
        for item in items:
            raw_t = item.get("title", {}).get("rendered") if isinstance(item.get("title"), dict) else str(item.get("title", ""))
            title = html.unescape(re.sub(r"<[^>]+>", "", raw_t or "")).strip()
            link = str(item.get("link") or "").strip()
            if title and link:
                posts.append({"title": title, "link": link})
        if posts:
            return posts
    except Exception:
        pass
    return list(DEFAULT_FEATURED_POSTS)


def fetch_live_contributions(token: str) -> dict[str, Any]:
    """Query GitHub API in parallel for all tracked PRs plus overall @nertwork search counts."""
    def _fetch_one(item: dict[str, Any]) -> dict[str, Any]:
        repo = item["repo"]
        pr_num = item["pr"]
        data = _gh_get(f"https://api.github.com/repos/{repo}/pulls/{pr_num}", token)
        merged = bool(data.get("merged"))
        raw_state = str(data.get("state", "open")).lower()
        head_sha = str((data.get("head") or {}).get("sha") or "")[:7]
        comments = int(data.get("comments", 0)) + int(data.get("review_comments", 0))
        mergeable_state = str(data.get("mergeable_state") or "unknown")
        if mergeable_state == "unstable" and data.get("mergeable") is True:
            mergeable_state = "clean (awaiting maintainer CI)"
        if merged:
            status = "MERGED"
            badge = f"![Merged](https://img.shields.io/badge/PR_%23{pr_num}-Merged-8957e5?style=flat-square&logo=github)"
        elif raw_state == "open":
            status = "OPEN"
            badge = f"![Open](https://img.shields.io/badge/PR_%23{pr_num}-Open-2ea043?style=flat-square&logo=github)"
        elif item.get("manual_merge_note"):
            status = "MERGED_MANUALLY"
            label = urllib.parse.quote(item["manual_merge_note"].replace(" ", "_"))
            badge = f"![{item['manual_merge_note']}](https://img.shields.io/badge/PR_%23{pr_num}-{label}-8957e5?style=flat-square&logo=github)"
        else:
            status = "CLOSED"
            badge = f"![Closed](https://img.shields.io/badge/PR_%23{pr_num}-Closed-6e7681?style=flat-square&logo=github)"

        created_at = str(data.get("created_at") or "")[:10]
        merged_at = str(data.get("merged_at") or "")[:10]
        updated_at = str(data.get("updated_at") or "")[:10]
        return {
            **item,
            "status": status,
            "badge": badge,
            "head_sha": head_sha,
            "comments": comments,
            "mergeable_state": mergeable_state,
            "title": data.get("title") or item["summary"],
            "created_at": created_at,
            "merged_at": merged_at,
            "updated_at": updated_at,
            "pr_url": f"https://github.com/{repo}/pull/{pr_num}",
            "issue_url": f"https://github.com/{repo}/issues/{item['issue']}" if item.get("issue") else None,
        }

    with ThreadPoolExecutor(max_workers=8) as ex:
        enriched = list(ex.map(_fetch_one, TRACKED_CONTRIBUTIONS))

    all_prs = _gh_get(
        f"https://api.github.com/search/issues?q=author:{GITHUB_USER}+is:pr&per_page=1",
        token,
    )
    merged_prs = _gh_get(
        f"https://api.github.com/search/issues?q=author:{GITHUB_USER}+is:pr+is:merged&per_page=1",
        token,
    )
    open_prs = _gh_get(
        f"https://api.github.com/search/issues?q=author:{GITHUB_USER}+is:pr+is:open&per_page=1",
        token,
    )
    all_issues = _gh_get(
        f"https://api.github.com/search/issues?q=author:{GITHUB_USER}+is:issue&per_page=1",
        token,
    )

    bluepill_rel = _gh_get("https://api.github.com/repos/nertwork/bluepill/releases/latest", token)
    bluepill_version = str(bluepill_rel.get("tag_name") or "v1.2.2").strip() or "v1.2.2"
    bluepill_tests = 68
    try:
        t_req = urllib.request.Request(
            "https://raw.githubusercontent.com/nertwork/bluepill/main/tests/imsg_tests.cpp",
            headers={"User-Agent": USER_AGENT},
        )
        with urllib.request.urlopen(t_req, timeout=10) as resp:
            cnt = len(re.findall(r"^\s*void\s+test[A-Za-z0-9_]+\s*\(", resp.read().decode("utf-8", errors="ignore"), re.M))
            if cnt > 0:
                bluepill_tests = cnt
    except Exception:
        pass

    tracked_keys = {(it["repo"].lower(), int(it["pr"])) for it in TRACKED_CONTRIBUTIONS}
    discovered_prs: list[dict[str, Any]] = []
    search_prs = _gh_get(
        f"https://api.github.com/search/issues?q=author:{GITHUB_USER}+is:pr+-user:{GITHUB_USER}&sort=updated&per_page=100",
        token,
    )
    for raw in search_prs.get("items") or []:
        repo_url = str(raw.get("repository_url") or "")
        parts = repo_url.rstrip("/").split("/")
        if len(parts) < 2:
            continue
        repo_name = f"{parts[-2]}/{parts[-1]}"
        pr_num = int(raw.get("number") or 0)
        if not pr_num or (repo_name.lower(), pr_num) in tracked_keys:
            continue
        pr_info = raw.get("pull_request") or {}
        is_merged = bool(pr_info.get("merged_at"))
        is_open = str(raw.get("state") or "").lower() == "open"
        if not is_merged and not is_open:
            continue
        badge = (
            f"![Merged](https://img.shields.io/badge/PR_%23{pr_num}-Merged-8957e5?style=flat-square&logo=github)"
            if is_merged
            else f"![Open](https://img.shields.io/badge/PR_%23{pr_num}-Open-2ea043?style=flat-square&logo=github)"
        )
        discovered_prs.append(
            {
                "repo": repo_name,
                "pr": pr_num,
                "pr_url": str(raw.get("html_url") or f"https://github.com/{repo_name}/pull/{pr_num}"),
                "title": str(raw.get("title") or "").strip(),
                "badge": badge,
                "updated_at": str(raw.get("updated_at") or "")[:10],
            }
        )

    curated_repos = {p["repo"].lower() for p in PUBLISHED_PROJECTS}
    curated_repos.add(f"{GITHUB_USER}/{GITHUB_USER}".lower())
    discovered_projects: list[dict[str, str]] = []
    owned_repos = _gh_get(
        f"https://api.github.com/users/{GITHUB_USER}/repos?type=owner&per_page=100&sort=pushed",
        token,
    )
    if isinstance(owned_repos, list):
        for r in owned_repos:
            if r.get("fork") or r.get("archived") or r.get("private"):
                continue
            full_name = str(r.get("full_name") or "")
            if not full_name or full_name.lower() in curated_repos:
                continue
            desc = str(r.get("description") or "").strip()
            if not desc:
                continue
            lang = str(r.get("language") or "Infra / Automation").strip()
            discovered_projects.append(
                {
                    "repo": full_name,
                    "language": lang,
                    "description": desc,
                    "pushed_at": str(r.get("pushed_at") or "")[:10],
                }
            )

    return {
        "updated_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "featured_posts": fetch_latest_nertwork_posts(limit=5),
        "bluepill_version": bluepill_version,
        "bluepill_tests": bluepill_tests,
        "discovered_prs": discovered_prs,
        "discovered_projects": discovered_projects,
        "totals": {
            "total_prs": int(all_prs.get("total_count", len(enriched))),
            "merged_prs": int(merged_prs.get("total_count", 0)),
            "open_prs": int(open_prs.get("total_count", 0)),
            "total_issues": int(all_issues.get("total_count", 0)),
            "tracked_count": len(enriched),
            "tracked_merged": sum(1 for x in enriched if x["status"] in ("MERGED", "MERGED_MANUALLY")),
            "tracked_open": sum(1 for x in enriched if x["status"] == "OPEN"),
        },
        "items": enriched,
    }


def render_readme(data: dict[str, Any]) -> str:
    """Render the complete Markdown for `nertwork/nertwork/README.md`."""
    totals = data["totals"]
    items = data["items"]
    bp_ver = str(data.get("bluepill_version") or "v1.2.2")
    bp_tests = int(data.get("bluepill_tests") or 68)

    def _render_table(cat: str) -> str:
        rows = [
            "| Status | Upstream Repository & Component | Pull Request & Issue | Technical Summary |",
            "| :--- | :--- | :--- | :--- |",
        ]
        for it in items:
            if it["category"] != cat:
                continue
            repo = it["repo"]
            pr_link = f"[`#{it['pr']}`]({it['pr_url']})"
            if it.get("issue") and it.get("issue_url"):
                pr_link += f" / [Issue `#{it['issue']}`]({it['issue_url']})"
            repo_col = f"**[{repo}](https://github.com/{repo})**<br><sub>{it['component']}</sub>"
            rows.append(f"| {it['badge']} | {repo_col} | {pr_link} | {it['summary']} |")
        return "\n".join(rows)

    proj_rows = [
        "| Repository | Category / Plugin ID | Description |",
        "| :--- | :--- | :--- |",
    ]
    for p in PUBLISHED_PROJECTS:
        desc = p["description"]
        proj_rows.append(
            f"| **[`{p['repo']}`](https://github.com/{p['repo']})** | `{p['plugin_id']}` | {desc} |"
        )
    proj_table = "\n".join(proj_rows)

    discovered_prs = data.get("discovered_prs") or []
    discovered_pr_section = ""
    if discovered_prs:
        dp_rows = [
            "| Status | Upstream Repository | Pull Request | Title | Updated |",
            "| :--- | :--- | :--- | :--- | :--- |",
        ]
        for dp in discovered_prs:
            title_clean = dp["title"].replace("|", "\\|")
            dp_rows.append(
                f"| {dp['badge']} | **[{dp['repo']}](https://github.com/{dp['repo']})** | [`#{dp['pr']}`]({dp['pr_url']}) | {title_clean} | `{dp['updated_at']}` |"
            )
        discovered_pr_section = "\n---\n\n### 4. Additional Upstream Pull Requests (Auto-Discovered)\n\n" + "\n".join(dp_rows) + "\n"

    discovered_projects = data.get("discovered_projects") or []
    discovered_proj_section = ""
    if discovered_projects:
        dproj_rows = [
            "| Repository | Stack | Description | Last Updated |",
            "| :--- | :--- | :--- | :--- |",
        ]
        for dp in discovered_projects:
            desc_clean = dp["description"].replace("|", "\\|")
            dproj_rows.append(
                f"| **[`{dp['repo']}`](https://github.com/{dp['repo']})** | `{dp['language']}` | {desc_clean} | `{dp['pushed_at']}` |"
            )
        discovered_proj_section = "\n### Additional Public Projects & Tooling (Auto-Discovered)\n\n" + "\n".join(dproj_rows) + "\n"

    return f"""# James Farr Gomez (James Gomez • James Farr • `@nertwork`)

**James Farr Gomez** (also known professionally as **James Gomez**, **James Farr**, and **James F. Gomez**; GitHub & X `@nertwork`) is a **Principal Cloud (GCP & AWS), Network Security (`JNCIP-SEC`) & Agentic AI Infrastructure Architect (`ai-ops`)** with **15+ years** of production experience architecting global multi-cloud platforms (`GCP`, `AWS`, `OpenStack`, `Proxmox VE`, `Kubernetes`), global golden-image & IaC CI/CD pipelines (`Terraform Enterprise` across 500+ workspaces, `Ansible`, `Puppet`, `Pulumi`, `Packer`, `GitLab CI`, `GitHub Actions`), carrier & data center routing/switching (`1,000+` devices • `BGP`, `OSPF`, `EVPN-VXLAN`, `Juniper Junos`, `Cisco IOS-XE/NX-OS`, `Cumulus Linux`), and autonomous Zero-Trust SecOps (`Wazuh SIEM/XDR`, `HashiCorp Vault`, `MCP`, `Graphify`).

📍 **Location & Mobility:** `Remote (US)` • `Los Angeles Metro` • `San Francisco Bay Area` • `Austin, TX` • `New York City Metro` *(Open to Relocation w/ Package)*

🤝 **Available For:** `Staff / Principal Cloud, Network Security & AI Infrastructure Roles` • `Technical Advisory & Architecture Consulting` • `Speaking & Open Source`

[![Portfolio & Executive Resume](https://img.shields.io/badge/Architect_Dossier_%26_Resume-nertwork.com%2Fabout-38bdf8?style=for-the-badge&logo=cloudflare&logoColor=white)](https://www.nertwork.com/about/)
[![Technical Blog](https://img.shields.io/badge/Engineering_Dispatches-nertwork.com-818cf8?style=for-the-badge&logo=rss&logoColor=white)](https://www.nertwork.com/)
[![LinkedIn](https://img.shields.io/badge/LinkedIn-James_Gomez_%2F_James_Farr-0a66c2?style=for-the-badge&logo=linkedin&logoColor=white)](https://www.linkedin.com/in/james-farr/)
[![Medium](https://img.shields.io/badge/Medium-@nertwork-12100E?style=for-the-badge&logo=medium&logoColor=white)](https://medium.com/@nertwork)
[![DEV Community](https://img.shields.io/badge/DEV.to-@nertwork-0A0A0A?style=for-the-badge&logo=devdotto&logoColor=white)](https://dev.to/nertwork)
[![Hashnode](https://img.shields.io/badge/Hashnode-nertwork.hashnode.dev-2962FF?style=for-the-badge&logo=hashnode&logoColor=white)](https://nertwork.hashnode.dev/)
[![Gravatar](https://img.shields.io/badge/Gravatar-Verified_Profile-1D4FC4?style=for-the-badge&logo=gravatar&logoColor=white)](https://gravatar.com/jamesfarrgomez)
[![Wikidata](https://img.shields.io/badge/Wikidata-Q142189612-006699?style=for-the-badge&logo=wikidata&logoColor=white)](https://www.wikidata.org/wiki/Q142189612)
[![ORCID](https://img.shields.io/badge/ORCID-0009--0005--2123--9648-A6CE39?style=for-the-badge&logo=orcid&logoColor=white)](https://orcid.org/0009-0005-2123-9648)
[![Crunchbase](https://img.shields.io/badge/Crunchbase-James_Farr_Gomez-0288D1?style=for-the-badge&logo=crunchbase&logoColor=white)](https://www.crunchbase.com/person/james-farr-gomez)
[![X / Twitter](https://img.shields.io/badge/X-@nertwork-111827?style=for-the-badge&logo=x&logoColor=white)](https://x.com/nertwork)

[![Total Pull Requests](https://img.shields.io/badge/Pull_Requests_Authored-{totals['total_prs']}-2ea043?style=for-the-badge&logo=github)](https://github.com/pulls?q=is%3Apr+author%3Anertwork)
[![Merged Pull Requests](https://img.shields.io/badge/Merged_PRs-{totals['merged_prs']}-8957e5?style=for-the-badge&logo=git)](https://github.com/pulls?q=is%3Apr+author%3Anertwork+is%3Amerged)
[![Active Open PRs](https://img.shields.io/badge/Open_Upstream_PRs-{totals['open_prs']}-1f6feb?style=for-the-badge&logo=githubactions)](https://github.com/pulls?q=is%3Apr+author%3Anertwork+is%3Aopen)
[![Issues Reported](https://img.shields.io/badge/Upstream_Issues_Filed-{totals['total_issues']}-d29922?style=for-the-badge&logo=github)](https://github.com/issues?q=is%3Aissue+author%3Anertwork)

---

## Core Architecture Stack & Certifications (15+ Years Production Leadership)

| Domain | Technologies & Production Capabilities |
| :--- | :--- |
| **Agentic AI & Autonomous SecOps (`ai-ops`)** | Two-Tier Orchestrator/Sub-Agent Architecture (`Vertex AI`, `Google Agentspace`, `AI Agent Gateways`, `Bedrock`, `OpenAI`, `Gemini`), `LLMOps`/`MLOps` Governance, Model Context Protocol (`MCP`), `Graphify` Topological Knowledge Graphs (`<150-token` queries), Autonomous `Wazuh` & CI/CD Remediation (`Hermes`), Candidate Diff Staging |
| **Google Cloud (GCP) & AWS Architecture** | **GCP:** `GKE`, `Cloud Run`, `Vertex AI`, `Agentspace`, `Shared VPC`, `Cloud Router` & `NCC` HA BGP/IPsec, `Cloud Armor` WAF, `Workload Identity Federation`, `BigQuery`/`GMP` • **AWS:** `1,000+` VM Migrations, `Transit Gateway (TGW)`, `Direct Connect`, `EKS`/`ECS`, `GuardDuty`, `Security Hub`, `Network Firewall`, Cloud FinOps |
| **Multi-Cloud IaC & Global CI/CD** | Terraform & Terraform Enterprise (`500+` Workspaces), Pulumi (`Python`/`TypeScript`), Ansible, Puppet, Packer Golden Images, GitLab CI/CD, GitHub Actions, Jenkins across `NA`, `LATAM`, `EU` & `APAC` |
| **Carrier & Data Center Networking** | `1,000+` Managed Devices • `BGP` (95th-Percentile TE), `OSPF`, `EVPN-VXLAN`, `VRF-Lite`, `ECMP`, `VRRP`, `LACP`; Juniper `Junos` (`MX`/`EX`/`QFX`/`SRX`, `PyEZ`, `NETCONF`), Cisco (`IOS-XE`/`NX-OS`/`ASA`), `Cumulus Linux` (`FRRouting`), `MikroTik RouterOS` |
| **Zero-Trust Security, SIEM/XDR & SSOT** | `Wazuh` SIEM/XDR (`OpenSearch` CVE Indexing, MITRE ATT&CK, CIS Benchmarks), `HashiCorp Vault` Dynamic Secrets/PKI, `Authentik` SAML/OIDC SSO, Enterprise `RADIUS`/`TACACS+` AAA, Global Factory `IPsec`/`VTI`, `NetBox` SSOT, `Grafana Cloud` (`Prometheus`/`Mimir`/`Loki`) |
| **Industry Certifications & Education** | **`JNCIP-SEC`** • **`JNCIP-DC`** • **`JNCIP-ENT`** • **`JNCDA`** • **Juniper SE Champion** • **`CCNP`** • **`CCNA`** • **`VMware VCP5-DCV`** • **Mitel CVE** • **Cypress College** (Cisco Network & Security Lab, *Grade: A*) • **Victor Valley College** (Linux Administration, *Grade: A*) |

## 📌 Featured Open-Source Release: [`BluePill` (`nertwork/bluepill`)](https://bluepill.app) (`{bp_ver}`)

[![bluepill.app](https://img.shields.io/badge/Website-bluepill.app-0ea5e9?style=for-the-badge&logo=googlechrome&logoColor=white)](https://bluepill.app)
[![Release {bp_ver}](https://img.shields.io/badge/Release-{bp_ver}-7aa2f7?style=for-the-badge&logo=github)](https://github.com/nertwork/bluepill/releases/tag/{bp_ver})
[![AUR Package](https://img.shields.io/aur/version/bluepill?style=for-the-badge&logo=archlinux&logoColor=white&label=AUR%20%7C%20bluepill&color=1793d1)](https://aur.archlinux.org/packages/bluepill)
[![Homebrew Tap](https://img.shields.io/badge/Homebrew-nertwork%2Ftap%2Fbluepill-FBB040?style=for-the-badge&logo=homebrew&logoColor=white)](https://github.com/nertwork/homebrew-tap)
[![CI Status](https://img.shields.io/github/actions/workflow/status/nertwork/bluepill/ci.yml?branch=main&style=for-the-badge&logo=githubactions&logoColor=white&label=CI%20%26%20{bp_tests}%20Tests)](https://github.com/nertwork/bluepill/actions/workflows/ci.yml)
[![CodeRabbit Pull Request Reviews](https://img.shields.io/coderabbit/prs/github/nertwork/bluepill?utm_source=oss&utm_medium=github&utm_campaign=nertwork%2Fbluepill&labelColor=171717&color=FF570A&link=https%3A%2F%2Fcoderabbit.ai&label=CodeRabbit+Reviews&style=for-the-badge)](https://coderabbit.ai)
[![License: MIT](https://img.shields.io/badge/License-MIT-9ece6a?style=for-the-badge)](https://github.com/nertwork/bluepill/blob/main/LICENSE)
[![Stack](https://img.shields.io/badge/C%2B%2B20_%E2%80%A2_Qt6%2FQML-Linux_%2F_Windows_%2F_macOS-bb9af7?style=for-the-badge&logo=qt&logoColor=white)](https://bluepill.app)

**[`BluePill` (`bluepill.app`)](https://bluepill.app)** is a unified, native **C++20 and Qt6/QML** desktop and CLI client for **Apple iMessage, RCS, and SMS** across Linux (`x86_64` & `aarch64` — Arch/Omarchy, Debian/Ubuntu, Fedora) and Windows (`x64` installer) paired with a **zero-Electron macOS `chat.db` relay daemon & Web UI** (`bluepill-server`). Built with **[BlueBubbles](https://bluebubbles.app/)** as its starting point and inspiration, BluePill remains 100% backward compatible with BlueBubbles servers while delivering a fast, native desktop and cloud experience:

- **Native Desktop UX, Spellcheck & Multi-Message Copy:** Real-time composer spellcheck with custom dictionary and macOS `NSSpellChecker` grammar assist, `Ctrl+Click` / `Shift+Click` multi-message selection & **Copy with Names**, right-click tapbacks, expressive effects (`Lasers`, `Echo`, `Confetti`, `Slam`), and proportional Photo/Calendar/Notes viewers.
- **Multi-Recipient Group Chats & System Tray Integration:** Chip/token `To:` group chat creation (`POST /api/v1/chat/new`), minimize-to-tray on close with single-instance wake, notification click-to-focus, pinned conversations bar, and 1-click 2FA OTP copy pills.
- **Native Windows Voice Memos & Silent Auto-Updates:** `Qt6::Multimedia` voice memo capture with bundled `ffmpeg.exe`, silent in-place Windows Inno Setup updates, and default-on SHA-256-verified updates across Linux, Windows, and macOS (`bluepill-server`).
- **Zero-Electron macOS Relay (`bluepill-server`) & Cloud Portal (`bluepill.app`):** Single-file Python 3 stdlib macOS daemon (`brew install nertwork/tap/bluepill`) reading `chat.db` WAL, `AddressBook-v22.abcddb`, and `NSAttributedString` `streamtyped` blobs directly, with a built-in Web UI (`/web`), Cloud Relay (`https://bluepill.app`), and Direct SSH (`ssh://user@mac-host`) transport.

```bash
# Linux Desktop & CLI Client (Arch Linux / Omarchy — AUR):
yay -S bluepill

# macOS Headless Relay Daemon + Web UI (Apple Silicon & Intel — Homebrew):
brew tap nertwork/tap && brew install nertwork/tap/bluepill
```

🔗 [**BluePill Portal (`bluepill.app`)**](https://bluepill.app) • [**Live Demo**](https://bluepill.app/demo) • [**GitHub Repository (`nertwork/bluepill`)**](https://github.com/nertwork/bluepill) • [**Arch User Repository (`aur/bluepill`)**](https://aur.archlinux.org/packages/bluepill) • [**Homebrew Tap (`nertwork/homebrew-tap`)**](https://github.com/nertwork/homebrew-tap) • [**Release `{bp_ver}`**](https://github.com/nertwork/bluepill/releases/tag/{bp_ver}) • [**macOS Relay & BlueBubbles Setup Guide**](https://github.com/nertwork/bluepill/blob/main/docs/BLUEBUBBLES_SETUP_GUIDE.md) • [**Architecture Deep-Dive**](https://github.com/nertwork/bluepill/blob/main/docs/ARCHITECTURE.md)

<p align="center">
  <a href="https://bluepill.app">
    <img src="https://raw.githubusercontent.com/nertwork/bluepill/main/docs/screenshots/chat-conversation.png" alt="BluePill {bp_ver} — Native Qt6/QML iMessage, SMS & RCS Client (bluepill.app)" width="100%" />
  </a>
</p>

---

### Featured Technical Publications on [`nertwork.com`](https://www.nertwork.com/)
{chr(10).join(f"- [**{p['title']}**]({p['link']})" for p in (data.get("featured_posts") or DEFAULT_FEATURED_POSTS))}
- [**Full Architect Resume, Experience Timeline & Full Publication Archive (`/about/`)**](https://www.nertwork.com/about/)

---

## Upstream Open Source Contributions (Auto-Updated)

> *Automatically synchronized via GitHub Actions (`.github/workflows/update-profile.yml`) and `sync_github_profile.py`. Last verified: **{data['updated_at']}***

### 1. Home Assistant Core Libraries, Smart Home & Clean Energy Integrations

{_render_table("smarthome")}

---

### 2. Omarchy Linux, Hyprland & Quickshell Desktop Ecosystem

{_render_table("omarchy")}

---

### 3. Cloud, Routing (`FRRouting` / BGP) & Network Monitoring (`LibreNMS`)

{_render_table("infra")}
{discovered_pr_section}
---

## Published Open Source Projects & Omarchy Plugins

{proj_table}
{discovered_proj_section}"""


WORKFLOW_YAML = """name: Auto-Update Open Source Contributions README

on:
  schedule:
    - cron: '0 */6 * * *'
  workflow_dispatch:
  push:
    branches:
      - main
    paths:
      - 'scripts/update_readme.py'
      - '.github/workflows/update-profile.yml'

concurrency:
  group: update-profile-readme
  cancel-in-progress: false

permissions:
  contents: write

jobs:
  update-readme:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout profile repository
        uses: actions/checkout@v7

      - name: Set up Python
        uses: actions/setup-python@v7
        with:
          python-version: '3.12'

      - name: Update README with live GitHub PR & Issue statuses
        env:
          GH_TOKEN: ${{ secrets.GITHUB_TOKEN }}
        run: |
          python3 scripts/update_readme.py --output README.md

      - name: Commit and push if changed
        run: |
          git config user.name "James Farr Gomez"
          git config user.email "james@nertwork.com"
          git add README.md
          if ! git diff --cached --quiet; then
            git commit -m "chore(profile): auto-update upstream PR and issue statuses [skip ci]"
            git pull --rebase --autostash origin main || true
            git push
          fi
"""


def ensure_github_user_profile(token: str) -> dict[str, Any]:
    """Ensure the @nertwork GitHub account sidebar metadata (name, company, blog, bio, hireable, twitter_username) is aligned."""
    if not token:
        return {"updated": False, "reason": "no_token"}
    desired = {
        "name": "James Farr Gomez (James Gomez)",
        "company": "Nertwork · Advisory & Architecture",
        "blog": "https://www.nertwork.com/about/",
        "twitter_username": "nertwork",
        "hireable": True,
        "bio": "James Farr Gomez (James Gomez • James Farr) — Principal Cloud, Network Security & Agentic AI Architect | Creator of BluePill & Nxtflow | nertwork.com",
    }
    curr = _gh_get("https://api.github.com/user", token)
    if "error" in curr or not curr.get("login"):
        return {"updated": False, "reason": "unauthenticated"}
    if all(curr.get(k) == v for k, v in desired.items()):
        return {"updated": False, "status": "already_aligned"}
    patched = _gh_request("https://api.github.com/user", token, method="PATCH", payload=desired)
    return {
        "updated": "error" not in patched,
        "name": patched.get("name"),
        "blog": patched.get("blog"),
        "twitter_username": patched.get("twitter_username"),
    }


def sync_to_github_repo(readme_text: str, script_text: str, token: str) -> dict[str, Any]:
    """Clone `nertwork/nertwork`, write `README.md`, `scripts/update_readme.py`, and `.github/workflows/update-profile.yml`, and push."""
    profile_meta = ensure_github_user_profile(token)
    work_dir = Path("/tmp/nertwork_profile_repo")
    subprocess.run(["rm", "-rf", str(work_dir)], check=False)
    https_url = f"https://{GITHUB_USER}:{token}@github.com/{GITHUB_USER}/{GITHUB_USER}.git"
    ssh_url = f"git@github.com:{GITHUB_USER}/{GITHUB_USER}.git"
    git_env = {
        **os.environ,
        "GIT_AUTHOR_NAME": "James Farr Gomez",
        "GIT_AUTHOR_EMAIL": "james@nertwork.com",
        "GIT_COMMITTER_NAME": "James Farr Gomez",
        "GIT_COMMITTER_EMAIL": "james@nertwork.com",
        "GIT_TERMINAL_PROMPT": "0",
        "GIT_SSH_COMMAND": "ssh -o BatchMode=yes -o StrictHostKeyChecking=accept-new",
    }
    try:
        res = subprocess.run(
            ["git", "-c", "credential.helper=", "clone", ssh_url, str(work_dir)],
            capture_output=True,
            text=True,
            timeout=25,
            check=False,
            env=git_env,
        )
        if res.returncode != 0:
            subprocess.run(["rm", "-rf", str(work_dir)], check=False)
            res = subprocess.run(
                ["git", "-c", "credential.helper=", "clone", https_url, str(work_dir)],
                capture_output=True,
                text=True,
                timeout=25,
                check=False,
                env=git_env,
            )
        if res.returncode != 0:
            return {"pushed": False, "error": res.stderr.strip()}

        (work_dir / "README.md").write_text(readme_text, encoding="utf-8")
        scripts_dir = work_dir / "scripts"
        scripts_dir.mkdir(parents=True, exist_ok=True)
        (scripts_dir / "update_readme.py").write_text(script_text, encoding="utf-8")
        wf_dir = work_dir / ".github" / "workflows"
        wf_dir.mkdir(parents=True, exist_ok=True)
        (wf_dir / "update-profile.yml").write_text(WORKFLOW_YAML, encoding="utf-8")

        subprocess.run(["git", "-C", str(work_dir), "add", "-A"], check=True, env=git_env)
        diff_check = subprocess.run(
            ["git", "-C", str(work_dir), "diff", "--cached", "--quiet"],
            check=False,
            env=git_env,
        )
        if diff_check.returncode == 0:
            return {"pushed": False, "status": "up_to_date", "url": f"https://github.com/{GITHUB_USER}", "user_profile": profile_meta}

        subprocess.run(
            [
                "git",
                "-C",
                str(work_dir),
                "commit",
                "-m",
                "feat(profile): sync upstream Open Source PR & issue attribution showcase",
            ],
            check=True,
            env=git_env,
        )
        push_res = subprocess.run(
            ["git", "-c", "credential.https://github.com.helper=", "-C", str(work_dir), "push", "origin", "HEAD:main"],
            capture_output=True,
            text=True,
            timeout=25,
            check=False,
            env=git_env,
        )
        return {
            "pushed": push_res.returncode == 0,
            "status": "updated" if push_res.returncode == 0 else "push_failed",
            "url": f"https://github.com/{GITHUB_USER}",
            "user_profile": profile_meta,
            "error": None if push_res.returncode == 0 else push_res.stderr.strip(),
        }
    finally:
        subprocess.run(["rm", "-rf", str(work_dir)], check=False)


def print_compact_summary(data: dict[str, Any]) -> None:
    """Print <150-token compact summary of @nertwork upstream contributions."""
    t = data["totals"]
    items = data["items"]
    print(
        f"@nertwork GitHub OSS Attribution (https://github.com/nertwork | {data['updated_at']}):\n"
        f"  Totals : {t['total_prs']} PRs Authored ({t['merged_prs']} Merged, {t['open_prs']} Open) | "
        f"{t['total_issues']} Issues Filed | Tracked Showcase: {t['tracked_merged']} Merged, {t['tracked_open']} Open"
    )
    merged_list = [
        f"{it['repo'].split('/')[-1]}#{it['pr']}"
        for it in items
        if it["status"] in ("MERGED", "MERGED_MANUALLY")
    ]
    print(f"  Merged : {', '.join(merged_list)}")
    print("  Open PRs & Companion Issues:")
    for it in items:
        if it["status"] == "OPEN":
            iss_str = f" (Fixes #{it['issue']})" if it.get("issue") else ""
            print(
                f"    • {it['repo']}#{it['pr']}{iss_str} [{it['head_sha']}] "
                f"(mergeable={it['mergeable_state']}, comments={it['comments']})"
            )


def print_detailed_prs(data: dict[str, Any], state_filter: str = "all", cat_filter: str = "all") -> None:
    """Print detailed table of tracked upstream PRs."""
    print(f"=== @nertwork Tracked Upstream PRs ({data['updated_at']}) ===")
    for it in data["items"]:
        if state_filter != "all" and state_filter.upper() not in it["status"]:
            continue
        if cat_filter != "all" and it["category"] != cat_filter:
            continue
        iss = f" | Issue #{it['issue']} ({it['issue_url']})" if it.get("issue") else ""
        print(
            f"[{it['status']}] {it['repo']}#{it['pr']} ({it['category']}) — {it['component']}\n"
            f"  URL     : {it['pr_url']}{iss}\n"
            f"  Head/CI : sha={it['head_sha']} | mergeable={it['mergeable_state']} | comments={it['comments']} | updated={it['updated_at']}\n"
            f"  Summary : {it['summary']}"
        )


def print_detailed_issues(token: str) -> None:
    """Fetch and print live status of companion upstream GitHub Issues filed by @nertwork."""
    issue_items = [it for it in TRACKED_CONTRIBUTIONS if it.get("issue")]
    print("=== @nertwork Upstream Companion Issues ===")
    for it in issue_items:
        repo = it["repo"]
        iss_num = it["issue"]
        iss_data = _gh_get(f"https://api.github.com/repos/{repo}/issues/{iss_num}", token)
        state = str(iss_data.get("state", "unknown")).upper()
        title = iss_data.get("title") or it["summary"]
        comments = iss_data.get("comments", 0)
        print(
            f"[{state}] {repo}#{iss_num} (linked to PR #{it['pr']}) — comments={comments}\n"
            f"  Title : {title}\n"
            f"  URL   : https://github.com/{repo}/issues/{iss_num}"
        )


def print_recent_comments(token: str, repo_filter: str = "") -> None:
    """Fetch and print recent comments on tracked PRs and companion Issues."""
    print("=== Recent Comments on @nertwork Upstream PRs & Companion Issues ===")
    for it in TRACKED_CONTRIBUTIONS:
        repo = it["repo"]
        if repo_filter and repo_filter.lower() not in repo.lower():
            continue
        pr_num = it["pr"]
        iss_num = it.get("issue")
        for kind, num in [("PR", pr_num)] + ([("Issue", iss_num)] if iss_num else []):
            comments = _gh_get(f"https://api.github.com/repos/{repo}/issues/{num}/comments?per_page=5", token)
            if isinstance(comments, list) and comments:
                for c in comments[-3:]:
                    user = (c.get("user") or {}).get("login", "unknown")
                    dt = str(c.get("created_at") or "")[:16].replace("T", " ")
                    body = " ".join(str(c.get("body") or "").strip().splitlines())[:220]
                    print(f"[{repo} {kind} #{num}] @{user} ({dt}): {body}")


def add_tracked_contribution(
    repo: str,
    pr_num: int,
    issue_num: int | None,
    category: str,
    component: str,
    summary: str,
    link_issue: bool,
    token: str,
) -> dict[str, Any]:
    """Add or update an entry in TRACKED_CONTRIBUTIONS in this script file (and mirror copies)."""
    pr_data = _gh_get(f"https://api.github.com/repos/{repo}/pulls/{pr_num}", token)
    if not summary:
        summary = str(pr_data.get("title") or f"Upstream contribution to {repo}#{pr_num}").strip()
    if not component:
        component = repo.split("/")[-1]

    if link_issue and issue_num and token:
        body = str(pr_data.get("body") or "")
        if f"#{issue_num}" not in body:
            new_body = f"Fixes #{issue_num}\n\n{body}".strip()
            _gh_request(
                f"https://api.github.com/repos/{repo}/pulls/{pr_num}",
                token,
                method="PATCH",
                payload={"body": new_body},
            )

    # Update in-memory list
    updated_existing = False
    for item in TRACKED_CONTRIBUTIONS:
        if item["repo"].lower() == repo.lower() and int(item["pr"]) == int(pr_num):
            item["issue"] = issue_num
            item["category"] = category
            item["component"] = component
            item["summary"] = summary
            updated_existing = True
            break
    if not updated_existing:
        TRACKED_CONTRIBUTIONS.append(
            {
                "category": category,
                "repo": repo,
                "pr": int(pr_num),
                "issue": int(issue_num) if issue_num else None,
                "component": component,
                "summary": summary,
            }
        )

    # Persist into canonical script files so update_readme.py stays 100% self-contained
    start_marker = "# BEGIN_TRACKED_" + "CONTRIBUTIONS"
    end_marker = "# END_TRACKED_" + "CONTRIBUTIONS"
    formatted_items = ["TRACKED_CONTRIBUTIONS: list[dict[str, Any]] = ["]
    for it in TRACKED_CONTRIBUTIONS:
        iss_val = None if it.get("issue") is None else int(it["issue"])
        formatted_items.append("    {")
        formatted_items.append(f'        "category": {json.dumps(it["category"], ensure_ascii=False)},')
        formatted_items.append(f'        "repo": {json.dumps(it["repo"], ensure_ascii=False)},')
        formatted_items.append(f'        "pr": {int(it["pr"])},')
        formatted_items.append(f'        "issue": {iss_val},')
        formatted_items.append(f'        "component": {json.dumps(it["component"], ensure_ascii=False)},')
        formatted_items.append(f'        "summary": {json.dumps(it["summary"], ensure_ascii=False)},')
        if it.get("manual_merge_note"):
            formatted_items.append(f'        "manual_merge_note": {json.dumps(it["manual_merge_note"], ensure_ascii=False)},')
        formatted_items.append("    },")
    formatted_items.append("]")
    new_block = start_marker + "\n" + "\n".join(formatted_items) + "\n" + end_marker

    target_paths = [
        Path("/home/jfarr/projects/nertwork-ai-ops/tools/github/sync_github_profile.py"),
        Path("/home/jfarr/projects/nertwork-ai-ops/ops/registry/skills/github-oss/scripts/oss_cli.py"),
        Path("/home/jfarr/projects/nertwork-ai-registry/skills/github-oss/scripts/oss_cli.py"),
    ]
    for p in target_paths:
        if p.exists() and not p.is_symlink():
            src = p.read_text(encoding="utf-8")
            if start_marker in src and end_marker in src:
                s_idx = src.index(start_marker)
                e_idx = src.index(end_marker) + len(end_marker)
                updated_src = src[:s_idx] + new_block + src[e_idx:]
                p.write_text(updated_src, encoding="utf-8")

    return {
        "action": "updated" if updated_existing else "added",
        "repo": repo,
        "pr": pr_num,
        "issue": issue_num,
        "category": category,
    }


def inspect_pr(repo: str, pr_num: int, token: str) -> None:
    """Inspect a specific upstream PR's state, check-runs, reviews, and inline comments."""
    pr = _gh_get(f"https://api.github.com/repos/{repo}/pulls/{pr_num}", token)
    head_sha = (pr.get("head") or {}).get("sha", "")
    mergeable = pr.get("mergeable")
    m_state = pr.get("mergeable_state")
    if m_state == "unstable" and mergeable is True:
        m_state = "clean (awaiting maintainer CI)"
    print(f"=== {repo}#{pr_num}: {pr.get('title')} ===")
    print(f"State: {pr.get('state')} | Merged: {pr.get('merged')} | Mergeable: {mergeable} ({m_state}) | Head: {head_sha[:7]}")
    if head_sha:
        checks = _gh_get(f"https://api.github.com/repos/{repo}/commits/{head_sha}/check-runs", token)
        runs = checks.get("check_runs", []) if isinstance(checks, dict) else []
        if runs:
            print("Check Runs:")
            for r in runs:
                print(f"  • {r.get('name')}: status={r.get('status')} conclusion={r.get('conclusion')}")
    reviews = _gh_get(f"https://api.github.com/repos/{repo}/pulls/{pr_num}/reviews", token)
    if isinstance(reviews, list) and reviews:
        print("Reviews:")
        for rv in reviews:
            u = (rv.get("user") or {}).get("login")
            st = rv.get("state")
            sub = str(rv.get("submitted_at") or "")[:19]
            print(f"  • [{sub}] @{u} ({st})")
    inline = _gh_get(f"https://api.github.com/repos/{repo}/pulls/{pr_num}/comments", token)
    if isinstance(inline, list) and inline:
        print("Inline Review Comments:")
        for ic in inline:
            u = (ic.get("user") or {}).get("login")
            sub = str(ic.get("created_at") or "")[:19]
            body = " ".join(str(ic.get("body") or "").split())[:180]
            print(f"  • [{sub}] @{u} ({ic.get('path')}:{ic.get('line')}): {body}")
    comments = _gh_get(f"https://api.github.com/repos/{repo}/issues/{pr_num}/comments", token)
    if isinstance(comments, list) and comments:
        print("Issue Comments:")
        for c in comments:
            u = (c.get("user") or {}).get("login")
            sub = str(c.get("created_at") or "")[:19]
            body = " ".join(str(c.get("body") or "").split())[:180]
            print(f"  • [{sub}] @{u}: {body}")


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Nertwork GitHub Open Source Attribution & Profile Sync CLI (github-oss)."
    )
    parser.add_argument(
        "command",
        nargs="?",
        default="summary",
        choices=["summary", "prs", "issues", "comments", "inspect", "sync", "add", "ha-patches"],
        help="Subcommand to execute (default: summary)",
    )
    parser.add_argument("--output", help="Write generated README.md to this file path without pushing")
    parser.add_argument("--json", action="store_true", help="Output structured JSON")
    parser.add_argument("--push", action="store_true", help="Push updated README and workflow to nertwork/nertwork")
    parser.add_argument("--state", default="all", choices=["all", "open", "merged"], help="Filter PRs by state")
    parser.add_argument(
        "--category",
        default="all",
        choices=["all", "smarthome", "omarchy", "infra"],
        help="Filter or assign category (smarthome, omarchy, infra)",
    )
    parser.add_argument("--repo", help="Upstream owner/repo for `add` (e.g. alandtse/tesla)")
    parser.add_argument("--pr", type=int, help="Upstream PR number for `add`")
    parser.add_argument("--issue", type=int, help="Companion Issue number for `add`")
    parser.add_argument("--component", default="", help="Component display name for `add`")
    parser.add_argument("--summary", default="", help="Technical summary for `add`")
    parser.add_argument(
        "--link-issue",
        action="store_true",
        help="When running `add`, also prepend `Fixes #<issue>` to the upstream PR body",
    )
    args = parser.parse_args()

    token = _get_github_token()

    # Backwards-compatible flags (`--output` or `--push` without explicit subcommand)
    if args.output or (args.push and args.command == "summary"):
        args.command = "sync"

    if args.command == "ha-patches":
        checker = Path("/home/jfarr/projects/nertwork-ai-ops/ops/smarthome/tools/check_upstream_fixes.py")
        cmd = [sys.executable, str(checker)]
        if args.push:
            cmd.append("--sync-profile")
        if args.json:
            cmd.append("--json")
        return subprocess.run(cmd, check=False).returncode

    if args.command == "issues":
        print_detailed_issues(token)
        return 0

    if args.command == "inspect":
        if not args.repo or not args.pr:
            parser.error("`inspect` requires `--repo <owner/repo>` and `--pr <number>`")
        inspect_pr(args.repo, args.pr, token)
        return 0

    if args.command == "comments":
        print_recent_comments(token, repo_filter=args.repo or "")
        return 0

    if args.command == "add":
        if not args.repo or not args.pr:
            parser.error("`add` requires `--repo <owner/repo>` and `--pr <number>`")
        cat = args.category if args.category != "all" else "smarthome"
        res = add_tracked_contribution(
            repo=args.repo,
            pr_num=args.pr,
            issue_num=args.issue,
            category=cat,
            component=args.component,
            summary=args.summary,
            link_issue=args.link_issue,
            token=token,
        )
        print(f"Registered contribution: {json.dumps(res)}")
        if not args.push:
            return 0
        args.command = "sync"

    data = fetch_live_contributions(token)

    if args.command == "summary":
        if args.json:
            print(json.dumps(data, indent=2))
        else:
            print_compact_summary(data)
        return 0

    if args.command == "prs":
        if args.json:
            print(json.dumps(data["items"], indent=2))
        else:
            print_detailed_prs(data, state_filter=args.state, cat_filter=args.category)
        return 0

    # args.command == "sync"
    readme_md = render_readme(data)
    if args.output:
        Path(args.output).write_text(readme_md, encoding="utf-8")

    push_result = None
    if args.push or not args.output:
        self_src = Path(__file__).read_text(encoding="utf-8")
        push_result = sync_to_github_repo(readme_md, self_src, token)

    if args.json:
        print(json.dumps({"data": data, "push": push_result}, indent=2))
    elif not args.output:
        print(
            f"Synced @nertwork GitHub Profile ({data['totals']['tracked_merged']} merged / "
            f"{data['totals']['tracked_open']} open tracked upstream PRs, "
            f"{data['totals']['total_prs']} total PRs, {data['totals']['total_issues']} total issues)."
        )
        if push_result:
            print(f"Profile Repo Status: {push_result}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
