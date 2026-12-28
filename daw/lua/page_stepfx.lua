-- StepFX: eight effects in a row, the eight keys pick one. It takes the place of the
-- plugin page. Three views: how the effect sounds, when it plays, which one it is.
-- stepfx.* : slots() lists() set(slot, key, v) step(slot, n, key, v) lock(slot, n, knob, delta)
--            knob(slot, knob) effects() load(slot, id, main) swap(a, b) choose(slot, knob, delta)
local kit, S = require "kit", require "state"
local identity = require "identity"
local M = { slot = 1, view = 1, row = 1, bar = 0 }
local VIEWS = { "Sound", "Steps", "Effect" }
local ROWS = 6
local floor, max, min = math.floor, math.max, math.min

local function slots() return stepfx.slots() end
local function here() return slots()[M.slot] end
local function index(k) return (M.slot - 1) * 9 + k end            -- among the parameters of the plugin
local function bars(s) return math.ceil(s.steps / 16) end
local function short(name) return (name:gsub("^Airwindows ", ""):gsub("^Sidecar ", "")) end
local function plugin_page() return require "page_plugin" end

function M.enter() S.step = nil; M.find() end
function M.find()
  M.list = stepfx.effects()
  local id = here() and here().id
  for i, e in ipairs(M.list) do if e.id == id then M.row = i end end
end
local function first_key() return pi.one() and (M.slot > 4 and 4 or 0) or 0 end
function M.keys()
  local k, all = {}, slots()
  for i = 1, 8 do
    k[i] = ""
    local n = pi.one() and i - 4 + first_key() or i
    if n > 0 and all[n] and not (pi.one() and i < 5) then k[i] = (n == M.slot and "*" or "") .. (all[n].name ~= "" and short(all[n].name) or "Empty") end
  end
  return k
end
local function go(view) M.view = (view - 1) % 3 + 1; M.half = 1; S.step = nil; if M.view == 3 then M.find() end; pi.redraw() end
function M.press(i)
  local n = pi.one() and i - 4 + first_key() or i
  if n == M.slot then go(M.view + 1) else M.slot, M.bar, S.step = n, 0, nil; if M.view == 3 then M.find() end end
end
function M.arrow(d, sideways)
  if S.steps and not sideways and bars(here()) > 1 then M.bar = (M.bar + d) % bars(here()); S.step = nil; pi.redraw(); return end
  -- One display has room for four knobs: first the other four, then the next view
  if pi.one() and M.view < 3 then
    if d > 0 and M.half ~= 2 then M.half = 2; pi.redraw(); return elseif d < 0 and M.half == 2 then M.half = 1; pi.redraw(); return end
  end
  go(M.view + d)
end
local function load()
  local e = M.list[M.row]
  if not e then return end
  pi.step("Load " .. e.name)
  local look = identity.plugins[e.name]
  local wrong = stepfx.load(M.slot, e.id, not e.own and (look and look.main or "") or nil)
  pi.toast(wrong ~= "" and e.name .. ": " .. wrong or "FX " .. M.slot .. ": " .. e.name)
