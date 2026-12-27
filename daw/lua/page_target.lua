-- What one macro or LFO does to each of its targets.
local kit, S = require "kit", require "state"
local M = {}
local function list() return mod.targets(S.kind, S.slot) end
local function this() local l = list(); S.target = kit.clamp(S.target, 1, math.max(1, #l)); return l[S.target], #l end
local function change(t) mod.assign(S.kind, S.slot, t.param, t) end
function M.keys()
  local t = this()
  if not t then return { S.kind == "macro" and "< Macros" or "< LFO", "+ Targets", "", "", "", "", "", "" } end
  return { S.kind == "macro" and "< Macros" or "< LFO", "+ Targets", "Remove", "Invert", (t.fixed and "*" or "") .. "Fixed", (t.fixed and "" or "*") .. "Relative",
           S.kind == "lfo" and not t.fixed and (t.unipolar and "One way" or "Both ways") or "", "" }
end
function M.press(i)
  local t = this()
  if i == 1 then S.go(S.kind == "macro" and "macro" or "lfo") return elseif i == 2 then S.go("map") return end
  if not t then return end
  if i == 3 then mod.release(S.kind, S.slot, t.param); return end
  if i == 4 then if t.fixed then t.low, t.high = t.high, t.low else t.amount = -t.amount end end
  if i == 5 then t.fixed = true elseif i == 6 then t.fixed = false elseif i == 7 then t.unipolar = not t.unipolar end
  change(t)
end
local fields = { nil, nil, nil, { "offset", -1, 1 }, { "curve", -1, 1 }, { "from", 0, 1 }, { "to", 0, 1 } }
local function field(t, i)
  if i == 2 then return t.fixed and { "low", 0, 1 } or { "amount", -1, 1 } end
  if i == 3 then return t.fixed and { "high", 0, 1 } or nil end
  return fields[i]
end
function M.knob(i, d)
  local t, n = this()
  if not t then return end
  if i == 1 then S.target = kit.clamp(S.target + kit.steps("target", d, 20), 1, n); return end
  if i == 8 then if S.kind == "macro" then mod.macro(S.slot, kit.clamp(mod.macro(S.slot) + d)) else local l = mod.lfo(S.slot); l.depth = kit.clamp(l.depth + d); mod.lfo(S.slot, l) end; return end
  local f = field(t, i)
  if not f then return end
  t[f[1]] = kit.clamp(t[f[1]] + d * (f[3] - f[2]), f[2], f[3])
  if f[1] == "from" then t.from = math.min(t.from, t.to - .02) elseif f[1] == "to" then t.to = math.max(t.to, t.from + .02) end
  change(t)
end
function M.wheel(d) local _, n = this(); if n > 0 then S.target = (S.target - 1 + d) % n + 1; pi.redraw() end end
M.arrow = M.wheel
function M.pad(i) if list()[i] then S.target = i end end
function M.pads()
  local r, l = {}, list()
  for i = 1, 16 do r[i] = l[i] and { kit.source_colour(S.kind), i == S.target } or { 0, false } end
  return r
end
local function strip(t)
  local lfo = S.kind == "lfo"
  local source = function(v) return lfo and kit.signed(2 * v - 1) or kit.percent(v) end
  local _, n = this()
  local v = lfo and mod.lfo(S.slot).depth or mod.macro(S.slot)
  return { { "Target", kit.name(t.param), v = S.target / n },
    t.fixed and { "Min", pi.text(t.param, t.low), v = t.low } or { "Amount", kit.signed(t.amount), v = (t.amount + 1) / 2, centre = true },
    t.fixed and { "Max", pi.text(t.param, t.high), v = t.high } or nil,
    { "Offset", kit.signed(t.offset), v = (t.offset + 1) / 2, centre = true },
    { "Curve", math.abs(t.curve) < .03 and "straight" or (t.curve > 0 and "early " or "late ") .. kit.round(math.abs(t.curve) * 100), v = (t.curve + 1) / 2, centre = true },
    { lfo and "LFO from" or "Macro from", source(t.from), v = t.from }, { lfo and "LFO to" or "Macro to", source(t.to), v = t.to },
    { lfo and "Depth" or "Macro " .. S.slot, kit.percent(v), v = v } }
end
function M.draw(side)
  local L, c, lfo = kit.look(), kit.source_colour(S.kind), S.kind == "lfo"
  local t, n = this()
  kit.head(side == 1 and ((lfo and "LFO " or "Macro ") .. S.slot) or (n == 1 and "1 target" or n .. " targets"),
           side == 1 and t and (kit.area_of(t.param) .. "  >  " .. kit.name(t.param)) or side == 2 and "up to 8" or "", c)
  if not t then if side == 1 then kit.note("No target yet. \"+ Targets\" opens the map.") end return end
  if side == 2 then kit.targets(S.kind, S.slot, S.target)
  else
    local x, y, w, h = 66, 60, 396, 144
    for i = 0, 4 do g.line(x + w * i / 4, y, x + w * i / 4, y + h, L.line); if i % 2 == 0 then g.line(x, y + h * i / 4, x + w, y + h * i / 4, L.line) end end
    if t.from > 0 then g.rect(x, y, w * t.from, h, g.alpha(L.high, .3)) end
    if t.to < 1 then g.rect(x + w * t.to, y, w * (1 - t.to), h, g.alpha(L.high, .3)) end
    local where
    for i, o in ipairs(list()) do
      local rest, pts = o.fixed and 0 or pi.rest(o.param, S.kind, S.slot), {}
      local f = function(u) return kit.clamp(mod.map(o, u, lfo) + rest) end
      for k = 0, 48 do pts[#pts + 1] = x + w * k / 48; pts[#pts + 1] = y + h * (1 - f(k / 48)) end
      if i == S.target then where = { pts, f, rest } else g.path(pts, L.high, 1.5) end
    end
    g.path(where[1], c, 3.5)
    if not t.fixed then for k = 0, 39 do g.rect(x + w * k / 40, y + h * (1 - where[3]), 4, 1, L.text) end end
    local _, out = 0, mod.macro(S.slot)
    if lfo then _, out = mod.lfo_now(S.slot); out = (out + 1) / 2 end
    g.line(x + w * out, y, x + w * out, y + h, L.text); g.circle(x + w * out, y + h * (1 - where[2](out)), 6, L.text)
    g.text(x - 6, y + 9, 12, pi.text(t.param, 1), L.soft, "right", false, 58); g.text(x - 6, y + h, 12, pi.text(t.param, 0), L.soft, "right", false, 58)
    g.text(x, y + h + 17, 12, lfo and "LFO -100 %" or "Macro 0 %", L.soft); g.text(x + w, y + h + 17, 12, lfo and "+100 %" or "100 %", L.soft, "right")
    g.text(x + w / 2, y + h + 17, 13, pi.text(t.param, where[2](out)), c, "center", true)
  end
  kit.strip(side, strip(t), c)
end
return M
