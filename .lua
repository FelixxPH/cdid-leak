local ReplicatedStorage = game:GetService("ReplicatedStorage")
local HttpService = game:GetService("HttpService")

local FOLDER_CAR_DATA = ReplicatedStorage:WaitForChild("CarData")
local NAMA_FILE = "car_data.json"
local NAMA_GAME_FILE = "game_data.json"

local function sanitasi_nilai(val, visited)
    local tipe = typeof(val)
    if tipe == "nil" or tipe == "boolean" or tipe == "string" then
        return val
    elseif tipe == "number" then
        if val ~= val or val == math.huge or val == -math.huge then
            return nil
        end
        return val
    elseif tipe == "Vector3" then
        return { x = val.X, y = val.Y, z = val.Z }
    elseif tipe == "Color3" then
        return { r = val.R, g = val.G, b = val.B }
    elseif tipe == "CFrame" then
        return { val:GetComponents() }
    elseif tipe == "Instance" then
        return val:GetFullName()
    elseif tipe == "EnumItem" or tipe == "BrickColor" then
        return tostring(val)
    elseif tipe == "table" then
        visited = visited or {}
        if visited[val] then
            return nil
        end
        visited[val] = true
        local out = {}
        for k, v in pairs(val) do
            local tk = type(k)
            if tk == "string" or tk == "number" then
                local sv = sanitasi_nilai(v, visited)
                if sv ~= nil then
                    out[k] = sv
                end
            end
        end
        visited[val] = nil
        return out
    end
    return nil
end

local function konversi_nilai(objek)
    if objek:IsA("ValueBase") then
        return sanitasi_nilai(objek.Value)
    elseif objek:IsA("ModuleScript") then
        local ok, data = pcall(require, objek)
        if ok then
            return sanitasi_nilai(data)
        end
    end
    return nil
end

local function nilai_sama(a, b)
    local ta, tb = type(a), type(b)
    if ta ~= tb then
        return false
    end
    if ta == "number" then
        return math.abs(a - b) <= 1e-4
    elseif ta ~= "table" then
        return a == b
    end
    for k, va in pairs(a) do
        if not nilai_sama(va, b[k]) then
            return false
        end
    end
    for k in pairs(b) do
        if a[k] == nil then
            return false
        end
    end
    return true
end

local function bandingkan_lama(baru)
    if type(isfile) ~= "function" or type(readfile) ~= "function" then
        return nil
    end
    local ok_ada, ada = pcall(isfile, NAMA_FILE)
    if not ok_ada or not ada then
        return nil
    end
    local ok_baca, teks = pcall(readfile, NAMA_FILE)
    if not ok_baca or type(teks) ~= "string" or teks == "" then
        return nil
    end
    local ok_dec, lama = pcall(HttpService.JSONDecode, HttpService, teks)
    if not ok_dec or type(lama) ~= "table" then
        return nil
    end

    local jml_baru, jml_diubah, jml_dihapus = 0, 0, 0
    for key, val in pairs(baru) do
        if lama[key] == nil then
            jml_baru += 1
        elseif not nilai_sama(lama[key], val) then
            jml_diubah += 1
        end
    end
    for key in pairs(lama) do
        if baru[key] == nil then
            jml_dihapus += 1
        end
    end
    return jml_baru, jml_diubah, jml_dihapus
end

local function ekstrak_rekursif(parent)
    local data = {}
    local ada_isi = false

    for _, child in ipairs(parent:GetChildren()) do
        if #child:GetChildren() > 0 then
            local hasil_sub = ekstrak_rekursif(child)
            local nilai = konversi_nilai(child)
            if nilai ~= nil and type(nilai) ~= "table" then
                hasil_sub._Value = nilai
            end
            data[child.Name] = hasil_sub
            ada_isi = true
        else
            local nilai = konversi_nilai(child)
            if nilai ~= nil then
                data[child.Name] = nilai
                ada_isi = true
            end
        end
    end

    if not ada_isi then
        return konversi_nilai(parent)
    end
    return data
end

local hasil = {}
local total = 0

