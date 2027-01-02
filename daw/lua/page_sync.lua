-- SYNC: SETTINGS, D3 (or from the MIDI page to the right). Two questions:
--   who sets the tempo        other gear (the Octatrack), Ableton Link, or MusicPI itself
--   who gets what             each instrument: nothing, the clock, the clock with Start and Stop
-- pi.sync() tells how it stands, pi.sync(what, value, name) changes it.
local kit, S = require "kit", require "state"
local M = { row = 2, top = 1 }
local ROWS, MODES, BEGINS = 6, { "Off", "Clock", "Clock + Start" }, { "At once", "Next beat", "Next bar" }
local icons = {
  usb = "l12,3,12,21 l12,10,18,10,18,6 l12,14,6,14,6,10 c12,3,2.5 c18,6,2 c6,10,2",
  bluetooth = "l12,3,12,21 l12,3,17,8 l17,8,7,16 l12,21,17,16 l17,16,7,8",
  computer = "b4,5,16,11 l2,20,22,20", octatrack = "b3,5,18,14 c7,15,1.6 c12,15,1.6 c17,15,1.6 l6,10,18,10" }
icons.widi, icons.air = icons.bluetooth, icons.bluetooth

local function read() return pi.sync() end
local function act(what, value, name) pi.sync(what, value or 0, name or ""); pi.redraw() end
-- The first row speaks for every instrument that has no row of its own opinion yet
local function rows(c) local r = { { all = true, mode = c.others, shown = "New instruments", kind = "usb", there = true } }; for _, g in ipairs(c.gear) do r[#r + 1] = g end; return r end
local function at(list) M.row = kit.clamp(M.row, 1, #list); return list[M.row] end
function M.enter() local c = read(); M.row = kit.clamp(M.row, 1, #c.gear + 1) end

function M.keys()
  local c = read()
  local g = at(rows(c))
  return { (c.lead == "gear" and "*" or "") .. "Gear leads", (c.lead == "link" and "*" or "") .. "Link leads", (c.lead == "own" and "*" or "") .. "MusicPI leads",
    c.lead == "gear" and c.locked and "Beat 1 now" or "",
    (c.link and "*" or "") .. "Link", g.mode > 0 and not g.all and not g.leads and g.there and (g.waiting and "*Waiting" or g.playing and "Stop it" or "Start it") or "", "Bluetooth", "Close" }
end
function M.press(i)
  local c = read()
  local g = at(rows(c))
  if i <= 3 then act("lead", 0, ({ "gear", "link", "own" })[i])
  elseif i == 4 then act("mark")
  elseif i == 5 then act("link")
  elseif i == 6 then act((g.playing or g.waiting) and "stop" or "start", 0, g.name)
  elseif i == 7 then pi.command("bluetooth")
  elseif i == 8 then pi.command("close") end
end
local function move(d) M.row = kit.clamp(M.row + d, 1, #read().gear + 1); pi.redraw() end
local function mode(d)
  local g = at(rows(read()))
  local to = kit.clamp(g.mode + d, 0, 2)
  if to ~= g.mode then if g.all then act("others", to) else act("mode", to, g.name) end end
end
function M.wheel(d) move(d) end
function M.push() local g = at(rows(read())); if g.leads then return end; if g.mode == 2 then mode(-2) else mode(1) end end
function M.arrow(d) if d < 0 then require("page_pipes").show(3); S.go("pipes") end end
local function turn(what, turns, per) return kit.steps("sync " .. what, turns, per) end
function M.knob(i, turns)
  local c = read()
  local g = at(rows(c))
  local n
  if i == 1 then n = turn("leader", turns, 8); if n ~= 0 then act("leader", n) end
  elseif i == 2 then n = turn("together", turns, 5); if n ~= 0 then act("together", n < 0 and 1 or 0) end
  elseif i == 3 then n = turn("begin", turns, 6); if n ~= 0 then act("begin", kit.clamp(c.begin + n, 0, 2)) end
  elseif i == 4 then n = turn("offset", turns, 30); if n ~= 0 then act("offset", kit.clamp(c.offset + n, -100, 100)) end
  elseif i == 5 then n = turn("row", turns, 16); if n ~= 0 then move(n) end
  elseif i == 6 and not g.leads then n = turn("mode", turns, 6); if n ~= 0 then mode(n) end
  elseif i == 7 and not g.all and not g.leads then n = turn("shift", turns, 30); if n ~= 0 then act("shift", kit.clamp(g.offset + n, -100, 100), g.name) end end
end
function M.tick() if pi.time() - (M.seen or 0) > .06 then M.seen = pi.time(); pi.redraw() end end

function M.area() return 0, 48, 480, 180 end
function M.pointer(what, x, y, amount)
  if what == "wheel" then return move(amount > 0 and -1 or 1) end
  local n = M.top + (y - 48) // 30
  if what ~= "down" or n > #read().gear + 1 then return end
  M.row = math.floor(n)
  if x > 330 then M.push() else pi.redraw() end
end

local function ms(v) v = kit.round(v); return (v > 0 and "+" or "") .. v .. " ms" end
local function advice(c, g)
  if g.leads and not c.locked then return "On it: CLOCK SEND on, CLOCK RECEIVE off. TRANSPORT SEND on tells us where its bar begins, without starting us." end
  if g.leads then return c.bars and "It sets the tempo and gets no clock back." or "It sets the tempo. Where its bar begins is not known: start it once more, or press D4 on beat 1." end
  if g.all then return "What an instrument gets that is plugged in for the first time. The ones in the list can differ." end
  if not g.there then return "Not connected. The choice is kept." end
  if g.mode == 0 then return "Gets no clock." end
  local how = g.mode == 1 and "Gets the tempo only. Start it with its own key, or with D6 on the next bar." or "Starts and stops with MusicPI."
  if g.kind == "octatrack" then return how .. " On the Octatrack: CLOCK RECEIVE on, CLOCK SEND off." end
  if g.kind == "widi" then return how .. " WIDI pairs by itself and serves all in its group alike." end
  if g.kind == "air" or g.kind == "bluetooth" then return how .. " Bluetooth is a little late: knob 7 a few ms to the left evens that out." end
  return how
end
local function wrapped(text, x, y, width, colour)
  local line = ""
  for w in text:gmatch("%S+") do
    local try = line == "" and w or line .. " " .. w
    if g.width(try, 14) > width then g.text(x, y, 14, line, colour); y, line = y + 19, w else line = try end
  end
  g.text(x, y, 14, line, colour)
end

function M.draw(side)
  local L, c = kit.look(), read()
  local list = rows(c)
  local chosen = at(list)
  if side == 1 then
    kit.head("Who gets the clock", #c.gear == 1 and "1 instrument" or #c.gear .. " instruments")
    M.top = kit.clamp(math.max(M.row - ROWS + 1, math.min(M.top, M.row)), 1, math.max(1, #list - ROWS + 1))
    for i = 0, ROWS - 1 do
      local q = list[M.top + i]
      if q then
        local y, on = 48 + i * 30, M.top + i == M.row
        if on then kit.row(0, y, 474, 29) end
        local ink = not q.there and L.soft or (q.leads or q.mode > 0) and L.colours[1] or L.soft
        kit.icon(8, y + 4, 21, icons[q.kind] or icons.usb, ink, on and (L.row or L.high) or L.bg)
        g.text(40, y + 19, 15, q.shown, q.there and L.text or L.soft, "left", on or q.leads, 280)
        if q.playing then g.fill({ 330, y + 9, 330, y + 20, 340, y + 14.5 }, L.colours[1]) elseif q.waiting then g.circle(335, y + 14, 4, L.colours[1], 1.5) end
        g.text(466, y + 19, 13, q.leads and "LEADS" or not q.there and "Not connected" or MODES[kit.round(q.mode) + 1], (q.leads or q.mode > 0) and L.text or L.soft, "right", q.leads or q.mode > 0)
      end
    end
    kit.strip(1, { { "Gear", c.leader, v = 0 }, { "Its Start / Stop", c.together and "For us as well" or "Not for us", v = c.together and 0 or 1 }, { "PLAY begins", BEGINS[kit.round(c.begin) + 1], v = c.begin / 2 }, { "All later", ms(c.offset), v = (c.offset + 100) / 200, centre = true } }, L.colours[1])
    return
  end
  local who = c.lead == "gear" and (c.heard ~= "" and c.heard or c.leader == "Any" and "Gear" or c.leader) or c.lead == "link" and "Ableton Link" or "MusicPI"
  kit.head(who .. " leads", c.link and (c.peers == 0 and "Link: nobody yet" or "Link: " .. kit.round(c.peers) .. (c.peers == 1 and " other" or " others")) or "")
  g.text(14, 104, 46, c.locked and string.format("%.1f", c.bpm) or "---", c.locked and L.text or L.soft, "left", true)
  g.text(160, 104, 14, "BPM", L.soft)
  -- The bar, one box per beat
  local beats = math.max(1, kit.round(c.bar))
  local now = c.locked and c.bars and math.floor(c.beat % c.bar) + 1 or 0
  local wide = math.min(44, 240 / beats)
  for i = 1, beats do
    local x = 224 + (i - 1) * wide
    if i == now then g.rect(x, 70, wide - 6, 34, L.colours[i == 1 and 2 or 1], 3) else g.rect(x, 70, wide - 6, 34, L.panel, 3); g.frame(x, 70, wide - 6, 34, L.line, 3, 1) end
  end
  local state = not c.locked and (c.lead == "gear" and "No clock is coming in. CLOCK SEND on over there?" or "")
    or c.waiting and "MusicPI begins on the next " .. (c.begin == 1 and "beat" or "bar") .. ". PLAY again takes it back."
    or c.slipped and "Same tempo, but off the beat, as it was started."
    or not c.bars and c.lead == "gear" and "The tempo is there, the beginning of the bar is not."
    or c.playing and "MusicPI plays." or "MusicPI stands still, the clock goes on."
  g.text(14, 134, 14, state, L.text, "left", false, 452)
  g.rect(14, 146, 452, 1, L.line)
  g.text(14, 168, 15, chosen.shown, L.text, "left", true, 452)
  wrapped(advice(c, chosen), 14, 188, 452, L.soft)
  kit.strip(2, { [5] = { "Instrument", chosen.shown, v = (M.row - 1) / math.max(1, #list - 1) }, [6] = not chosen.leads and { "Gets", MODES[kit.round(chosen.mode) + 1], v = chosen.mode / 2 } or nil,
    [7] = not chosen.all and not chosen.leads and { "Later", ms(chosen.offset), v = (chosen.offset + 100) / 200, centre = true } or nil }, L.colours[1])
end
return M
