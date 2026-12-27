--[[ =========================================================================
  seren.a ✧ MusicPI Remote · Root-Skript (TouchOSC 2, iPad quer)
  -------------------------------------------------------------------------
  Verbindung: OSC-Verbindung 1 (UDP), Host = Pi, Send Port 9000, Receive Port 9001.
  Gegenstelle: RemoteControl.cpp in der MusicPI-DAW. Protokoll: PROTOKOLL.md
========================================================================= ]]
local CFG = {
  conn = 1,             -- OSC-Verbindung in TouchOSC (1–5)
  replyPort = 9001,     -- = Receive Port in TouchOSC
  xyYUp = true,         -- XY: y = 1 oben. Reagiert Ziehen senkrecht verkehrt -> false
  holdMs = 400,         -- so lange nach dem Ziehen werden Rückmeldungen ignoriert
  doubleMs = 320,
}
local N = 16
local MAIN, EQ = { 16, 200, 920, 808 }, { 16, 200, 920, 520 }
local BACK, FRONT = 130, 712
local C1 = { 0.878, 0.498, 0.741 }   -- Orchidee
local C2 = { 1.000, 0.310, 0.561 }   -- Hot Pink
local C3 = { 1.000, 0.812, 0.878 }   -- Rosé
local C4 = { 0.663, 0.435, 0.769 }   -- Beere
local COL = { C1, C2, C3, C4 }
local TXT, DIM, PANEL2, DARK = { 0.953, 0.902, 0.941 }, { 0.718, 0.584, 0.706 }, { 0.169, 0.098, 0.188 }, { 0.141, 0.063, 0.122 }
local HOTTEST = { 1, 0.23, 0.23 }

local floor, abs, min, max = math.floor, math.abs, math.min, math.max
local function clamp(v, a, b) if v < a then return a elseif v > b then return b end return v end
local function ms() return getMillis() end
local function colOf(i) return COL[(i - 1) % 4 + 1] end

--------------------------------------------------------------------------
-- Zustand
--------------------------------------------------------------------------
local st = { n = 0, source = 0, sel = 1, group = 0, filled = 0, names = {}, pan = {}, gain = {}, flags = {}, depth = {}, level = {},
             room = {}, eq = nil, curve = {}, master = {}, mgain = 0, playing = false, rec = false, bpm = 120, pos = '1.1',
             info = {}, meters = {}, spec = {} }
local page = 1
local lastRx, lastHello, first = -1e9, -1e9, true
local held, downAt, tapAt = {}, {}, {}
local grab = nil                 -- was auf der Bühne / im EQ gerade gezogen wird
local dirty = true
local shown = {}                 -- letzte Ausgabe je Element: nur Änderungen schreiben

local ctl = {}
local function C(name)
  local c = ctl[name]
  if c == nil then c = root:findByName(name, true); if c then ctl[name] = c end end
  return c
end
local function setText(name, s) if shown['t' .. name] ~= s then shown['t' .. name] = s; local c = C(name); if c then c.values.text = s end end end
local function setVisible(name, v) if shown['v' .. name] ~= v then shown['v' .. name] = v; local c = C(name); if c then c.visible = v end end end
local function setColor(name, rgb, a)
  a = a or 1
  local key = floor(rgb[1] * 255) * 16777216 + floor(rgb[2] * 255) * 65536 + floor(rgb[3] * 255) * 256 + floor(a * 255)
  if shown['c' .. name] == key then return end
  shown['c' .. name] = key
  local c = C(name); if c then c.color = Color(rgb[1], rgb[2], rgb[3], a) end
end
local function setTextColor(name, rgb)
  if shown['x' .. name] == rgb then return end
  shown['x' .. name] = rgb
  local c = C(name); if c then c.textColor = Color(rgb[1], rgb[2], rgb[3], 1) end
end
local function setFrame(name, x, y, w, h)
  x, y, w, h = floor(x + 0.5), floor(y + 0.5), floor(w + 0.5), floor(h + 0.5)
  local key = x .. ',' .. y .. ',' .. w .. ',' .. h
  if shown['f' .. name] == key then return end
  shown['f' .. name] = key
  local c = C(name); if c then c.frame = Rectangle(x, y, w, h) end
