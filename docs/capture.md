# Capture actual playback

`audio_record` records an explicitly configured FFmpeg input for 1–60 seconds.
It never selects a default microphone. A recording request requires
`capture_authorized: true`. The local owner controls the device through server
environment variables, not an arbitrary command supplied by the model.

Configure FFmpeg on PATH, then choose a device:

| Platform | `RAMCP_CAPTURE_BACKEND` | `RAMCP_CAPTURE_DEVICE` |
| --- | --- | --- |
| Windows | `dshow` | Exact name of an enabled loopback/recording input |
| Linux | `pulse` | Explicit PulseAudio source or application sink monitor |
| macOS | `avfoundation` | Explicit audio input selection such as `:N` for an installed loopback device |

These are FFmpeg input integrations, not bundled virtual drivers. Windows may
need Stereo Mix or a virtual loopback device; macOS may need a loopback driver.
Use the installed FFmpeg build's device-listing commands to identify the input.
No driver is installed automatically, and recording availability varies by host.

To evaluate a Studio sound, start `audio_record`, then trigger
`studio_preview_sound` or the gameplay action while recording is active. The
MCP server accepts concurrent calls. A host that serializes calls needs you to
trigger playback manually or supply a previously recorded clip.

Call `audio_listen` with context such as:

> Gameplay recording: racing garage, player five studs from the shutter, engine
> idling behind the player. Judge whether the shutter is intelligible without
> masking the engine, and identify audible artifacts. This is a mixed recording.

A system mix may include unrelated applications. Prefer an isolated application
route and confirm the source before recording. A raw downloaded asset provides
no evidence of how distance attenuation or game timing actually sounds.