for _, mobil in ipairs(FOLDER_CAR_DATA:GetChildren()) do
    local data_mobil = ekstrak_rekursif(mobil)
    if data_mobil ~= nil then
        hasil[mobil.Name] = data_mobil
        total += 1
    end
end

local jml_baru, jml_diubah, jml_dihapus = bandingkan_lama(hasil)

local ok_json, json_string = pcall(HttpService.JSONEncode, HttpService, hasil)
if not ok_json then
    warn("gagal encode car_data json:", json_string)
    return
end

local ringkasan = ("%d data mobil"):format(total)
if jml_baru ~= nil then
    ringkasan = ("%s (+%d baru, ~%d diubah, -%d dihapus)"):format(ringkasan, jml_baru, jml_diubah, jml_dihapus)
end

if type(writefile) == "function" then
    writefile(NAMA_FILE, json_string)
    print(("berhasil simpan %s ke %s"):format(ringkasan, NAMA_FILE))
elseif type(setclipboard) == "function" then
    setclipboard(json_string)
    warn(("writefile tidak tersedia, json disalin ke clipboard: %s"):format(ringkasan))
else
    warn("writefile dan setclipboard tidak tersedia")
end

local function safe_require(inst)
    if not inst or not inst:IsA("ModuleScript") then
        return nil
    end
    local ok, mod = pcall(require, inst)
    if ok then
        return mod
    end
    return nil
end