end
local function setFader(name, x)
  local c = C(name)
  if not c or c.values.touch or (held[name] and ms() - held[name] < CFG.holdMs) then return end
  if abs((c.values.x or 0) - x) > 0.0005 then c.values.x = x end
end
local function send(path, ...)
  local args = { ... }
  local list = {}
  for i = 1, #args do
    local v = args[i]
    list[i] = (type(v) == 'string') and { tag = 's', value = v } or { tag = 'f', value = v }
  end
  local conns = {}
  for i = 1, 5 do conns[i] = (i == CFG.conn) end
  sendOSC({ path, list }, conns)
end

--------------------------------------------------------------------------
-- Regler: Name -> Umrechnung, Anzeige, Senden
--------------------------------------------------------------------------
local function lin(a, b) return { to = function(x) return a + (b - a) * x end, from = function(v) return clamp((v - a) / (b - a), 0, 1) end } end
local function log(a, b) local k = math.log(b / a)
  return { to = function(x) return a * math.exp(k * x) end, from = function(v) return clamp(math.log(max(v, 1e-6) / a) / k, 0, 1) end } end
local GAIN = {   -- oben fein (-30..+6 dB auf drei Vierteln), unten grob
  to = function(x) if x <= 0.005 then return -100 elseif x < 0.25 then return -60 + x * 120 else return -30 + (x - 0.25) * 48 end end,
  from = function(v) if v <= -60 then return 0 elseif v < -30 then return (v + 60) / 120 else return clamp(0.25 + (v + 30) / 48, 0, 1) end end,
}
local function sgn(v) if v <= -99 then return '-∞' end if abs(v) < 0.05 then return '0.0' end return string.format('%+.1f', v) end
local function fDb(v) return sgn(v) .. (v <= -99 and '' or ' dB') end
local function fPan(v) local p = floor(abs(v) * 100 + 0.5); if p == 0 then return 'mitte' end return (v < 0 and 'L ' or 'R ') .. p end
local function fHz(v) if v >= 1000 then return string.format('%.2f kHz', v / 1000) end return string.format('%.0f Hz', v) end
local function fPct(v) return string.format('%.0f %%', v) end
local function fMs(v) return string.format('%.0f ms', v) end
local function fRatio(v) return string.format('%.1f : 1', v) end
local function fQ(v) return string.format('%.2f', v) end

local P = {}        -- Name -> { map, fmt, get, set, default, text }
local function param(i) return function() return st.master[i + 1] end, function(v) st.master[i + 1] = v; send('/master/set', i, v) end end
local function addMaster(name, i, map, fmt, default, text)
  local g, s = param(i); P[name] = { map = map, fmt = fmt, get = g, set = s, default = default, text = text or name .. '_txt', page = 4 }
