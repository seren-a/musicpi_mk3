-- MIDI, beside the arpeggiator: NOTE RP, then the arrow to the right.
--   Pad       filters, remaps, echoes ... in front of the sound of the chosen pad
--   Lines     eight ways from an instrument on the table to the pads or to other gear
--   Controls  what a pedal or a button does here
-- pi.pipes(where) tells how it stands (0 the pad, 1 to 8 a line, -1 the controls),
-- pi.pipes(where, what, a, b, c) changes it, pi.pipe_kinds() is all there is to put in.
local kit, S = require "kit", require "state"
local M = { tab = 1, line = 1, row = {}, page = 1, pick = nil, kind = 1 }
local ROWS = 6
local max, min = math.max, math.min

local function where() return M.tab == 1 and 0 or M.tab == 2 and M.line or -1 end
local function read() return pi.pipes(where()) end
local function act(what, a, b, c) local ok = pi.pipes(where(), what, a or 0, b or 0, c or 0); pi.redraw(); return ok end
-- Everything as rows; a line has its two ends as well
local function rows(c)
  local r = {}
  if M.tab == 3 then for i, x in ipairs(c.rows) do r[i] = { control = x, n = i } end; return r end
  if M.tab == 2 then r[1] = { cap = "in" } end
  for i, p in ipairs(c.pipes) do r[#r + 1] = { pipe = p, n = i } end
  if M.tab == 2 then r[#r + 1] = { cap = "out" } end
  return r
end
local function key() return M.tab == 2 and "line" .. M.line or M.tab end
local function at(list) local n = kit.clamp(M.row[key()] or 1, 1, max(1, #list)); M.row[key()] = n; return list[n], n end
local function choose(n) M.row[key()], M.page, M.sure = n, 1, nil end
local function to(tab) M.tab, M.pick, M.page, M.sure = tab, nil, 1, nil; pi.redraw() end
function M.enter() M.pick, M.sure = nil, nil end
function M.show(tab) M.tab = tab end

function M.keys()
  if M.pick then return { "", "", "", "", "Add", "", "", "Cancel" } end
  local c = read()
  local list = rows(c)
  local r = at(list)
  local item = r and (r.pipe or r.control)
  local empty = M.tab == 1 and not c.possible
  return { (M.tab == 1 and "*" or "") .. "Pad", (M.tab == 2 and "*" or "") .. "Lines", (M.tab == 3 and "*" or "") .. "Controls",
    not empty and (r or M.tab == 3) and (c.learning and "*Learn" or "Learn") or "",
    empty and "" or "Add", item and (item.on and "*On" or "Off") or M.tab == 2 and (c.on and "*On" or "Off") or "",
    r and r.pipe and #r.pipe.params > 8 and "More " .. M.page .. " / 2" or M.tab == 2 and (c.pass and "*Also direct" or "Also direct") or "",
    item and (M.sure and "*Sure?" or "Remove") or "" }
end
local function add()
  if M.tab == 3 then if act("add") then choose(#read().rows) end; return end
  -- A pad has one channel and no clock, so what is about those is for lines
  M.kinds = {}
  for i, k in ipairs(pi.pipe_kinds()) do if M.tab == 2 or not (k.group == "Clock" or ("channels channel dispatch micro clock"):find(k.id, 1, true)) then k.n = i; M.kinds[#M.kinds + 1] = k end end
  M.kind = kit.clamp(M.kind, 1, #M.kinds)
  M.pick = #M.kinds > 0 or nil
end
local function put_in()
  local _, n = at(rows(read()))
  local after = M.tab == 2 and max(0, min(n - 1, #read().pipes)) or #read().pipes == 0 and 0 or n
  if act("add", M.kinds[M.kind].n, after) then choose(after + (M.tab == 2 and 2 or 1)) end
  M.pick = nil
end
function M.press(i)
  if M.pick then if i == 5 then put_in() else M.pick = nil end; pi.redraw(); return end
  local c, sure = read(), M.sure
  local r = at(rows(c))
  M.sure = nil
  if i <= 3 then to(i)
  elseif i == 4 then act("learn", r and r.n or 0)
  elseif i == 5 then add()
  elseif i == 6 then if r and r.n then act("on", r.n) else act("power") end
  elseif i == 7 then if r and r.pipe and #r.pipe.params > 8 then M.page = 3 - M.page else act("pass") end
  elseif i == 8 and r and r.n then if sure then act("remove", r.n) else M.sure = true end end
  pi.redraw()
end
function M.wheel(d, shift)
  if M.pick then M.kind = kit.clamp(M.kind + d, 1, #M.kinds); pi.redraw(); return end
  local list = rows(read())
  local r, n = at(list)
  if shift and r and r.pipe then if act("move", r.n, d) then choose(n + d) end
  else choose(kit.clamp(n + d, 1, max(1, #list))) end
  pi.redraw()
end
function M.push()
  if M.pick then put_in(); pi.redraw(); return end
  local r = at(rows(read()))
  if r and r.n then act("on", r.n) elseif r then act("power") else add(); pi.redraw() end
end
function M.arrow(d)
  if M.pick then M.pick = nil
  elseif M.tab == 2 and M.line + d >= 1 and M.line + d <= 8 then M.line, M.page, M.sure = M.line + d, 1, nil
  elseif M.tab == 1 and d < 0 then return S.go("arp")
  elseif M.tab == 3 and d > 0 then return S.go("sync")
  else local t = kit.clamp(M.tab + d, 1, 3); if t == 2 and M.tab ~= 2 then M.line = d > 0 and 1 or 8 end; to(t) end
  pi.redraw()
end

local function turn(what, turns, per) return kit.steps("pipes " .. what, turns, per or 12) end
function M.knob(i, turns)
  if M.pick then if i == 1 then M.wheel(turn("kind", turns, 20)) end; return end
  local c = read()
  local r = at(rows(c))
  if not r then return end
  if r.pipe then
    local k = (M.page - 1) * 8 + i
    local p = r.pipe.params[k]
    if not p then return end
    local span = p.high - p.low
    local n = turn("p" .. r.n .. "/" .. k, turns, span <= 3 and 6 or span <= 40 and 20 or span <= 200 and 90 or span / 6)
    if n ~= 0 then act("set", r.n, k, kit.clamp(p.value + n, p.low, p.high)) end
  elseif r.cap == "in" then
    if i == 1 then local n = turn("in", turns, 8); if n ~= 0 then act("in", n) end
    elseif i == 2 then local n = turn("ch", turns, 16); if n ~= 0 then act("channel", kit.clamp(c.channel + n, 0, 16)) end end
  elseif r.cap == "out" then if i == 1 then local n = turn("out", turns, 8); if n ~= 0 then act("out", n) end end
  else
    local x, n = r.control, 0
    if i == 1 then n = turn("type", turns, 6); if n ~= 0 then act("type", r.n, kit.clamp(x.type + n, 0, 2)) end
    elseif i == 2 then n = turn("number", turns, 60); if n ~= 0 then act("number", r.n, kit.clamp(x.number + n, 0, 128)) end
    elseif i == 3 then n = turn("cch", turns, 16); if n ~= 0 then act("channel", r.n, kit.clamp(x.channel + n, 0, 16)) end
    elseif i == 4 then n = turn("dev", turns, 8); if n ~= 0 then act("device", r.n, n) end
    elseif i == 5 then n = turn("action", turns, 20); if n ~= 0 then act("action", r.n, kit.clamp(x.action + n, 0, #c.actions - 1)) end
    elseif i == 6 then n = turn("target", turns, x.count > 20 and 40 or 16); if n ~= 0 then act("target", r.n, kit.clamp(x.target + n, 0, x.count)) end end
  end
end
function M.tick()
  if pi.time() - (M.seen or 0) > .1 then M.seen = pi.time(); local h = pi.pipes(-1).heard; if h ~= M.heard then M.heard = h; pi.redraw() end end
end

-- With a mouse: a click chooses, on the dot it switches
local function first(n, count) return kit.clamp(max(n - ROWS + 1, min(M.top or 1, n)), 1, max(1, count - ROWS + 1)) end
function M.area() return 0, 48, 480, 180 end
function M.pointer(what, x, y, amount)
  if what == "wheel" then M.wheel(amount > 0 and -1 or 1); return end
  if what ~= "down" then return end
  local n = (M.top or 1) + (y - 48) // 30
  if M.pick then if n <= #M.kinds then M.kind = math.floor(n) end; pi.redraw(); return end
  local list = rows(read())
  if not list[n] then return end
  choose(math.floor(n))
  if x < 34 then M.push() end
  pi.redraw()
end

local function wrapped(text, x, y, width, colour)
  local line = ""
  for word in text:gmatch("%S+") do
    if #line + #word + 1 > width then g.text(x, y, 14, line, colour); y, line = y + 19, word else line = line == "" and word or line .. " " .. word end
  end
  g.text(x, y, 14, line, colour)
  return y
end
local function knobs(c, r)
  local k = {}
  if not r then return k end
  if r.pipe then
    for i = 1, 8 do
      local p = r.pipe.params[(M.page - 1) * 8 + i]
      if p then k[i] = { p.name, p.text, v = p.high > p.low and (p.value - p.low) / (p.high - p.low) or 0, centre = p.low < 0 } end
    end
  elseif r.cap == "in" then k[1] = { "From", c.input == "" and "Nothing" or c.input, v = 0 }; k[2] = { "Channel", c.channel == 0 and "All" or c.channel, v = c.channel / 16 }
  elseif r.cap == "out" then k[1] = { "To", c.output, v = 0 }
  else
    local x = r.control
    k = { { "When", x.kind, v = x.type / 2 }, { "Number", x.shown, v = x.number / 128 }, { "Channel", x.channel == 0 and "All" or x.channel, v = x.channel / 16 }, { "From", x.device == "" and "Anything" or x.device, v = 0 },
      { "Does", x.does, v = x.action / (#c.actions - 1) }, x.count > 0 and { "Which", x.target == 0 and "Its number" or x.target, v = x.target / x.count } or nil }
  end
  return k
end
local function short(text, n) return #text > n and text:sub(1, n - 1) .. "." or text end

function M.draw(side)
  local L, c = kit.look(), read()
  if M.pick then
    if side == 1 then
      kit.head("Add to the " .. (M.tab == 1 and "pad" or "line"), M.kind .. " / " .. #M.kinds)
      M.top = first(M.kind, #M.kinds)
      for i = 0, ROWS - 1 do
        local k = M.kinds[M.top + i]
        if k then
          local y = 48 + i * 30
          if M.top + i == M.kind then kit.row(0, y, 474, 29) end
          g.text(16, y + 19, 15, k.name, L.text, "left", M.top + i == M.kind, 290); g.text(466, y + 19, 12, k.group, L.soft, "right")
        end
      end
      kit.strip(1, { { "Browse", M.kinds[M.kind].group, v = (M.kind - 1) / (#M.kinds - 1) } }, L.colours[1])
    else
      local k = M.kinds[M.kind]
      kit.head(k.name, k.group)
      wrapped(k.about, 16, 80, 56, L.text)
      kit.strip(2, {}, L.colours[1])
    end
    return
  end
  local list = rows(c)
  local r, n = at(list)
  if side == 1 then
    if M.tab == 1 then kit.head("MIDI: " .. c.place .. (c.name ~= "" and " " .. c.name or ""), "In front of the sound")
    elseif M.tab == 2 then kit.head("MIDI line " .. M.line, c.on and "On" or c.input == "" and "Not in use" or "Off")
    else kit.head("Pedals and buttons", #list == 0 and "" or #list .. (#list == 1 and " control" or " controls")) end
    M.top = first(n, #list)
    for i = 0, ROWS - 1 do
      local q = list[M.top + i]
      if q then
        local y = 48 + i * 30
        if M.top + i == n then kit.row(0, y, 474, 29) end
        local item = q.pipe or q.control
        local on = item and item.on or q.cap and c.on
        if on then g.circle(18, y + 14, 6, L.colours[1]) else g.circle(18, y + 14, 6, L.soft, 1.5) end
        local name, right = "", ""
        if q.pipe then name, right = q.pipe.name, q.pipe.params[1] and q.pipe.params[1].name .. " " .. q.pipe.params[1].text or ""
        elseif q.cap == "in" then name = c.input == "" and "From: nothing yet" or "From: " .. c.input; right = c.input ~= "" and not c.there and "Not connected" or c.channel == 0 and "All channels" or "Channel " .. c.channel
        elseif q.cap == "out" then name = c.output == "Pads" and "To: the pads" or "To: " .. c.output; right = c.out_there == false and "Not connected" or ""
        else
          local x = q.control
          name = x.kind .. " " .. x.shown .. " > " .. x.does .. (x.count > 0 and (x.target == 0 and ", its number" or " " .. x.target) or "")
          right = x.device == "" and "" or short(x.device, 16)
        end
        g.text(36, y + 19, 15, name, on and L.text or L.soft, "left", on, right == "" and 420 or 300); g.text(466, y + 19, 12, right, L.soft, "right", false, 130)
      end
    end
    if #list == 0 then
      if M.tab == 3 then g.text(240, 120, 16, "D4 Learn, then step on the pedal", L.text, "center", true); g.text(240, 146, 14, "It comes up here, and knob 5 chooses what it does.", L.soft, "center")
      elseif not c.possible then g.text(240, 130, 16, "This pad is empty", L.text, "center", true); g.text(240, 154, 14, "BROWSER puts a sound on it first.", L.soft, "center")
      else g.text(240, 120, 16, "Nothing in between", L.text, "center", true); g.text(240, 146, 14, "D5 Add: filters, remaps, echoes, chords ...", L.soft, "center") end
    end
    kit.strip(1, knobs(c, r), L.colours[1])
    return
  end
  local head = r and (r.pipe and r.pipe.name or r.cap == "in" and "Where it comes from" or r.cap == "out" and "Where it goes" or r.control and "Control " .. r.n) or "MIDI"
  kit.head(c.learning and "Learn: play or step on it now" or head, r and r.pipe and r.pipe.group or "")
  local y = 70
  if r and r.pipe then y = wrapped(r.pipe.about, 12, y, 62, L.text)
  elseif r and r.cap == "in" then y = wrapped(c.pass and "Also direct is on: what is played also goes its usual way." or "What comes in here goes through this line only. Also direct sends it its usual way as well.", 12, y, 62, L.text)
  elseif r and r.cap == "out" then y = wrapped("The pads, an instrument, or a bus that a line below listens to.", 12, y, 62, L.text)
  elseif r and r.control then y = wrapped(r.control.count > 0 and r.control.target == 0 and "Program 1 is " .. r.control.does .. " 1, program 2 is 2 ... With one row like this a whole pedal board is done." or "A program change or a note counts when it comes, a CC from 64 on.", 12, y, 62, L.text) end
  -- What came by, the latest at the top
  if M.tab > 1 then
    for i = 1, min(#c.seen, (222 - y - 14) // 17) do
      local s, yy = c.seen[i], y + 14 + i * 17
      local ink = s.ago < 1 and L.text or L.soft
      g.text(12, yy, 12, s.out and "OUT" or "IN", s.out and L.colours[1] or ink, "left", true); g.text(48, yy, 12, s.text, ink, "left", false, 240); g.text(470, yy, 12, short(s.device, 26), L.soft, "right")
    end
    if #c.seen == 0 then g.text(12, y + 34, 13, "Nothing has come in yet.", L.soft) end
  end
  kit.strip(2, knobs(c, r), L.colours[1])
end
return M
