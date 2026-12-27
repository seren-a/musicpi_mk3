-- One LFO. "Simple" shows what is ticked under Options, "Advanced" everything.
local kit, S = require "kit", require "state"
local M = {}
M.fields = { -- order is also the order of the pads under Options
  { "wave", "Wave" }, { "shape", "Shape" }, { "steps", "Steps" }, { "rate", "Rate" },
  { "depth", "Depth" }, { "offset", "Offset" }, { "phase", "Phase" }, { "jitter", "Jitter" },
  { "smooth", "Smooth" }, { "t1", "Amount target 1" }, { "t2", "Amount target 2" }, { "t3", "Amount target 3" },
  { "t4", "Amount target 4" }, { "k_sync", "Key Sync or Hz" }, { "k_hold", "Key Hold" }, { "k_retrigger", "Key Retrigger" } }
M.standard = "wave rate depth offset t1 t2 t3 t4"
local advanced = { "shape", "steps", "rate", "depth", "offset", "phase", "jitter", "smooth" }
local fast = { 3, 5, 8, 9, 10, 11, 14, 17 } -- lower pads: 1 bar, 1/2, 1/4, 1/4 D, 1/8 T, 1/8, 1/16, 1/32

function M.shown() local r = {}; for w in (pi.setting("lfoSimple") or M.standard):gmatch("%S+") do r[w] = true end; return r end
function M.show(set)
  local l = {}
  for _, f in ipairs(M.fields) do if set[f[1]] then l[#l + 1] = f[1] end end
  pi.setting("lfoSimple", #l > 0 and table.concat(l, " ") or "-")
end
local function knobs()
  if S.advanced then return advanced end
  local r, set = {}, M.shown()
  for _, f in ipairs(M.fields) do if set[f[1]] and f[1]:sub(1, 2) ~= "k_" then r[#r + 1] = f[1] end end
  return r
end
local function hertz(l) return string.format(l.hz < 1 and "%.2f Hz" or "%.1f Hz", l.hz) end
local function wave_name(l) return mod.waves()[l.wave] or "Sine" end
local chance = { Random = true, Bin = true, Stray = true, Glider = true }
local no_steps = { Random = true, Bin = true, Square = true }

function M.keys()
  local l, on = mod.lfo(S.slot), M.shown()
  local function z(k) return S.advanced or on[k] end
  return { (S.advanced and "" or "*") .. "Simple", (S.advanced and "*" or "") .. "Advanced", #mod.targets("lfo", S.slot) > 0 and "Targets" or "", "+ Targets",
    z "k_sync" and (l.sync and "Sync" or "Hz") or "", z "k_hold" and (l.hold and "*" or "") .. "Hold" or "",
    z "k_retrigger" and (l.retrigger and "*" or "") .. "Retrigger" or "", "Options" }
end
function M.press(i)
  local l = mod.lfo(S.slot)
  if i <= 2 then S.advanced = i == 2; pi.setting("lfoAdvanced", S.advanced and "1" or "0"); return
  elseif i == 3 then S.target = 1; S.go "target"; return
  elseif i == 4 then S.go "map"; return
  elseif i == 5 then l.sync = not l.sync
  elseif i == 6 then l.hold = not l.hold
  elseif i == 7 then l.retrigger = not l.retrigger
  else S.go "options"; return end
  mod.lfo(S.slot, l)
end
local function describe(l)
  local r, t = {}, mod.targets("lfo", S.slot)
  for i, k in ipairs(knobs()) do
    local n = k
    for _, f in ipairs(M.fields) do if f[1] == k then n = f[2] end end
    local w = wave_name(l)
    if k == "wave" then r[i] = { n, w, v = (l.wave - 1) / math.max(1, #mod.waves() - 1) }
    elseif k == "shape" then r[i] = { n, chance[w] and "not for " .. w or kit.signed(l.shape), v = (l.shape + 1) / 2, centre = true }
    elseif k == "steps" then r[i] = { n, no_steps[w] and "not for " .. w or l.steps > 1 and l.steps or "off", v = l.steps / 24 }
    elseif k == "rate" then r[i] = l.sync and { n, mod.rates()[l.rate], v = (l.rate - 1) / 20 } or { n, hertz(l), v = math.log(l.hz / .02) / math.log(1000) }
    elseif k == "offset" then r[i] = { n, kit.signed(l.offset), v = (l.offset + 1) / 2, centre = true }
    elseif k:match("^t%d") then
      local q = t[tonumber(k:sub(2))]
      r[i] = q and { kit.name(q.param), q.fixed and "fixed" or (q.unipolar and kit.signed(q.amount) or "± " .. kit.percent(q.amount)), v = q.fixed and .5 or (q.amount + 1) / 2, centre = true } or { n, "no target", v = .5, centre = true }
    else r[i] = { n, kit.percent(l[k]), v = l[k] } end
  end
  return r
end
function M.knob(i, d)
  local k, l = knobs()[i], mod.lfo(S.slot)
  if not k then return end
  if k == "wave" then l.wave = kit.clamp(l.wave + kit.steps("wave", d, 14), 1, #mod.waves())
  elseif k == "steps" then l.steps = kit.clamp(l.steps + kit.steps("steps", d, 26), 0, 24)
  elseif k == "rate" then
    if l.sync then l.rate = kit.clamp(l.rate + kit.steps("rate", d, 24), 1, 21) else l.hz = kit.clamp(l.hz * 1000 ^ d, .02, 20) end
  elseif k == "shape" or k == "offset" then l[k] = kit.clamp(l[k] + 2 * d, -1, 1)
  elseif k:match("^t%d") then
    local q = mod.targets("lfo", S.slot)[tonumber(k:sub(2))]
    if q and not q.fixed then q.amount = kit.clamp(q.amount + 2 * d, -1, 1); mod.assign("lfo", S.slot, q.param, q) end
    return
  else l[k] = kit.clamp(l[k] + d) end
  mod.lfo(S.slot, l)
end
function M.wheel(d) local l = mod.lfo(S.slot); l.wave = (l.wave - 1 + d) % #mod.waves() + 1; mod.lfo(S.slot, l); pi.redraw() end
function M.arrow(d) S.slot = (S.slot - 1 + d) % 8 + 1; pi.redraw() end
function M.pad(i)
  if i <= 8 then S.slot = i else local l = mod.lfo(S.slot); l.sync, l.rate = true, fast[i - 8]; mod.lfo(S.slot, l) end
end
function M.pads()
  local r, l, c = {}, mod.lfo(S.slot), kit.source_colour("lfo")
  for i = 1, 8 do r[i] = { (i == S.slot or #mod.targets("lfo", i) > 0) and c or kit.look().line, i == S.slot } end
  for i = 1, 8 do r[i + 8] = { kit.look().colours[3], l.sync and l.rate == fast[i] } end
  return r
end
function M.draw(side)
  local L, c, l = kit.look(), kit.source_colour("lfo"), mod.lfo(S.slot)
  local n = #mod.targets("lfo", S.slot)
  if side == 1 then
    kit.head("LFO " .. S.slot .. ": " .. wave_name(l), l.hold and "on hold" or "", c)
    local x, y, w, h = 10, 54, 460, 168
    local mid = y + h / 2
    for i = 0, 8 do g.line(x + w * i / 8, y, x + w * i / 8, y + h, L.line, i % 4 == 0 and 2 or 1) end
    g.line(x, mid, x + w, mid, L.high)
    if l.offset ~= 0 then for i = 0, 45 do g.rect(x + w * i / 46, mid - l.offset * h / 2, 5, 1, c) end end
    local at, out = mod.lfo_now(S.slot)
    local from = math.floor(at / 2) * 2
    local v, line, body = mod.wave(l, S.slot, from, from + 2, 230), {}, { x, mid }
    for i, q in ipairs(v) do
      local px, py = x + w * (i - 1) / 230, mid - q * h * .48
      line[#line + 1] = px; line[#line + 1] = py; body[#body + 1] = px; body[#body + 1] = py
    end
    body[#body + 1] = x + w; body[#body + 1] = mid
    g.fill(body, g.alpha(c, .16)); g.path(line, c, 3)
    local px = x + w * (at - from) / 2
    g.line(px, y, px, y + h, g.alpha(L.text, .5)); g.circle(px, mid - out * h * .48, 6, L.text)
  else
    kit.head(n == 0 and "No target" or n == 1 and "1 target" or n .. " targets", l.sync and mod.rates()[l.rate] or hertz(l), c)
    if n == 0 then kit.note("\"+ Targets\" opens the map.") else kit.targets("lfo", S.slot) end
  end
  kit.strip(side, describe(l), c)
end
return M
