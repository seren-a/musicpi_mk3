-- MIDI instruments over Bluetooth. bluetooth.state() tells what is there,
-- bluetooth.run(action, path) asks for something.
local kit = require "kit"
local M = { row = 1, turn = 0 }
local ROWS = 8
local icon = "l12,3,12,21 l12,3,17,8 l17,8,7,16 l12,21,17,16 l17,16,7,8"

local function list() return bluetooth.state().devices or {} end
local function chosen()
  local all = list()
  M.row = math.max(1, math.min(M.row, #all))
  return all[M.row], all
end

function M.enter() if #list() == 0 then bluetooth.run("scan") end end
function M.keys()
  local s, p = bluetooth.state(), chosen()
  return { s.scanning and "*Search" or "Search", s.offered and "*Be found" or "Be found", "", "Sync",
    p and not p.busy and (p.connected and "Disconnect" or "Connect") or "", p and p.known and (M.sure == p.path and "*Really?" or "Forget") or "", "", "Close" }
end
function M.press(i)
  local p = chosen()
  if i == 1 then bluetooth.run(bluetooth.state().scanning and "stop" or "scan")
  elseif i == 2 then bluetooth.run(bluetooth.state().offered and "hide" or "offer")
  elseif i == 4 then require("state").go("sync")
  elseif i == 5 and p then bluetooth.run(p.connected and "disconnect" or "connect", p.path)
  elseif i == 6 and p then
    if M.sure == p.path then M.sure = nil; bluetooth.run("forget", p.path) else M.sure = p.path end
  elseif i == 8 then
    if bluetooth.state().scanning then bluetooth.run("stop") end
    pi.command("close")
  end
  pi.redraw()
end
local function move(d) M.row = math.max(1, math.min(#list(), M.row + d)); M.sure = nil; pi.redraw() end
function M.wheel(d) move(d) end
function M.knob(i, turns)
  if i ~= 1 then return end
  local n = kit.steps("bluetooth", turns, 24)
  if n ~= 0 then move(n) end
end

function M.draw(side)
  local L, s = kit.look(), bluetooth.state()
  local p, all = chosen()
  if side == 1 then
    kit.head("Bluetooth MIDI", s.scanning and "Searching ..." or #all == 1 and "1 device" or #all .. " devices")
    if s.message ~= "" then g.text(240, #all == 0 and 128 or 264, 13, s.message, 0xffb454, "center", true, 460) end
    if #all == 0 then
      if s.message == "" then
        g.text(240, 128, 16, s.scanning and "Looking for instruments near you" or "No instrument found", L.text, "center", true)
        g.text(240, 152, 14, "Switch on Bluetooth MIDI on the instrument, then Search.", L.soft, "center")
      end
      return
    end
    local first = math.max(1, math.min(M.row - 3, #all - ROWS + 1))
    for i = 0, ROWS - 1 do
      local d = all[first + i]
      if d then
        local y, on = 48 + i * 27, first + i == M.row
        if on then kit.row(0, y, 480, 27) end
        kit.icon(10, y + 3, 21, icon, d.midi and L.colours[1] or L.soft, on and (L.row or L.high) or L.bg)
        g.text(42, y + 19, 15, d.name, (on or d.connected) and L.text or L.soft, "left", true, 260)
        g.text(468, y + 19, 13, d.busy and "..." or d.failed and "Failed" or d.connected and "Connected" or d.known and "Known" or "", d.failed and 0xffb454 or on and L.text or L.colours[1], "right", true, 150)
      end
    end
    return
  end
  kit.head(p and p.name or "", p and p.address or "", p and p.failed and 0xffb454 or nil)
  if s.offered then
    g.rect(0, 232, 480, 40, L.panel)
    g.text(14, 249, 14, s.used and "Somebody is connected to MusicPI." or "MusicPI can be found as a Bluetooth instrument.", L.text, "left", true, 452)
    g.text(14, 265, 12, "On the iPad, Mac or in the WIDI app choose \"MusicPI\" there.", L.soft, "left", false, 452)
  end
  if not p then return end
  kit.icon(14, 62, 54, icon, p.midi and L.colours[1] or L.soft, L.bg)
  g.text(84, 82, 17, p.status ~= "" and #p.status < 40 and p.status or p.connected and "Connected" or p.failed and "That did not work" or "Not connected", L.text, "left", true, 380)
  local near = p.signal > -60 and "Strong signal" or p.signal > -80 and "Medium signal" or p.signal > -127 and "Weak signal" or ""
  g.text(84, 104, 14, near, L.soft)
  local y = 146
  local function say(text, colour)
    local line = ""
    for w in text:gmatch("%S+") do
      local try = line == "" and w or line .. " " .. w
      if g.width(try, 14) > 450 then g.text(14, y, 14, line, colour or L.soft); y = y + 19; line = w else line = try end
    end
    g.text(14, y, 14, line, colour or L.soft); y = y + 25
  end
  if #p.status >= 40 then say(p.status, L.text) end
  if p.connected and p.midi and not p.failed then
    say("Plays the active instrument, channel 10 the pads.")
    say("For its clock: D4 Sync.")
    say("It comes back by itself next time.")
  elseif not p.midi then say("This device has not said that it knows MIDI. It may still work.") end
end
return M