local function ekstrak_game_data()
    local shared = ReplicatedStorage:FindFirstChild("Shared")
    local game_data = {
        placeId = game.PlaceId,
        gameId = game.GameId,
        placeVersion = game.PlaceVersion,
        dumpedAt = os.time(),
    }

    if shared then
        local gacha_mod = shared:FindFirstChild("Gacha")
        local gacha_raw = safe_require(gacha_mod)
        if gacha_mod then
            local gacha_meta = {}
            if type(gacha_raw) == "table" then
                for k, v in pairs(gacha_raw) do
                    local tv = type(v)
                    if tv == "number" or tv == "string" then
                        gacha_meta[k] = sanitasi_nilai(v)
                    end
                end
            end
            local boxes = {}
            for _, child in ipairs(gacha_mod:GetChildren()) do
                if child:IsA("ModuleScript") then
                    local box_data = safe_require(child)
                    if type(box_data) == "table" then
                        boxes[child.Name] = sanitasi_nilai(box_data)
                    end
                end
            end
            game_data.gacha = {
                meta = gacha_meta,
                boxes = boxes,
            }
        end

        local function req_child(name)
            local v = safe_require(shared:FindFirstChild(name))
            return type(v) == "table" and sanitasi_nilai(v) or nil
        end

        game_data.tuning = {
            ecuRemap = req_child("ECURemap"),
            engineInternals = req_child("EngineInternals"),
            turboCharger = req_child("TurboCharger"),
            superCharger = req_child("SuperCharger"),
            twinCharger = req_child("TwinCharger"),
            blacklistMod = req_child("BlacklistModification"),
        }

        game_data.categories = {
            limited = req_child("LimitedCar"),
            exclusive = req_child("ExclusiveCar"),
            luxury = req_child("LuxuryCar"),
            rareImport = req_child("RareImportCar"),
            retro = req_child("RetroCar"),
            emergency = req_child("EmergencyCar"),
            newCar = req_child("NewCar"),
        }

        local fuel_mod = shared:FindFirstChild("Fuel")
        local fuel_raw = safe_require(fuel_mod)
        if fuel_mod then
            local fuel_prices = {}
            if type(fuel_raw) == "table" then
                for k, v in pairs(fuel_raw) do
                    if type(v) == "number" then
                        fuel_prices[k] = sanitasi_nilai(v)
                    end
                end
            end
            local fuel_cars = {}
            for _, child in ipairs(fuel_mod:GetChildren()) do
                if child:IsA("ModuleScript") then
                    local fc = safe_require(child)
                    if type(fc) == "table" then
                        fuel_cars[child.Name] = sanitasi_nilai(fc)
                    end
                end
            end
            game_data.fuel = {
                prices = fuel_prices,
                cars = fuel_cars,
            }
        end

        game_data.odometer = req_child("Odometer")

        local veh_raw = safe_require(shared:FindFirstChild("Vehicle"))
        if type(veh_raw) == "table" then
            local veh_prices = {}
            for k, v in pairs(veh_raw) do
                if type(v) == "number" then
                    veh_prices[k] = sanitasi_nilai(v)
                end
            end
            game_data.vehiclePrices = veh_prices
        end

        local prod_mod = shared:FindFirstChild("Product")
        if prod_mod then
            local prod_data = safe_require(prod_mod:FindFirstChild("Data"))
            if type(prod_data) == "table" then
                game_data.products = {
                    gamepass = sanitasi_nilai(prod_data.Gamepass),
                    currency = sanitasi_nilai(prod_data.Currency),
                    box = sanitasi_nilai(prod_data.Box),
                }
            end
        end

        local job_raw = safe_require(shared:FindFirstChild("Job"))
        if type(job_raw) == "table" then
            game_data.jobs = {
                multiplier = sanitasi_nilai(job_raw.Multiplier),
                gamepassBonus = sanitasi_nilai(job_raw.Gamepass1),
                list = sanitasi_nilai(job_raw.UIListTemplate),
            }
        end

        game_data.minigame = req_child("MinigameConfig")

        local data_folder = shared:FindFirstChild("Data")
        if data_folder then
            local ll = safe_require(data_folder:FindFirstChild("LimitedList"))
            if type(ll) == "table" then
                game_data.limitedList = sanitasi_nilai(ll)
            end
        end

        local rv = shared:FindFirstChild("RefactoredVehicle")
        if rv then
            local function req_rv(name)
                local v = safe_require(rv:FindFirstChild(name))
                return type(v) == "table" and sanitasi_nilai(v) or nil
            end
            game_data.refactoredVehicle = {
                bodykits = {
                    frontBumper = req_rv("FrontBumper"),
                    rearBumper = req_rv("RearBumper"),
                    roof = req_rv("Roof"),
                    sideSkirt = req_rv("SideSkirt"),
                    additional = req_rv("Additional1"),
                },
                plates = {
                    red = req_rv("Red"),
                    dinas = req_rv("Dinas"),
                    yellow = req_rv("Yellow"),
                },
                classes = {
                    bus = req_rv("BusList"),
                    bigVehicle = req_rv("BigVehicleList"),
                },
                horns = {
                    hornPack = req_rv("HornPackList"),
                    busHorn = req_rv("BusHorn"),
                },
            }
        end
    end

    local car_pack_inst = ReplicatedStorage:FindFirstChild("CarPack")
    if car_pack_inst then
        local attrs = car_pack_inst:GetAttributes()
        if type(attrs) == "table" and next(attrs) ~= nil then
            game_data.carPack = sanitasi_nilai(attrs)
        end
    end

    local rims_folder = ReplicatedStorage:FindFirstChild("RimsData")
    if rims_folder then
        local rims_list = {}
        for _, child in ipairs(rims_folder:GetChildren()) do
            local tex = nil
            if child:IsA("Decal") or child:IsA("Texture") then
                tex = child.Texture
            end
            table.insert(rims_list, {
                name = child.Name,
                texture = tex,
            })
        end
        game_data.rims = rims_list
    end

    local function sorted_child_names(parent)
        local names = {}
        if parent then
            for _, child in ipairs(parent:GetChildren()) do
                table.insert(names, child.Name)
            end
            table.sort(names)
        end
        return names
    end

    local event_patterns = {
        "event", "newyear", "christmas", "ramadhan", "halloween",
        "show", "billboard", "holiday", "festival",
    }
    local events_map = {}
    for _, child in ipairs(ReplicatedStorage:GetChildren()) do
        local lname = child.Name:lower()
        local matched = (child.Name == "MinigameMap")
        if not matched then
            for _, pat in ipairs(event_patterns) do
                if lname:find(pat, 1, true) then
                    matched = true
                    break
                end
            end
        end
        if matched and #child:GetChildren() > 0 then
            events_map[child.Name] = sorted_child_names(child)
        end
    end

    local rp_tools_folder = ReplicatedStorage:FindFirstChild("RPTools")
    local rp_tools_sub = rp_tools_folder and rp_tools_folder:FindFirstChild("Tools") or nil
    local asset_folder = ReplicatedStorage:FindFirstChild("Asset")
    local sound_folder = ReplicatedStorage:FindFirstChild("Sound")
    local sounds_map = {}
    local function add_sound_entry(label, raw_id)
        if type(raw_id) == "string" and raw_id ~= "" then
            sounds_map[label] = raw_id
        end
    end
    if sound_folder then
        for _, child in ipairs(sound_folder:GetChildren()) do
            if child:IsA("Sound") then
                sounds_map[child.Name] = child.SoundId
            end
        end
        for _, desc in ipairs(sound_folder:GetDescendants()) do
            if desc:IsA("Sound") and desc.SoundId ~= "" then
                add_sound_entry(desc.Name, desc.SoundId)
            end
        end
    end
    for _, svc in ipairs({ game:GetService("SoundService"), ReplicatedStorage }) do
        for _, desc in ipairs(svc:GetDescendants()) do
            if desc:IsA("Sound") and type(desc.SoundId) == "string" and desc.SoundId:match("%d%d%d%d%d") then
                local label = desc.Name
                if sounds_map[label] ~= nil and sounds_map[label] ~= "" and sounds_map[label] ~= desc.SoundId then
                    label = desc:GetFullName()
                end
                add_sound_entry(label, desc.SoundId)
            end
        end
    end
    local xmas = ReplicatedStorage:FindFirstChild("CDID_ChristmasEvent")
    if xmas then
        local sfx_mod = safe_require(xmas:FindFirstChild("Sfx"))
        if type(sfx_mod) == "table" then
            for k, v in pairs(sfx_mod) do
                if type(v) == "string" and v:match("%d%d%d%d%d") then
                    add_sound_entry("Xmas_" .. tostring(k), v)
                end
            end
        end
    end

    game_data.eventAssets = {
        events = events_map,
        rpTools = sorted_child_names(rp_tools_sub),
        emotes = shared and (function()
            local v = safe_require(shared:FindFirstChild("EmoteList"))
            return type(v) == "table" and sanitasi_nilai(v) or nil
        end)() or nil,
        npcVehicles = sorted_child_names(asset_folder and asset_folder:FindFirstChild("NPCVehicle") or nil),
        planes = sorted_child_names(asset_folder and asset_folder:FindFirstChild("Plane") or nil),
        sounds = sounds_map,
    }

    local function dump_stock(folder_name)
        local folder = ReplicatedStorage:FindFirstChild(folder_name)
        local out = {}
        if folder then
            for _, child in ipairs(folder:GetChildren()) do
                if child:IsA("ValueBase") then
                    out[child.Name] = sanitasi_nilai(child.Value)
                end
            end
        end
        return out
    end

    game_data.limitedStock = {
        new = dump_stock("NEW_LIMITED_STOCK"),
        archive = dump_stock("LimitedStock"),
    }

    return game_data
end

local ok_gd, game_data = pcall(ekstrak_game_data)
if not ok_gd then
    warn("gagal ekstrak game_data:", game_data)
    return
end

local ok_gd_json, gd_json_string = pcall(HttpService.JSONEncode, HttpService, game_data)
if not ok_gd_json then
    warn("gagal encode game_data json:", gd_json_string)
    return
end

if type(writefile) == "function" then
    writefile(NAMA_GAME_FILE, gd_json_string)
    local box_count = 0
    if game_data.gacha and type(game_data.gacha.boxes) == "table" then
        for _ in pairs(game_data.gacha.boxes) do
            box_count += 1
        end
    end
    print(("berhasil simpan %s (%d box, %.1f KB)"):format(NAMA_GAME_FILE, box_count, #gd_json_string / 1024))
else
    warn("writefile tidak tersedia untuk " .. NAMA_GAME_FILE)
end
