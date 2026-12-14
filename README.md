![PingDiff — Call of Duty network tools for Windows](assets/pingdiff-banner.svg)

**PingDiff helps you manage Call of Duty connections on Windows.** Choose which locations to block, compare ping, and see where the game is trying to connect. Matchmaking still decides which server you join.

[![Download PingDiff for Windows](https://img.shields.io/badge/Download_PingDiff.exe-Windows_x64-cb1637?style=for-the-badge&labelColor=211e26)](https://github.com/OnlyCredit/PingDiff/releases/latest/download/PingDiff.exe)

Windows x64 · No Python required · [Release notes and checksum](https://github.com/OnlyCredit/PingDiff/releases/latest)

## 🚀 First time here?

1. **Open PingDiff.exe** and approve the Windows administrator prompt. The app is unsigned.
2. **Open Settings** and select your game's `cod.exe`. Return to **Server Select**.
3. **Click a dot or a city** to mark it for blocking. Click again to undo. Leave the locations you want to use open.
4. **Between matches**, choose **Review & apply** and confirm the changes.

> [!IMPORTANT]
> Blocking during a match can disconnect you. Rules stay active after you close PingDiff. To turn off all PingDiff rules, choose **Firewall → Emergency disable all**, then review and confirm.

![Server Select with the globe open beside the city list](assets/globe.png)

*Example with simulated game activity, ping results and rules. The gold ring marks the latest mapped game event. A blocked attempt can appear here too.*

## 🌎 Using the globe

Drag to rotate, scroll to zoom, and right-click to reset. Select **List** for more room and local times. Select **Globe** to bring the map back. Your choices carry over.

| I want to… | What to do |
| --- | --- |
| Find a city | Type its name in **Search**. Locations without coordinates still appear in the list. |
| Compare speeds | Choose **Test Ping**. Faster responses move to the top. These are provider tests, so in-game ping may differ. |
| Leave just a few locations open | Choose **Block All**, then clear the cities you want open. Check the preview before applying. **Block All** includes cities hidden by search. |
| Clear location blocks | Choose **Unblock All → Review & apply**. **Undo changes** only discards pending edits. |
| See game traffic | Choose **Start Live** before queuing. Click the latest event for details. Choose **Stop Live** when finished. |

<details>
<summary><strong>Show the full list view</strong></summary>

![List view with example ping, approximate local times and block status](assets/server-select.png)

**Open** means there is no exact PingDiff block for that location and game path. Broader rules may still apply. **Unknown** means PingDiff cannot verify the status.

</details>

## 💬 Help

<details>
<summary><strong>Why does the firewall say unavailable?</strong></summary>

Check your game path in **Settings** and choose **Retry**. Existing rules may still be active. If the error persists, click **Copy error** and [report the issue](https://github.com/OnlyCredit/PingDiff/issues/new). Keep your full log private.

</details>

<details>
<summary><strong>Why can't I connect to a data center?</strong></summary>

Choose **COD error?** on Server Select. Pick the location and record the result. Leave unknown ping values blank. The check tests provider and website connectivity and compares recent recorded game events with PingDiff rules. It cannot establish whether a match is available or force a connection.

![Connection check example](assets/checks.png)

</details>

<details>
<summary><strong>How does Live work?</strong></summary>

Live temporarily enables Windows connection auditing system-wide. It matches game traffic to approximate locations. A single mapped UDP event can highlight a city, but it cannot confirm your match host. Use **Stop Live** to restore the previous audit settings. After an interruption, use **Settings → Restore audit flags**.

Settings, recordings and reports stay in `%LOCALAPPDATA%\PingDiff`. Map positions are approximate. The offline globe uses [Natural Earth land outlines](https://www.naturalearthdata.com/about/terms-of-use/).

</details>

<details>
<summary><strong>Can I see how busy a DMZ lobby is?</strong></summary>

**DMZ • Quiet lobbies** ranks locations using your own reports for Hajin or X01. PingDiff cannot see current player counts.

</details>

<details>
<summary><strong>How do I update?</strong></summary>

PingDiff checks GitHub at startup. When a **Download** button appears in the sidebar, save the new EXE under a new filename. PingDiff verifies the download against GitHub's SHA-256 checksum. Close the old app and open the new file. You can check manually or turn off startup checks in **Settings**.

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