end
local function chan(list, path) return function() return st[list][st.sel] end, function(v) st[list][st.sel] = v; send(path, st.sel - 1, v) end end
do
  local g, s = chan('pan', '/ch/pan'); P.s_pan = { map = lin(-1, 1), fmt = fPan, get = g, set = s, default = 0, page = 1 }
  g, s = chan('gain', '/ch/gain'); P.s_gain = { map = GAIN, fmt = fDb, get = g, set = s, default = 0, page = 1 }
  g, s = chan('depth', '/ch/depth'); P.s_depth = { map = lin(0, 100), fmt = fPct, get = g, set = s, page = 1 }
  P.room_size = { map = lin(0, 100), fmt = fPct, get = function() return st.room[1] end, set = function(v) st.room[1] = v; send('/room/size', v) end, page = 1 }
  P.room_decay = { map = log(0.2, 6), fmt = function(v) return string.format('%.2f s', v) end, get = function() return st.room[2] end, set = function(v) st.room[2] = v; send('/room/decay', v) end, page = 1 }
  for i = 1, N do
    P['c' .. i .. '_pan'] = { map = lin(-1, 1), fmt = fPan, default = 0, text = 'c' .. i .. '_pantxt', page = 2,
      get = function() return st.pan[i] end, set = function(v) st.pan[i] = v; send('/ch/pan', i - 1, v) end }
    P['c' .. i .. '_gain'] = { map = GAIN, fmt = sgn, default = 0, text = 'c' .. i .. '_db', page = 2,
      get = function() return st.gain[i] end, set = function(v) st.gain[i] = v; send('/ch/gain', i - 1, v) end }
  end
  for b = 1, 4 do
    local function eqv(offset, path, start)
      return function() return st.eq and st.eq[offset + b] end,
             function(v) if st.eq then st.eq[offset + b] = v end; send(path, b - 1, v) end
    end
    g, s = eqv(0, '/eq/freq'); P['e_freq' .. b] = { map = log(20, 20000), fmt = fHz, get = g, set = s, page = 3, empty = ({ 80, 400, 3000, 9000 })[b] }
    g, s = eqv(4, '/eq/gain'); P['e_gain' .. b] = { map = lin(-20, 20), fmt = fDb, get = g, set = s, default = 0, page = 3, empty = 0 }
    g, s = eqv(8, '/eq/q'); P['e_q' .. b] = { map = log(0.1, 4), fmt = fQ, get = g, set = s, page = 3, empty = 0.5 }
    local base = 4 + (b - 1) * 6
    addMaster('mb' .. b .. '_thr', base, lin(-60, 0), function(v) return string.format('%.1f', v) end)
    addMaster('mb' .. b .. '_rat', base + 1, log(1, 20), fRatio)
    addMaster('mb' .. b .. '_mak', base + 4, lin(-12, 12), sgn, 0)
  end
  addMaster('co_thr', 29, lin(-48, 0), fDb); addMaster('co_drv', 31, lin(0, 100), fPct); addMaster('co_mix', 32, lin(0, 100), fPct, 100)
  addMaster('li_gain', 34, lin(0, 18), fDb, 0); addMaster('li_ceil', 35, lin(-12, 0), fDb, -1); addMaster('li_rel', 36, log(10, 1000), fMs)
  P.ma_gain = { map = GAIN, fmt = fDb, get = function() return st.mgain end, set = function(v) st.mgain = v; send('/master/gain', v) end, default = 0, page = 4 }
end
local ON = { mb_on = 0, co_on = 28, li_on = 33, mb1_on = 9, mb2_on = 15, mb3_on = 21, mb4_on = 27 }

--------------------------------------------------------------------------
-- Bühne
--------------------------------------------------------------------------
local function spread(t) return MAIN[3] * (0.48 - 0.2 * t) end
local function place(pan, depth)                 -- -> x, y in Bildschirmkoordinaten
  local t = clamp((depth or 0) / 100, 0, 1)
  return MAIN[1] + MAIN[3] / 2 + (pan or 0) * spread(t) * 0.88, MAIN[2] + FRONT - (FRONT - BACK) * t, t
end
local function unplace(x, y)
  local t = clamp((MAIN[2] + FRONT - y) / (FRONT - BACK), 0, 1)
  return clamp((x - MAIN[1] - MAIN[3] / 2) / (spread(t) * 0.88), -1, 1), t * 100
end
local function finger(name, area)
  local c = C(name)
  local y = CFG.xyYUp and (1 - c.values.y) or c.values.y
  return area[1] + c.values.x * area[3], area[2] + y * area[4]
end
local function hasDepth() return st.source ~= 2 end

local function eqPoint(b)
  local f = P['e_freq' .. b].get() or P['e_freq' .. b].empty
  local g = P['e_gain' .. b].get() or 0
  return EQ[1] + EQ[3] * P['e_freq' .. b].map.from(f), EQ[2] + EQ[4] / 2 - g / 20 * EQ[4] / 2
end

