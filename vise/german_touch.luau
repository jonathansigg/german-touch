-- German Touch: menu switch for the German dub (F4 / Insert menu, page "German Touch")
-- Stores the setting in scripts/.data/german_touch.json; mods/german-touch.dll polls that file.
-- Keys: enabled (boolean), dialect ("hochdeutsch" or "mundart": the -gsw patch and text files are used where they exist).

local MenuBridge = require("menu_bridge")

local enabled = vise.storage.get("enabled")
if type(enabled) ~= "boolean" then
    enabled = true
    vise.storage.set("enabled", true)
end

local dialect = vise.storage.get("dialect")
if dialect ~= "hochdeutsch" and dialect ~= "mundart" then
    dialect = "hochdeutsch"
    vise.storage.set("dialect", dialect)
end

local function dialect_label()
    return if dialect == "mundart" then "Dialect: Mundart (Swiss German)" else "Dialect: Hochdeutsch"
end

local bridge = MenuBridge.new()
local page = bridge:add_menu("german_touch", "German Touch", "German dub and subtitles")
page:add_toggle(
    "enabled",
    "German dub active",
    "Off: the game plays its original voices and texts. Scenes already loaded change at the next load.",
    enabled,
    function(on)
        vise.storage.set("enabled", on)
    end
)
page:add_action(
    "dialect",
    dialect_label(),
    "Click to switch between Hochdeutsch and Mundart (Swiss German, only where a scene has it). Scenes already loaded change at the next load.",
    function()
        dialect = if dialect == "mundart" then "hochdeutsch" else "mundart"
        vise.storage.set("dialect", dialect)
        page:set_label("dialect", dialect_label())
    end
)
bridge:sync(true)

vise.on_tick(function(_dt)
    bridge:poll()
    bridge:sync()
end)
