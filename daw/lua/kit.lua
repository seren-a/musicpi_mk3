-- Shared by all pages: the plugin on show, its areas, and things to draw with.
-- A display is 480 x 272. Colours are 0xRRGGBB.
local identity = require "identity"
local kit = { W = 480, H = 272 }

local sin, cos, rad, floor, max, min, abs = math.sin, math.cos, math.rad, math.floor, math.max, math.min, math.abs
function kit.clamp(v, a, b) return max(a or 0, min(b or 1, v)) end
function kit.round(v) return floor(v + 0.5) end
function kit.percent(v) return kit.round(v * 100) .. " %" end
function kit.signed(v) return (v >= 0.005 and "+" or "") .. kit.round(v * 100) .. " %" end
function kit.dial(n) return -140 + 280 * kit.clamp(n) end
function kit.at(x, y, r, a) return x + r * sin(rad(a)), y - r * cos(rad(a)) end

-- ── The plugin ──────────────────────────────────────────────────────────

local neutral = { title = "", about = "", family = "studio", colours = { 0xe07fbd, 0xff4f8f, 0xffcfe0, 0xa96fc4 },
  bg = 0x110812, panel = 0x1c0f1e, line = 0x3a2440, soft = 0xb496b3, high = 0x6b4870, text = 0xf3e6f0, on = 0x1a0a14,
  icon = "b3,3,18,18 c12,12,3", main = "", areas = {} }

kit.neutral = neutral