local function startGrab(name)                   -- ein Bild nach dem Berühren: dann stimmen x und y
  local best, bd
  if name == 'stage_xy' then
    local fx, fy = finger(name, MAIN)
    for i = 1, st.n do
      local x, y = place(st.pan[i], hasDepth() and st.depth[i] or 0)
      local d = (x - fx) ^ 2 + (y - fy) ^ 2
      if i == st.sel then d = max(0, d - 900) end -- liegen mehrere übereinander, gilt die gewählte
      if not bd or d < bd then best, bd = i, d end
    end
    if best and bd < 80 * 80 then
      if best ~= st.sel then st.sel = best; send('/select', best - 1) end
    else best = st.sel end                       -- daneben getippt: die gewählte Quelle folgt der Bewegung
    if not best or best > st.n then return end
    local x, y = place(st.pan[best], hasDepth() and st.depth[best] or 0)
    grab = { name = name, i = best, dx = x - fx, dy = y - fy }
  else
    local fx, fy = finger(name, EQ)
    for b = 1, 4 do
      local x, y = eqPoint(b)
      local d = (x - fx) ^ 2 + (y - fy) ^ 2
      if not bd or d < bd then best, bd = b, d end
    end
    if bd > 90 * 90 then return end
    local x, y = eqPoint(best)
    grab = { name = name, i = best, dx = x - fx, dy = y - fy }
  end
  dirty = true
end

local function moveGrab()
  if not grab then return end
  local c = C(grab.name)
  if not c.values.touch then grab = nil; return end
  local fx, fy = finger(grab.name, grab.name == 'stage_xy' and MAIN or EQ)
  if grab.fx == fx and grab.fy == fy then return end
  local started = grab.fx ~= nil
  grab.fx, grab.fy = fx, fy
  if not started then return end                 -- antippen allein verschiebt nichts
  local x, y, i = fx + grab.dx, fy + grab.dy, grab.i
  if grab.name == 'stage_xy' then
    local pan, depth = unplace(x, y)
    if abs(pan) < 0.02 then pan = 0 end
    if pan ~= st.pan[i] then st.pan[i] = pan; held['pan' .. i] = ms(); send('/ch/pan', i - 1, pan) end
    if hasDepth() and abs(depth - (st.depth[i] or 0)) > 0.05 then st.depth[i] = depth; held['depth' .. i] = ms(); send('/ch/depth', i - 1, depth) end
  else
    local f = P['e_freq' .. i].map.to(clamp((x - EQ[1]) / EQ[3], 0, 1))
    local g = clamp(-(y - EQ[2] - EQ[4] / 2) / (EQ[4] / 2) * 20, -20, 20)
    if abs(g) < 0.3 then g = 0 end
    held.eq = ms(); P['e_freq' .. i].set(f); P['e_gain' .. i].set(g)
  end
  dirty = true
end

--------------------------------------------------------------------------
-- Zeichnen
--------------------------------------------------------------------------
local function online() return ms() - lastRx < 3000 end
local function bit(v, b) return floor((v or 0) / b) % 2 == 1 end
local function lvl(v) return clamp(((v or -100) + 60) / 60, 0, 1) end
local function pill(name, on, rgb)
  setColor(name .. '_bg', on and (rgb or C1) or PANEL2)
  setTextColor(name .. '_lbl', on and DARK or TXT)
end

local function renderHeader()
  for i = 1, 4 do pill('pg' .. i, page == i) end
  for i = 0, 2 do pill('src' .. i, st.source == i, C4) end
  for g = 0, 7 do
    local there = bit(st.filled, 2 ^ g)
    pill('grp' .. g, there and st.group == g and st.source == 0, C2)
    if not (there and st.group == g and st.source == 0) then setTextColor('grp' .. g .. '_lbl', there and TXT or DIM) end
    setColor('grp' .. g .. '_bg', (there and st.group == g and st.source == 0) and C2 or PANEL2, there and 1 or 0.35)
  end
  pill('play', st.playing, C3); pill('rec', st.rec, C2)
  if not st.rec then setTextColor('rec_lbl', C2) end
  setText('bpm', string.format('%.1f', st.bpm)); setText('pos', st.pos)
  setText('status', online() and (st.n == 0 and 'verbunden ♡ hier ist noch nichts geladen' or 'verbunden ♡') or 'sucht den music pi …')
  setTextColor('status', online() and C1 or C2)
  for i = 1, N do
    local n, there = 'sel' .. i, i <= st.n
    setColor(n .. '_bg', there and colOf(i) or PANEL2, there and (i == st.sel and 1 or 0.45) or 0.35)
    setVisible(n .. '_ring', there and i == st.sel)
    setTextColor(n .. '_num', i == st.sel and DARK or TXT); setTextColor(n .. '_name', i == st.sel and DARK or TXT)
    setText(n .. '_name', st.names[i] or '')
    setVisible(n .. '_num', there)
  end
