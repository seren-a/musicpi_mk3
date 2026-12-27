-- Every parameter at once. Key = area, pad = parameter on or off, touching another
-- knob switches to that macro or LFO, holding a pad opens its range.
local kit, S = require "kit", require "state"
local M = {}
local function areas() return kit.plugin().areas end
local function area() S.area = kit.clamp(S.area, 1, #areas()); return areas()[S.area] end
local function bank() return math.floor((S.area - 1) / 8) end
local function mine(p)
  if S.kind == "auto" then return mod.lane(p) end
  for i, t in ipairs(mod.targets(S.kind, S.slot)) do if t.param == p then return t, i end end
end
function M.keys()
  local k = {}
  for i = 1, 8 do local a = areas()[bank() * 8 + i]; k[i] = a and ((bank() * 8 + i == S.area and "*" or "") .. a.name) or "" end
  return k
end
function M.press(i) S.area = bank() * 8 + i end
function M.arrow(d) local b = kit.clamp(bank() + d, 0, math.floor((#areas() - 1) / 8)); if b ~= bank() then S.area = b * 8 + 1 end; pi.redraw() end
function M.wheel(d) S.area = (S.area - 1 + d) % #areas() + 1; pi.redraw() end
function M.touch(i, down) if down and S.kind ~= "auto" then S.slot, S.target = i, 1 end end
function M.knob(i, d)
  if S.kind == "auto" then return end
  S.slot = i
  if S.kind == "macro" then mod.macro(i, kit.clamp(mod.macro(i) + d)) else local l = mod.lfo(i); l.depth = kit.clamp(l.depth + d); mod.lfo(i, l) end
end
function M.pad(i)
  local p = area().params[i]
  if not p then return end
  if S.kind == "auto" then
    if mine(p) then mod.lane(p, false) elseif mod.lane(p, true) then S.lane = p else pi.toast("Eight lanes are the maximum") end
  elseif mine(p) then mod.release(S.kind, S.slot, p)
  elseif not mod.assign(S.kind, S.slot, p, { amount = (S.kind == "macro" and pi.base(p) > .75) and -.4 or .3 }) then pi.toast("Eight targets are the maximum") end
end
function M.hold(i)
  local p = area().params[i]
  if not p then return end
  if not mine(p) then M.pad(i) end
  if S.kind == "auto" then if mine(p) then S.lane = p; S.go("auto") end; return end
  local _, n = mine(p)
  if n then S.target = n; S.go("target") end
end
function M.pads()
  local r, c = {}, kit.source_colour(S.kind)
  for i = 1, 16 do
    local p = area().params[i]
    r[i] = p and { mine(p) and c or kit.look().colours[1], mine(p) ~= nil } or { 0, false }
  end
  return r
end
local function short(t)
  if t.fixed then return pi.text(t.param, kit.clamp(t.low + t.offset)) .. " to " .. pi.text(t.param, kit.clamp(t.high + t.offset)) end
  if S.kind == "lfo" and not t.unipolar then return "± " .. kit.percent(t.amount) end
  return kit.signed(t.amount)
end
function M.draw(side)
  local L, c = kit.look(), kit.source_colour(S.kind)
  local what = S.kind == "auto" and "automation" or (S.kind == "macro" and "macro " or "LFO ") .. S.slot
  if side == 1 then
    kit.head("Map: targets for " .. what, #kit.plugin().params .. " parameters", c)
    local n = #areas()
    local across = n > 24 and 8 or n > 12 and 6 or n > 6 and 4 or 3
    local down = math.ceil(n / across)
    local w, h = 476 / across, 182 / down
    for i, a in ipairs(areas()) do
      local x, y = 2 + (i - 1) % across * w, 48 + math.floor((i - 1) / across) * h
      local on = i == S.area
      g.rect(x + 2, y + 1, w - 4, h - 3, on and L.line or L.panel, 3)
      if on then g.frame(x + 2, y + 1, w - 4, h - 3, L.colours[1], 3, 2) end
      local tall = h > 34
      g.text(x + 7, y + (tall and 14 or 12), tall and 12 or 11, a.name, on and L.text or L.soft, "left", true, w - 12)
      local q, r = math.min(13, (w - 12) / 8), math.min(16, (h - (tall and 22 or 17)) / 2)
      if r > 3 then for k, p in ipairs(a.params) do
        local m, by = mine(p), kit.movers(p)
        local col = m and c or by[1] and g.mix(L.bg, by[1].colour, .5) or L.high
        g.rect(x + 7 + (k - 1) % 8 * q, y + (tall and 19 or 15) + math.floor((k - 1) / 8) * r, q - 2.5, r - 2, col, 1.5)
      end end
    end
  else
    kit.head(area().name, "Pads: tap to assign, hold for range", c)
    for k, p in ipairs(area().params) do
      local x, y = (k - 1) % 4 * 120, 48 + math.floor((k - 1) / 4) * 45
      local m = mine(p)
      local ink, faint = m and kit.on_source() or L.text, m and kit.on_source() or L.soft
      g.rect(x + 3, y + 1, 114, 42, m and c or L.panel, 4)
      if not m then g.frame(x + 3, y + 1, 114, 42, L.line, 4, 1) end
      g.text(x + 9, y + 17, 13, kit.name(p), ink, "left", true, 102)
      local others = {}
      local own = S.kind == "auto" and "A" or (S.kind == "macro" and "M" or "L") .. S.slot
      for _, b in ipairs(kit.movers(p)) do if b.tag ~= own then others[#others + 1] = b end end
      local n = math.min(2, #others)
      g.text(x + 9, y + 35, 12, m and S.kind ~= "auto" and short(m) or pi.text(p), faint, "left", false, 102 - n * 24)
      for q = 1, n do g.rect(x + 116 - q * 24, y + 24, 21, 14, others[q].colour, 2); g.text(x + 126.5 - q * 24, y + 35, 11, others[q].tag, kit.on_source(), "center", true) end
    end
  end
  g.rect(0, 230, 480, 42, L.panel)
  if S.kind == "auto" then if side == 1 then g.text(10, 255, 14, "Chosen parameters get an automation lane.", L.soft) end; return end
  for k = 1, 4 do
    local i, x = (side - 1) * 4 + k, (k - 1) * 120
    local n, on = #mod.targets(S.kind, i), (side - 1) * 4 + k == S.slot
    if on then g.rect(x + 3, 232, 114, 38, c, 3) end
    local label = S.kind == "macro" and require "page_macro".name(i) or mod.waves()[mod.lfo(i).wave] or ""
    g.text(x + 10, 248, 14, (S.kind == "macro" and "M" or "L") .. i, on and kit.on_source() or c, "left", true)
    g.text(x + 34, 248, 13, label, on and kit.on_source() or L.text, "left", false, 78)
    g.text(x + 10, 264, 12, n == 0 and "empty" or n == 1 and "1 target" or n .. " targets", on and kit.on_source() or L.soft)
  end
end
return M
