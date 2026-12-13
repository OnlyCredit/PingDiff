# PingDiff

**Choose which locations to block, compare connection times, and track your DMZ matches on Windows.**

[Download PingDiff.exe](https://github.com/OnlyCredit/PingDiff/releases/latest/download/PingDiff.exe) · [All releases](https://github.com/OnlyCredit/PingDiff/releases) · [Report an issue](https://github.com/OnlyCredit/PingDiff/issues)

PingDiff is a Windows desktop app for Call of Duty players. It gives you a searchable list of locations and lets you review game-specific Windows Firewall changes before applying them. You can browse the bundled catalog offline. The Windows download runs without a separate Python installation.

## First run

1. Open **PingDiff.exe**. To change firewall rules or record connections, run it as administrator.
2. In **Settings**, detect your game or browse to **cod.exe**.
3. Open **Server Select** and click a location. **Will block** means the change is pending. Click the row again to undo it.
4. Choose **Review & apply** between matches. Check the list before confirming.

**Block All** covers all listed locations, even during a search. **Unblock All** stages removal of matching location blocks. **Undo changes** cancels pending edits. If a firewall check times out, choose **Retry**. Unknown status means PingDiff could not verify the rules.

> Blocking a connection during a match can disconnect you and cost DMZ equipment. Rules remain active after the app closes. To disable managed rules, open **Firewall → Emergency disable all** and review the change. Blocking locations cannot guarantee where matchmaking places you.

## What you can do

| Screen | How to use it |
| --- | --- |
| Server Select | Search 121 mapped locations by city, country code or region. Click anywhere on a row to change its block status. |
| Multiplayer | Choose **Test All Cities** to compare 32 provider targets, fastest first. Lower times are better. Open **History & options** for individual tests and charts. |
| DMZ | Choose a city, enter the number of other players you saw, and save the lobby. Rankings come from your own reports. Leave unknown counts unrecorded. |
| Server Explorer | Browse addresses and networks, mark favorites, create groups, and import or export CSV and JSON. |
| Connections | Review allowed and blocked connection events for the game and its folder. Search past events or export a selection. |
| Firewall | Review, disable or restore PingDiff rules. New location blocks apply to outbound UDP for the selected game executable. |

A provider test measures connection time to a test host. Actual match latency can differ. Address ranges can cover shared services, and a recorded connection alone does not identify a match server. PingDiff cannot read live lobby populations.

## Local data

Settings, reports, tests, logs and recordings stay under `%LOCALAPPDATA%\PingDiff`. Close the app before backing up that folder. Keep your logs and exports private.

Recording temporarily enables Windows connection auditing system-wide. Stop recording to restore the previous settings. After an interrupted session, use **Settings → Restore audit flags**.

## Run or build from source

Clone this repository or download the source ZIP from [Releases](https://github.com/OnlyCredit/PingDiff/releases). On Windows, use 64-bit Python with Tk. The release build used Python 3.14.3 and PyInstaller 6.22.3.

```powershell
python PingDiff.pyw
```

To build a standalone EXE, run **Build PingDiff EXE.bat**. The script installs the build dependency, runs tests, and writes `dist\PingDiff.exe`.

```powershell
python -m unittest discover -s tests -v
python PingDiff.pyw --smoke
```

The smoke check uses temporary data. The optional live test in `tests/live_ui.py` connects to a provider test host. The Windows build is unsigned. Live privileged recording, firewall writes and in-game behavior still need verification.

## License

See [LICENSE](LICENSE) and [third-party notices](THIRD_PARTY_LICENSES/).
