# Architecture

The MCP host starts one Python process. It reads newline-delimited JSON-RPC from
stdin and writes only protocol messages to stdout. A separate loopback HTTP
listener on `127.0.0.1:44755` is used by the Studio plugin, not by remote MCP clients.

```mermaid
flowchart TD
    A["MCP host"] --> B["Python MCP server"]
    B --> C["Audio files and reports"]
    B --> D["Listening and generation APIs"]
    B --> E["Roblox Open Cloud"]
    F["Studio plugin"] -->|"Authenticated polling"| B
    F --> G["Authorized Studio workspace"]
```

## Protocol scope

The dependency-free implementation negotiates MCP version `2025-11-25` and
supports initialize, initialized notification, ping, tools/list and tools/call.
The host must support that version or reconnect with a compatible implementation.
Tools are described with JSON Schema and validated before dispatch. Four worker
threads permit a recording to overlap with a sound preview. Requests are bounded
and excess work is rejected. Cancellation notifications do not terminate an
already dispatched tool; side effects must be inspected rather than assumed
cancelled. No resources, prompts, sampling, or remote HTTP MCP transport are
advertised.

This is intentionally a small protocol surface. Cross-client conformance tests
and migration to the official SDK are useful future work; test coverage is not
the same as official MCP certification.

## Studio bridge

The owner pairs a Studio plugin manually with a random local capability token.
Registration creates a unique session ID. Every tool names that ID; jobs also
carry place and universe IDs. Plugin reconnects create new sessions; a changed
place identity disconnects. The server never chooses the first open game.

The plugin polls every 0.5 seconds and receives at most one job per poll. A job
is never delivered twice. Undelivered jobs expire without executing. If a
delivered job times out, the result is explicitly uncertain and is not retried.

Audio edits require the plugin's edits toggle. Previews have a separate toggle.
Production edits use ChangeHistoryService recording, reject stale values, and
validate the complete patch before mutation. Unsupported properties and
ambiguous paths are rejected. Script updates use ScriptEditorService and exact
expected-source matching. The bridge never publishes the place.

## Audio evidence

Measurements inspect actual PCM, independently from a model's opinion. RMS is
not perceptual loudness; full-scale samples are not conclusive proof of
clipping; loop-boundary discontinuity is a screening flag only.

The Gemini adapter attaches actual audio bytes, supplies the user's creative
brief, validates the returned review, and records the submitted byte hash.
Failures never fall back to filename-based claims. Generated or downloaded
audio starts with `listened: false`. Applying an asset does not mark a listening
review as verified in-game.

The first adapter implementations are functions in `providers.py`. Additional
providers should preserve the same evidence fields and error behavior. The
MCP host can be a different AI from the model doing audio analysis.

## Sources

- [MCP stdio transport](https://modelcontextprotocol.io/specification/2025-11-25/basic/transports)
- [Roblox plugin HTTP and localhost](https://create.roblox.com/docs/cloud-services/http-service)
- [Roblox audio assets](https://create.roblox.com/docs/audio/assets)
- [Open Cloud asset usage](https://create.roblox.com/docs/cloud/guides/usage-assets)
- [Authenticated asset delivery announcement](https://devforum.roblox.com/t/creator-action-required-new-asset-delivery-api-endpoints-for-community-tools/3574403)
- [ChangeHistoryService](https://create.roblox.com/docs/reference/engine/classes/ChangeHistoryService)
- [AudioPlayer](https://create.roblox.com/docs/reference/engine/classes/AudioPlayer)
- [Gemini audio understanding](https://ai.google.dev/gemini-api/docs/audio)
- [ElevenLabs sound effects API](https://elevenlabs.io/docs/api-reference/text-to-sound-effects/convert)