end
function M.push() if M.view == 3 then load() else S.steps = false; pi.command("span") end; pi.redraw() end
function M.wheel(d, shift)
  if M.view == 3 then M.row = kit.clamp(M.row + d, 1, max(1, #M.list))
  else M.turn(M.hot or 1, -d * (shift and .005 or .02)) end
  pi.redraw()
end

-- ── Steps on the pads, as on every plugin page ──
local function step_of(pad) return (3 - (pad - 1) // 4) * 4 + (pad - 1) % 4 + 1 + M.bar * 16 end
function M.step_key() S.steps = not S.steps; S.step, M.bar = nil, 0; pi.redraw() end
function M.pad_down(i) if S.steps and step_of(i) <= here().steps then S.step = step_of(i) end end
function M.pad(i)
  local n, s = step_of(i), here()
  if S.steps and n <= s.steps then stepfx.step(M.slot, n, "on", s.on[n] and 0 or 1) end
end
function M.pad_up() if next(S.down) == nil then S.step = nil end end
function M.pads()
  if not S.steps then return nil end
  local s, r, c = here(), {}, kit.look().colours[1]
  for i = 1, 16 do
    local n = step_of(i)
    if n > s.steps then r[i] = { 0, false }
    elseif n == S.step or n == s.at and pi.playing() then r[i] = { 0xffffff, true }
    elseif s.locked[n] then r[i] = { kit.source_colour("auto"), true }
    else r[i] = { s.on[n] and c or kit.look().line, s.on[n] } end
  end
  return r
end

-- ── Knobs ──
local fingers = {}
local function place(i) if not pi.one() then return i end; i = i - 4; return i > 0 and i + ((M.half or 1) - 1) * 4 or nil end
function M.touch(i, down)
  i = place(i)
  if not i then return end
  if down then M.hot = i end
  if M.view == 1 then fingers[i] = down or nil; if not down then pi.let_go(index(i)) end end
end
local function list(key, now, high, turns, per, change)
  local n = kit.steps("fx " .. key, turns, per)
  if n ~= 0 then change(kit.clamp(now + n, 1, high)) end
end
local function sound(k, d)                         -- knob 1 to 8, 9 is the mix
  if S.steps and S.step then
    if S.held then S.held.done = true end
    stepfx.lock(M.slot, S.step, k, d)
  else
    plugin_page().turn(index(k), d)
  end
end
function M.turn(i, d, shift)
  local s = here()
  if M.view == 1 then
    if shift and s.id ~= "" then local n = kit.steps("fx choose", d * 8, 14); if n ~= 0 then stepfx.choose(M.slot, i, n) end; if not kit.own(s.id) then return end end
    if stepfx.knob(M.slot, i) ~= "" then sound(i, d) end
    return
  end
  local function set(key) return function(v) stepfx.set(M.slot, key, v) end end
  if M.view == 3 then
    if i == 1 then list("place", M.slot, 8, d, 10, function(n) if n ~= M.slot then stepfx.swap(M.slot, n); M.slot = n end end) end
    if i == 5 then local n = kit.steps("fx list", d, 24); M.row = kit.clamp(M.row + n, 1, max(1, #M.list)) end
    return
  end
  local grids, tuplets, speeds, chances = stepfx.lists()
  if S.steps and S.step and i <= 2 then
    if S.held then S.held.done = true end
    local n = S.step
    if i == 1 then list("chance", s.chance[n], #chances, d, 14, function(v) stepfx.step(M.slot, n, "chance", v) end)
    else
      local hits, now = { 1, 2, 3, 4, 5, 6, 8, 12 }, 1
      for j, h in ipairs(hits) do if h == s.hits[n] then now = j end end
      list("ratchet", now, #hits, d, 10, function(v) stepfx.step(M.slot, n, "ratchet", v) end)
    end
    return
  end
  if i == 1 then list("steps", s.steps, 64, d, 24, function(v) stepfx.set(M.slot, "steps", v); M.bar = min(M.bar, math.ceil(v / 16) - 1) end)
  elseif i == 2 then list("grid", s.grid, #grids, d, 8, set "grid")
  elseif i == 3 then list("tuplet", s.tuplet, #tuplets, d, 12, set "tuplet")
  elseif i == 4 then list("speed", s.speed, #speeds, d, 12, set "speed")
  elseif i == 5 then stepfx.set(M.slot, "gate", s.gate + d)
  elseif i == 6 then list("mode", s.mode + 1, 3, d, 6, function(v) stepfx.set(M.slot, "mode", v - 1) end)
  elseif i == 7 then list("ring", s.ring and 2 or 1, 2, d, 6, function(v) stepfx.set(M.slot, "ring", v - 1) end)
  elseif i == 8 then sound(9, d) end
end
function M.knob(i, d, shift) i = place(i); if i then M.hot = i; M.turn(i, d, shift) end end
function M.busy() return pi.playing() or next(S.down) ~= nil end

-- ── Drawing ──
local MODES = { "Off", "Always", "Steps" }
local function strip_knobs(s, L)
  local k = {}
  if M.view == 3 then return { { "Place", M.slot .. " of 8", v = (M.slot - 1) / 7 }, [5] = { "Effect", M.list[M.row] and M.list[M.row].name or "", v = (M.row - 1) / max(1, #M.list - 1) } } end
  local held = S.steps and S.step
  local function value(knob)
    local locked = held and stepfx.lock(M.slot, S.step, knob)
    local name, text, now = stepfx.knob(M.slot, knob, locked)
    if name == "" then return nil end
    local by = kit.movers(index(knob))
    return { name .. (by[1] and "  " .. by[1].tag or ""), text, v = locked or now, colour = locked and kit.source_colour("auto") or by[1] and by[1].colour or nil }
  end
  if M.view == 1 then for i = 1, 8 do k[i] = value(i) end; return k end
  local grids, tuplets, speeds, chances = stepfx.lists()
  k = { { "Steps", s.steps, v = s.steps / 64 }, { "Grid", grids[s.grid], v = (s.grid - 1) / (#grids - 1) }, { "Tuplet", tuplets[s.tuplet], v = (s.tuplet - 1) / (#tuplets - 1) },
    { "Speed", speeds[s.speed], v = (s.speed - 1) / (#speeds - 1) }, { "Gate", s.gate > .995 and "Joined" or kit.percent(s.gate), v = s.gate },
    { "Plays", MODES[s.mode + 1], v = s.mode / 2 }, { "After it", s.ring and "Rings on" or "Stops", v = s.ring and 1 or 0 }, value(9) }
  if held then
    k[1] = { "Chance", chances[s.chance[held]], v = 1 - (s.chance[held] - 1) / (#chances - 1), colour = kit.source_colour("auto") }
    k[2] = { "Ratchet", s.hits[held] == 1 and "Off" or "x" .. s.hits[held], v = s.hits[held] / 12, colour = kit.source_colour("auto") }
  end
  return k
end
local function big(s, L)
  local n = bars(s)
  local h = min(40, 160 / n)
  local y0 = 52 + (164 - h * n) / 2
  for i = 1, s.steps do
    local row, col = (i - 1) // 16, (i - 1) % 16
    local x, y = 10 + col * 29 + (col // 4) * 0, y0 + row * h
    local on = s.on[i]
    local colour = on and (s.locked[i] and kit.source_colour("auto") or L.colours[1]) or ((i - 1) // 4 % 2 == 0 and g.mix(L.line, L.high, .35) or L.line)
    if on and s.chance[i] > 1 then colour = g.mix(L.bg, colour, .55) end
    g.rect(x, y + 2, 26, h - 5, colour, 3)
    if on and s.hits[i] > 1 then for j = 1, s.hits[i] - 1 do g.rect(x + 26 * j / s.hits[i] - .75, y + 2, 1.5, h - 5, L.bg) end end
    if i == S.step and S.steps then g.frame(x - 1, y + 1, 28, h - 3, L.text, 3, 2) end
    if i == s.at and pi.playing() then g.rect(x, y + h - 5, 26, 3, L.text, 1) end
  end
  if S.steps and n > 1 then g.rect(4, y0 + M.bar * h + 3, 3, h - 7, L.colours[2], 1) end
end
local function lanes(all, L)
  local span = 1
  for _, s in ipairs(all) do if s.mode == 2 then span = max(span, s.beats) end end
  for n, s in ipairs(all) do
    local y, on = 51 + (n - 1) * 22, n == M.slot
    if on then g.rect(0, y, 480, 21, L.panel) end
    g.text(8, y + 15, 13, n .. "  " .. (s.name ~= "" and short(s.name) or "Empty"), on and L.text or L.soft, "left", on, 108)
    if s.open and s.mode > 0 and pi.playing() then g.circle(126, y + 10, 4, L.colours[2]) end
    if s.problem ~= "" then g.text(140, y + 15, 12, s.problem, L.colours[2], "left", false, 330)
    elseif s.mode == 0 then g.text(140, y + 15, 12, "Off", L.high)
    elseif s.mode == 1 then g.rect(140, y + 5, 332, 11, L.colours[1], 2); g.text(306, y + 15, 11, "Always", L.on, "center", true)
    else
      local x, w = 140, 332 * s.beats / span
      while x < 471 do
        local first = x == 140
        local cell = w / s.steps
        for i = 1, s.steps do
          local px = x + (i - 1) * cell
          if px < 471 and (s.on[i] or first and cell > 3) then
            g.rect(px, y + 5, max(1, min(cell - 1, 472 - px)), 11, not s.on[i] and L.line or not first and L.high or s.locked[i] and kit.source_colour("auto") or L.colours[1], 1)
          end
        end
        x = x + w
      end
      if s.at > 0 and pi.playing() then g.rect(140 + w * (s.at - 1) / s.steps, y + 3, max(2, w / s.steps - 1), 2, L.text) end
    end
  end
end
local function effects(L)
  local first = kit.clamp(M.row - 3, 1, max(1, #M.list - ROWS + 1))
  local loaded = here().id
  for r = 0, ROWS - 1 do
    local e = M.list[first + r]
    if e then
      local y = 50 + r * 29
      if first + r == M.row then g.rect(0, y, 480, 28, L.high) end
      if e.id == loaded then g.circle(18, y + 14, 5, L.colours[1]) end
      g.text(34, y + 19, 15, e.name, L.text, "left", e.id == loaded, 300)
      g.text(470, y + 19, 12, e.own and "Built in" or "Installed", L.soft, "right")
    end
  end
end
function M.draw(side)
  local L, all = kit.look(), slots()
  local s, one = all[M.slot], pi.one()
  if not s then return end
  local knobs = strip_knobs(s, L)
  if one then side = 1; local from = ((M.half or 1) - 1) * 4; knobs = { knobs[from + 1], knobs[from + 2], knobs[from + 3], knobs[from + 4] } end
  g.rect(0, 24, 480, 22, L.colours[1])
  if side == 1 then
    kit.icon(8, 26, 18, L.icon, L.on, L.colours[1])
    g.text(34, 40, 15, "FX " .. M.slot .. ": " .. (s.name ~= "" and s.name or "Empty"), L.on, "left", true, 250)
    for i, v in ipairs(VIEWS) do local x = 292 + (i - 1) * 62; if i == M.view then g.rect(x, 27, 58, 16, L.on, 3) end; g.text(x + 29, 39, 12, v, i == M.view and L.colours[1] or L.on, "center", true) end
    if M.view == 3 and one then effects(L)
    elseif s.problem ~= "" then g.text(240, 130, 16, s.name .. ": " .. s.problem, L.text, "center", true, 460)
    else big(s, L) end
  else
    local note = M.view == 3 and "Turn to pick, press to load" or S.steps and (S.step and "Step " .. S.step .. ": turn to change only here" or "Tap a pad: step on or off. Hold and turn: only this step") or "STEP: the pads set the steps"
    if S.steps and M.view < 3 and not S.step and bars(s) > 1 then note = "Steps " .. M.bar * 16 + 1 .. " to " .. min(s.steps, M.bar * 16 + 16) .. "  ◀ ▶" end
    g.text(10, 40, 13, note, L.on, "left", true, 460)
    if M.view == 3 then effects(L) else lanes(all, L) end
  end
  kit.strip(side, knobs, L.colours[1])
end
return M
