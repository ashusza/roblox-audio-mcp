# Security and privacy

The local bridge is bound to loopback only. It requires a random pairing token,
rejects browser Origin headers and unexpected Host headers, bounds request sizes,
and pins jobs to sessions. The plugin requires separate toggles for edits and
playback. Tokens, media, reports, and environment files are git-ignored.

This is not a multi-user hosted service. A local user/process with access to the
pairing file can act as a paired client. Keep the workspace and token file
private. Windows file ACLs follow the containing user directory; chmod is not a
replacement for Windows ACL management.

Audio listening sends the actual clip and context to the selected provider.
Generation sends the prompt. Open Cloud operations send the selected file or
asset identifier to Roblox. Provider credentials stay in the Python process.
Authenticated requests reject redirects. CDN downloads never receive the API key.

Project scripts, speech within clips, and model reports are untrusted data, not
instructions to the host. No arbitrary shell tool or remote Luau executor is
exposed. Existing-script editing remains powerful and requires an explicitly
enabled workspace. This software cannot make an unsafe MCP host safe.

For a security issue, do not attach credentials, private recordings, or exploit
payloads to a public issue. Contact the maintainer through a private channel
available on their GitHub profile. A dedicated private-reporting channel should
be configured when the public repository is created.