end

local function renderFaders()
  for name, p in pairs(P) do
    if p.page == page then
      local v = p.get()
      if v == nil then v = p.empty end
      if v ~= nil then setFader(name, p.map.from(v)); setText(p.text or name .. '_txt', p.fmt(v))
      else setText(p.text or name .. '_txt', '–') end
    end
  end
end

local function renderStage()
  local s, there = st.sel, st.sel <= st.n
  setText('det_num', there and tostring(s) or ''); setText('det_name', there and (st.names[s] or '') or '–')
  setColor('det_chip', there and colOf(s) or PANEL2)
  local far = there and hasDepth() and bit(st.flags[s], 4)
  setText('det_v1', there and fPan(st.pan[s] or 0) or '–')
  setText('det_v2', far and st.info[1] and string.format('%.1f m', st.info[1]) or (there and hasDepth() and 'ganz vorn' or '–'))
  setText('det_v3', far and st.info[2] and st.info[2] < 90 and string.format('%+.1f dB', st.info[2]) or '–')
  if not hasDepth() then setText('s_depth_txt', 'nur für einzelne sounds') end
  pill('s_mute', there and bit(st.flags[s], 1), C2); pill('s_solo', there and bit(st.flags[s], 2), C3)
  if st.room[3] then
    setText('room_lbl', string.format('raum %.0f × %.0f m', st.room[3], st.room[3] * 0.75))
    for i = 0, 4 do setText('m' .. i, string.format('%.1f m', st.room[4 + i])) end
  end
end

local function renderDots()                      -- jedes Bild: Pegel und Bewegung
  local sx, sy = place(st.pan[st.sel], hasDepth() and st.depth[st.sel] or 0)
  local under = 0                                -- was genau unter der gewählten Quelle liegt, wird nur gezählt
  local function covered(i)
    if i == st.sel or st.sel > st.n then return false end
    local x, y = place(st.pan[i], hasDepth() and st.depth[i] or 0)
    return abs(x - sx) < 12 and abs(y - sy) < 12
  end
  for i = 1, st.n do if covered(i) then under = under + 1 end end
  for i = 1, N do
    local n = 'd' .. i
    if i > st.n or covered(i) then setVisible(n, false)
    else
      local x, y, t = place(st.pan[i], hasDepth() and st.depth[i] or 0)
      local muted, size, l = bit(st.flags[i], 1), 58 - 24 * t, lvl(st.level[i])
      local glow, c = size + 18 + l * (74 - 20 * t), colOf(i)
      setFrame(n, x - 75, y - 200 - 75, 150, 150)
      setFrame(n .. '_glow', 75 - glow / 2, 75 - glow / 2, glow, glow); setColor(n .. '_glow', c, muted and 0.05 or 0.10 + 0.45 * l)
      setFrame(n .. '_dot', 75 - size / 2, 75 - size / 2, size, size); setColor(n .. '_dot', c, muted and 0.3 or 0.95 - 0.25 * t)
      setFrame(n .. '_ring', 75 - size / 2 - 6, 75 - size / 2 - 6, size + 12, size + 12); setVisible(n .. '_ring', i == st.sel)
      setFrame(n .. '_name', 0, 75 + size / 2 + 5, 150, 20); setText(n .. '_name', (st.names[i] or '') .. (i == st.sel and under > 0 and '  +' .. under or ''))
      setVisible(n, true)
    end
  end
  local l = st.sel <= st.n and lvl(st.level[st.sel]) or 0
  setFrame('det_lvl', 972, 108, 358 * l, 12); setColor('det_lvl', l > 0.95 and HOTTEST or C1)
end

