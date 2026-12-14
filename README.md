![PingDiff — Call of Duty network tools for Windows](assets/pingdiff-banner.svg)

<div align="center">

**121 mapped locations**　 ·　 **32 latency test targets**　 ·　 **Windows x64**

[![Download PingDiff for Windows](https://img.shields.io/badge/Download_PingDiff.exe-Windows_x64-cb1637?style=for-the-badge&labelColor=211e26)](https://github.com/OnlyCredit/PingDiff/releases/latest/download/PingDiff.exe)
[![Latest release](https://img.shields.io/github/v/release/OnlyCredit/PingDiff?style=for-the-badge&label=Release&labelColor=211e26&color=474351)](https://github.com/OnlyCredit/PingDiff/releases/latest)

[📦 All releases](https://github.com/OnlyCredit/PingDiff/releases)　 ·　 [🧩 Source code](https://github.com/OnlyCredit/PingDiff/archive/refs/heads/main.zip)　 ·　 [🐞 Report a bug](https://github.com/OnlyCredit/PingDiff/issues/new)

</div>

PingDiff helps Call of Duty players choose which locations to block, compare connection times, and keep a history of their DMZ matches. Browse the catalog offline or run a fresh latency test before you play.

![Server Select showing real provider response times, fastest first](assets/server-select.png)

| 🌙 DMZ • Quiet lobbies | 🔎 Server Explorer |
| :--- | :--- |
| [![DMZ reports on a new profile](assets/quiet.png)](assets/quiet.png) | [![Chicago networks and providers](assets/server-explorer.png)](assets/server-explorer.png) |
| Compare quiet lobbies separately for Hajin and X01. | Pick a city to see its addresses and providers. |

## ⚡ Three buttons to know

- **Test Ping** compares 32 provider targets and sorts responding locations fastest first. The screenshot shows one test run. Your results will vary.
- **Keep fastest 3** appears when at least four targets reply. It stages blocks for slower responding cities and clears matching blocks for the three fastest. Untested locations and failed probes keep their previous choices. Check the list and select **Review & apply** between matches.
- **Start Live** shows the latest allowed or blocked event for `cod.exe` on Server Select. Click the event to see connection history. **Stop Live** ends recording.

## 🌐 Explore the globe

Choose **Globe** beside **Start Live**. Drag to rotate, scroll to zoom and right-click to reset. Click a dot to stage a selection, then **Review & apply**. Use **List** to switch back. The checklist includes locations without map coordinates. Open means no exact PingDiff block for the selected game path. Local times are approximate.

![PingDiff globe with sample activity](assets/globe.png)

*Server Select and Globe screenshots use simulated events, rules and ping results.* A gold ring marks the latest uniquely mapped game UDP event, including blocked attempts. This cannot confirm the match host. Positions are approximate city or region markers. The offline globe uses [Natural Earth land outlines](https://www.naturalearthdata.com/about/terms-of-use/).

## 🔄 Updates

PingDiff checks GitHub for stable versions on startup. Click **Download** in the sidebar to save a new EXE. PingDiff checks its size and SHA-256 against the GitHub release. Close the old version and open the new file. To check manually or turn off startup checks, open **Settings**. The updater sends no game logs or server selections.

## 🔍 Can't connect to a data center?

Choose **COD error?** in Server Select. Pick the location you tried and mark **COD error** or **Connected**. Enter latency only if you saw a measurement. The matchmaking search limit belongs in **Searching under**. Leave unknowns blank.

PingDiff stores your report locally and tests TCP connectivity to the provider target when available, Activision Support and Microsoft. For more evidence, configure cod.exe and start Live before queueing. The check compares the last two minutes of recorded game UDP events with current PingDiff blocks across all cities. It does not change firewall rules. A rule overlap cannot prove which rule blocked a connection. Reachable websites and providers cannot confirm match availability.

<details>
<summary>View the connection check</summary>

![Data center check](assets/checks.png)

</details>

## 🛠️ Firewall unavailable on first launch?

Use version 3.2.1 or newer. A new installation with no PingDiff rules should show zero managed rules. If the error persists, choose **Copy error** beside **Retry** to share a short diagnostic without file paths or IP addresses.

## 🚀 Get started

1. [Download **PingDiff.exe**](https://github.com/OnlyCredit/PingDiff/releases/latest/download/PingDiff.exe) and open it. No Python installation is required.
2. Double-click **PingDiff.exe** and approve the Windows administrator prompt. If you cancel, the app closes. Select **cod.exe** in **Settings**.
3. In **Server Select**, click a location. **Will block** means the change is pending. Click again to undo it.
4. Between matches, choose **Review & apply** and check the list before confirming.

> [!WARNING]
> Blocking a connection during a match can disconnect you and cost you DMZ equipment. Rules stay active after you close PingDiff. To disable them, open **Firewall → Emergency disable all** and review the change.

## 🎮 Pick a screen

| I want to… | Open | What to do |
| :--- | :--- | :--- |
| 🌎 Choose locations | **Server Select** | Search by city, country code or region. Click anywhere on a row to change its block status. |
| ⚡ Find the lowest ping | **Server Select** | Click **Test Ping**. The fastest responses appear first. Lower milliseconds are better. |
| 🌙 Find quieter lobbies | **DMZ** | Select **Hajin** or **X01**, choose a city and save how many other players you saw. Compare quiet matches across cities. |
| 🔎 Inspect a network | **Server Explorer** | Browse addresses, save favorites, create groups or exchange lists in CSV and JSON. |
| 📡 Review connections | **Connections** | Search allowed and blocked events for the game and its folder. Export selected rows or the filtered history. |
| 🛡️ Restore my rules | **Firewall** | Inspect, disable or restore PingDiff rules for outbound UDP traffic. |

> [!TIP]
> **Block All** includes every listed location, even during a search. **Unblock All** stages removal of matching location blocks. **Undo changes** discards pending edits.

## 📡 What does Live remember?

While recording, PingDiff saves public remote addresses locally. **Connections → Frequent addresses** counts allowed and blocked events for each game address and shows when it first and last appeared. The banner shows the latest event from this session, not a guaranteed active match connection. A catalog match is a location hint. Repeated events are not separate matches and never trigger automatic blocking.

## 💡 Good to know

<details>
<summary><strong>Start Live says it cannot read the audit policy. What should I do?</strong></summary>

Close older copies of PingDiff, open version 3.2.2 or later and approve the Windows prompt. Click **Start Live**. The updated reader recognizes disabled auditing. If Windows still reports error 5 or 1314, your account may lack the required policy permissions. On a managed PC, contact your administrator. Server browsing and Test Ping still work without recording.

</details>

<details>
<summary><strong>Can I force a specific match server?</strong></summary>

No. PingDiff can block selected networks for the game, but matchmaking still decides where you play. A network range may cover shared services. A recorded connection alone does not identify a match server.

</details>

<details>
<summary><strong>Why is my in-game ping different?</strong></summary>

The city test measures TCP connection time to provider hosts. Your match may use a different endpoint or route. Open **Settings → Ping history & individual tests** to compare past results or test one endpoint.

</details>

<details>
<summary><strong>How does DMZ know which lobbies are quiet?</strong></summary>

Choose **Hajin** or **X01** before saving a lobby. Rankings and history use your own reports for that map. **Older reports** lets you assign previously untagged observations if you remember the map. Unassigned reports stay out of both rankings. The map selector does not change firewall rules. By default, zero to three other players counts as quiet. Leave unknown counts unrecorded. PingDiff cannot read live lobby populations.

</details>

<details>
<summary><strong>What if the firewall status says Unknown?</strong></summary>

PingDiff could not verify your rules. PingDiff reads saved local rules first. If that fails, it tries Windows NetSecurity. The app stops waiting after 16 seconds. Confirm your game path, and choose **Retry**. Existing rules may still be active.

</details>

<details>
<summary><strong>Where are my reports and recordings stored?</strong></summary>

Settings, reports, logs and recordings stay under `%LOCALAPPDATA%\PingDiff`. Close the app before backing up that folder. Keep logs and exports private.

Recording temporarily enables Windows connection auditing system-wide. Stop recording to restore the previous settings. After an interrupted session, use **Settings → Restore audit flags**.

</details>

## 🛠️ Build from source

<details>
<summary><strong>Windows setup, build and tests</strong></summary>

Clone the repository or download the [source ZIP](https://github.com/OnlyCredit/PingDiff/archive/refs/heads/main.zip). Use 64-bit Python with Tk. The release build used Python 3.14.3 and PyInstaller 6.22.3.

```powershell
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
