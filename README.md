![PingDiff — Call of Duty network tools for Windows](assets/pingdiff-banner.svg)

**PingDiff helps you manage Call of Duty connections on Windows.** Choose which locations to block, compare ping, and see where the game is trying to connect. Matchmaking still decides which server you join.

[![Download PingDiff for Windows](https://img.shields.io/badge/Download_PingDiff.exe-Windows_x64-cb1637?style=for-the-badge&labelColor=211e26)](https://github.com/OnlyCredit/PingDiff/releases/latest/download/PingDiff.exe)

Windows x64 · No Python required · [Release notes and checksum](https://github.com/OnlyCredit/PingDiff/releases/latest)

## 🚀 First time here?

1. **Open PingDiff.exe** and approve the Windows administrator prompt. The app is unsigned.
2. **Check Settings.** PingDiff looks for `cod.exe` automatically on first use. If it picked the wrong installation or found nothing, choose **Browse**.
3. **Choose a country or city.** Right-click a country and choose **Only this country** to keep its locations open and stage blocks elsewhere. Or click individual cities to mark them for blocking.
4. **Between matches**, stop Live if it is running, then choose **Review & apply** and confirm the changes.

> [!IMPORTANT]
> Blocking during a match can disconnect you. Rules stay active after you close PingDiff. To turn off all PingDiff rules, choose **Settings → Firewall → Emergency disable all**, then review and confirm.

![Servers with the globe open beside the city list](assets/globe.png)

*Example with simulated game activity, ping results and rules. The gold ring marks the latest mapped game event. A blocked attempt can appear here too.*

## 🌎 Switch countries

Click a country name to show or hide its cities. A single-location country appears as one city row. Search by country or city to reveal matches. Turn off **By country** if you prefer one flat list.

- **Check a country** to block its listed cities. Clear the check to open them. A dash means some locations or ranges are blocked.
- **Right-click → Only this country** to leave its cities open and stage blocks elsewhere. This replaces pending choices. For a single city, use **Only this server**.
- **Collapse all** hides grouped cities without changing your selections. Gold stars mark favorites.

Search only changes which rows you see. Country actions cover the whole country. **Block All** and **Unblock All** still cover the entire catalog. These controls cannot force a match or guarantee connectivity.

## ⚡ Faster Apply

PingDiff prepares your preview as you select cities and groups newly created rules by country. Eligible changes use the native Windows Firewall interface. PowerShell remains available for other cases. After a successful read-back, **Applied in** shows the elapsed time from confirmation through verification.

PingDiff keeps unchanged rules in place. PingDiff checks for changes since the preview, saves a backup before writing, and attempts to restore affected rules on failure. The time needed depends on the selection and your PC.

## ⭐ Shortcuts

**Want to try Iowa only?** Right-click Iowa in the city list, choose **Only this server**, then **Review & apply**. This stages blocks for the other listed locations. Shared ranges, unlisted servers and matchmaking can affect the result.

| Shortcut | What it does |
| --- | --- |
| Right-click → **Add favorite** | Moves its country up and pins the city within the group. |
| **Presets → Save current selection** | Saves a named selection, including pending changes. Choose it later to replace pending choices and review before applying. |
| Right-click → **History & report COD result** | Shows past reports for that city. Record a success or error after trying it. |
| Gold crescent beside a checkbox | Local time is approximately 2–7 AM. This says nothing about player counts. |

## 🌎 Using the globe

Drag to rotate, scroll to zoom, and right-click to reset. Select **List** for more room and local times. Select **Globe** to bring the map back. Your choices carry over.

| I want to… | What to do |
| --- | --- |
| Find a city | Type its name in **Search**. Locations without coordinates still appear in the list. |
| Compare speeds | Choose **Test Ping** to compare 49 provider locations, including Iowa. Favorites stay pinned. A dash means no measurement. |
| Leave just a few locations open | Choose **Block All**, then clear the cities you want open. Check the preview before applying. **Block All** includes cities hidden by search. |
| Clear location blocks | Choose **Unblock All → Review & apply**. **Undo changes** only discards pending edits. |
| See game traffic | Choose **Start Live** before queuing. Click the latest event for details. Choose **Stop Live** when finished. |

<details>
<summary><strong>Show the full list view</strong></summary>

![List view with example ping, approximate local times and block status](assets/server-select.png)

**Open** means there is no exact PingDiff block for that location and game path. Broader rules may still apply. **Unknown** means PingDiff cannot verify the status.

</details>

## ⚙️ Settings

Use **Settings** for Firewall, Explorer, Diagnostics, Ping history and COD checks. **Auto Live with COD** is optional. Enable it once to record when `cod.exe` runs while PingDiff is open. Stopping manually pauses it until the game exits. See the Live notes below before enabling.

<details>
<summary>Show Settings</summary>

![Settings with example game path](assets/settings.png)

</details>

## 💬 Help

<details>
<summary><strong>Why can Chicago be faster than Iowa?</strong></summary>

Test Ping measures TCP connections to Vultr and [Google Cloud regional endpoints](https://docs.cloud.google.com/docs/security/compliance/restrict-endpoint-usage). Network routes and providers differ. Iowa uses the [us-central1 region](https://cloud.google.com/compute/docs/regions-zones). Your in-game latency may differ.

</details>

<details>
<summary><strong>Why does the firewall say unavailable?</strong></summary>

Check your game path in **Settings** and choose **Retry**. Existing rules may still be active. If the error persists, click **Copy error** and [report the issue](https://github.com/OnlyCredit/PingDiff/issues/new). Keep your full log private.

</details>

<details>
<summary><strong>Why can't I connect to a data center?</strong></summary>

Choose **Connections → COD checks**. Pick the location and record the result. Leave unknown ping values blank. The check tests provider and website connectivity and compares recent recorded game events with PingDiff rules. It cannot establish whether a match is available or force a connection.

![Connection check example](assets/checks.png)

</details>

<details>
<summary><strong>How does Live work?</strong></summary>

Live temporarily enables Windows connection auditing system-wide. It matches game traffic to approximate locations. A single mapped UDP event can highlight a city, but it cannot confirm your match host. Use **Stop Live** to restore the previous audit settings. After an interruption, use **Settings → Restore audit flags**.

Settings, recordings and reports stay in `%LOCALAPPDATA%\PingDiff`. Map positions are approximate. The offline globe uses [Natural Earth land outlines](https://www.naturalearthdata.com/about/terms-of-use/).

</details>

<details>
<summary><strong>Can I see how busy a DMZ lobby is?</strong></summary>

**DMZ** ranks locations using your own reports for Hajin or X01. PingDiff cannot see current player counts.

</details>

<details>
<summary><strong>How do I update?</strong></summary>

PingDiff checks GitHub at startup. Stop Live and click **Update** in the sidebar when available. PingDiff verifies the release size and SHA-256 checksum, keeps the previous EXE as a backup, and replaces it if Windows permits. Reopen PingDiff to switch versions. If Windows locks the original, open the new file shown in the message. You can check manually or turn off startup checks in **Settings**.

</details>

## 🛠️ Build from source

<details>
<summary><strong>Windows setup, build and tests</strong></summary>

Clone the repository or download the [source ZIP](https://github.com/OnlyCredit/PingDiff/archive/refs/heads/main.zip). Use 64-bit Python with Tk. The release build used Python 3.14.3 and PyInstaller 6.22.3.

```powershell
python -m pip install -r requirements.txt
python PingDiff.pyw
```

Run **Build PingDiff EXE.bat** to install the build dependency, run the tests and create `dist\PingDiff.exe`.

```powershell
python -m unittest discover -s tests -v
python PingDiff.pyw --smoke
```

The smoke check uses temporary data. The optional live test in `tests/live_ui.py` connects to a provider test host.

</details>

The Windows build is unsigned. Live privileged recording, firewall writes and in-game behavior still need verification.

---

[📄 License](LICENSE) · [Third-party notices](THIRD_PARTY_LICENSES/) · [Release history](CHANGELOG.md)
