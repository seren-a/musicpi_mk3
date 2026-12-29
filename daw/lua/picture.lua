-- Pictures of what the knobs do: envelopes, filter curves, echoes, grains ... Which ones a
-- page gets follows from the names of its parameters, so new plugins have pictures too.
-- They are drawn from where the knobs stand (macros and LFOs included), not measured.
--   picture.panes(page) finds them, picture.draw(side, page) draws them. A plugin can have a
--   picture of its own on its first page: see M.own at the end.
local kit = require "kit"
local M = {}
local sin, cos, pi_, exp, sqrt, abs, floor, min, max = math.sin, math.cos, math.pi, math.exp, math.sqrt, math.abs, math.floor, math.min, math.max
local clamp = kit.clamp
local TOP, BOTTOM = 54, 226
local function log10(x) return math.log(x, 10) end

-- The same "random" numbers in every picture, so that nothing flickers
local dice = {}
do local s = 7; for i = 1, 997 do s = (s * 16807) % 2147483647; dice[i] = s / 2147483647 end end
local function r(i) return dice[floor(i) % 997 + 1] end

-- ── Drawing ─────────────────────────────────────────────────────────────
local L                                            -- the look, set by draw()
local function c(i) return L.colours[(i - 1) % #L.colours + 1] end
local function dim(colour, a) return g.mix(L.bg, colour, a) end
local function pane(b, title, right)
  local x, y, w, h = b[1], b[2], b[3], b[4]
  if L.glass then g.rect(x + 4, y + 2, w - 8, h - 5, L.panel, 9); g.frame(x + 4, y + 2, w - 8, h - 5, L.line, 9, 1)
  elseif x > 0 then g.line(x, y, x, y + h, L.line) end
  local wide = right and right ~= "" and w * .5 or w - 20
  if title then g.text(x + 10, y + 14, 12, title, L.soft, "left", false, wide) end
  if right and right ~= "" then g.text(x + w - 10, y + 14, 12, right, c(3), "right", true, w * .5 - 14) end
  return x + 10, y + 22, w - 20, h - 32
end
local function grid(x, y, w, h, n, m)
  for i = 0, n do g.line(x + w * i / n, y, x + w * i / n, y + h, dim(L.line, .8)) end
  for i = 0, m or -1 do g.line(x, y + h * i / m, x + w, y + h * i / m, dim(L.line, .8)) end
end
local function plot(f, x0, x1, n)                  -- f(0..1) gives y
  local p = {}
  for i = 0, n do p[#p + 1] = x0 + (x1 - x0) * i / n; p[#p + 1] = f(i / n) end
  return p
end
local function area(p, base, colour, strength)
  local q = { table.unpack(p) }
  q[#q + 1] = p[#p - 1]; q[#q + 1] = base; q[#q + 1] = p[1]; q[#q + 1] = base
  g.fill(q, dim(colour, strength or .2))
end
local function curve(p, base, colour, w) area(p, base, colour); g.path(p, colour, w or 2) end
local function dashed(p, colour)
  for i = 1, #p - 7, 8 do g.path({ p[i], p[i + 1], p[i + 2], p[i + 3], p[i + 4], p[i + 5] }, colour, 1.2) end
end
local function handle(x, y, colour)
  if L.glass then g.circle(x, y, 4, 0xffffff) else g.rect(x - 4, y - 4, 8, 8, L.bg); g.frame(x - 4, y - 4, 8, 8, colour, 0, 1.6) end
end
local function saw(t) return 1 - 2 * (t % 1) end
local function tri(t) t = t % 1; return 4 * abs(t - .5) - 1 end
local function sine(t) return sin(2 * pi_ * t) end
local function square(pw) return function(t) return t % 1 < pw and 1 or -1 end end
local function noise(t) return 2 * r(floor(t * 70) + 3) - 1 end

-- What a waveform is called, else a walk from sine to square with the value
local function shape_of(text, v, pw)
  local s = (text or ""):lower()
  if s:find "noise" or s:find "rand" or s:find "s&h" or s:find "hold" then return noise end
  if s:find "saw" or s:find "ramp" then return saw end
  if s:find "tri" then return tri end
  if s:find "sq" or s:find "pul" or s:find "rect" then return square(pw or .5) end
  if s:find "sin" then return sine end
  v = clamp(v or 0) * 3
  local list = { sine, tri, saw, square(pw or .5) }
  local i = min(3, floor(v) + 1)
  local a, b, t = list[i], list[i + 1], v - (i - 1)
  return function(x) return a(x) * (1 - t) + b(x) * t end
end

local draw = {}
function draw.env(b, p)
  local x, y, w, h = pane(b, p.title)
  grid(x, y, w, h, 4)
  local base, a, d, s, rel = y + h, p.v.attack or 0, p.v.decay or .4, p.v.sustain, p.v.release
  local pts, marks = { x, base }, {}
  local xa = x + w * (.02 + .2 * a)
  local function bend(x0, y0, x1, y1)
    for i = 0, 12 do local k = (exp(-3.5 * i / 12) - exp(-3.5)) / (1 - exp(-3.5)); pts[#pts + 1] = x0 + (x1 - x0) * i / 12; pts[#pts + 1] = y1 + (y0 - y1) * k end
  end
  bend(x, base, xa, y + 4); marks[1] = { xa, y + 4 }
  local xh = xa + w * .15 * (p.v.hold or 0)
  if xh > xa + 1 then pts[#pts + 1] = xh; pts[#pts + 1] = y + 4; marks[#marks + 1] = { xh, y + 4 } end
  if s or rel then
    local ys = base - (h - 4) * (s or (p.v.decay and 0 or 1))
    local xd = p.v.decay and xh + w * (.05 + .22 * d) or xh
    if p.v.decay then bend(xh, y + 4, xd, ys); marks[#marks + 1] = { xd, ys } end
    local xs = x + w * .7
    pts[#pts + 1] = xs; pts[#pts + 1] = ys; marks[#marks + 1] = { xs, ys }
    local xr = xs + w * (.02 + .28 * (rel or .1))
    bend(xs, ys, xr, base); marks[#marks + 1] = { xr, base }
  else
    local xd = xh + w * (.08 + .7 * d)
    bend(xh, y + 4, xd, base); marks[#marks + 1] = { xd, base }
  end
  curve(pts, base, c(3))
  for _, m in ipairs(marks) do handle(m[1], m[2], c(1)) end
end
local function gain(f, fc, q, mode)
  local k = f / fc
  local n = mode == "HP" and k * k or mode == "BP" and k / q or mode == "Notch" and abs(1 - k * k) + .02 or 1
  local v = 20 * log10(n / (sqrt((1 - k * k) ^ 2 + (k / q) ^ 2) + 1e-9) + 1e-6)
  if mode == "LP" then v = v - 20 * log10(sqrt(1 + k * k)) * 1.5 elseif mode == "HP" then v = v + 20 * log10(k / sqrt(1 + k * k) + 1e-6) * 1.5 end
  return v
end
function draw.filter(b, p)
  local x, y, w, h = pane(b, p.title, p.text.mode)
  local t = (p.text.mode or p.hint or ""):lower()
  -- A high cut leaves the lows
  local cut = t:gsub("[_ ]", "")
  local mode = (cut:find "highcut" or cut:find "hicut") and "LP" or (cut:find "lowcut" or cut:find "locut" or t:find "hp" or t:find "high") and "HP" or (t:find "bp" or t:find "band") and "BP" or t:find "notch" and "Notch" or "LP"
  for i, f in ipairs { 100, 1000, 10000 } do
    local gx = x + w * log10(f / 20) / 3
    g.line(gx, y, gx, y + h, dim(L.line, .8))
    if w > 180 then g.text(gx + 3, y + h - 2, 11, ({ "100", "1k", "10k" })[i], L.high) end
  end
  local function level(db) return y + h * clamp((20 - db) / 56) end
  g.line(x, level(0), x + w, level(0), L.high)
  local q = .6 + 9 * (p.v.reso or .1) ^ 2
  local function of(cut) local fc = 30 * 600 ^ clamp(cut, 0, 1.05); return plot(function(u) return level(gain(20 * 1000 ^ u, fc, q, mode)) end, x, x + w, w > 300 and 110 or 70), clamp(log10(fc / 20) / 3), fc end
  if p.v.env and abs(p.v.env - (p.centred and .5 or 0)) > .02 then dashed((of(p.v.cutoff + (p.v.env - (p.centred and .5 or 0)) * .5)), c(4)) end
  local line, at, fc = of(p.v.cutoff)
  curve(line, y + h, c(1))
  handle(x + w * at, clamp(level(gain(fc, fc, q, mode)), y, y + h), c(3))
end
function draw.lfo(b, p)
  local x, y, w, h = pane(b, p.title, p.text.shape)
  local m, f = y + h / 2, shape_of(p.text.shape, p.v.shape)
  local depth, turns = p.v.depth and .12 + .88 * p.v.depth or .8, 1 + 7 * (p.v.rate or .3)
  g.line(x, m, x + w, m, L.high)
  local line = plot(function(u) return m - (h / 2 - 3) * depth * f(u * turns) end, x, x + w, 150)
  curve(line, m, c(4))
end
function draw.osc(b, p)
  local x, y, w, h = pane(b, p.title, p.text.wave)
  local m, f = y + h / 2, shape_of(p.text.wave, p.v.wave, p.v.pw and .5 - .45 * p.v.pw)
  g.line(x, m, x + w, m, L.high)
  local size = (h / 2 - 3) * (p.v.level and .2 + .8 * p.v.level or .9)
  if p.v.detune and p.v.detune > .02 then
    for i = 1, 2 do g.path(plot(function(u) return m - size * .8 * f(u * 3 * (1 + (i == 1 and .06 or -.05) * p.v.detune) + i * .3 * p.v.detune) end, x, x + w, 120), dim(c(i + 1), .6), 1.2) end
  end
  curve(plot(function(u) return m - size * f(u * 3) end, x, x + w, 180), m, c(1))
end
function draw.shaper(b, p)
  local x, y, w, h = pane(b, p.title, p.text.mode)
  local k = 1 + 8 * p.v.drive
  local function f(v) local q = v * k; return (exp(q) - exp(-q)) / (exp(q) + exp(-q)) / ((exp(k) - exp(-k)) / (exp(k) + exp(-k))) end
  local s = min(h, w * .42)
  local top = y + (h - s) / 2
  grid(x, top, s, s, 4, 4)
  g.line(x, top + s, x + s, top, L.high)
  g.path(plot(function(u) return top + s / 2 - s / 2 * clamp(f(2 * u - 1), -1, 1) end, x, x + s, 60), c(2), 2.4)
  local x2, m = x + s + 14, y + h / 2
  if w - s < 50 then return end
  g.line(x2, m, x + w, m, L.high)
  g.path(plot(function(u) return m - h * .42 * sin(u * 4 * pi_) end, x2, x + w, 90), dim(c(4), .8), 1.2)
  curve(plot(function(u) return m - h * .42 * f(sin(u * 4 * pi_)) end, x2, x + w, 130), m, c(2))
end
function draw.taps(b, p)
  local x, y, w, h = pane(b, p.title, p.text.time)
  local two = p.pingpong
  local base, full = two and y + h / 2 or y + h, (two and h / 2 or h) - 4
  grid(x, y, w, h, 8)
  g.line(x, base, x + w, base, L.high)
  local gap, a, at, i = w * (.05 + .25 * p.v.time), 1, x + 3, 0
  while at < x + w - 6 and a > .03 and i < 40 do
    local up, colour = not (two and i % 2 == 1), i == 0 and c(3) or c(1)
    for k = 0, 4 do local size = full * a * exp(-k * .45); g.rect(at + k * 3, up and base - size or base, 2, size, dim(colour, 1 - .15 * k)) end
    a = a * (i == 0 and .35 + .6 * (p.v.mix or .6) or .15 + .82 * p.v.fb)
    at, i = at + gap, i + 1
  end
end
function draw.hall(b, p)
  local x, y, w, h = pane(b, p.title, p.text.decay or p.text.size)
  local size, dec, mix = p.v.size or .5, p.v.decay or p.v.size or .5, p.v.mix or .7
  grid(x, y, w, h, 6)
  g.rect(x, y + 4, 3, h - 4, c(3))
  local from = x + w * (.02 + .14 * (p.v.pre or .1))
  for k = 0, 8 do local e = (h - 10) * .5 * (1 - .07 * k) * (.6 + .4 * r(k + 5)); g.rect(from + w * (.02 + .02 * k * (1 + size)), y + h - e, 2, e, c(4)) end
  local x0 = from + w * (.08 + .12 * size)
  local loud = (h - 8) * (.25 + .75 * mix)
  local function f(u) return exp(-u * (.8 + 8 * (1 - dec))) * min(1, u * 14) end
  for at = x0, x + w - 2, 3.5 do local u = (at - x0) / (x + w - x0); local v = f(u) * (.55 + .45 * r(at)) * loud * (1 - (p.v.damp or 0) * .5 * u); g.rect(at, y + h - v, 2, v, dim(c(1), .75)) end
  g.path(plot(function(u) return y + h - f(u) * loud end, x0, x + w, 60), c(3), 1.6)
end
function draw.bars(b, p)
  local x, y, w, h = pane(b, p.title)
  local n = #p.items
  local step = w / n
  local wide, tall = min(26, step * .55), h - 14
  for i, it in ipairs(p.items) do
    local bx, v = x + step * (i - .5) - wide / 2, clamp(pi.live(it))
    g.rect(bx, y, wide, tall, dim(L.line, .7), L.glass and 4 or 0)
    g.rect(bx, y + tall * (1 - v), wide, tall * v, c(i), L.glass and 4 or 0)
    g.rect(bx - 3, y + tall * (1 - v) - 1, wide + 6, 2.5, L.text)
    g.text(x + step * (i - .5), y + h, n > 6 and 10 or 11, p.names[i], L.soft, "center", false, step - 2)
  end
end
function draw.steps(b, p)
  local x, y, w, h = pane(b, p.title)
  local step = w / #p.items
  for i, it in ipairs(p.items) do
    local v, px = clamp(pi.live(it)), x + (i - 1) * step
    g.rect(px + 1.5, y, step - 3, h, dim(L.line, .5))
    g.rect(px + 1.5, y + (h - 4) * (1 - v) + 4, step - 3, (h - 4) * v, dim(c(1), .35))
    g.rect(px + 1.5, y + (h - 4) * (1 - v), step - 3, 4, c(1))
  end
end
function draw.rows(b, p)
  local x, y, w, h = pane(b, p.title)
  local n = max(6, #p.items)
  for i, it in ipairs(p.items) do
    local py, v = y + (i - 1) * h / n, clamp(pi.live(it))
    g.text(x, py + 12, 12, kit.name(it), L.soft, "left", false, w * .34)
    g.rect(x + w * .36, py + 5, w * .4, 6, L.line, 2)
    g.rect(x + w * .36, py + 5, max(2, w * .4 * v), 6, c(i), 2)
    g.text(x + w, py + 12, 12, pi.text(it), L.text, "right", true, w * .22)
  end
end
function draw.comp(b, p)
  local x, y, w, h = pane(b, p.title, p.text.ratio)
  local s = min(h, w)
  local t, slope = p.v.threshold, 1 / (1 + 19 * p.v.ratio ^ 2)
  grid(x, y, s, s, 4, 4); g.line(x, y + s, x + s, y, L.high)
  curve(plot(function(u) return y + s - s * (u < t and u or t + (u - t) * slope) end, x, x + s, 40), y + s, c(1))
  handle(x + s * t, y + s - s * t, c(3))
  if w - s > 60 then
    local x2, m = x + s + 16, y + h / 2
    for i = 0, floor((x + w - x2) / 5) do
      local v = abs(sin(i * .7)) * (.35 + .65 * r(i + 11))
      local out = v < t and v or t + (v - t) * slope
      g.rect(x2 + i * 5, m - h * .48 * v, 3, h * .96 * v, dim(c(4), .45)); g.rect(x2 + i * 5, m - h * .48 * out, 3, h * .96 * out, c(1))
    end
  end
end
function draw.tone(b, p)
  local x, y, w, h = pane(b, p.title)
  local m = y + h / 2
  grid(x, y, w, h, 9, 4); g.line(x, m, x + w, m, L.high)
  local at = { low = .12, mid = .45, high = .72, top = .88 }
  local function f(u)
    local s = 0
    for k, pos in pairs(at) do if p.v[k] then
      local a = (p.v[k] - .5) * 2
      s = s + (k == "low" and a / (1 + exp((u - .25) * 22)) or k == "high" and not p.v.top and a / (1 + exp(-(u - .62) * 22)) or k == "top" and a / (1 + exp(-(u - .82) * 26)) or (k == "mid" or k == "high") and a * exp(-((u - pos) / .12) ^ 2) or 0)
    end end
    return m - clamp(s, -1.1, 1.1) * h * .42
  end
  local line = plot(f, x, x + w, 100)
  curve(line, m, c(1))
  for i, k in ipairs { "low", "mid", "high", "top" } do if p.v[k] then handle(x + w * at[k], f(at[k]), c(i)) end end
end
function draw.grains(b, p)
  local x, y, w, h = pane(b, p.title, p.text.size)
  local pos, size, dens, spread = p.v.position or .5, p.v.size or .4, p.v.density or .5, p.v.spread or .3
  local m = y + h * .8
  for i = 0, floor(w / 4) do local v = (.25 + .75 * abs(sin(i * .37)) * abs(sin(i * 1.24))) * h * .17; g.rect(x + i * 4, m - v, 2.4, 2 * v, dim(c(4), .55)) end
  local px, reach = x + w * pos, w * (.12 + .7 * spread)
  g.rect(max(x, px - reach / 2), y, min(x + w, px + reach / 2) - max(x, px - reach / 2), h, dim(c(1), .1))
  for k = 1, floor(5 + 30 * dens) do
    local gw = clamp((8 + 70 * size) * (.7 + .5 * r(k)), 6, 90)
    local gx, gy, bell = clamp(px + (r(k * 3) + r(k * 5) - 1) * reach / 2 - gw / 2, x, x + w - gw), y + 4 + r(k * 7) * h * .48, {}
    for i = 0, 8 do bell[#bell + 1] = gx + gw * i / 8; bell[#bell + 1] = gy + 9 - 9 * sin(pi_ * i / 8) end
    g.fill(bell, dim(c(k), .5)); g.line(gx, gy + 9, gx + gw, gy + 9, c(k), 1.2)
  end
  g.line(px, y, px, y + h, c(3), 1.6)
end
function draw.xy(b, p)
  local x, y, w, h = pane(b, p.title)
  h = h - 14
  grid(x, y, w, h, 8, 4)
  local px, py, z = x + w * clamp(pi.live(p.items[1])), y + h * (1 - clamp(pi.live(p.items[2]))), p.items[3] and clamp(pi.live(p.items[3])) or .4
  for k = 0, 6 do
    g.path(plot(function(u) local d = (x + w * u - px) / w; return clamp(y + h * (k + .5) / 7 + (py - y - h * (k + .5) / 7) * .75 * exp(-(d / (.12 + .3 * z)) ^ 2), y, y + h) end, x, x + w, 40), dim(c(4), .55), 1.1)
  end
  g.line(px, y, px, y + h, dim(c(1), .7)); g.line(x, py, x + w, py, dim(c(1), .7))
  g.circle(px, py, 6 + 12 * z, dim(c(1), .5)); g.circle(px, py, 5, c(3))
  g.text(x + w, y + h + 13, 11, p.names[1] .. " ▸", L.soft, "right", false, w / 2 - 4); g.text(x, y + h + 13, 11, p.names[2] .. " ▴", L.soft, "left", false, w / 2 - 4)
end
function draw.sweep(b, p)                          -- phaser, flanger, chorus
  local x, y, w, h = pane(b, p.title, p.text.rate)
  local depth, rate = p.v.depth or .5, p.v.rate or .3
  grid(x, y, w, h, 8)
  for k = 3, 1, -1 do
    local shift = (k - 1) * .05 * (1 + 2 * depth)
    local line = plot(function(u)
      local dip = 0
      for n = 0, 3 do dip = max(dip, exp(-((u - (.12 + shift + n * (.19 + .05 * rate))) / .03) ^ 2)) end
      return y + 6 + (h - 10) * dip * (.3 + .7 * (p.v.fb or depth))
    end, x, x + w, w > 300 and 160 or 100)
    if k == 1 then curve(line, y + h, c(1)) else g.path(line, dim(c(4), .8 - .2 * k), 1.2) end
  end
end
function draw.stereo(b, p)
  local x, y, w, h = pane(b, p.title, p.text.width)
  local cx, cy, R = x + w / 2, y + h - 2, min(h - 6, w / 2 - 8)
  g.arc(cx, cy, R, -90, 90, L.high, 1); g.arc(cx, cy, R / 2, -90, 90, L.line, 1)
  local open = 6 + 82 * p.v.width
  local fan = { cx, cy }
  for i = 0, 16 do local px, py = kit.at(cx, cy, R, -open + 2 * open * i / 16); fan[#fan + 1] = px; fan[#fan + 1] = py end
  g.fill(fan, dim(c(1), .22))
  for k = 1, 90 do local px, py = kit.at(cx, cy, R * (.15 + .8 * r(k)), (r(k * 3) + r(k * 7) - 1) * open); g.circle(px, py, 1.5, k % 3 == 0 and c(3) or c(1)) end
end
function draw.hit(b, p)
  local x, y, w, h = pane(b, p.title)
  local m, tune, dec, drive, nz = y + h / 2, p.v.tune or .4, p.v.decay, p.v.drive or 0, p.v.noise or 0
  g.line(x, m, x + w, m, L.high)
  local phase, k = 0, 1 + 5 * drive
  local fade = function(u) return exp(-u * (1.6 + 11 * (1 - dec))) end
  local n = 170
  curve(plot(function(u)
    phase = phase + (3 + 13 * tune) * (1 + 3.5 * exp(-u * 22)) / n * 2 * pi_
    local s = clamp(sin(phase) * k, -1, 1) * (1 - nz * .7) + (2 * r(u * 900) - 1) * nz * .7
    return m - (h / 2 - 3) * s * fade(u)
  end, x, x + w, n), m, c(1), 1.6)
  dashed(plot(function(u) return m - (h / 2 - 3) * fade(u) end, x, x + w, 60), c(3))
end
function draw.string(b, p)
  local x, y, w, h = pane(b, p.title)
  local m, pos, dec = y + h / 2 - 3, clamp(p.v.position or .3, .04, .96), p.v.decay or .6
  local function f(u) local s = 0; for j = 1, 6 do s = s + sin(pi_ * j * u) * sin(pi_ * j * pos) / j ^ (1.5 - .5 * (p.v.bright or .5)) end; return s end
  local top = .01
  for i = 0, 40 do top = max(top, abs(f(i / 40))) end
  for k = 0, 5 do
    local a = h * .42 * dec ^ (k * .5) * (1 - k * .15) / top
    g.path(plot(function(u) return m - a * f(u) end, x, x + w, 70), dim(k < 3 and c(1) or c(4), 1 - k * .14), k == 0 and 2 or 1)
    g.path(plot(function(u) return m + a * f(u) end, x, x + w, 70), dim(c(4), .55 - k * .07), 1)
  end
  g.rect(x - 2, m - 14, 4, 28, c(3)); g.rect(x + w - 2, m - 14, 4, 28, c(3))
  g.fill({ x + w * pos, y + h - 10, x + w * pos - 5, y + h, x + w * pos + 5, y + h }, c(2))
end

-- ── Which picture for which names ───────────────────────────────────────
local function set(words) local s = {}; for w in words:gmatch "%S+" do s[w] = true end; return s end
local roles = {
  attack = set "attack atk att a", decay = set "decay dcy dec d", sustain = set "sustain sus s", release = set "release rel r", hold = set "hold",
  cutoff = set "cutoff cut", freq = set "freq frequency", reso = set "resonance reso res peak q", env = set "env env_amt env_amount env_mod env_depth eg mod_env filt_env filter_env",
  mode = set "mode type style", time = set "time delay_time tempo division", fb = set "feedback fb fdbk regen repeats repeat", mix = set "mix wet dry_wet amount amt level send",
  size = set "size room", damp = set "damp damping tone hpf", pre = set "predelay pre_delay pre", rate = set "rate speed freq frequency", depth = set "depth amt amount int intensity amplitude mod_depth",
  shape = set "shape wave waveform type", wave = set "waveform wave shape wave_frame pos frame wave_pos start", pw = set "pw pulse_width duty width", level = set "level vol volume",
  detune = set "detune unison_detune unison", threshold = set "threshold thresh", ratio = set "ratio", low = set "low bass lo low_gain", mid = set "mid mids middle mid_gain", high = set "high treble hi high_gain", top = set "presence air brilliance",
  position = set "position pos scan strike", density = set "density dens grains", spread = set "spray spread scatter jitter random rand", grain = set "grain_size grain size length texture",
  width = set "width stereo_width spread wide stereo", tune = set "tune pitch freq", drive = set "drive dist distortion overdrive sat saturation fold fold_drive crush gain_drive dist_amt", noise = set "snappy noise snap", bright = set "bright brightness tone",
}
local function has(stem, words) for w in words:gmatch "%S+" do if stem:find(w, 1, true) then return true end end return false end

-- id, or the name where the id is only a number; words with "_" between
local function key_of(q)
  local id = q.id:gsub("^p_", "")
  if not id:find "%a%a" then id = q.name end
  return (id:gsub("(%l)(%u)", "%1_%2"):lower():gsub("[^%a%d]+", "_"):gsub("^_", ""):gsub("_$", ""))
end
-- "filter_attack" as a word of `role`: the rest is the stem, "filter".
local function split(key, role)
  local words = roles[role]
  if words[key] then return "" end
  for at in key:gmatch "()_" do if words[key:sub(at + 1)] then return key:sub(1, at - 1) end end
  local w, n = key:match "^(.-)_?(%d)$"             -- "cutoff2"
  if w and words[w] then return n end
end

-- kind, roles it can use, what must be there, a test for the stem
local movement = "cho flang phas ensemble"
local rules = {
  { "grains", "position grain density spread", function(p) return p.position and (p.density or p.grain) and true end, "Grains" },
  { "comp", "threshold ratio", function(p) return p.threshold and p.ratio end, "Compressor" },
  { "taps", "time rate freq fb mix", function(p, s, all) return p.fb and (p.time or p.rate or p.freq) and (has(s, "dly delay echo tape") or s == "" and not all.cutoff_there and not has(all.name, movement)) end, "Echo" },
  { "hall", "size decay time fb mix damp pre", function(p, s, all) return (p.size or p.decay or p.time or p.fb) and (has(s, "rev hall verb space shimmer") and not has(s, "delay dly") or s == "" and p.decay and (p.size or p.pre) and not all.attack_there) end, "Reverb" },
  { "sweep", "rate freq depth fb mix", function(p, s, all) return (p.rate or p.freq or p.depth) and (has(s, movement) or has(all.name, movement)) and not has(s, "lfo") end, "Movement" },
  { "lfo", "rate freq shape depth", function(p, s) return (p.rate or p.freq) and has(s, "lfo mg vib trem wobble flutter wow") end, "LFO" },
  { "env", "attack hold decay sustain release", function(p, s) return p.attack and (p.decay or p.release) or p.decay and p.sustain or p.decay and p.release and not has(s, "rev") end, "Envelope" },
  { "filter", "cutoff freq reso env mode", function(p, s) return p.cutoff or p.freq and (p.reso or has(s, "flt filt lpf hpf vcf")) and not has(s, "lfo osc") end, "Filter" },
  { "hit", "tune decay drive noise", function(p, s, all) return p.tune and p.decay and not all.body and (s ~= "" or all.drums) and not p.attack end, "Drum" },
  { "tone", "low mid high top", function(p) return (p.low and 1 or 0) + (p.mid and 1 or 0) + (p.high and 1 or 0) >= 2 end, "Tone" },
  { "osc", "wave pw level detune", function(p, s) return p.wave and (has(s, "osc vco wt w1 w2 w3 v1 v2 dco") or s == "" and (p.wave_word)) end, "Oscillator" },
  { "string", "position decay bright", function(p, s, all) return p.position and all.body end, "String" },
  { "shaper", "drive mode", function(p) return p.drive end, "Drive" },
  { "stereo", "width", function(p) return p.width end, "Stereo" },
}
local xy = set "harmonics timbre color colour morph structure geometry brightness material model_a texture"

local small = { lfo = "LFO", vcf = "VCF", vca = "VCA", vco = "VCO", hpf = "HPF", lpf = "LPF", eq = "EQ", fm = "FM", bd = "BD", sd = "SD", ch = "CH", oh = "OH", cp = "CP", lt = "LT", mt = "MT", ht = "HT", cy = "CY", rs = "RS", rc = "RC", cc = "CC", cb = "CB", lf = "LF", lm = "LM", hm = "HM", hf = "HF", mg = "MG" }
local function nice(stem) return (stem:gsub("_", " "):gsub("(%a)([%w]*)", function(a, b) return small[a .. b] or a:upper() .. b end)) end

-- Bands of an equaliser: freq and gain with the same stem
function M.bands(P)
  local by, r = {}, {}
  for i, q in ipairs(P.params) do
    local k = key_of(q)
    for role, words in pairs { freq = "freq frequency hz", gain = "gain db", q = "q width bw" } do
      for w in words:gmatch "%S+" do
        local stem = k:match("^(.-)_?" .. w .. "$")
        if stem and stem ~= "" and not has(stem, "lfo osc mod flt filt") then by[stem] = by[stem] or { stem = stem, at = i }; by[stem][role] = by[stem][role] or i end
      end
    end
  end
  for _, u in pairs(by) do if u.freq and u.gain then r[#r + 1] = u end end
  table.sort(r, function(a, b) return a.at < b.at end)
  return r
end
local function hertz(i)
  local n, k = pi.text(i):match "([%d%.]+)%s*(k?)"
  n = tonumber(n)
  return n and clamp(n * (k == "k" and 1000 or 1), 20, 20000)
end
function draw.eq(b, p)
  local x, y, w, h = pane(b, p.title)
  local m, n = y + h / 2, #p.bands
  for _, f in ipairs { 50, 100, 200, 500, 1000, 2000, 5000, 10000 } do
    local gx = x + w * log10(f / 20) / 3
    g.line(gx, y, gx, y + h, dim(L.line, .8))
    if f == 100 or f == 1000 or f == 10000 then g.text(gx + 3, y + h - 2, 11, f == 100 and "100" or f == 1000 and "1k" or "10k", L.high) end
  end
  g.line(x, m, x + w, m, L.high)
  local at = {}
  for i, q in ipairs(p.bands) do
    local f = hertz(q.freq)
    at[i] = { f and log10(f / 20) / 3 or (i - .5) / n, (clamp(pi.live(q.gain)) - .5) * 2, q.q and .05 + .16 * (1 - clamp(pi.live(q.q))) or .11 }
  end
  local function f(u)
    local s = 0
    for i, q in ipairs(at) do
      if i == 1 and n > 2 then s = s + q[2] / (1 + exp((u - q[1]) * 26)) elseif i == n and n > 2 then s = s + q[2] / (1 + exp(-(u - q[1]) * 26)) else s = s + q[2] * exp(-((u - q[1]) / q[3]) ^ 2) end
    end
    return m - clamp(s, -1.05, 1.05) * h * .44
  end
  curve(plot(f, x, x + w, 130), m, c(1))
  for i, q in ipairs(at) do
    local hx, hy = x + w * q[1], f(q[1])
    g.circle(hx, hy, 8, L.bg); g.circle(hx, hy, 8, c(i), 1.8); g.text(hx, hy + 4, 11, i, L.text, "center", true)
  end
end

local known, for_plugin = {}, nil
-- { panes }, each { kind, title, use = { role = parameter }, items, names }
function M.panes(page)
  local P = kit.plugin()
  if P ~= for_plugin then known, for_plugin = {}, P end
  if known[page] then return known[page] end
  local list = P.pages[page].params
  local look = P.look
  local all = { body = look.family == "koerper", drums = look.family == "drums", name = P.name:lower() }
  local keys, taken, found = {}, {}, {}
  for _, i in ipairs(list) do
    local k = key_of(P.params[i])
    keys[i] = k
    if split(k, "cutoff") then all.cutoff_there = true end
    if split(k, "attack") then all.attack_there = true end
  end
  local own = page == 1 and M.own[P.name]
  own = own and own(P)
  if own then for _, i in pairs(own.use) do taken[i] = true end end
  -- Numbered ones side by side: steps
  local rows = {}
  for _, i in ipairs(list) do local stem = keys[i]:match "^(.-)_?%d+$"; if stem and stem ~= "" then rows[stem] = rows[stem] or {}; table.insert(rows[stem], i) end end
  for stem, items in pairs(rows) do if #items >= 6 then found[#found + 1] = { kind = "steps", title = nice(stem), items = items, at = items[1], size = #items }; for _, i in ipairs(items) do taken[i] = true end end end
  -- Several bands with a frequency and a gain: one curve for all of them, wherever the page is
  local bands, near = M.bands(P), false
  -- "eq1" and "eqm1" are two equalisers: only the one of this page
  local here
  for _, i in ipairs(list) do for _, q in ipairs(bands) do if not here and (q.freq == i or q.gain == i or q.q == i) then here = q.stem:match "^(.-)%d+$" or "" end end end
  for k = #bands, 1, -1 do if (bands[k].stem:match "^(.-)%d+$" or "") ~= here then table.remove(bands, k) end end
  if #bands >= 2 then
    for _, i in ipairs(list) do for _, q in ipairs(bands) do if q.freq == i or q.gain == i or q.q == i then taken[i], near = true, near or i end end end
    if near then found[#found + 1] = { kind = "eq", title = "Equaliser", bands = bands, items = {}, at = near, size = 6 }; for _, q in ipairs(bands) do for _, i in ipairs { q.freq, q.gain, q.q } do table.insert(found[#found].items, i) end end end
  end
  for _, rule in ipairs(rules) do
    local by = {}
    for _, i in ipairs(list) do if not taken[i] then
      for role in rule[2]:gmatch "%S+" do
        local stem = split(keys[i], role)
        -- "filter_env" and "resonance" belong together although one has a stem
        if stem and rule[1] == "filter" and (role == "env" or role == "mode") and has(stem, "filt flt") and #stem <= 6 then stem = by[""] and "" or stem end
        if stem and rule[1] == "shaper" and role == "mode" and roles.drive[stem] then stem = "" end
        if stem then by[stem] = by[stem] or { n = 0 }; local u = by[stem]; if not u[role] then u[role] = i; u.n = u.n + 1; if role == "wave" and keys[i]:find "wave" then u.wave_word = true end; break end end
      end
    end end
    local stems = {}
    for s in pairs(by) do stems[#stems + 1] = s end
    table.sort(stems)
    for _, s in ipairs(stems) do
      local u = by[s]
      if rule[3](u, s, all) then
        local use, first, count = {}, 1e9, 0
        for role in rule[2]:gmatch "%S+" do if u[role] and not taken[u[role]] then use[role] = u[role]; first = min(first, u[role]); count = count + 1; taken[u[role]] = true end end
        if count > 0 then found[#found + 1] = { kind = rule[1], title = (s == "" or has(rule[4]:lower(), s)) and rule[4] or rule[1] == "shaper" and nice(s) .. " drive" or nice(s), use = use, at = first, size = count, stem = s } end
      end
    end
  end
  local two = {}
  for _, i in ipairs(list) do if not taken[i] and xy[keys[i]] then two[#two + 1] = i end end
  if #two >= 2 then
    found[#found + 1] = { kind = "xy", title = "Timbre", items = two, at = two[1], size = #two + 1, names = {} }
    for k, i in ipairs(two) do taken[i] = true; found[#found].names[k] = P.params[i].name end
  end
  local levels = {}
  for _, i in ipairs(list) do local k = keys[i]; if not taken[i] and #levels < 8 and (k:find "level$" or k:find "lvl$" or k:find "vol$" or k:find "volume$" or k:find "mix$" or k:find "^mix_" or k:find "gain$" or k:find "amt$") then levels[#levels + 1] = i end end
  if #levels >= 2 then
    local p = { kind = "bars", title = "Levels", items = levels, names = {}, at = levels[1], size = #levels }
    for k, i in ipairs(levels) do taken[i] = true; p.names[k] = P.params[i].name:gsub(" ?Level$", ""):gsub(" ?Volume$", ""):gsub(" ?Vol$", ""):gsub("^Mix ", ""); if p.names[k] == "" then p.names[k] = P.params[i].name end end
    found[#found + 1] = p
  end
  -- The four that say most, then in the order of the knobs
  local weight = { shaper = -.5, stereo = -.5, bars = -1.5, osc = .5, filter = 1.5, env = 1, grains = 2 }
  table.sort(found, function(a, b) local x, y = a.size + (weight[a.kind] or 0), b.size + (weight[b.kind] or 0); if x ~= y then return x > y end return a.at < b.at end)
  while #found > 4 do table.remove(found) end
  table.sort(found, function(a, b) return a.at < b.at end)
  if own then table.insert(found, 1, own); while #found > 4 do table.remove(found) end end
  if #found == 1 then
    local rest = {}
    local mine = {}
    for _, i in pairs(found[1].use or {}) do mine[i] = true end
    for _, i in ipairs(found[1].items or {}) do mine[i] = true end
    for _, i in ipairs(list) do if not mine[i] and #rest < 8 then rest[#rest + 1] = i end end
    if #rest > 0 then found[2] = { kind = "rows", title = "More on this page", items = rest } end
  end
  known[page] = found
  return found
end

-- One picture alone goes over both displays
local broad = set "eq steps env filter lfo taps hall sweep osc comp tone bars"
local LEFT, RIGHT = 0, 240
local function boxes(n, side)
  local h = BOTTOM - TOP
  if n <= 2 then return { { 0, TOP, 480, h } } end
  if n == 3 and side == 1 then return { { 0, TOP, 480, h } } end
  return { { LEFT, TOP, 240, h }, { RIGHT, TOP, 240, h } }
end
function M.has(page) return #M.panes(page) > 0 end
function M.draw(side, page)
  L = kit.look()
  local all = M.panes(page)
  local n = #all
  local list = pi.one() and { all[1], n > 2 and all[2] or nil } or n <= 2 and { all[side] } or n == 3 and (side == 1 and { all[1] } or { all[2], all[3] }) or { all[side * 2 - 1], all[side * 2] }
  local b = pi.one() and boxes(#list == 2 and 4 or 1, 1) or boxes(n, side)
  if n == 1 and not pi.one() and broad[all[1].kind] then list, b = { all[1] }, { { side == 1 and 0 or -480, TOP, 960, BOTTOM - TOP } } end
  for i, p in ipairs(list) do
    p.v, p.text = {}, {}
    for role, q in pairs(p.use or {}) do
      p.v[role] = clamp(pi.live(q))
      if role == "mode" or role == "shape" or role == "wave" or role == "time" or role == "decay" or role == "rate" or role == "ratio" or role == "width" or role == "size" or role == "grain" then p.text[role] = pi.text(q) end
    end
    if p.kind == "taps" then p.v.time = p.v.time or p.v.rate or 1 - (p.v.freq or .5); p.pingpong = kit.plugin().name:lower():find "ping" ~= nil
    elseif p.kind == "hall" then p.v.decay = p.v.decay or p.v.time or p.v.fb
    elseif p.kind == "grains" then p.v.size, p.text.size = p.v.grain, p.text.grain
    elseif p.kind == "lfo" or p.kind == "sweep" then p.v.rate = p.v.rate or p.v.freq
    elseif p.kind == "filter" then p.v.cutoff = p.v.cutoff or p.v.freq; p.hint = p.title .. " " .. kit.plugin().params[p.use.cutoff or p.use.freq].name; p.centred = p.use.env and pi.default and (pi.default(p.use.env) or 0) > .4 end
    draw[p.kind](b[i], p)
  end
end

-- ── Pictures of their own ───────────────────────────────────────────────
local function pick(P, wanted)                     -- role = "first_id second_id": the first that exists
  local use = {}
  for role, ids in pairs(wanted) do
    for id in ids:gmatch "%S+" do
      for i, q in ipairs(P.params) do if not use[role] and key_of(q) == id then use[role] = i end end
    end
  end
  return next(use) and use or nil
end
local function own(kind, title, wanted) return function(P) local use = pick(P, wanted); return use and { kind = kind, title = title, use = use, at = 0, size = 9 } end end
local cloud = { position = "position pos scan", size = "grain_size size grain length", density = "density dens", spread = "spray spread scatter random texture shape", fb = "feedback fb" }

function draw.hourglass(b, p)
  local x, y, w, h = pane(b, p.title)
  local pos, size, dens, rnd = p.v.position or .4, p.v.size or .4, p.v.density or .5, p.v.spread or .3
  local cx, half, top, bottom, mid = x + w / 2, min(w * .3, h * .55), y + 4, y + h - 2, y + h / 2
  local function wide(v) return 6 + (half - 8) * clamp(abs(v - mid) / (h / 2) * 1.25) ^ .6 end
  for _, s in ipairs { -1, 1 } do
    local line = {}
    for i = 0, 24 do local v = top + (bottom - top) * i / 24; line[#line + 1] = cx + s * (wide(v) + 2); line[#line + 1] = v end
    g.path(line, c(1), 2.4)
  end
  g.rect(cx - half - 14, top - 2, 2 * half + 28, 4, c(3)); g.rect(cx - half - 14, bottom - 2, 2 * half + 28, 4, c(3))
  local fill, bead = top + (mid - top) * (.2 + .5 * pos), 1.4 + 4 * size
  for k = 1, floor(50 + 110 * dens) do
    local v = fill + (mid - 6 - fill) * r(k) ^ .8
    g.circle(cx + (2 * r(k * 3) - 1) * max(1, wide(v) - bead - 3), v, bead * (.5 + .4 * r(k * 5)), dim(c(k), .85))
    local q = r(k * 7); v = bottom - 4 - (bottom - mid) * (.22 + .5 * pos) * q
    g.circle(cx + (2 * r(k * 11) - 1) * (1 - q) * (half - 10), v, bead * (.5 + .4 * r(k * 13)), dim(c(k + 1), .85))
  end
  for k = 0, 15 do g.circle(cx + (r(k + 40) - .5) * (3 + 18 * rnd), mid - 4 + (bottom - mid) * .62 * k / 16, bead * .6, c(2)) end
end
function draw.beads(b, p)
  local x, y, w, h = pane(b, p.title)
  local pos, size, n = p.v.position or .5, p.v.size or .5, floor(9 + 12 * (p.v.density or .5))
  local function f(u) return y + h * (.45 + .27 * sin(u * pi_ * 2.1 + .4)) end
  g.path(plot(f, x, x + w, 80), c(4), 2)
  for k = 1, n do
    local u = (k - .5) / n
    local q = exp(-((u - pos) / .2) ^ 2)
    local R = min((5 + 20 * size * (.25 + q)) * (1 + .25 * sin(k * 2.3)), w / n * .62)
    g.circle(x + w * u, f(u), R, dim(c(k), .45)); g.circle(x + w * u, f(u), R, c(k), 2); g.circle(x + w * u - R * .3, f(u) - R * .35, max(1.6, R * .2), L.text)
  end
  g.line(x + w * pos, y, x + w * pos, y + h, c(2), 1.6)
end
function draw.ice(b, p)
  local x, y, w, h = pane(b, p.title)
  local pos, size, tex, n = p.v.position or .5, p.v.size or .4, p.v.spread or .4, floor(14 + 26 * (p.v.density or .5))
  for k = 1, n do
    local u = (k - .5) / n
    local H, bw, lean, base = h * (.35 + .65 * exp(-((u - pos) / .3) ^ 2)) * (.45 + .53 * r(k)), w / n * (.9 + 1.6 * size), (r(k * 3) - .5) * 50 * tex, y + h
    local px = x + w * u
    local q = { px - bw / 2, base, px - bw * .3 + lean * .7, base - H * .72, px + lean, base - H, px + bw * .35 + lean * .6, base - H * .62, px + bw / 2, base }
    g.fill(q, dim(c(k), .45)); g.path(q, dim(c(k + 2), .8), 1.2); g.line(px + lean, base - H, px - bw * .05, base, c(3))
  end
  g.fill({ x + w * pos - 7, y, x + w * pos + 7, y, x + w * pos, y + 10 }, c(2))
end
function draw.clouds(b, p)
  local x, y, w, h = pane(b, p.title)
  local size, rain = p.v.size or .5, p.v.density or .5
  for k, q in ipairs { { .24, .42, 1 }, { .68, .6, 1.15 }, { .5, .24, .6 }, { .88, .28, .55 } } do
    local cx, cy, s = x + w * q[1], y + h * q[2], q[3] * h * (.17 + .12 * size)
    for i = 1, floor(3 + 12 * rain) do
      local px, py = cx + (r(k * 31 + i) - .5) * 2.6 * s, cy + .6 * s + r(k * 17 + i) * s
      if py < y + h - 12 then g.line(px, py, px - 3, py + 6 + 6 * r(i), c(k), 1.6) end
    end
    local tint = dim(c(k), .6)
    g.circle(cx - s, cy + .1 * s, .6 * s, tint); g.circle(cx - .1 * s, cy - .25 * s, .85 * s, tint); g.circle(cx + .9 * s, cy + .1 * s, .65 * s, tint)
    g.rect(cx - 1.1 * s, cy, 2.1 * s, .72 * s, tint, 4)
  end
end
function draw.loop(b, p)                            -- one loop of tape, a head that writes and one that reads
  local x, y, w, h = pane(b, p.title, p.text.time)
  local x0, x1, y0, y1, q = x + 14, x + w - 14, y + 8, y + h - 24, 20
  g.frame(x0, y0, x1 - x0, y1 - y0, c(1), q, 5)
  for _, at in ipairs { { x0 + q, y0 + q }, { x1 - q, y0 + q }, { x1 - q, y1 - q }, { x0 + q, y1 - q } } do g.circle(at[1], at[2], q - 7, L.bg); g.circle(at[1], at[2], q - 7, c(3), 2); g.circle(at[1], at[2], 3, c(3)) end
  local rec = x0 + q + 22
  local play = rec + 26 + (x1 - q - 60 - rec) * (p.v.time or .5)
  local fade = .2 + .75 * (p.v.fb or .4)
  local at, a = rec, 1
  for i = 1, 14 do if at > x1 - q then break end; g.rect(at + 6, y0 - 3, 7, 11, dim(c(3), a)); at, a = at + (play - rec), a * fade end
  for _, v in ipairs { { rec, "Rec", c(2) }, { play, "Play", c(3) } } do g.rect(v[1], y1 - 11, 20, 18, L.bg, 2); g.frame(v[1], y1 - 11, 20, 18, v[3], 2, 2); g.text(v[1] + 10, y1 + 21, 12, v[2], v[3], "center", true) end
end
function draw.heads(b, p)
  local x, y, w, h = pane(b, p.title, p.text.mode)
  local line, fb = y + h * .42, p.v.fb or .4
  g.rect(x, line - 3, w, 6, c(1))
  for i = 0, 15 do g.rect(x + w * i / 16 + 3, line - 3, 5, 6, c(4)) end
  g.rect(x + w * .04, line + 8, 24, 26, L.bg, 2); g.frame(x + w * .04, line + 8, 24, 26, c(2), 2, 2); g.text(x + w * .04 + 12, line + 48, 12, "Rec", c(2), "center", true)
  for k, u in ipairs { .3, .55, .8 } do
    local px, colour = x + w * u - 17, c(({ 3, 1, 4 })[k])
    g.fill({ px, line + 8, px + 34, line + 8, px + 34, line + 24, px + 26, line + 36, px + 8, line + 36, px, line + 24 }, colour)
    g.text(px + 17, line + 52, 14, k, colour, "center", true)
    for e = 0, 2 do local size = (line - y - 8) * (fb * .8 + .2) ^ e * (1 - .18 * (k - 1)); g.rect(px + 4 + e * 10, line - 6 - size, 6, size, dim(colour, .9)) end
  end
end
function draw.cassette(b, p)
  local x, y, w, h = pane(b, p.title)
  local W = min(w - 8, (h - 2) * 1.6); local H = W / 1.6
  local X, Y = x + (w - W) / 2, y + (h - H) / 2
  local run = p.v.time or .4
  g.rect(X, Y, W, H, L.panel, 8); g.frame(X, Y, W, H, c(1), 8, 2.5)
  g.rect(X + W * .07, Y + H * .08, W * .86, H * .56, dim(c(1), .85), 4); g.rect(X + W * .07, Y + H * .08, W * .86, H * .17, c(3), 3)
  g.text(X + W * .1, Y + H * .21, 13, p.text.time or "", L.on, "left", true, W * .5)
  g.rect(X + W * .18, Y + H * .32, W * .64, H * .27, L.bg, 12)
  for _, q in ipairs { { .3, 1 - run }, { .7, run } } do
    local cx, cy = X + W * q[1], Y + H * .455
    g.circle(cx, cy, H * (.08 + .05 * q[2]), c(4)); g.circle(cx, cy, H * .07, c(3)); g.circle(cx, cy, H * .035, L.bg)
  end
  g.path({ X + W * .2, Y + H, X + W * .25, Y + H * .76, X + W * .75, Y + H * .76, X + W * .8, Y + H }, c(1), 2)
  -- Worn tape: the more, the more of it is missing
  for k = 1, floor(26 * (p.v.age or 0)) do g.rect(X + W * (.19 + .6 * r(k)), Y + H * (.33 + .24 * r(k * 3)), 3, 2, dim(c(2), .8)) end
end
function draw.map(b, p)
  local x, y, w, h = pane(b, p.title)
  local px, py, R = x + w * (p.v.bright or .5), y + h * (1 - (p.v.tune or .5)), w * (.06 + .14 * (p.v.spread or .4))
  grid(x, y, w, h, 6, 4)
  local spots = { { .2, .3 }, { .45, .65 }, { .7, .35 }, { .85, .8 }, { .35, .15 } }
  for k = 1, 170 do
    local s = spots[k % 5 + 1]
    local dx, dy = x + w * clamp(s[1] + (r(k) + r(k * 3) - 1) * .22, .01, .99), y + h * (1 - clamp(s[2] + (r(k * 5) + r(k * 7) - 1) * .26, .02, .98))
    local on = (dx - px) ^ 2 + (dy - py) ^ 2 < R * R
    g.circle(dx, dy, on and 2.8 or 1.8, on and c(3) or dim(c(k), .6))
  end
  g.circle(px, py, R, c(3), 1.6)
end
M.own = {
  ["Airwindows Galactic"] = own("hall", "Space", { size = "bigness", decay = "replace", mix = "mix" }), Nimbus = own("hall", "Space", { decay = "decay", mix = "mix" }),
  ["Sidecar Metal"] = own("hit", "Metal", { tune = "tune", decay = "decay", drive = "fm_index" }), ["Sidecar Snare"] = own("hit", "Snare", { tune = "tune", decay = "body_decay", noise = "body_noise" }),
  ["Hatchet"] = own("string", "String", { position = "pickpos", decay = "sustain", bright = "bright" }), MooniVibe = own("sweep", "Vibe", { rate = "speed", depth = "intensity", mix = "mix" }),
  ["Boris Granular"] = own("hourglass", "Grains", cloud), Gresil = own("beads", "Beads", cloud), Verglas = own("ice", "Ice", cloud), Ambiotica = own("clouds", "Clouds", cloud), Mist = own("beads", "Beads", cloud),
  TapeDelay = own("loop", "Tape loop", { time = "time delay_time", fb = "feedback fb" }), ["Tape Echo 2"] = own("heads", "Three heads", { mode = "mode head_mode heads", fb = "feedback intensity fb", time = "rate repeat_rate time" }),
  Magneto = own("cassette", "Tape", { time = "time delay_time speed", age = "age wow_flutter wear crinkle flutter" }),
  Concat = own("map", "Sounds", { bright = "brightness bright target_x x", tune = "pitch target_y y", spread = "radius spread variation" }),
}
M.kinds = draw
return M