local function renderMixer()
  for i = 1, N do
    local n, there = 'c' .. i, i <= st.n
    for _, part in ipairs({ '_pan', '_gain', '_col', '_mbg', '_lvl', '_mute', '_mute_bg', '_mute_lbl', '_solo', '_solo_bg', '_solo_lbl' }) do setVisible(n .. part, there) end
    setColor(n .. '_bg', { 0.110, 0.059, 0.118 }, there and 1 or 0.4)
    setText(n .. '_name', there and st.names[i] or '')
    if there then
      setColor(n .. '_col', colOf(i))
      pill(n .. '_mute', bit(st.flags[i], 1), C2); pill(n .. '_solo', bit(st.flags[i], 2), C3)
    else setText(n .. '_pantxt', ''); setText(n .. '_db', '') end
  end
end
local function renderMixerLevels()
  for i = 1, st.n do
    local l = GAIN.from(st.level[i] or -100)
    setFrame('c' .. i .. '_lvl', 16 + (i - 1) * 83.4 + 58, 116 + 520 * (1 - l), 12, 520 * l)
    setColor('c' .. i .. '_lvl', (st.level[i] or -100) > -1 and HOTTEST or colOf(i))
  end
end

local function renderEq()
  local s, there = st.sel, st.sel <= st.n
  setText('eq_num', there and tostring(s) or ''); setText('eq_name', there and (st.names[s] or '') or '–')
  setColor('eq_chip', there and colOf(s) or PANEL2)
  setText('eq_state', not there and 'nichts gewählt' or st.eq and '' or 'noch kein eq auf diesem kanal.\nbeim ersten anfassen kommt er dazu.')
  for i = 1, 64 do
    local g = clamp(st.curve[i] or 0, -20, 20)
    local y = EQ[4] / 2 - g / 20 * EQ[4] / 2
    local top, h = min(y, EQ[4] / 2), max(3, abs(y - EQ[4] / 2))
    setFrame('q' .. i, EQ[1] + (i - 1) * EQ[3] / 64, top, EQ[3] / 64 - 1, h)
    setColor('q' .. i, g >= 0 and C1 or C4, 0.35 + 0.65 * min(1, abs(g) / 12))
  end
  for b = 1, 4 do
    local x, y = eqPoint(b)
    setFrame('h' .. b, x - 32, y - 200 - 32, 64, 64)
    setVisible('h' .. b .. '_ring', grab ~= nil and grab.name == 'eq_xy' and grab.i == b)
    setVisible('h' .. b, there)
  end
end

local function num(v, d) if not v or v < -99 then return '–' end return string.format(d or '%.1f', v) end
local function renderMeters()
  local m = st.meters
  for i, s in ipairs({ 'L', 'R' }) do
    local v, h = lvl(m[8 + i]), lvl(m[10 + i])
    setFrame('m' .. s, 716, i == 1 and 82 or 95, 300 * v, 9); setColor('m' .. s, (m[8 + i] or -100) > -1 and HOTTEST or C1)
    setFrame('m' .. s .. 'h', 716 + 297 * h, i == 1 and 82 or 95, 3, 9)
  end
  setText('sum', 'LUFS-S ' .. num(m[5]) .. '   ·   TP ' .. num(m[1]))
  if page ~= 4 then return end
  for i, n in ipairs({ 'tp', 'pk', 'rms', 'lm', 'ls', 'lw', 'li', 'lra' }) do setText('v_' .. n, num(m[i])) end
  setTextColor('v_tp', (m[1] or -100) > -1 and HOTTEST or TXT)
  for b = 1, 4 do
    local r = max(0, m[13 + b] or 0)
    setFrame('mb' .. b .. '_gr', 16 + (b - 1) * 233 + 110.5 - 11, 418, 22, clamp(r / 24, 0, 1) * 264)
    setText('mb' .. b .. '_gr_txt', r > 0.05 and string.format('-%.1f', r) or '0')
  end
  for i, n in ipairs({ 'co', 'li' }) do
    local r = max(0, m[21 + i] or 0)
    setFrame(n .. '_gr', i == 1 and 968 or 1159, 402, 175 * clamp(r / 12, 0, 1), 14)
    setText(n .. '_gr_txt', r > 0.05 and string.format('-%.1f dB', r) or '0 dB')
  end
  for i = 1, 64 do
    local h = clamp(((st.spec[i] or -120) + 72) / 72, 0, 1) * 296
    setFrame('s' .. i, 22 + (i - 1) * 908 / 64, 308 - h, 908 / 64 - 2, max(2, h))
  end
