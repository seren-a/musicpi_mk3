-- What "Simple" shows: one pad per control, up to eight knobs.
local kit, S = require "kit", require "state"
local lfo = require "page_lfo"
local M = {}
local function knobs(set) local n = 0; for k in pairs(set) do if k:sub(1, 2) ~= "k_" and k ~= "-" then n = n + 1 end end; return n end
function M.keys() return { "< LFO", "Standard", "Clear", "", "", "", "", "" } end
function M.press(i)
  if i == 1 then S.go "lfo" elseif i == 2 then pi.setting("lfoSimple", lfo.standard) elseif i == 3 then lfo.show {} end
end
function M.pad(i)
  local set, k = lfo.shown(), lfo.fields[i][1]
  if set[k] then set[k] = nil
  elseif k:sub(1, 2) ~= "k_" and knobs(set) >= 8 then pi.toast("All eight knobs are taken") return
  else set[k] = true end
  lfo.show(set)
end
function M.pads()
  local r, set = {}, lfo.shown()
  for i, f in ipairs(lfo.fields) do r[i] = { set[f[1]] and kit.source_colour("lfo") or kit.look().line, set[f[1]] == true } end
  return r
end
function M.draw(side)
  local L, c, set = kit.look(), kit.source_colour("lfo"), lfo.shown()
  if side == 1 then
    kit.head("What Simple shows", knobs(set) .. " of 8 knobs", c)
    local list, keys = {}, {}
    for _, f in ipairs(lfo.fields) do if set[f[1]] then if f[1]:sub(1, 2) == "k_" then keys[#keys + 1] = f[2]:sub(5) else list[#list + 1] = f[2] end end end
    for i = 1, 8 do
      local x, y = (i - 1) % 4 * 120 + 60, 63 + math.floor((i - 1) / 4) * 90
      g.text(x, y + 2, 13, "Knob " .. i, L.soft, "center")
      g.circle(x, y + 30, 20, list[i] and L.high or L.panel); g.circle(x, y + 30, 20, list[i] and c or L.line, 2.5)
      if list[i] then g.line(x, y + 24, x, y + 13, L.text, 3) end
      g.text(x, y + 67, 14, list[i] or "free", list[i] and L.text or L.soft, "center", true, 114)
    end
    g.text(10, 257, 13, "Extra keys:", L.soft); g.text(90, 257, 13, #keys > 0 and table.concat(keys, ", ") or "none", L.text, "left", true)
  else
    kit.head("Pads: on and off", "for all LFOs", c)
    for i, f in ipairs(lfo.fields) do
      local x, y, on = (i - 1) % 4 * 120, 50 + math.floor((i - 1) / 4) * 54, set[f[1]]
      local ink = on and kit.on_source() or L.soft
      g.rect(x + 3, y + 1, 114, 50, on and c or L.panel, 4)
      if not on then g.frame(x + 3, y + 1, 114, 50, L.line, 4, 1) end
      local a, b = f[2]:match("^(%S+) (.+)$")
      if a then g.text(x + 60, y + 22, 14, a, ink, "center", true); g.text(x + 60, y + 39, 14, b, ink, "center", true)
      else g.text(x + 60, y + 31, 14, f[2], ink, "center", true) end
    end
  end
end
return M
