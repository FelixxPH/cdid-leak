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
        -- Hindari NaN / Infinity yang bikin JSONEncode gagal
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

-- === 1. DUMP CAR_DATA.JSON ===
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

-- === 2. DUMP GAME_DATA.JSON ===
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
        dumpedAt = os.time(),
    }

    if shared then
        -- Gacha / Boxes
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

        -- Tuning compatibility & blacklist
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

        -- Category / Gamepass car lists
        game_data.categories = {
            limited = req_child("LimitedCar"),
            exclusive = req_child("ExclusiveCar"),
            luxury = req_child("LuxuryCar"),
            rareImport = req_child("RareImportCar"),
            retro = req_child("RetroCar"),
            emergency = req_child("EmergencyCar"),
            newCar = req_child("NewCar"),
        }

        -- Fuel prices & compatibility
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

        -- Odometer per dealer
        game_data.odometer = req_child("Odometer")

        -- Vehicle modification & sell prices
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

        -- Jobs
        local job_raw = safe_require(shared:FindFirstChild("Job"))
        if type(job_raw) == "table" then
            game_data.jobs = {
                multiplier = sanitasi_nilai(job_raw.Multiplier),
                gamepassBonus = sanitasi_nilai(job_raw.Gamepass1),
                list = sanitasi_nilai(job_raw.UIListTemplate),
            }
        end

        -- Minigame config & rewards
        game_data.minigame = req_child("MinigameConfig")

        -- Products (Gamepass, Currency, Box)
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

        -- Emotes
        game_data.emotes = req_child("EmoteList")
    end

    -- Active CarPack
    local car_pack = ReplicatedStorage:FindFirstChild("CarPack")
    if car_pack then
        game_data.carPack = sanitasi_nilai(car_pack:GetAttributes())
    end

    -- Limited Stock (new + archive)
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