-- For plugins identity.lua does not know: put parameters with the same first word together
local function guess(params)
  local areas, open, rest, last = {}, {}, {}, {}
  local count = {}
  for _, p in ipairs(params) do local w = p.name:match("^%S+") or p.name; count[w] = (count[w] or 0) + 1 end
  for i, p in ipairs(params) do
    local w = p.name:match("^%S+") or p.name
    if p.name == "Dry Level" or p.name == "Wet Level" then last[#last + 1] = i  -- every hosted plugin has these two
    elseif count[w] < 3 then rest[#rest + 1] = i
    else
      local a = open[w]
      if not a or #a.params >= 16 then
        a = { name = a and (w .. " +") or w, params = {} }
        open[w] = a; areas[#areas + 1] = a
      end
      a.params[#a.params + 1] = i
    end
  end
  -- Two small neighbours share an area, so that no page stays half empty
  for i = #areas - 1, 1, -1 do
    local a, b = areas[i], areas[i + 1]
    if #a.params + #b.params <= 8 and not a.name:find(",") and not b.name:find(",") then
      for _, q in ipairs(b.params) do a.params[#a.params + 1] = q end
      a.name = a.name .. ", " .. b.name
      table.remove(areas, i + 1)
    end
  end
  for _, i in ipairs(last) do rest[#rest + 1] = i end
  for i = 1, #rest, 16 do
    areas[#areas + 1] = { name = #areas == 0 and "Main" or "Other", params = { table.unpack(rest, i, min(i + 15, #rest)) } }
  end
  return areas
end

local current, epoch
-- { name, look, params = {{name,id}}, areas = {{name, params = {index}}}, pages = the same with the main knobs in front }
function kit.plugin()
  local name, e = pi.plugin()
  if not name then current, epoch = nil, nil; return nil end
  if current and epoch == e and #current.params > 0 then return current end
  epoch = e
  local look = identity.plugins[name] or setmetatable({ title = name }, { __index = neutral })
  local p = { name = name, look = look, params = pi.params(), areas = {}, pages = {} }
  local index = {}
  for i, q in ipairs(p.params) do index[q.id] = i; index[q.id:gsub("^p_", "")] = i end
  local seen = {}
  for _, a in ipairs(look.areas) do
    local list = {}
    for id in a[2]:gmatch("%S+") do local i = index[id]; if i and not seen[i] then list[#list + 1] = i; seen[i] = true end end
    if #list > 0 then p.areas[#p.areas + 1] = { name = a[1], params = list } end
  end
  if #p.areas == 0 and p.params[1] and p.params[1].group then      -- the Relay: one area per plugin
    local open, group, n
    for i, q in ipairs(p.params) do
      if q.group ~= group or #open.params >= 16 then
        n = q.group == group and n + 1 or 1
        open = { name = n > 1 and q.group .. " · " .. n or q.group, params = {} }
        group = q.group; p.areas[#p.areas + 1] = open
      end
      open.params[#open.params + 1] = i
    end
  elseif #p.areas == 0 then p.areas = guess(p.params) else
    local left = {}
    for i in ipairs(p.params) do if not seen[i] then left[#left + 1] = i end end
    for i = 1, #left, 16 do p.areas[#p.areas + 1] = { name = "More", params = { table.unpack(left, i, min(i + 15, #left)) } } end
  end
  if #p.areas == 0 then p.areas[1] = { name = "Empty", params = {} } end
  local main = {}
  for id in look.main:gmatch("%S+") do if index[id] and #main < 8 then main[#main + 1] = index[id] end end
  if #main > 0 then p.pages[1] = { name = "Main", params = main } end
  for _, a in ipairs(p.areas) do p.pages[#p.pages + 1] = a end
  current = p
  return p
end
local looks = require "looks"
function kit.look() local p = not kit.dress and kit.plugin(); return looks.apply(kit.dress or p and p.look or neutral) end
function kit.own(id) return not id:find("[-:]") end               -- an effect StepFX brings along
function kit.family() return identity.families[kit.look().family] or identity.families.studio end
function kit.name(i) if i < 0 then return "Macro " .. -i end; local p = kit.plugin(); return p and p.params[i] and p.params[i].name or "" end
-- The same with the plugin in front, where one page speaks for several (Relay)
function kit.full(i)
  if i < 0 then return kit.name(i) end
  local p = kit.plugin()
  local q = p and p.params[i]
  return q and (q.group and q.group .. " " .. q.name or q.name) or ""
end
function kit.area_of(i)
  if i < 0 then return "Macros" end
  local p = kit.plugin()
  for _, a in ipairs(p and p.areas or {}) do for _, q in ipairs(a.params) do if q == i then return a.name end end end
  return ""
end

-- Colours of the three things that can move a knob; darker on the light panels
local bright, dark = { macro = 0xff4f8f, lfo = 0xffb454, auto = 0xd9c4ff }, { macro = 0xd2246a, lfo = 0xc97a12, auto = 0x7a55c0 }
function kit.source_colour(kind) if kit.look().pixel then return 0xff0000 end; return (kit.look().family == "mutable" and not kit.look().plain and dark or bright)[kind] end
function kit.on_source() if kit.look().pixel then return 0 end; return kit.look().family == "mutable" and not kit.look().plain and 0xffffff or 0x1a0a14 end

-- Everything that moves a parameter: { tag, colour, low, high }. Looked up once per frame.
local movers, moved_at = {}, -1
local function range_of(kind, slot, t)
  local lo, hi, rest = 1e9, -1e9, t.fixed and 0 or pi.rest(t.param, kind, slot)
  for i = 0, 12 do
    local v = mod.map(t, i / 12, kind == "lfo") + rest
    lo, hi = min(lo, v), max(hi, v)
  end
  return kit.clamp(lo), kit.clamp(hi)
end
kit.range_of = range_of
function kit.movers(param)
  local now = pi.time()
  if now ~= moved_at then
    if now - moved_at > 0.03 then
      movers = {}
      local function add(p, m) movers[p] = movers[p] or {}; table.insert(movers[p], m) end
      for _, kind in ipairs { "macro", "lfo" } do
        for s = 1, 8 do for _, t in ipairs(mod.targets(kind, s)) do
          local lo, hi = range_of(kind, s, t)
          add(t.param, { tag = (kind == "macro" and "M" or "L") .. s, colour = kit.source_colour(kind), low = lo, high = hi })
        end end
      end
      for _, p in ipairs(mod.lanes()) do
        local lo, hi = 1, 0
        for _, q in ipairs(mod.lane(p).points) do lo, hi = min(lo, q.value), max(hi, q.value) end
        add(p, { tag = "A", colour = kit.source_colour("auto"), low = min(lo, hi), high = max(lo, hi) })
      end
      moved_at = now
    end
  end
  return movers[param] or {}
end
function kit.forget() moved_at = -1 end
function kit.moving()
  if #mod.lanes() > 0 then return true end
  for i = 1, 8 do if #mod.targets("lfo", i) > 0 then return true end end
  return false
end

-- ── Drawing ─────────────────────────────────────────────────────────────

function kit.keys(side, keys)
  local L = kit.look()
  for i = 1, 4 do
    local k = keys[(side - 1) * 4 + i]
    if k and k ~= "" then
      local on = k:sub(1, 1) == "*"
      local x = (i - 1) * 120
      if on then g.rect(x + 3, 1, 114, 20, L.colours[1], 2) else g.rect(x + 3, 20, 114, 1.5, L.line) end
      g.text(x + 60, 16, 13, on and k:sub(2) or k, on and L.on or L.soft, "center", true, 106)
    end
  end
end
function kit.head(left, right, colour)
  local L = kit.look()
  local ink = colour and kit.on_source() or L.on
  g.rect(0, 24, 480, 22, colour or L.colours[1])
  g.text(10, 40, 15, left, ink, "left", true, 320)
  if right and right ~= "" then g.text(470, 40, 13, right, ink, "right", true, 220) end
end
-- What the four knobs below do: { name, value, v = 0..1, centre = true, colour }
function kit.strip(side, knobs, colour)
  local L = kit.look()
  g.rect(0, 230, 480, 42, L.panel)
  for i = 1, 4 do
    local k = knobs[(side - 1) * 4 + i]
    local x = (i - 1) * 120 + 9
    if i > 1 then g.line(x - 9, 232, x - 9, 272, L.line) end
    if k then
      g.text(x, 244, 12, k[1], L.soft, "left", false, 104)
      g.text(x, 261, 15, tostring(k[2]), L.text, "left", true, 104)
      g.rect(x, 266, 102, 3, L.line)
      local v = kit.clamp(k.v or 0)
      if k.centre then g.rect(x + 51 + min(0, (v - 0.5) * 102), 266, abs(v - 0.5) * 102, 3, k.colour or colour)
      else g.rect(x, 266, 102 * v, 3, k.colour or colour) end
    end
  end
end
function kit.bar(x, y, w, h, low, high, colour, value)
  g.rect(x, y, w, h, kit.look().line, 2)
  g.rect(x + w * low, y, max(3, w * (high - low)), h, colour, 2)
  if value then g.rect(x + w * value - 1.5, y - 3, 3, h + 6, kit.look().text) end
end
-- The chosen line of a list
function kit.row(x, y, w, h)
  local L = kit.look()
  if L.pixel then g.frame(x, y, w, h, L.text, 0, 2) else g.rect(x, y, w, h, L.high) end
end
function kit.note(text) g.text(240, 140, 16, text, kit.look().soft, "center", false, 460) end

-- One row per target: name, area, range, current value
function kit.targets(kind, slot, selected)
  local L = kit.look()
  for i, t in ipairs(mod.targets(kind, slot)) do
    local y = 50 + (i - 1) * 22
    if i == selected then g.rect(2, y - 1, 476, 21, L.panel, 3); g.frame(2, y - 1, 476, 21, L.high, 3, 1) end
    g.text(10, y + 14, 13, kit.name(t.param), i == selected and L.text or L.soft, "left", true, 104)
    g.text(118, y + 14, 12, kit.area_of(t.param), L.soft, "left", false, 76)
    local lo, hi = range_of(kind, slot, t)
    kit.bar(200, y + 6, 150, 8, lo, hi, kit.source_colour(kind), pi.live(t.param))
    g.text(470, y + 14, 13, pi.text(t.param), L.text, "right", true, 108)
  end
end

-- Small drawings in a 24 x 24 box: l line, p path, f filled, c dot, o ring, r box, b frame,
-- a arc(x,y,r,from,to), s sine(x,y,w,h,waves,phase), # pixels, rows split by "/", one letter per colour.
-- In front: ! cut out, ^ thinner line, %40 forty percent between background and colour.
local pixel = { r = 0xff3b4e, o = 0xff9330, y = 0xffe04a, g = 0x3fc46b, b = 0x4a7dff, v = 0xa45cf0, p = 0xff7fc0, t = 0x6fd0ff,
  w = 0xffffff, n = 0x8a5a3c, k = 0x1a0a14, h = 0x8be08a, d = 0x2c8c4c,
  e = 0x2c2a30, m = 0x85828c, s = 0xe9e5da }
function kit.icon(x, y, size, code, ink, back)
  local k, line = size / 24, max(1.3, 2.2 * size / 24)
  for word in code:gmatch("%S+") do
    local colour, w = ink, line
    while true do
      local c = word:sub(1, 1)
      if c == "!" then colour = back or 0; word = word:sub(2)
      elseif c == "^" then w = line * .6; word = word:sub(2)
      elseif c == "=" then colour = pixel[word:sub(2, 2)] or ink; word = word:sub(3)
      elseif c == "%" then colour = g.mix(back or 0, ink, tonumber(word:sub(2, 3)) / 100); word = word:sub(4)
      else break end
    end
    local kind, a, pts = word:sub(1, 1):lower(), {}, {}
    if kind == "#" then
      local rows, wide = {}, 1
      for r in word:sub(2):gmatch("[^/]+") do rows[#rows + 1] = r; wide = max(wide, #r) end
      local u = min(size / wide, size / #rows)
      if u >= 1.5 then u = floor(u + .25) end
      local ox, oy = floor(x + (size - u * wide) / 2), floor(y + (size - u * #rows) / 2)
      for j, r in ipairs(rows) do for from, run in r:gmatch("()(%a+)") do
        local i = 1
        while i <= #run do
          local c, n = run:sub(i, i), 1
          while run:sub(i + n, i + n) == c do n = n + 1 end
          g.rect(ox + (from + i - 2) * u, oy + (j - 1) * u, n * u, u, pixel[c] or ink)
          i = i + n
        end
      end end
    else for n in word:sub(2):gmatch("[^,]+") do a[#a + 1] = tonumber(n) end end
    if kind == "l" or kind == "p" or kind == "f" then for i = 1, #a, 2 do pts[i], pts[i + 1] = x + a[i] * k, y + a[i + 1] * k end end
    if kind == "l" or kind == "p" then g.path(pts, colour, w)
    elseif kind == "f" then g.fill(pts, colour)
    elseif kind == "c" then g.circle(x + a[1] * k, y + a[2] * k, a[3] * k, colour)
    elseif kind == "o" then g.circle(x + a[1] * k, y + a[2] * k, a[3] * k, colour, w)
    elseif kind == "r" then g.rect(x + a[1] * k, y + a[2] * k, a[3] * k, a[4] * k, colour)
    elseif kind == "b" then g.frame(x + a[1] * k - w / 2, y + a[2] * k - w / 2, a[3] * k + w, a[4] * k + w, colour, 0, w)
    elseif kind == "a" then g.arc(x + a[1] * k, y + a[2] * k, a[3] * k, a[4], a[5], colour, w)
    elseif kind == "s" then
      for i = 0, 24 do pts[#pts + 1] = x + (a[1] + a[3] * i / 24) * k; pts[#pts + 1] = y + (a[2] - a[4] * sin(2 * math.pi * (a[5] * i / 24 + a[6]))) * k end
      g.path(pts, colour, w)
    end
  end
end

-- ── Knobs, one shape per family ─────────────────────────────────────────
-- Write your own: knobs.name = function(x, y, r, n, c, L) ... end   n = 0..1, c = colour, L = look

local knobs = {}
kit.knobs = knobs
local at, dial = kit.at, kit.dial
local function ticks(x, y, r, n, c, L)
  for i = 0, 10 do
    local a = -140 + 28 * i
    local x1, y1 = at(x, y, r * 1.12, a); local x2, y2 = at(x, y, r * (i % 5 == 0 and 1.28 or 1.2), a)
    g.line(x1, y1, x2, y2, i / 10 <= n + 0.01 and c or L.high, 1.4)
  end
end
local function pointer(x, y, r, n, from, to, colour, w)
  local x1, y1 = at(x, y, r * from, dial(n)); local x2, y2 = at(x, y, r * to, dial(n))
  g.line(x1, y1, x2, y2, colour, w)
end
local INK, WHITE = 0x1c0f1e, 0xffffff
local function against(c) return .3 * (c >> 16 & 255) + .59 * (c >> 8 & 255) + .11 * (c & 255) > 170 and INK or WHITE end
function knobs.rogan(x, y, r, n, c, L)
  g.circle(x, y, r, 0xc9c6bd); g.circle(x, y, r, 0x8d8a82, 1.5); g.circle(x, y, r * .74, 0xf6f4ee); g.circle(x, y, r * .74, 0xb3b0a8, 1)
  pointer(x, y, r, n, .1, .98, c, 5)
end
function knobs.puck(x, y, r, n, c, L)
  g.circle(x, y, r * .94, 0x0a0a0b); g.circle(x, y, r * .94, L.high, 2)
  local px, py = at(x, y, r * .66, dial(n)); g.rect(px - 3, py - 3, 6, 6, WHITE)
  g.arc(x, y, r * 1.08, -140, dial(n), c, 3)
end
function knobs.skirt(x, y, r, n, c, L) ticks(x, y, r, n, c, L); g.circle(x, y, r, L.panel); g.circle(x, y, r, L.high, 2); g.circle(x, y, r * .6, c); pointer(x, y, r, n, .05, .58, against(c), 3); pointer(x, y, r, n, .62, .98, WHITE, 3) end
function knobs.flach(x, y, r, n, c, L) ticks(x, y, r, n, c, L); g.circle(x, y, r, L.high); g.circle(x, y, r, c, 2); g.circle(x, y, r * .8, 0xd8cdd8); pointer(x, y, r, n, .2, .95, INK, 4) end
function knobs.ring(x, y, r, n, c, L)
  for i = 0, 20 do local px, py = at(x, y, r * 1.12, -140 + 14 * i); local on = i / 20 <= n + .001; g.circle(px, py, on and 2.7 or 1.5, on and c or L.high) end
  g.circle(x, y, r * .82, L.panel); g.circle(x, y, r * .82, L.high, 2); local px, py = at(x, y, r * .5, dial(n)); g.circle(px, py, 3.8, WHITE)
end
function knobs.torte(x, y, r, n, c, L)
  g.circle(x, y, r, L.panel); g.circle(x, y, r, L.high, 2)
  local pts, to = { x, y }, dial(n)
  for i = 0, 20 do local px, py = at(x, y, r * .86, -140 + (to + 140) * i / 20); pts[#pts + 1] = px; pts[#pts + 1] = py end
  if n > .01 then g.fill(pts, c) end
  pointer(x, y, r, n, 0, .95, WHITE, 3); g.circle(x, y, 3.5, WHITE)
end
function knobs.fader(x, y, r, n, c, L)
  local h, top = r * 2.3, y - r * 1.15
  for i = 0, 10 do g.line(x - r * .75, top + h * i / 10, x - r * .45, top + h * i / 10, L.high); g.line(x + r * .45, top + h * i / 10, x + r * .75, top + h * i / 10, L.high) end
  g.rect(x - 3, top, 6, h, L.line, 3); g.rect(x - 3, top + h * (1 - n), 6, h * n, c)
  local cy = top + h * (1 - n); g.rect(x - r * .62, cy - 8, r * 1.24, 16, L.panel, 2); g.frame(x - r * .62, cy - 8, r * 1.24, 16, c, 2, 2); g.rect(x - r * .62, cy - 1.5, r * 1.24, 3, L.text)
end
function knobs.rand(x, y, r, n, c, L)
  ticks(x, y, r, n, c, L)
  for i = 0, 23 do local a = dial(n) + 15 * i; local x1, y1 = at(x, y, r * .84, a); local x2, y2 = at(x, y, r, a); g.line(x1, y1, x2, y2, L.high, 2.6) end
  g.circle(x, y, r * .84, L.panel); g.circle(x, y, r * .84, L.high, 1.5); if n > .02 then g.arc(x, y, r * .62, -140, dial(n), c, 3.5) end; pointer(x, y, r, n, .35, .8, WHITE, 3.5)
end
function knobs.zeiger(x, y, r, n, c, L)
  ticks(x, y, r, n, c, L); g.circle(x, y, r, c); g.circle(x, y, r * .7, INK); pointer(x, y, r, n, .74, .97, INK, 4); pointer(x, y, r, n, .2, .62, WHITE, 4)
end
function knobs.punkt(x, y, r, n, c, L) ticks(x, y, r, n, c, L); g.circle(x, y, r, c); g.circle(x, y, r, L.high, 2); local px, py = at(x, y, r * .62, dial(n)); g.circle(px, py, r * .17, INK) end
-- Tape reel: three windows between the spokes, behind them the tape, which grows with the value
function knobs.spule(x, y, r, n, c, L)
  local turn, fill = dial(n), r * (.46 + .41 * n)
  local function window(outer, wide, colour, line)
    for i = 0, 2 do
      local pts, m = {}, turn + 60 + 120 * i
      for k = 0, 8 do local px, py = at(x, y, outer, m - wide + 2 * wide * k / 8); pts[#pts + 1] = px; pts[#pts + 1] = py end
      for k = 0, 8 do local px, py = at(x, y, r * .42, m + 30 - 60 * k / 8); pts[#pts + 1] = px; pts[#pts + 1] = py end
      g.fill(pts, colour)
      if line then g.path(pts, line, 1.2, true) end
    end
  end
  g.circle(x, y, r * 1.06, g.mix(L.high, L.soft, .45)); g.circle(x, y, r * 1.06, c, 2)
  window(r * .87, 40, L.bg, L.bg)
  window(fill, 30 + 10 * (fill / r - .42) / .45, c)
  g.circle(x, y, r * .27, WHITE)
  for i = 0, 2 do local x1, y1 = at(x, y, r * .07, turn + 120 * i); local x2, y2 = at(x, y, r * .2, turn + 120 * i); g.line(x1, y1, x2, y2, INK, 3) end
  pointer(x, y, r, n, .95, 1.22, WHITE, 4)
end
-- Two for the Elektron line; pick one in identity.lua under families
function knobs.zahl(x, y, r, n, c, L)
  local q = r * .8
  g.circle(x, y, q, 0x050506); g.circle(x, y, q, L.text, 2.5); pointer(x, y, r, n, 0, .78, c, 4)
  for _, a in ipairs { -140, 140 } do local px, py = at(x, y, r * 1.05, a); g.circle(px, py, 1.6, L.high) end
end
function knobs.balken(x, y, r, n, c, L) -- the page writes the value large above it
  local w = r * 2.7
  g.rect(x - w / 2, y + r * .75, w, 12, 0x050506); g.frame(x - w / 2, y + r * .75, w, 12, L.high, 0, 1.5)
  g.rect(x - w / 2 + 2, y + r * .75 + 2, (w - 4) * n, 8, c)
end
function knobs.kugel(x, y, r, n, c, L)
  ticks(x, y, r, n, c, L); g.circle(x, y, r, g.mix(L.bg, c, .6)); g.circle(x, y, r, c, 2); g.arc(x, y, r * .72, -60, 5, WHITE, 3)
  local px, py = at(x, y, r * .7, dial(n)); g.circle(px, py, r * .2, WHITE)
end
function knobs.sechs(x, y, r, n, c, L)
  g.arc(x, y, r * 1.06, -140, 140, L.panel, 7); if n > .01 then g.arc(x, y, r * 1.06, -140, dial(n), c, 7) end
  g.circle(x, y, r * .8, L.panel); g.circle(x, y, r * .8, L.high, 2); g.circle(x, y, r * .62, L.high); pointer(x, y, r, n, .28, .78, WHITE, 4)
end
function knobs.konsole(x, y, r, n, c, L)
  ticks(x, y, r, n, L.soft, L); g.circle(x, y, r, 0x77707a); g.circle(x, y, r, L.panel, 2); g.circle(x, y, r * .6, c); g.circle(x, y, r * .6, L.panel, 1.5); pointer(x, y, r, n, .12, .58, against(c), 3.5); pointer(x, y, r, n, .62, .97, WHITE, 3.5)
end
function knobs.block(x, y, r, n, c, L)
  for i = 0, 14 do local px, py = at(x, y, r * 1.12, -140 + 20 * i); if i / 14 <= n + .001 then g.rect(px - 3, py - 3, 6, 6, c) else g.frame(px - 3, py - 3, 6, 6, L.high, 0, 1) end end
  g.circle(x, y, r * .78, c); pointer(x, y, r, n, .3, .7, INK, 5)
end
function kit.knob(x, y, r, n, colour)
  local L = kit.look()
  if L.pixel then                                   -- a circle with a pointer, more is only noise
    local a = math.rad(-140 + 280 * kit.clamp(n))
    g.circle(x, y, r, L.text, 2)
    g.line(x, y, x + (r - 3) * math.sin(a), y - (r - 3) * math.cos(a), L.text, 2)
    return
  end
  (knobs[kit.family().knob] or knobs.flach)(x, y, r, kit.clamp(n), colour, L)
end

-- Turns a movement into steps. per_turn: how many a slow revolution makes, 24 for a list.
-- With few choices, speed must not leap over them.
local carry = {}
kit.gain = 1
function kit.steps(key, turns, per_turn)
  if per_turn <= 20 and kit.gain > 1.5 then turns = turns * 1.5 / kit.gain end
  local c = carry[key] or 0
  if c * turns < 0 then c = 0 end                  -- the other way counts from here
  carry[key] = c + turns * per_turn
  local n = carry[key] >= 0 and floor(carry[key]) or -floor(-carry[key])
  carry[key] = carry[key] - n
  return n
end
return kit
