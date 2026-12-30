-- CHAIN: SHIFT + CHANNEL. What a sound goes through, from the pad over its group to the
-- master, like the plugin list of a Maschine. pi.chain(level) tells how it stands,
-- pi.chain(level, what, slot, value) changes it. The pads keep playing.
local kit, S = require "kit", require "state"
local M = { level = 1, row = { 1, 1, 1, 1, 1, 1, 1 } }
local levels = { "sound", "group", "master", "send1", "send2", "send3", "send4" }
local ROWS = 6
local kinds = { source = "Sound", sample = "Sample", instrument = "Instrument", notes = "MIDI out", midi = "MIDI effect", effect = "Effect", master = "Master" }
local notes = { "C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B" }
local max, min = math.max, math.min

local function level() return levels[M.level] end
local function here() return pi.chain(level()) end
local function act(what, slot, value) local ok = pi.chain(level(), what, slot or 0, value or 0); pi.redraw(); return ok end
local function at(c) M.row[M.level] = kit.clamp(M.row[M.level], 1, max(1, #c.rows)); return c.rows[M.row[M.level]], M.row[M.level] end
local function to(l) M.level, M.sure = kit.clamp(l, 1, #levels), nil; pi.redraw() end
function M.show(name) for i, l in ipairs(levels) do if l == name then M.level, M.sure = i, nil end end end
function M.enter() M.sure = nil end

function M.keys()
  local c = here()
  local r = at(c)
  local empty = r and r.kind == "source"
  return { (M.level == 1 and "*" or "") .. "Sound", (M.level == 2 and "*" or "") .. "Group", (M.level == 3 and "*" or "") .. "Master",
    c.effects > 0 and (c.all_off and "*All off" or "All off") or "",
    r and not empty and r.kind ~= "sample" and (r.on and "*On" or "Off") or "", r and r.opens and "Open" or "",
    empty and "Load synth" or "Add effect", r and r.removes and (M.sure and "*Sure?" or "Remove") or "" }
end
local function browse(tab) pi.chain(level(), "into"); require("page_store").show(tab); S.go("store") end
function M.press(i)
  local c, sure = here(), M.sure
  local r = at(c)
  M.sure = nil
  if i <= 3 then to(i)
  elseif i == 4 then act("all")
  elseif i == 5 then act("toggle", r.slot)
  elseif i == 6 then act("open", r.slot)
  elseif i == 7 then browse(r and r.kind == "source" and 2 or 3)
  elseif i == 8 then if sure then act("remove", r.slot) else M.sure = true end end
  pi.redraw()
end
local function move(d) local c = here(); local _, now = at(c); M.row[M.level] = kit.clamp(now + d, 1, max(1, #c.rows)); M.sure = nil; pi.redraw() end
function M.wheel(d) move(d) end
function M.push(shift) local r = at(here()); if not r or r.kind == "source" or r.kind == "sample" then return end; if shift then act("toggle", r.slot) elseif r.opens then act("open", r.slot) end end
function M.arrow(d) to(M.level + d) end
function M.knob(i, turns)
  local c = here()
  local r, n = at(c)
  if i == 1 then n = kit.steps("chain", turns, 20); if n ~= 0 then move(n) end
  elseif i == 2 and r and r.moves then
    local s = kit.steps("chain place", turns, 12)
    for _ = 1, math.abs(s) do
      local before = r.slot
      if not act("move", before, s) then break end
      local now = here()
      M.row[M.level] = kit.clamp(M.row[M.level] + (s > 0 and 1 or -1), 1, #now.rows); r = at(now)
    end
  elseif i == 5 and c.volume then act("volume", 0, kit.clamp(c.volume + turns * 40, -60, 6))
  elseif i == 6 and c.plays and c.plays ~= "own" and c.group_instrument ~= "" then
    local s = kit.steps("chain plays", turns, 10); if s ~= 0 and (s > 0) ~= (c.plays == "group") then act("plays", 0, s > 0 and 1 or 0) end
  elseif i == 7 and c.note then local s = kit.steps("chain note", turns, 24); if s ~= 0 then act("note", 0, c.note + s) end end
end
function M.tick() if pi.time() - (M.seen or 0) > .2 then M.seen = pi.time(); pi.redraw() end end

-- With a mouse: a click on the dot switches, on the name chooses, twice opens; on the right a click chooses the level
local function top(c) local _, n = at(c); local first = kit.clamp(n - ROWS + 1, 1, max(1, n)); return kit.clamp(max(first, min(M.first or 1, n)), 1, max(1, #c.rows - ROWS + 1)) end
function M.area() return 0, 48, 960, 180 end
function M.pointer(what, x, y, amount)
  if what == "wheel" then move(amount > 0 and -1 or 1); return end
  if what ~= "down" then return end
  if x >= 480 then to(kit.clamp((x - 480) // 160 + 1, 1, 3)); return end
  local c = here()
  local n = math.floor(top(c) + (y - 48) // 30)
  local r = c.rows[n]
  if not r then return end
  local again = M.row[M.level] == n and amount >= 2
  M.row[M.level], M.sure = n, nil
  if x < 34 and r.kind ~= "source" and r.kind ~= "sample" then act("toggle", r.slot) elseif again and r.opens then act("open", r.slot) end
  pi.redraw()
end

local function db(v) return v <= -60 and "Off" or ("%.1f dB"):format(math.abs(v) < 0.05 and 0 or v) end
local function name_of(n) return notes[n % 12 + 1] .. n // 12 - 2 end
function M.draw(side)
  local L, c = kit.look(), here()
  if side == 1 then
    kit.head(c.place .. (c.name ~= "" and ": " .. c.name or ""), c.all_off and "Effects are off" or c.effects > 0 and c.live .. " of " .. c.effects .. (c.effects == 1 and " effect on" or " effects on") or "No effects")
    local r, n = at(c)
    M.first = top(c)
    for i = 0, ROWS - 1 do
      local p = c.rows[M.first + i]
      if p then
        local y, on = 48 + i * 30, M.first + i == n
        if on then kit.row(0, y, 474, 29) end
        if i > 0 then g.line(18, y - 6, 18, y + 5, L.line, 2) end
        if p.on then g.circle(18, y + 14, 6, L.colours[1]) else g.circle(18, y + 14, 6, L.soft, 1.5) end
        g.text(36, y + 19, 15, p.name, p.on and L.text or L.soft, "left", p.on, 290)
        g.text(466, y + 19, 12, p.on and kinds[p.kind] or "Off", L.soft, "right")
      end
    end
    if #c.rows == 0 then kit.note(M.level > 3 and "This send is not in use yet" or "Nothing here") end
    if #c.rows > ROWS then g.rect(476, 48 + 180 * (M.first - 1) / #c.rows, 3, 180 * ROWS / #c.rows, L.colours[1]) end
    kit.strip(1, { { "Browse", #c.rows > 0 and n .. " / " .. #c.rows or "", v = #c.rows > 1 and (n - 1) / (#c.rows - 1) or 0 }, r and r.moves and { "Place", "Move", v = .5 } or nil }, L.colours[1])
    return
  end
  -- The whole way at a glance
  kit.head(M.level > 3 and c.place or "Sound > Group > Master", "SHIFT + push: on / off")
  for k = 1, 3 do
    local x, d = (k - 1) * 160, pi.chain(levels[k])
    local on = k == M.level
    g.rect(x + 4, 50, 152, 174, on and (L.row or L.high) or L.panel, 5)
    g.text(x + 80, 68, 14, d.place, L.text, "center", true, 140)
    for i = 1, min(#d.rows, 8) do
      local p, y = d.rows[i], 88 + (i - 1) * 17
      if i == 8 and #d.rows > 8 then g.text(x + 24, y, 12, "and " .. #d.rows - 7 .. " more", L.soft)
      else
        if p.on then g.circle(x + 14, y - 4, 3.5, L.colours[k % #L.colours + 1]) else g.circle(x + 14, y - 4, 3.5, L.soft, 1) end
        g.text(x + 24, y, 12, p.name, p.on and L.text or L.soft, "left", false, 128)
      end
    end
    if k < 3 then g.path({ x + 157, 132, x + 163, 137, x + 157, 142 }, L.colours[1], 2) end
  end
  local plays = c.plays and (c.plays == "group" and "Group" or c.plays == "own" and "Own sound" or "Nothing")
  kit.strip(2, { [5] = c.volume and { "Volume", db(c.volume), v = (c.volume + 60) / 66 } or nil,
    [6] = plays and { "Pad plays", plays, v = c.plays == "group" and 1 or 0 } or nil,
    [7] = c.note and { "Note", name_of(c.note), v = c.note / 127 } or nil }, L.colours[1])
end
return M
