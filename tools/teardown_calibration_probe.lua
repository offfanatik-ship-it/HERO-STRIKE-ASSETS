-- HERO STRIKE Stage A.3 calibration probe.
-- Run only inside the exact Teardown build used to author the source maps.
-- Required tagged Locations: HS_CAL_ORIGIN, HS_CAL_X_AXIS_3M,
-- HS_CAL_Y_AXIS_5M, HS_CAL_Z_AXIS_7M.
-- Required tagged Shapes: HS_CAL_ROOT, HS_CAL_NESTED_GROUP,
-- HS_CAL_NESTED_SHAPE, HS_CAL_VOXEL_SCALE_PROBE.
-- This script reads state only; it does not modify the scene.

local function number(n)
    if n == nil then return "null" end
    return string.format("%.9g", n)
end

local function vector3(v)
    return "[" .. number(v[1]) .. "," .. number(v[2]) .. "," .. number(v[3]) .. "]"
end

local function quaternion4(q)
    return "[" .. number(q[1]) .. "," .. number(q[2]) .. "," .. number(q[3]) .. "," .. number(q[4]) .. "]"
end

local function transform_json(t)
    return "{\"position_m\":" .. vector3(t.pos) ..
        ",\"rotation_quaternion_xyzw\":" .. quaternion4(t.rot) .. "}"
end

local function require_location(tag)
    local handle = FindLocation(tag, true)
    if handle == 0 then error("Missing calibration Location tag: " .. tag) end
    return GetLocationTransform(handle)
end

local function require_shape(tag)
    local handle = FindShape(tag, true)
    if handle == 0 then error("Missing calibration Shape tag: " .. tag) end
    return handle
end

local function shape_json(tag, with_voxel_data)
    local handle = require_shape(tag)
    local local_t = GetShapeLocalTransform(handle)
    local world_t = GetShapeWorldTransform(handle)
    local body_t = GetBodyTransform(GetShapeBody(handle))
    local result = "{\"local_transform\":" .. transform_json(local_t) ..
        ",\"world_transform\":" .. transform_json(world_t) ..
        ",\"body_transform_world\":" .. transform_json(body_t)
    if with_voxel_data then
        local sx, sy, sz, voxel_scale = GetShapeSize(handle)
        local bmin, bmax = GetShapeBounds(handle)
        result = result ..
            ",\"size_voxels\":[" .. number(sx) .. "," .. number(sy) .. "," .. number(sz) .. "]" ..
            ",\"voxel_scale_m\":" .. number(voxel_scale) ..
            ",\"bounds_min_world_m\":" .. vector3(bmin) ..
            ",\"bounds_max_world_m\":" .. vector3(bmax)
    end
    return result .. "}"
end

function client.init()
    local ok, payload = pcall(function()
        local markers = {
            origin = require_location("HS_CAL_ORIGIN"),
            x_axis_3m = require_location("HS_CAL_X_AXIS_3M"),
            y_axis_5m = require_location("HS_CAL_Y_AXIS_5M"),
            z_axis_7m = require_location("HS_CAL_Z_AXIS_7M")
        }
        local shapes = {
            root = shape_json("HS_CAL_ROOT", false),
            nested_group = shape_json("HS_CAL_NESTED_GROUP", false),
            nested_shape = shape_json("HS_CAL_NESTED_SHAPE", false),
            voxel_scale_probe = shape_json("HS_CAL_VOXEL_SCALE_PROBE", true)
        }
        local marker_json = "{"
        local marker_names = {"origin", "x_axis_3m", "y_axis_5m", "z_axis_7m"}
        for i, name in ipairs(marker_names) do
            if i > 1 then marker_json = marker_json .. "," end
            marker_json = marker_json .. "\"" .. name .. "\":{\"world_position_m\":" ..
                vector3(markers[name].pos) .. "}"
        end
        marker_json = marker_json .. "}"
        local shape_json_all = "{"
        local shape_names = {"root", "nested_group", "nested_shape", "voxel_scale_probe"}
        for i, name in ipairs(shape_names) do
            if i > 1 then shape_json_all = shape_json_all .. "," end
            shape_json_all = shape_json_all .. "\"" .. name .. "\":" .. shapes[name]
        end
        shape_json_all = shape_json_all .. "}"
        return "{\"markers\":" .. marker_json .. ",\"shapes\":" .. shape_json_all .. "}"
    end)
    if not ok then
        DebugPrint("HS_CAL_ERROR: " .. tostring(payload))
        return
    end
    DebugPrint("HS_CAL_CAPTURE_BEGIN")
    DebugPrint(payload, true)
    DebugPrint("HS_CAL_CAPTURE_END")
end
