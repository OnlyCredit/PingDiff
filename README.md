![PingDiff — Call of Duty network tools for Windows](assets/pingdiff-banner.svg)

<div align="center">

**121 mapped locations**　 ·　 **32 latency test targets**　 ·　 **Windows x64**

[![Download PingDiff for Windows](https://img.shields.io/badge/Download_PingDiff.exe-Windows_x64-cb1637?style=for-the-badge&labelColor=211e26)](https://github.com/OnlyCredit/PingDiff/releases/latest/download/PingDiff.exe)
[![Latest release](https://img.shields.io/github/v/release/OnlyCredit/PingDiff?style=for-the-badge&label=Release&labelColor=211e26&color=474351)](https://github.com/OnlyCredit/PingDiff/releases/latest)

[📦 All releases](https://github.com/OnlyCredit/PingDiff/releases)　 ·　 [🧩 Source code](https://github.com/OnlyCredit/PingDiff/archive/refs/heads/main.zip)　 ·　 [🐞 Report a bug](https://github.com/OnlyCredit/PingDiff/issues/new)

</div>

PingDiff helps Call of Duty players choose which locations to block, compare connection times, and keep a history of their DMZ matches. Browse the catalog offline or run a fresh latency test before you play.

![Server Select with Ohio, Atlanta and Miami marked for review](assets/server-select.png)

| ⚡ Multiplayer | 🔎 Server Explorer |
| :--- | :--- |
| [![Multiplayer results sorted by response time](assets/multiplayer.png)](assets/multiplayer.png) | [![Chicago network entries in Server Explorer](assets/server-explorer.png)](assets/server-explorer.png) |
| Compare provider response times. Your results will vary. | Select a location to see its networks and providers. |

> [!TIP]
> **Seeing a firewall timeout?** [Download version 2.5.1](https://github.com/OnlyCredit/PingDiff/releases/latest/download/PingDiff.exe) for faster startup with large rule lists. Close the previous version before opening the new EXE.

## 🚀 Get started

1. [Download **PingDiff.exe**](https://github.com/OnlyCredit/PingDiff/releases/latest/download/PingDiff.exe) and open it. No Python installation is required.
2. To manage blocks or record connections, run as administrator and select **cod.exe** in **Settings**.
3. In **Server Select**, click a location. **Will block** means the change is pending. Click again to undo it.
4. Between matches, choose **Review & apply** and check the list before confirming.

> [!WARNING]
> Blocking a connection during a match can disconnect you and cost you DMZ equipment. Rules stay active after you close PingDiff. To disable them, open **Firewall → Emergency disable all** and review the change.

## 🎮 Pick a screen

| I want to… | Open | What to do |
| :--- | :--- | :--- |
| 🌎 Choose locations | **Server Select** | Search by city, country code or region. Click anywhere on a row to change its block status. |
| ⚡ Find the lowest ping | **Multiplayer** | Click **Test All Cities**. The fastest responses appear first. Lower milliseconds are better. |
| 🌙 Find quieter lobbies | **DMZ** | Choose a city and save how many other players you saw. Compare quiet matches across cities. |
| 🔎 Inspect a network | **Server Explorer** | Browse addresses, save favorites, create groups or exchange lists in CSV and JSON. |
| 📡 Review connections | **Connections** | Search allowed and blocked events for the game and its folder. Export selected rows or the filtered history. |
| 🛡️ Restore my rules | **Firewall** | Inspect, disable or restore PingDiff rules for outbound UDP traffic. |

> [!TIP]
> **Block All** includes every listed location, even during a search. **Unblock All** stages removal of matching location blocks. **Undo changes** discards pending edits.

## 💡 Good to know

<details>
<summary><strong>Can I force a specific match server?</strong></summary>

No. PingDiff can block selected networks for the game, but matchmaking still decides where you play. A network range may cover shared services. A recorded connection alone does not identify a match server.

</details>

<details>
<summary><strong>Why is my in-game ping different?</strong></summary>

The city test measures TCP connection time to provider hosts. Your match may use a different endpoint or route. Open **Multiplayer → History & options** to compare past results or test one endpoint.

</details>

<details>
<summary><strong>How does DMZ know which lobbies are quiet?</strong></summary>

Rankings use your own reports. By default, zero to three other players counts as quiet. Leave unknown counts unrecorded. PingDiff cannot read live lobby populations.

</details>

<details>
<summary><strong>What if the firewall status says Unknown?</strong></summary>

PingDiff could not verify your rules. PingDiff 2.5.1 reads saved local rules first. If that fails, it tries Windows NetSecurity. The app stops waiting after 16 seconds. Run as administrator, confirm your game path, and choose **Retry**. Existing rules may still be active.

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
