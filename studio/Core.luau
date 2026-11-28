-- Shared Studio operations. No remote code execution, implicit target, or publishing.
local Core = {}

local allowed = {
    SoundId = "string", Asset = "string", Volume = "number", PlaybackSpeed = "number",
    Looped = "boolean", Looping = "boolean", RollOffMinDistance = "number", RollOffMaxDistance = "number",
}

function Core.path(instance)
    local path = {}
    while instance and instance ~= game do
        table.insert(path, 1, instance.Name)
        instance = instance.Parent
    end
    return path
end

function Core.resolve(path)
    assert(type(path) == "table" and #path <= 30, "Invalid instance path")
    local current = game
    for _, name in ipairs(path) do
        assert(type(name) == "string", "Path segments must be strings")
        local found = nil
        for _, child in ipairs(current:GetChildren()) do
            if child.Name == name then
                assert(not found, "Ambiguous sibling names; rename manually before targeting this path")
                found = child
            end
        end
        assert(found, "Instance not found: " .. name)
        current = found
    end
    return current
end

local function snapshot(instance)
    local data = {path = Core.path(instance), class = instance.ClassName, name = instance.Name, properties = {}}
    local fields = {}
    if instance:IsA("Sound") then
        fields = {"SoundId", "Volume", "PlaybackSpeed", "Looped", "RollOffMinDistance", "RollOffMaxDistance", "TimeLength", "IsLoaded", "Playing"}
    elseif instance:IsA("AudioPlayer") then
        fields = {"Asset", "Volume", "PlaybackSpeed", "Looping", "TimeLength", "IsReady", "IsPlaying"}
    end
    for _, name in ipairs(fields) do
        local ok, value = pcall(function() return instance[name] end)
        if ok then data.properties[name] = value end
    end
    data.children = {}
    for _, child in ipairs(instance:GetChildren()) do
        table.insert(data.children, {name = child.Name, class = child.ClassName})
        if #data.children >= 100 then break end
    end
    if instance:IsA("Sound") and instance.SoundGroup then
        data.sound_group = Core.path(instance.SoundGroup)
    end
    return data
end

function Core.new(options)
    options = options or {}
    -- Dependency injection is used only by the test harness; the plugin always uses the real service.
    local history = options.history or game:GetService("ChangeHistoryService")
    local scriptEditor = game:GetService("ScriptEditorService")
    local function mutate(label, action)
        assert(options.editsEnabled and options.editsEnabled(), "Enable edits in the plugin first")
        assert(not game:GetService("RunService"):IsRunning(), "Edit operations require Studio edit mode")
        local recording = history:TryBeginRecording("RobloxAudioMCP", label)
        assert(recording, "Studio cannot start an undo recording right now")
        local ok, result = pcall(action)
        history:FinishRecording(recording, if ok then Enum.FinishRecordingOperation.Commit else Enum.FinishRecordingOperation.Cancel)
        if not ok then error(result) end
        return result
    end
    local handlers = {}
    handlers.tree = function(args)
        local parent = Core.resolve(args.path)
        local children = parent:GetChildren()
        local offset = args.offset or 0
        assert(type(offset) == "number" and offset >= 0 and offset % 1 == 0, "Invalid offset")
        local rows = {}
        for index = offset + 1, math.min(#children, offset + 100) do
            local child = children[index]
            table.insert(rows, {name = child.Name, class = child.ClassName, path = Core.path(child), child_count = #child:GetChildren()})
        end
        return {items = rows, total = #children, next_offset = if offset + 100 < #children then offset + 100 else nil}
    end
    handlers.audio_inventory = function(args)
        local offset = args.offset or 0
        assert(type(offset) == "number" and offset >= 0 and offset % 1 == 0, "Invalid offset")
        local rows, wiring, total = {}, {}, 0
        for index, instance in ipairs(game:GetDescendants()) do
            if instance:IsA("Sound") or instance:IsA("AudioPlayer") then
                total += 1
                if total > offset and #rows < 100 then table.insert(rows, snapshot(instance)) end
            elseif instance:IsA("Wire") and #wiring < 200 then
                table.insert(wiring, {path = Core.path(instance), source = if instance.SourceInstance then Core.path(instance.SourceInstance) else nil, target = if instance.TargetInstance then Core.path(instance.TargetInstance) else nil})
            end
            if index % 1000 == 0 then task.wait() end
        end
        return {items = rows, total = total, wires = wiring, wire_limit = 200, next_offset = if offset + 100 < total then offset + 100 else nil, listened = false}
    end
    handlers.read_script = function(args)
        local scriptInstance = Core.resolve(args.path)
        assert(scriptInstance:IsA("LuaSourceContainer"), "Target is not a script")
        local source = scriptEditor:GetEditorSource(scriptInstance)
        assert(#source <= 200000, "Script exceeds the supported size")
        return {path = args.path, source = source}
    end
    handlers.write_script = function(args)
        local scriptInstance = Core.resolve(args.path)
        assert(scriptInstance:IsA("LuaSourceContainer"), "Target is not a script")
        assert(type(args.source) == "string" and #args.source <= 200000 and type(args.expected_source) == "string", "Invalid source")
        return mutate("Update script", function()
            scriptEditor:UpdateSourceAsync(scriptInstance, function(current)
                assert(current == args.expected_source, "Script changed since it was read; read it again")
                return args.source
            end)
            return {updated = true, path = args.path}
        end)
    end
    handlers.patch_sound = function(args)
        local instance = Core.resolve(args.path)
        assert(instance:IsA("Sound") or instance:IsA("AudioPlayer"), "Target is not an audio source")
        assert(type(args.properties) == "table" and type(args.expected) == "table", "Properties and expected values required")
        local before, count = {}, 0
        for name, value in pairs(args.properties) do
            assert(allowed[name] and type(value) == allowed[name], "Unsupported property or value: " .. tostring(name))
            local valid = (instance:IsA("Sound") and name ~= "Asset" and name ~= "Looping") or (instance:IsA("AudioPlayer") and (name == "Asset" or name == "Looping" or name == "Volume" or name == "PlaybackSpeed"))
            assert(valid, "Property does not apply to this audio class")
            if type(value) == "number" then
                assert(value == value and value > -math.huge and value < math.huge, "Value must be finite")
                if name == "Volume" then assert(value >= 0 and value <= 10, "Volume must be 0..10")
                elseif name == "PlaybackSpeed" then assert(value >= 0.05 and value <= 4, "Playback speed must be 0.05..4")
                else assert(value >= 0 and value <= 100000, "Distance must be 0..100000") end
            elseif name == "SoundId" or name == "Asset" then
                assert(string.match(value, "^rbxassetid://[1-9]%d*$"), "Use a numeric rbxassetid URI")
            end
            before[name] = instance[name]
            assert(args.expected[name] == before[name], "Audio changed since inspection: " .. name)
            count += 1
        end
        assert(count > 0 and count <= 8, "Provide 1..8 properties")
        if instance:IsA("Sound") then
            assert((args.properties.RollOffMinDistance or instance.RollOffMinDistance) <= (args.properties.RollOffMaxDistance or instance.RollOffMaxDistance), "Minimum distance exceeds maximum")
        end
        return mutate("Edit sound", function()
            local ok, err = pcall(function()
                for name, value in pairs(args.properties) do instance[name] = value end
            end)
            if not ok then
                for name, value in pairs(before) do instance[name] = value end
                error(err)
            end
            return {before = before, after = snapshot(instance), listened = false}
        end)
    end
    handlers.create_sound = function(args)
        local parent = Core.resolve(args.parent)
        assert(type(args.name) == "string" and #args.name > 0 and #args.name <= 100 and not parent:FindFirstChild(args.name), "Choose a unique name")
        assert(type(args.asset_id) == "string" and string.match(args.asset_id, "^[1-9]%d*$"), "Invalid asset ID")
        return mutate("Create sound", function()
            local sound = Instance.new("Sound")
            sound.Name = args.name
            sound.SoundId = "rbxassetid://" .. args.asset_id
            sound.Parent = parent
            return snapshot(sound)
        end)
    end
    handlers.preview_sound = function(args)
        assert(options.previewEnabled and options.previewEnabled(), "Enable audio previews in the plugin")
        local instance = Core.resolve(args.path)
        assert(instance:IsA("Sound") or instance:IsA("AudioPlayer"), "Target is not audio")
        assert(args.action == "play" or args.action == "stop", "Invalid playback action")
        if args.action == "play" then instance:Play() else instance:Stop() end
        return {requested = args.action, listened = false, note = "Playback requested only. Capture or provide audio to perform a listening review."}
    end
    return function(method, args)
        assert(handlers[method], "Unsupported Studio operation")
        return handlers[method](args)
    end
end

return Core
