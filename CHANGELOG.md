# Changelog

## [2.5.1]

- Read saved local PingDiff rules in one pass to reduce firewall timeouts.
- Fall back to Windows NetSecurity when the saved rule list is empty, inaccessible or unsupported.
- Keep existing rules untouched during startup.

## [2.5.0]

- Browse server locations in a single checklist with Block All, Unblock All and a review step.
- Compare provider response times and save DMZ observations in separate histories.
- Search and export catalog entries and recorded connections.
- Limit the background firewall lookup to PingDiff rules. The check times out after eight seconds and can be retried without losing pending selections.