end
local function renderMaster() for n, i in pairs(ON) do pill(n, (st.master[i + 1] or 0) >= 0.5, n:sub(1, 2) == 'li' and C2 or n:sub(1, 3) == 'mb_' and C4 or C1) end end

local function render()
  renderHeader(); renderFaders()
  if page == 1 then renderStage() elseif page == 2 then renderMixer() elseif page == 3 then renderEq() else renderMaster() end
end

--------------------------------------------------------------------------
-- Eingaben
--------------------------------------------------------------------------
local function setPage(p)
  page = p
  for i = 1, 4 do setVisible('page' .. i, i == p) end
  send('/page', p - 1); dirty = true
end
local function flag(i, b, path)
  if i > st.n then return end
  local on = bit(st.flags[i], b)
  st.flags[i] = (st.flags[i] or 0) + (on and -b or b)
  held['flags'] = ms(); send(path, i - 1, on and 0 or 1); dirty = true
end

local function onButton(name)
  local d = name:match('^pg(%d)$'); if d then return setPage(tonumber(d)) end
  d = name:match('^src(%d)$'); if d then st.source = tonumber(d); st.sel = 1; send('/source', tonumber(d)); dirty = true; return end
  d = name:match('^grp(%d)$'); if d then if st.source ~= 0 then send('/source', 0) end; send('/group', tonumber(d)); return end
  d = name:match('^sel(%d+)$')
  if d then d = tonumber(d); if d <= st.n then st.sel = d; st.eq = nil; st.curve = {}; st.info = {}; send('/select', d - 1); dirty = true end; return end
  local i, what = name:match('^c(%d+)_(%a+)$')
  if what == 'mute' then return flag(tonumber(i), 1, '/ch/mute') elseif what == 'solo' then return flag(tonumber(i), 2, '/ch/solo') end
  if name == 's_mute' then return flag(st.sel, 1, '/ch/mute') elseif name == 's_solo' then return flag(st.sel, 2, '/ch/solo') end
  if name == 'play' then send('/play') elseif name == 'rec' then send('/rec')
  elseif name == 'bpm_dn' or name == 'bpm_up' then
    local v = floor(st.bpm + 0.5) + (name == 'bpm_up' and 1 or -1)
    if abs(st.bpm - floor(st.bpm + 0.5)) > 0.01 then v = name == 'bpm_up' and math.ceil(st.bpm) or floor(st.bpm) end
    st.bpm = clamp(v, 20, 300); held.bpm = ms(); send('/tempo', st.bpm); dirty = true
  elseif name == 'lreset' then send('/master/reset')
  elseif name == 'eq_flat' then if st.eq then for b = 1, 4 do P['e_gain' .. b].set(0) end; dirty = true end
  elseif ON[name] then
    local p = ON[name]; local v = (st.master[p + 1] or 0) >= 0.5 and 0 or 1
    st.master[p + 1] = v; held.master = ms(); send('/master/set', p, v); dirty = true
  end
end

local function touchKey(name)                    -- welche Rückmeldung dieser Regler betrifft
  if name:sub(1, 2) == 'e_' then return 'eq' end
  if name == 'ma_gain' then return 'mgain' end
  local i, w = name:match('^c(%d+)_(%a+)$'); if i then return w .. i end
  w = name:match('^s_(%a+)$'); if w then return w .. st.sel end
  if name:sub(1, 4) == 'room' then return 'room' end
  return 'master'
end

function onReceiveNotify(key, name)
  if key == 'btn' then return onButton(name) end
  if name == 'stage_xy' or name == 'eq_xy' then
    if key == 'down' then grab = { wait = name } else grab = nil; dirty = true end
    return
  end
  local p = P[name]
  if not p then return end
  if key == 'down' then
    local t = ms()
    if p.default ~= nil and tapAt[name] and t - tapAt[name] < CFG.doubleMs then
      held[name], held[touchKey(name)], tapAt[name] = nil, t, nil
      p.set(p.default); downAt[name] = -1
      C(name).values.x = p.map.from(p.default)
    else tapAt[name] = t; downAt[name] = t end
    dirty = true
  elseif key == 'fad' then
    if downAt[name] == -1 then return end        -- Doppeltipp: Finger liegt noch auf
    if name == 's_depth' and not hasDepth() then return end
    if (name:sub(1, 2) == 's_' or name:sub(1, 2) == 'e_') and st.sel > st.n then return end
    local v = p.map.to(C(name).values.x)
    if name:find('pan') and abs(v) < 0.03 then v = 0 end
    held[name], held[touchKey(name)] = ms(), ms()
    p.set(v); setText(p.text or name .. '_txt', p.fmt(v))
    dirty = true
  elseif key == 'up' then downAt[name] = nil; dirty = true end
