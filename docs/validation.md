# Validation status

Date: 2026-11-27. This file distinguishes actual runs from planned validation.

## Completed

- Python standard-library test suite: local signal fixtures, stereo/PCM edge
  cases, corrupt data, path restrictions, bridge session targeting and expiry,
  loopback authentication/host/origin validation, provider payload/error handling,
  and MCP handshake/tool calls through a real subprocess.
- Studio edit-time integration: 10 checks passed against real Sound and
  AudioPlayer instances in a user-authorized test workspace. Covered inventory,
  edits, stale-value protection, invalid patches, distance constraints, read-only
  protection, preview toggle, duplicate-name rejection, and tree inspection.
- Temporary sound fixtures removed after the Studio check.

## Important distinction

The Studio host MCP command already owns an undo recording. A direct attempt to
start a nested recording was refused. The 10-check integration run therefore
used a history stub while the host command retained the outer recording.
Production plugin code still uses the real ChangeHistoryService. Plugin-side
undo/redo and the full plugin-to-Python HTTP round trip remain to be tested.

## Not yet validated live

- Installation/UI pairing and full HTTP round trip from an installed local plugin.
- Model listening on a real provider account and subjective quality comparison.
- Paid sound generation, authenticated asset download, upload/moderation and
  experience permissions.
- FFmpeg hardware/loopback capture and audible before/after gameplay comparison.
- Compatibility in each named MCP host and operating system.
- Public GitHub push/CI until repository access is available.

Provider tests use mocked responses and assert that actual fixture audio bytes
are submitted. They are not evidence that a remote model heard the sound.

## Before a stable release

Use at least three distinct genres and several real clips per genre. Compare
human judgments with model observations, including ambiguous and silent clips.
Test source audio versus in-game mix recordings. Verify one generated candidate,
one authorized upload, permission assignment, and playback. Test interrupted
requests, server restarts, two Studio windows, and undo/redo. Record outcomes
without publishing private audio or credentials.
