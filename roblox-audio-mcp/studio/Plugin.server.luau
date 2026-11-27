-- Installed as a local Studio plugin, not a game Script.
local HttpService = game:GetService("HttpService")
local Core = require(script:WaitForChild("Core"))
local toolbar = plugin:CreateToolbar("Roblox Audio MCP")
local toggle = toolbar:CreateButton("Audio MCP", "Connect this workspace to your local audio MCP server", "")
local widget = plugin:CreateDockWidgetPluginGui("RobloxAudioMCP_v1", DockWidgetPluginGuiInfo.new(Enum.InitialDockState.Float, false, false, 420, 300, 320, 260))
widget.Title = "Roblox Audio MCP"
local frame = Instance.new("Frame")
frame.Size = UDim2.fromScale(1, 1)
frame.BackgroundColor3 = Color3.fromRGB(28, 31, 38)
frame.Parent = widget
local layout = Instance.new("UIListLayout")
layout.Padding = UDim.new(0, 8)
layout.Parent = frame
local padding = Instance.new("UIPadding")
padding.PaddingLeft = UDim.new(0, 12)
padding.PaddingRight = UDim.new(0, 12)
padding.PaddingTop = UDim.new(0, 12)
padding.Parent = frame
local function element(class, text)
    local item = Instance.new(class)
    item.Size = UDim2.new(1, 0, 0, 32)
    item.BackgroundColor3 = Color3.fromRGB(47, 52, 63)
    item.TextColor3 = Color3.fromRGB(236, 239, 244)
    item.Font = Enum.Font.SourceSans
    item.TextSize = 16
    item.Text = text
    item.Parent = frame
    return item
end
local port = element("TextBox", "44755")
port.PlaceholderText = "Local server port"
port.ClearTextOnFocus = false
local token = element("TextBox", "")
token.PlaceholderText = "Paste local pairing token (not an API key)"
token.ClearTextOnFocus = false
local edits = element("TextButton", "Edits: OFF")
local previews = element("TextButton", "Audio previews: OFF")
local connect = element("TextButton", "Connect this workspace")
local status = element("TextLabel", "Disconnected - no workspace access")
status.TextWrapped = true
status.Size = UDim2.new(1, 0, 0, 48)
local editsEnabled, previewEnabled, connected = false, false, false
local generation = 0
local session, credential, endpoint
local dispatch = Core.new({editsEnabled = function() return editsEnabled end, previewEnabled = function() return previewEnabled end})
local function post(route, body)
    local response = HttpService:RequestAsync({Url = endpoint .. route, Method = "POST", Headers = {["Content-Type"] = "application/json", Authorization = "Bearer " .. credential}, Body = HttpService:JSONEncode(body)})
    assert(response.Success, "Bridge returned HTTP " .. response.StatusCode)
    return HttpService:JSONDecode(response.Body)
end
local function disconnect()
    connected = false
    generation += 1
    editsEnabled, previewEnabled = false, false
    edits.Text, previews.Text = "Edits: OFF", "Audio previews: OFF"
    connect.Text = "Connect this workspace"
    status.Text = "Disconnected"
    credential = nil
end
edits.MouseButton1Click:Connect(function()
    editsEnabled = not editsEnabled
    edits.Text = "Edits: " .. (if editsEnabled then "ON (undoable)" else "OFF")
end)
previews.MouseButton1Click:Connect(function()
    previewEnabled = not previewEnabled
    previews.Text = "Audio previews: " .. (if previewEnabled then "ON" else "OFF")
end)
toggle.Click:Connect(function() widget.Enabled = not widget.Enabled end)
connect.MouseButton1Click:Connect(function()
    if connected then disconnect(); return end
    local number = tonumber(port.Text)
    if not number or number % 1 ~= 0 or number < 1024 or number > 65535 or #token.Text < 24 then
        status.Text = "Enter a port (1024-65535) and pairing token"
        return
    end
    endpoint = "http://127.0.0.1:" .. number
    credential = token.Text
    local placeId, universeId = game.PlaceId, game.GameId
    local ok, result = pcall(post, "/register", {name = game.Name, place_id = placeId, universe_id = universeId, edits_enabled = editsEnabled})
    if not ok then status.Text = "Connection failed. Check server and localhost permission."; return end
    session = result.session_id
    connected = true
    generation += 1
    local currentGeneration = generation
    token.Text = ""
    connect.Text = "Disconnect"
    status.Text = "Connected: " .. game.Name .. " (" .. placeId .. ")"
    task.spawn(function()
        while connected and generation == currentGeneration do
            if game.PlaceId ~= placeId or game.GameId ~= universeId then disconnect(); break end
            local pollOk, payload = pcall(post, "/poll", {session_id = session, edits_enabled = editsEnabled})
            if not pollOk then disconnect(); status.Text = "Connection lost. Reconnect manually."; break end
            if not connected or generation ~= currentGeneration then break end
            local job = payload.job
            if job then
                local operationOk, value = pcall(function()
                    assert(job.place_id == game.PlaceId and job.universe_id == game.GameId, "Workspace identity changed")
                    return dispatch(job.method, job.arguments)
                end)
                local response = if operationOk then {ok = true, value = value} else {ok = false, error = tostring(value)}
                local sent = pcall(post, "/result", {session_id = session, id = job.id, result = response})
                if not sent then status.Text = "Result delivery failed; inspect before retrying." end
            end
            task.wait(0.5)
        end
    end)
end)
plugin.Unloading:Connect(disconnect)
