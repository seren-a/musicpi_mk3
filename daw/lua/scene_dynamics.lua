-- Gate and compressor at work: the curve on the left, the last seconds on the right.
-- A scene takes the place of the round knobs on the plugin page; see page_plugin.lua.
local kit = require "kit"
local M = {}
local LOW = -72
local function level(db, y, h) return y + h * (1 - (kit.clamp((db - LOW) / -LOW))) end
local function grid(x, y, w, h, L)
  for _, db in ipairs { -12, -24, -36, -48, -60 } do g.line(x, level(db, y, h), x + w, level(db, y, h), L.line) end
end

function M.busy() return pi.playing() end
-- With a mouse: drag the curve sideways for the threshold and up or down for the ratio,
-- the wheel is the knee. On the right drag the line of the threshold or of the gate.
local from
function M.area() return 0, 54, pi.one() and 480 or 960, 170 end
function M.pointer(turn, kind, x, y, amount, shift)
  local fine = shift and .25 or 1
  if kind == "wheel" then
    if x < 480 then turn("knee", amount * .04 * fine) else turn("makeup", amount * .02 * fine) end
  elseif kind == "down" then
    from = nil
    if x < 176 then from = { "curve", x, y }
    elseif x >= 480 then
      local d = dynamics.now(1)
      local function off(db) return math.abs(y - level(db, 60, 162)) end
      from = { d and d.range > .05 and off(d.gate_at) < off(d.threshold) and "gate" or "threshold", x, y }
    end
  elseif kind == "move" and from then
    local dx, dy = x - from[2], y - from[3]
    from[2], from[3] = x, y
    if from[1] == "curve" then
      turn("threshold", dx / 162 * 72 / 60 * fine)
      turn("ratio", dy / 162 * fine)               -- down is flatter, so more
    elseif from[1] == "threshold" then turn("threshold", -dy / 162 * 72 / 60 * fine)
    else turn("gate", -dy / 162 * 72 / 80 * fine) end
  elseif kind == "up" then from = nil end
end
function M.draw(side)
  local L, c = kit.look(), kit.look().colours
  local d = dynamics.now(1)
  if not d then return end
  local last = #d.input
  if side == 1 then
    -- The curve: what goes in along the bottom, what comes out upwards
    local x, y, s = 10, 60, 162
    g.rect(x, y, s, s, L.panel)
    for _, db in ipairs { -12, -24, -36, -48, -60 } do
      local t = s * (db - LOW) / -LOW
      g.line(x + t, y, x + t, y + s, L.line); g.line(x, y + s - t, x + s, y + s - t, L.line)
    end
    g.line(x, y + s, x + s, y, L.high)
    local pts, curve = {}, dynamics.curve(LOW, 0, 82)
    for i, out in ipairs(curve) do pts[#pts + 1] = x + s * (i - 1) / 81; pts[#pts + 1] = kit.clamp(level(out, y, s), y, y + s) end
    g.path(pts, c[2], 3)
    local at = kit.clamp((d.input[last] - LOW) / -LOW)
    if at > 0 then
      local k = kit.clamp(math.floor(at * 81 + 1.5), 1, 82)
      g.circle(x + s * at, kit.clamp(level(curve[k], y, s), y, y + s), 5, L.text)
    end
    -- In, reduction, out
    local function bar(bx, name, from, to, colour, text)
      g.text(bx + 17, y + 8, 12, name, L.soft, "center")
      g.rect(bx, y + 14, 34, s - 32, L.panel)
      if to > from then g.rect(bx, y + 14 + (s - 32) * (1 - to), 34, (s - 32) * (to - from), colour) end
      g.text(bx + 17, y + s - 2, 13, text, L.text, "center", true, 44)
    end
    local function dbs(v) return v <= LOW and "-inf" or string.format("%.0f", v) end
    bar(196, "In", 0, kit.clamp((d.input[last] - LOW) / -LOW), c[4], dbs(d.input[last]))
    local r = d.reduction[last]
    bar(244, "Comp", 1 - kit.clamp(r / 24), 1, c[2], string.format("%.1f", r))
    local q = d.gate[last]
    bar(292, "Gate", 1 - kit.clamp(q / 48), 1, c[1], q < .05 and "open" or string.format("%.0f", q))
    bar(340, "Out", 0, kit.clamp((d.output[last] - LOW) / -LOW), c[3], dbs(d.output[last]))
    g.text(394, y + 8, 12, "Reduction", L.soft)
    local most = 0
    for _, v in ipairs(dynamics.now(100).reduction) do most = math.max(most, v) end
    g.text(394, y + 40, 26, string.format("%.1f", most), L.text, "left", true)
    g.text(394, y + 58, 12, "last second", L.soft)
  else
    local x, y, w, h = 10, 60, 460, 162
    local n = 230                       -- 10 ms each
    local t = dynamics.now(n)
    g.rect(x, y, w, h, L.panel)
    grid(x, y, w, h, L)
    local a, b, red = { x, y + h }, {}, { x, y }
    local shut
    for i = 1, n do
      local px = x + w * (i - 1) / (n - 1)
      a[#a + 1] = px; a[#a + 1] = level(t.input[i], y, h)
      b[#b + 1] = px; b[#b + 1] = level(t.output[i], y, h)
      red[#red + 1] = px; red[#red + 1] = y + h * kit.clamp(t.reduction[i] / 24) * .6
      local closed = t.gate[i] > 1
      if closed and not shut then shut = px elseif not closed and shut then g.rect(shut, y + h - 5, px - shut, 5, c[1]); shut = nil end
    end
    if shut then g.rect(shut, y + h - 5, x + w - shut, 5, c[1]) end
    a[#a + 1] = x + w; a[#a + 1] = y + h; red[#red + 1] = x + w; red[#red + 1] = y
    g.fill(a, g.alpha(c[4], .45)); g.path(b, c[3], 1.6)
    g.fill(red, g.alpha(c[2], .55))
    local th = level(d.threshold, y, h); g.line(x, th, x + w, th, c[2], 1.5)
    if d.range > .05 then local q = level(d.gate_at, y, h); g.line(x, q, x + w, q, c[1], 1.5) end
  end
end
return M
