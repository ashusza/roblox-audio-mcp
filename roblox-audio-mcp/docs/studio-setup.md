# Studio plugin setup

Build with `python studio/build_plugin.py`. This writes
`studio/RobloxAudioMCP.rbxmx`, containing a Script with a Core ModuleScript child.

Use Studio's local-plugin workflow: insert the model file into a disposable edit
place, select its top-level Script, and save it as a local plugin. Studio menu
wording may vary by version. Remove the temporary inserted Script after saving;
it belongs in Studio's plugin system, not in the published game. Restart Studio
if needed. The **Roblox Audio MCP** toolbar opens the connection panel.

1. Start your MCP host's server connection.
2. Read the generated local `pairing-token.txt` file.
3. In the intended Studio workspace, paste that token and the configured port.
4. Click **Connect this workspace** and grant localhost access if prompted.
5. Confirm the returned workspace in `studio_sessions` before using it.
6. Enable **Edits** for mutations; **Audio previews** for playback.

Pairing is deliberately not persisted. Restarting the server normally generates
a new token. Disconnecting resets edits/previews. API keys do not belong in the
plugin or the Roblox place.

If an edit reports that Studio cannot begin an undo recording, close conflicting
plugin operations and try again after inspecting the current state. Do not
disable undo protection. Running these operations from another MCP command can
already occupy the undo recording; the development smoke test injects a history
stub only for that testing context, never for the production plugin.
