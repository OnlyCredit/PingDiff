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

## 📶 Read your ping results

**Test Ping** checks 87 regional test addresses across 121 listed locations. Choose **Testable** to show just those locations. Tests use TCP port 443 or ICMP echo. Real game latency can differ.

| Result | Meaning |
| --- | --- |
| **42 ms** | Average of the replies received from a regional test address. |
| **No reply** | The test received no response. The game may still connect. |
| **No target** | This location has no dedicated public test address in PingDiff. |
| **—** | No completed measurement yet. |

## 🌍 Find a server

| What you want | What to do |
| --- | --- |
| Compare nearby options | After testing, **Keep fastest 3** stages blocks for slower locations with replies in the current view. Other locations keep their previous choices. Use **Undo** before applying. |
| Block one country | Select it under **All countries**, then click **Block shown**. Other locations keep their settings. |
| Leave one city open | Right-click the city and choose **Only this server**. This stages blocks everywhere else and can make matchmaking fail. |
| Stuck searching with one location open? | After testing, click the **+ Open** suggestion below the list if available. Review the second location before applying. |
| Switch setups quickly | Use **Presets → Save current selection**. Review and apply after loading a preset. |
| Find favorites or nighttime locations | Right-click a city to add a favorite. **Keep only** stages a switch to a pinned city. **Night** shows 2–7 AM local time. It doesn’t measure player counts. |

<details>
<summary><strong>🌐 Globe and live connections</strong></summary>

Click **Globe** to see mapped locations. Click or drag to stop rotation, scroll to zoom, and right-click to reset.

**Start Live** records Windows network events for the game and related apps. It temporarily enables system-wide connection auditing and can increase the Windows Security log size. Use **Stop Live** to restore the previous audit settings before applying changes.

**Settings → Connection log** shows allowed and blocked attempts. Sign-ins and background services can appear here too. A mapped event alone doesn’t confirm which server hosted your match.

![Globe beside the server list with simulated connection activity](assets/globe.png)

</details>

<details>
<summary><strong>⚙️ Setup and troubleshooting</strong></summary>

- **IPv4 or IPv6 error when applying?** Stop Live, close all copies, and open the [latest Windows release](https://github.com/OnlyCredit/PingDiff/releases/latest/download/PingDiff.exe). Select the city on **Servers** and review the changes again. Ping targets stay separate from game firewall rules.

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

[Regional test references](PROVIDERS.md) · [License](LICENSE) · [Third-party notices](THIRD_PARTY_LICENSES/) · [Release history](CHANGELOG.md)
