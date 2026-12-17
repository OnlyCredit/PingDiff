# Changelog

## [3.7.6]

[Download PingDiff.exe for Windows x64](https://github.com/OnlyCredit/PingDiff/releases/download/windows-3.7.6/PingDiff.exe)

- Fixed an address validation error that could occur when a saved provider test address reached the firewall selection. This includes Bogotá and older test entries.
- Explorer now keeps your staged addresses if you accidentally select only ping targets.
- Live shows a clearer message when Windows denies access to the recording lock.

**Updating** — Stop Live and close older copies before opening the new executable. Review changes between matches. You can keep your saved settings.

The Windows app is unsigned and requires administrator access. A SHA-256 checksum is included below.

## [3.7.5]

[Download PingDiff.exe for Windows x64](https://github.com/OnlyCredit/PingDiff/releases/download/windows-3.7.5/PingDiff.exe)

- Compare 87 regional test targets across 121 locations. Choose **Testable** to hide locations without a test address.
- Use **Keep only** to switch to a favorite. When one location is open, a tested alternative in the same region can appear below the list. Click it to stage a second choice.
- Review changes faster and keep editing while Windows verifies the previous selection. New edits require another confirmation.
- Fixed pending changes on shared address ranges and a hidden backup action when selecting a country with a single location.

Ping tests estimate regional latency. They cannot confirm game server availability or lobby population. Apply changes between matches to avoid disconnecting.

The Windows executable is unsigned and requests administrator access. The release includes a SHA-256 checksum.

## [3.6.1]

[Download PingDiff.exe for Windows x64](https://github.com/OnlyCredit/PingDiff/releases/download/windows-3.6.1/PingDiff.exe)

- Fixed the false “Recording already active or interrupted” message. Close older copies and click **Start Live**. A running session is protected, and a valid interrupted session can resume automatically.
- See ping results as they arrive, stop a test, and sort by ping, location or local time.
- Undo and redo pending choices. Review changes by country, including locations hidden by filters.
- Improved window resizing, multi-monitor placement and connection log performance.

Apply changes between matches to avoid disconnecting. The Windows app is unsigned and requests administrator access.

## [3.5.7]

- Find servers by country, ping, block status, favorites or local nighttime.
- Use **Block shown** or **Open shown** to change only matching locations.
- Preview block counts in Presets and explore locations on a rotating globe.
- The main tabs are now **Servers** and **Settings**. Find the connection log in Settings. The old lobby reporting tab has been retired.

## [3.5.1]

- Replace repeated country actions with a checkbox and a right-click menu.
- Show single-location countries as city rows and reveal matches during search.
- Mark favorites with gold stars and use a dash for partially blocked groups.

## [3.5.0]

- Group cities by country with expandable rows, country search, Block, Open and Only here.
- Prepare the preview ahead of time and keep new rule batches within country boundaries.
- Use the native Windows Firewall interface for eligible game blocks. Keep PowerShell fallback and recovery.
- Show elapsed time after verifying saved rules in the background.

## [3.4.2]

- Skip unchanged rules and update eligible address lists in place.
- Keep existing address batches stable and skip redundant writes.
- Retain snapshot backups and limit rollback to affected rule names.

## [3.4.1]

- Stop Live in the background, retain the recorder if stopping fails and prevent conflicting firewall previews.
- Drop pending choices that already match verified rules.
- Use a gold crescent and star for 2–7 AM in both views. Right-click a city for its local time.

## [3.4.0]

- Simplify navigation to Servers, Connections, DMZ and Settings.
- Add Only this server, favorites, saved presets, city reports and night markers.
- Detect game installations on first use and offer optional Auto Live.
- Expand provider tests to 49 locations including Iowa.
- Verify and install updates in place when Windows allows.

## [3.3.1]

- Open the globe beside the server list on startup.
- Simplify setup, troubleshooting and update instructions.

## [3.3.0]

- Add a rotatable offline globe with shared server selections and a live event marker.
- Show local time, firewall status and a compact latest-event banner.
- Check for GitHub updates on startup and verify user-requested downloads.
- Set the native PingDiff window and taskbar icons.

## [3.2.2]

- The Windows EXE requests administrator access automatically when opened. Windows can ask for consent or administrator credentials.

## [3.2.1]

- Handle an absent Windows RuleGroup on first launch and before the first write.
- Reject malformed firewall responses, avoid overlapping refreshes during writes and recheck after failures.
- Add Copy error and retry TCP probes over the other IP family when available.

## [3.2.0]

- Save successful and failed COD data center attempts by location.
- Compare recorded game latency, search limits, provider timings and recent blocked events.

## [3.1.0]

- Separate Hajin and X01 lobby reports, rankings and preferred cities.
- Preserve older reports without guessing which map they belong to.

## [3.0.1]

- Read the Windows connection audit state through the native API and recognize the disabled value.
- Distinguish permission errors from format errors. Leave already enabled auditing unchanged.

## [3.0.0]

- Test provider latency directly in Server Select. The separate Multiplayer screen is retired.
- Stage slower tested locations for blocking with Keep fastest 3.
- Start Live shows the latest game event. Frequent addresses summarizes local event history.
- Find advanced tests and prior measurements in Settings.

## [2.5.1]

- Read saved local PingDiff rules in one pass to reduce firewall timeouts.
- Fall back to Windows NetSecurity when the saved rule list is empty, inaccessible or unsupported.
- Keep existing rules untouched during startup.

## [2.5.0]

- Browse server locations in a single checklist with Block All, Unblock All and a review step.
- Compare provider response times and save DMZ observations in separate histories.
- Search and export catalog entries and recorded connections.
- Limit the background firewall lookup to PingDiff rules. The check times out after eight seconds and can be retried without losing pending selections.
