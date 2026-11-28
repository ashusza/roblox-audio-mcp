-- Edit-time integration harness, invoked inside a host MCP undo recording.
-- Tests real Roblox instances. History stub avoids nesting a recording inside the host's recording.
-- The production plugin DOES NOT use this stub.
local module = game.ServerStorage.RAMCP_Development.Core:Clone()
local Core = require(module)
module:Destroy()
local existing = workspace:FindFirstChild("RAMCP_TestFixture")
assert(not existing or existing:GetAttribute("RAMCP_TestFixture") == true, "Refusing to replace an unrelated folder")
if existing then existing:Destroy() end
local folder = Instance.new("Folder")
folder.Name = "RAMCP_TestFixture"
folder:SetAttribute("RAMCP_TestFixture", true)
folder.Parent = workspace
local sound = Instance.new("Sound")
sound.Name, sound.Volume, sound.Parent = "TestSound", 0.5, folder
local audioPlayer = Instance.new("AudioPlayer")
audioPlayer.Name, audioPlayer.Parent = "TestPlayer", folder
local commits = 0
local history = {
    TryBeginRecording = function() return "test-recording" end,
    FinishRecording = function(_, _, action) if action == Enum.FinishRecordingOperation.Commit then commits += 1 end end,
}
local dispatch = Core.new({history = history, editsEnabled = function() return true end, previewEnabled = function() return false end})
local path = {"Workspace", "RAMCP_TestFixture", "TestSound"}
local results = {}
local function check(name, fn)
    local ok, value = pcall(fn)
    table.insert(results, {name = name, passed = ok, detail = if ok then "PASS" else tostring(value)})
end
check("inventory discovers both audio source classes", function()
    local inventory = dispatch("audio_inventory", {})
    local found = {}
    for _, row in ipairs(inventory.items) do found[row.name] = row.class end
    assert(found.TestSound == "Sound" and found.TestPlayer == "AudioPlayer")
    assert(inventory.listened == false)
end)
check("volume edit updates a real Sound", function()
    dispatch("patch_sound", {path = path, expected = {Volume = 0.5}, properties = {Volume = 0.25}})
    assert(sound.Volume == 0.25 and commits == 1)
end)
check("stale edits leave the value unchanged", function()
    assert(not pcall(dispatch, "patch_sound", {path = path, expected = {Volume = 0.5}, properties = {Volume = 0.9}}))
    assert(sound.Volume == 0.25)
end)
check("invalid mixed properties cause no partial edit", function()
    assert(not pcall(dispatch, "patch_sound", {path = path, expected = {Volume = 0.25}, properties = {Volume = 0.8, Name = "bad"}}))
    assert(sound.Volume == 0.25 and sound.Name == "TestSound")
end)
check("invalid distance range rejected", function()
    assert(not pcall(dispatch, "patch_sound", {path = path, expected = {RollOffMinDistance = sound.RollOffMinDistance}, properties = {RollOffMinDistance = sound.RollOffMaxDistance + 1}}))
end)
check("AudioPlayer edit updates real player", function()
    dispatch("patch_sound", {path = {"Workspace", "RAMCP_TestFixture", "TestPlayer"}, expected = {Looping = false}, properties = {Looping = true}})
    assert(audioPlayer.Looping)
end)
check("preview requires explicit toggle", function()
    assert(not pcall(dispatch, "preview_sound", {path = path, action = "play"}))
end)
check("read-only session rejects edits", function()
    local readOnly = Core.new({history = history, editsEnabled = function() return false end})
    assert(not pcall(readOnly, "patch_sound", {path = path, expected = {Volume = 0.25}, properties = {Volume = 0.7}}))
    assert(sound.Volume == 0.25)
end)
check("ambiguous paths rejected", function()
    local duplicate = sound:Clone()
    duplicate.Parent = folder
    local ok = pcall(Core.resolve, path)
    duplicate:Destroy()
    assert(not ok)
end)
check("tree lists fixture children", function()
    local tree = dispatch("tree", {path = {"Workspace", "RAMCP_TestFixture"}})
    assert(tree.total == 2)
end)
folder:Destroy()
return {results = results, undo_service = "stubbed because host command owns the outer recording", fixture_removed = true}
