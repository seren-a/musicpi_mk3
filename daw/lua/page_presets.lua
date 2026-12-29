-- PRESETS of the plugin on show: SHIFT + PLUG-IN. Left and right load the one before or
-- after, so that they can be tried out while playing.
-- presets.list() load(name, own, number) save(name) remove(name, own) rename(name, new)
local kit, S, namer = require "kit", require "state", require "namer"
local M = { row = 1, show = "all", list = {}, all = {} }
local ROWS = 7
local max, min = math.max, math.min

local function read()
  M.all, M.now = presets.list()
  M.list = {}
  for _, p in ipairs(M.all) do if M.show == "all" or p.own == (M.show == "own") then M.list[#M.list + 1] = p end end
  M.row = kit.clamp(M.row, 1, max(1, #M.list))
end
local function to(name, own) for i, p in ipairs(M.list) do if p.name == name and (own == nil or p.own == own) then M.row = i; return end end end
function M.enter() namer.close(); M.sure, S.steps = nil, false; read(); if M.now ~= "" then to(M.now) end end
local function chosen() return M.list[M.row] end
local function mine() for _, p in ipairs(M.all) do if p.own and p.name == M.now then return p end end end

function M.keys()
  if namer.on() then return namer.keys() end
  local p = chosen()
  return { (M.show == "own" and "*" or "") .. "Own", (M.show == "factory" and "*" or "") .. "Factory", mine() and "Save" or "", "Save new",
    p and "Load" or "", p and p.own and "Rename" or "", p and p.own and (M.sure and "*Sure?" or "Delete") or "", "Window" }
end
local function load()
  local p = chosen()
  if not p then return end
  if presets.load(p.name, p.own, p.number) then M.now = p.name else pi.toast(p.name .. " cannot be loaded") end
end
-- A new one gets the next free name, which can be changed right away
local function fresh()
  local base = (M.now ~= "" and M.now or "Sound"):gsub("%s+%d+$", "")
  local taken, n = {}, M.now ~= "" and 2 or 1
  for _, p in ipairs(M.all) do taken[p.name] = true end
  while taken[base .. " " .. n] do n = n + 1 end
  return base .. " " .. n
end
local function edit(name)
  namer.open(name, function(new) if not presets.rename(name, new) then return false end; read(); to(new, true); return true end)
end
function M.press(i)
  if namer.on() then return namer.press(i) end
  local p, sure = chosen(), M.sure
  M.sure = nil
  if i == 1 then M.show = M.show == "own" and "all" or "own"; read(); to(M.now)
  elseif i == 2 then M.show = M.show == "factory" and "all" or "factory"; read(); to(M.now)
  elseif i == 3 then pi.toast(presets.save(M.now) and "Saved: " .. M.now or "Could not be saved"); read()
  elseif i == 4 then
    local name = fresh()
    if presets.save(name) then if M.show == "factory" then M.show = "all" end; read(); to(name, true); edit(name) else pi.toast("Could not be saved") end
  elseif i == 5 then load()
  elseif i == 6 then edit(p.name)
  elseif i == 7 then if sure then presets.remove(p.name, true); read() else M.sure = true end
  elseif i == 8 then pi.command("editor") end
end
function M.push() if namer.on() then namer.push() else load() end; pi.redraw() end
function M.arrow(d) if namer.on() then namer.arrow(d) else M.row = kit.clamp(M.row + d, 1, max(1, #M.list)); load() end; pi.redraw() end
function M.wheel(d) M.sure = nil; if namer.on() then namer.wheel(d) else M.row = kit.clamp(M.row + d, 1, max(1, #M.list)) end; pi.redraw() end
function M.knob(i, d)
  if namer.on() then return namer.knob(i, d) end
  local n = kit.steps("preset list", d, max(24, #M.list / 3)); if n ~= 0 then M.sure = nil; M.row = kit.clamp(M.row + n, 1, max(1, #M.list)) end
end
function M.tick()
  local P = kit.plugin()
  if P and P.name ~= M.of then M.of = P.name; M.row = 1; namer.close(); read(); if M.now ~= "" then to(M.now) end end
  if not namer.on() and pi.time() - (M.read_at or 0) > 2 then M.read_at = pi.time(); local p = chosen(); read(); if p then for i, q in ipairs(M.list) do if q.name == p.name and q.own == p.own and q.number == p.number then M.row = i; break end end end end
end

function M.draw(side)
  local L, P, one = kit.look(), kit.plugin(), pi.one()
  g.rect(0, 24, 480, 22, L.colours[1])
  if side == 1 or one then
    kit.icon(8, 26, 18, L.icon, L.on, L.colours[1])
    g.text(34, 40, 15, (L.title ~= "" and L.title or P.name) .. ": Presets", L.on, "left", true, 260)
    g.text(470, 40, 13, #M.list .. (M.show == "own" and " own" or M.show == "factory" and " from the plugin" or ""), L.on, "right", true)
  end
  if side == 1 and not one or namer.on() then
    if namer.on() and (side == 1 or one) then return namer.draw() end
    if side == 1 then
      g.text(240, 100, 14, "Loaded", L.soft, "center")
      g.text(240, 136, 28, M.now ~= "" and M.now or "None yet", L.text, "center", true, 450)
      g.text(240, 184, 14, "◀ ▶ load the one before or after. Play the pads meanwhile.", L.soft, "center")
      g.text(240, 204, 13, "Your own keep the sound and its macros, not the LFOs.", L.high, "center")
      return
    end
  end
  if side == 2 and not one then g.rect(0, 24, 480, 22, L.colours[1]); local p = chosen(); g.text(10, 40, 13, p and (p.own and "Your own" or "From the plugin") or "", L.on, "left", true) end
  local first = kit.clamp(M.row - 3, 1, max(1, #M.list - ROWS + 1))
  for r = 0, ROWS - 1 do
    local p = M.list[first + r]
    if p then
      local y = 50 + r * 31
      if first + r == M.row then g.rect(0, y, 472, 30, L.high) end
      if p.name == M.now then g.circle(18, y + 15, 5, L.colours[1]) end
      g.text(34, y + 20, 15, p.name, L.text, "left", p.name == M.now, 340)
      g.text(462, y + 20, 12, p.own and "Own" or p.number + 1, L.soft, "right")
    end
  end
  if #M.list > ROWS then local h = 217 * ROWS / #M.list; g.rect(475, 50, 3, 217, L.line, 1); g.rect(475, 50 + (217 - h) * (first - 1) / (#M.list - ROWS), 3, max(8, h), L.colours[1], 1) end
  if #M.list == 0 then g.text(240, 140, 16, "No presets yet. Save new keeps this sound.", L.soft, "center") end
end
return M