end

--------------------------------------------------------------------------
-- Rückmeldungen der DAW
--------------------------------------------------------------------------
local function free(k) return not held[k] or ms() - held[k] >= CFG.holdMs end
local function rowIn(list, a, key)
  for i = 1, N do if a[i] == nil or not key or free(key .. i) then st[list][i] = a[i] end end
end
local RX = {
  ['/st/list'] = function(a)
    if st.source ~= a[2] or st.n ~= a[1] then st.info = {} end
    if st.sel ~= a[3] + 1 then st.info = {} end
    st.n, st.source, st.group, st.filled = a[1], a[2], a[4], a[5]
    if not (grab and grab.i) then st.sel = a[3] + 1 end
  end,
  ['/st/names'] = function(a) rowIn('names', a) end,
  ['/st/pan'] = function(a) rowIn('pan', a, 'pan') end,
  ['/st/gain'] = function(a) rowIn('gain', a, 'gain') end,
  ['/st/depth'] = function(a) rowIn('depth', a, 'depth') end,
  ['/st/flags'] = function(a) if free('flags') then rowIn('flags', a) end end,
  ['/st/level'] = function(a) rowIn('level', a); return true end,
  ['/st/room'] = function(a) if free('room') then st.room = a end end,
  ['/st/eq'] = function(a)
    if a[1] == 0 then if free('eq') then st.eq = nil; st.curve = {} end
    elseif free('eq') or not st.eq then st.eq = {}; for i = 1, 12 do st.eq[i] = a[i + 1] end end
  end,
  ['/st/eqcurve'] = function(a) st.curve = a end,
  ['/st/master'] = function(a) if free('master') then st.master = a end end,
  ['/st/mastergain'] = function(a) if free('mgain') then st.mgain = a[1] end end,
  ['/st/transport'] = function(a) st.playing, st.rec, st.pos = a[1] == 1, a[2] == 1, a[4]; if free('bpm') then st.bpm = a[3] end end,
  ['/st/info'] = function(a) st.info = a end,
  ['/st/meters'] = function(a) st.meters = a; return true end,
  ['/st/spectrum'] = function(a) st.spec = a; return true end,
}
local NEED = { ['/st/list'] = 5, ['/st/room'] = 8, ['/st/eq'] = 1, ['/st/master'] = 37, ['/st/mastergain'] = 1, ['/st/transport'] = 4 }
function onReceiveOSC(message, connections)
  local f = RX[message[1]]
  if not f then return end
  local a, args = {}, message[2] or {}
  for i = 1, #args do a[i] = args[i].value end
  if #a < (NEED[message[1]] or 0) then return end
  if ms() - lastRx > 3000 then dirty = true end
  lastRx = ms()
  if not f(a) then dirty = true end
end

--------------------------------------------------------------------------
local wasOnline = nil
function update()
  local t = ms()
  if t - lastHello > 2000 or t < lastHello then
    lastHello = t
    send('/hello', CFG.replyPort, first and 1 or 0)
    if first or not online() then send('/page', page - 1) end
    first = false
  end
  if online() ~= wasOnline then wasOnline = online(); if not wasOnline then first = true; st.level = {} end; dirty = true end
  if grab and grab.wait then local n = grab.wait; grab = nil; if C(n).values.touch then startGrab(n) end end
  if grab then moveGrab() end
  if dirty then dirty = false; render() end
  if page == 1 then renderDots() elseif page == 2 then renderMixerLevels() end
  renderMeters()
end

function init()
  ctl, shown = {}, {}
  first, lastHello, dirty = true, -1e9, true
  setPage(1)
end
