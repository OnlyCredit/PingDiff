![PingDiff for Call of Duty on Windows](assets/pingdiff-banner.svg)

**Compare ping and choose which server locations to allow in Call of Duty.** PingDiff uses Windows Firewall to block known game server addresses for the locations you select. The game still picks your match, so a specific city or lower ping isn’t guaranteed.

[![Download PingDiff.exe for Windows x64](https://img.shields.io/badge/Download_PingDiff.exe-Windows_x64-e13951?style=for-the-badge&labelColor=20232b)](https://github.com/OnlyCredit/PingDiff/releases/latest/download/PingDiff.exe)

No Python or installer needed · [Release notes and SHA-256 checksum](https://github.com/OnlyCredit/PingDiff/releases/latest)

## 🎮 Get started

1. **Open PingDiff.exe.** The app is unsigned and requests administrator access to manage firewall rules.
2. **Check Settings.** If PingDiff didn’t find your game, click **Browse** and select `cod.exe`.
3. **Open Servers** and click **Test Ping** to compare locations. Use the country filter or search for a city.
4. **Check the locations you want to block.** Leave the ones you want to play on unchecked. Click **Review & apply**, check the changes, then confirm.

> [!IMPORTANT]
> Apply changes between matches. Changing rules mid-game can disconnect you. Blocks stay active after you close PingDiff.

**Want everything open again?** Clear filters, click **Unblock All**, then **Review & apply** and confirm. To disable all PingDiff rules, use **Settings → Firewall → Emergency disable all** and confirm.

![Servers with favorites, local times, ping results and block status](assets/server-select.png)

*Screenshots use sample data. A checkmark means blocked after you apply changes.*

**Shortcuts** — Ctrl+F searches, Ctrl+Z undoes and Ctrl+Y redoes pending selections. Click the pending count to see hidden changes.

## 🌍 Find a server

| What you want | What to do |
| --- | --- |
| Compare nearby options | **Test Ping** measures responses from provider test hosts. In-game ping can differ. A missing reply doesn’t prove a server is offline. |
| Block one country | Select it under **All countries**, then click **Block shown**. Other locations keep their settings. |
| Leave one city open | Right-click the city and choose **Only this server**. This stages blocks everywhere else and can make matchmaking fail. |
| Switch setups quickly | Use **Presets → Save current selection**. Review and apply after loading a preset. |
| Find favorites or nighttime locations | Right-click a city to add a favorite. **Night** shows 2–7 AM local time. It doesn’t measure player counts. |

<details>
<summary><strong>🌐 Globe and live connections</strong></summary>

Click **Globe** to see mapped locations. Click or drag to stop rotation, scroll to zoom, and right-click to reset.

**Start Live** records Windows network events for the game and related apps. It temporarily enables system-wide connection auditing and can increase the Windows Security log size. Use **Stop Live** to restore the previous audit settings before applying changes.

**Settings → Connection log** shows allowed and blocked attempts. Sign-ins and background services can appear here too. A mapped event alone doesn’t confirm which server hosted your match.

![Globe beside the server list with simulated connection activity](assets/globe.png)

</details>

<details>
<summary><strong>⚙️ Setup and troubleshooting</strong></summary>

- **Can’t find a match?** Allow more locations or unblock all, then try again. The server catalog may be incomplete or outdated.
- **Firewall unavailable?** Check your game path, reopen PingDiff as administrator, then click **Retry**.
- **Live recording was interrupted?** Close older copies and click **Start Live**. PingDiff checks for an active recording and automatically reuses a valid interrupted session when safe. **Stop Live** restores the original settings. To recover without recording, use **Settings → Restore audit flags**.

![Settings with game detection and troubleshooting tools](assets/settings.png)

</details>

<details>
<summary><strong>🛠️ Build from source</strong></summary>

On Windows with Python installed, run **Build PingDiff EXE.bat**. It installs the dependencies, runs the tests and creates `dist\PingDiff.exe`.

To run the checks separately after installing dependencies, use

```powershell
python -m unittest discover -s tests -v
python PingDiff.pyw --smoke
```

The smoke check uses temporary data. The optional `tests/live_ui.py` check contacts a provider test host.

</details>

[License](LICENSE) · [Third-party notices](THIRD_PARTY_LICENSES/) · [Release history](CHANGELOG.md)
