-- ARP: the arpeggiator of a pad and the MIDI effects in front of its sound.
-- pi.arp() tells how it stands, pi.arp(key, value, all) changes it, all = every pad
-- of the group. pi.midi_effects() is the list of what can be put in front.
local kit = require "kit"
local M = { all = false, row = 1, steps = false, held = {}, list = {} }
local ROWS = 6
local floor = math.floor

local function set(key, value) pi.arp(key, value, M.all); pi.redraw() end
local function build()
  M.list = {}
  for _, e in ipairs(pi.midi_effects()) do M.list[#M.list + 1] = e end
  M.row = kit.clamp(M.row, 1, math.max(1, #M.list))
end
local function chosen() return M.list[M.row] end
function M.enter() if store.revision() == 0 then store.run("list") end; M.steps, M.held = false, {}; build() end
function M.keys()
  local a, e = pi.arp(), chosen()
  return { (M.all and "" or "*") .. "Pad", (M.all and "*" or "") .. "All pads", (a.on and "*" or "") .. "Arp", (a.latch and "*" or "") .. "Latch",
    e and (e.slot and "Remove" or "Add") or "", e and e.slot and "Edit" or "", e and e.slot and (e.on and "*On" or "Off") or "", "Get more" }
end
local function add_or_remove()
  local e = chosen()
  if not e then return end
  if e.slot then pi.arp("remove", e.slot, false) else pi.command("load " .. e.id) end
  build()
end
function M.press(i)
  local a, e = pi.arp(), chosen()
  if i <= 2 then M.all = i == 2
  elseif i == 3 then set("on", a.on and 0 or 1)
  elseif i == 4 then set("latch", a.latch and 0 or 1)
  elseif i == 5 then add_or_remove()
  elseif i == 6 and e and e.slot then pi.arp("edit", e.slot, false)
  elseif i == 7 and e and e.slot then pi.arp("bypass", e.slot, false); build()
  elseif i == 8 then require("page_store").show(4); return require("state").go("store") end
  pi.redraw()
end
function M.push() add_or_remove(); pi.redraw() end
function M.arrow(d) if d > 0 then require("page_pipes").show(1); require("state").go("pipes") end end
function M.wheel(d) M.row = kit.clamp(M.row + d, 1, math.max(1, #M.list)); pi.redraw() end

local function turn(key, now, low, high, turns, per)
  local n = kit.steps("arp " .. key, turns, per or 12)
  if n ~= 0 then set(key, kit.clamp(now + n, low, high)) end
end
function M.knob(i, turns)
  local a = pi.arp()
  local moved = false
  for s in pairs(M.held) do moved = true end
  if M.steps and moved then                      -- a step is held: its semitones
    local n = kit.steps("arp shift", turns, 16)
    if n ~= 0 then for s in pairs(M.held) do M.held[s] = "turned"; set("shift" .. s, kit.clamp(a.shift[s] + n, -24, 24)) end end
    return
  end
  if i == 1 then turn("mode", a.mode, 1, #a.modes, turns)
  elseif i == 2 then if a.sync == 3 then set("hertz", kit.clamp(a.hertz * 2 ^ (turns * 4), .1, 50)) else turn("grid", a.grid, 1, #a.grids, turns, 8) end
  elseif i == 3 then if a.sync ~= 3 then turn("tuplet", a.tuplet, 1, #a.tuplets, turns) end
  elseif i == 4 then if a.pitched then turn("octaves", a.octaves, 1, 4, turns, 8) end
  elseif i == 5 then set("gate", kit.clamp(a.gate + turns, .05, 2))
  elseif i == 6 then turn("sync", a.sync, 1, 3, turns, 6)
  elseif i == 7 then turn("length", a.length, 1, 16, turns, 16) end
end
function M.busy() return pi.arp().keys > 0 end
function M.tick()
  local now = store.revision() .. "/" .. (pi.known() or 0) .. "/" .. (pi.focus() or "")
  if now ~= M.seen or pi.time() - (M.at or 0) > .5 then M.seen, M.at = now, pi.time(); build() end
  if pi.arp().keys > 0 then pi.redraw() end
end

-- STEP: the pads are the steps. A tap takes one out, held a knob moves its pitch.
local function step_of(i) return (3 - (i - 1) // 4) * 4 + (i - 1) % 4 + 1 end      -- bottom left is the first
function M.step_key() M.steps, M.held = not M.steps, {}; pi.redraw() end
function M.step_lamp() return M.steps end
function M.pads()
  if not M.steps then return nil end
  local a, r = pi.arp(), {}
  for p = 1, 16 do local i = step_of(p); r[p] = i > a.length and { 0, false } or a.on and a.at == i and { 0xffffff, true } or { a.rests[i] and kit.neutral.line or kit.neutral.colours[1], not a.rests[i] } end
  return r
end
function M.pad_down(p) local i = step_of(p); if M.steps then M.held[i] = "tap" end end
function M.pad_up(p)
  local i = step_of(p)
  if M.steps and M.held[i] == "tap" then local a = pi.arp(); if i <= a.length then set("rest" .. i, a.rests[i] and 0 or 1) end end
  M.held[i] = nil
end

local sync = { "Song", "First key", "Free" }
local function sign(n) return n > 0 and "+" .. n or tostring(n) end
function M.draw(side)
  local L, a = kit.look(), pi.arp()
  if side == 1 then
    kit.head(a.place .. (a.name ~= "" and ": " .. a.name or ""), M.all and "Arp of all pads" or a.on and (a.keys > 0 and a.keys .. (a.keys == 1 and " key" or " keys") or "Hold a key") or "Arp is off")
    local w, mid = 464 / 16, 128
    g.line(8, mid, 472, mid, L.line)
    for i = 1, 16 do
      local x = 8 + (i - 1) * w
      local inside = i <= a.length
      local s = a.pitched and a.shift[i] or 0
      local y = mid - s * 2.2
      if a.at == i and a.on then g.rect(x, 72, w - 3, 130, L.high, 3) end
      if not inside then g.rect(x + 3, mid - 2, w - 9, 4, L.panel, 2)
      elseif a.rests[i] then g.rect(x + 3, y - 2, w - 9, 4, L.high, 2)
      else
        local long = math.min(1, a.gate) * (w - 5)
        g.rect(x + 1, y - 9, math.max(4, long), 18, a.on and L.colours[1] or L.soft, 3)
      end
      if inside and s ~= 0 then g.text(x + w / 2 - 1, s > 0 and y - 13 or y + 22, 11, sign(s), L.text, "center", false, w) end
      if (i - 1) % 4 == 0 then g.text(x + 2, 214, 10, i, L.soft) end
    end
    g.text(470, 64, 12, M.steps and (a.pitched and "Pads: steps. Hold one and turn for its pitch" or "Pads: steps") or "STEP: pads edit the steps", L.soft, "right", false, 400)
    local free = a.sync == 3
    kit.strip(1, { { "Order", a.modes[a.mode], v = (a.mode - 1) / (#a.modes - 1) },
      free and { "Rate", string.format("%.1f Hz", a.hertz), v = math.log(a.hertz / .1) / math.log(500) } or { "Rate", a.grids[a.grid], v = (a.grid - 1) / (#a.grids - 1) },
      free and { "Tuplet", "" } or { "Tuplet", a.tuplets[a.tuplet], v = (a.tuplet - 1) / (#a.tuplets - 1) },
      { "Octaves", a.pitched and a.octaves or "One pitch", v = a.pitched and (a.octaves - 1) / 3 or 0 } }, L.colours[1])
    return
  end
  kit.head("MIDI effects", "Right arrow: MIDI filters")
  local first = kit.clamp(M.row - 3, 1, math.max(1, #M.list - ROWS + 1))
  for r = 0, ROWS - 1 do
    local e = M.list[first + r]
    if e then
      local y = 50 + r * 29
      local on = first + r == M.row
      if on then kit.row(0, y, 480, 28) end
      if e.slot then g.circle(18, y + 14, 5, e.on and L.colours[1] or L.soft) end
      g.text(34, y + 19, 15, e.name, e.slot and L.text or L.soft, "left", e.slot ~= nil, 300)
      g.text(470, y + 19, 12, e.slot and (e.on and "On this pad" or "Switched off") or "", L.soft, "right")
    end
  end
  if #M.list == 0 then g.text(240, 130, 16, "No MIDI effect installed yet", L.text, "center", true); g.text(240, 154, 14, "D8 Get more opens the browser.", L.soft, "center") end
  kit.strip(2, { [5] = { "Gate", kit.percent(a.gate), v = a.gate / 2 }, [6] = { "Start", sync[a.sync], v = (a.sync - 1) / 2 }, [7] = { "Steps", a.length, v = a.length / 16 } }, L.colours[1])
end
return M
