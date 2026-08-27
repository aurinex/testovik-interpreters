-- interpreters/lua/runner.lua
local socket = require("socket")
local cjson = require("cjson")

local PORT = os.getenv("PORT") or 9003
local MAX_CODE_LENGTH = 10000

function execute_code(code)
    if #code > MAX_CODE_LENGTH then
        return {
            output = "",
            success = false,
            error = "Код слишком длинный (макс. " .. MAX_CODE_LENGTH .. " символов)"
        }
    end
    
    local output_lines = {}
    local original_print = print
    
    print = function(...)
        local args = {...}
        local line = {}
        for i, v in ipairs(args) do
            table.insert(line, tostring(v))
        end
        table.insert(output_lines, table.concat(line, "\t"))
    end
    
    local success, err = pcall(function()
        local fn, compile_err = loadstring(code)
        if fn then
            fn()
        else
            error(compile_err or "Ошибка компиляции")
        end
    end)
    
    print = original_print
    
    local output = table.concat(output_lines, "\n")
    if output == "" then
        output = "(пустой вывод)"
    end
    
    return {
        output = output,
        success = success,
        error = err and tostring(err) or nil
    }
end

function send_response(client, status, body)
    local response = "HTTP/1.1 " .. status .. "\r\n"
    response = response .. "Content-Type: application/json\r\n"
    response = response .. "Access-Control-Allow-Origin: *\r\n"
    response = response .. "Content-Length: " .. #body .. "\r\n"
    response = response .. "\r\n"
    response = response .. body
    client:send(response)
    client:close()
end

local server = socket.tcp()
server:bind("0.0.0.0", PORT)
server:listen(5)

print("Lua interpreter running on port " .. PORT)

while true do
    local client = server:accept()
    if client then
        client:settimeout(5)
        
        local request, err = client:receive("*l")
        if request then
            local headers = {}
            local content_length = 0
            
            while true do
                local line, err = client:receive("*l")
                if not line or line == "" then
                    break
                end
                
                local key, value = string.match(line, "^(.-):%s*(.+)$")
                if key and value then
                    key = key:lower()
                    headers[key] = value
                    if key == "content-length" then
                        content_length = tonumber(value) or 0
                    end
                end
            end
            
            local body = ""
            if content_length > 0 then
                body, err = client:receive(content_length)
            end
            
            -- Парсим JSON
            local code = ""
            local language = "lua"
            
            if body and body ~= "" then
                local ok, data = pcall(cjson.decode, body)
                if ok then
                    code = data.code or ""
                    language = data.language or "lua"
                end
            end
            
            local result
            if language == "lua" then
                result = execute_code(code)
            else
                result = {
                    output = "",
                    success = false,
                    error = "Язык '" .. language .. "' не поддерживается"
                }
            end
            
            local json_response = cjson.encode(result)
            send_response(client, "200 OK", json_response)
        else
            client:close()
        end
    end
end