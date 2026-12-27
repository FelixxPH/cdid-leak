local ReplicatedStorage = game:GetService("ReplicatedStorage")
local HttpService = game:GetService("HttpService")

local FOLDER_CAR_DATA = ReplicatedStorage:WaitForChild("CarData")
local NAMA_FILE = "car_data.json"

local function konversi_nilai(objek)
    if objek:IsA("ValueBase") then
        local val = objek.Value
        local tipe = typeof(val)
        if tipe == "Vector3" then
            return { x = val.X, y = val.Y, z = val.Z }
        elseif tipe == "Color3" then
            return { r = val.R, g = val.G, b = val.B }
        elseif tipe == "CFrame" then
            return { val:GetComponents() }
        elseif tipe == "Instance" then
            return val:GetFullName()
        elseif tipe == "EnumItem" or tipe == "BrickColor" then
            return tostring(val)
        end
        return val
    elseif objek:IsA("ModuleScript") then
        local ok, data = pcall(require, objek)
        if ok then
            return data
        end
    end
    return nil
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

local ok_json, json_string = pcall(HttpService.JSONEncode, HttpService, hasil)
if not ok_json then
    warn("gagal encode json:", json_string)
    return
end

if type(writefile) == "function" then
    writefile(NAMA_FILE, json_string)
    print(("berhasil simpan %d data mobil ke %s"):format(total, NAMA_FILE))
elseif type(setclipboard) == "function" then
    setclipboard(json_string)
    warn("writefile tidak tersedia, json disalin ke clipboard")
else
    warn("writefile dan setclipboard tidak tersedia")
end