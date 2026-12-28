-- METRE: how the steps of a pad are counted. pi.metre() tells how it stands,
-- pi.metre(key, value, all) changes it, all = every pad of the group.
local kit = require "kit"
local M = { all = false }
local sin, cos, pi2 = math.sin, math.cos, math.pi * 2
local when = { "Now", "Next beat", "Next bar", "Pattern end" }

local function set(key, value) pi.metre(key, value, M.all); pi.redraw() end
function M.keys()
  local m = pi.metre()
  local k = { (M.all and "" or "*") .. "Pad", (M.all and "*" or "") .. "All pads", "", m.own and "Follow group" or "" }
  for i, w in ipairs(when) do k[4 + i] = (m.when == i and "*" or "") .. w end
  return k
end
function M.press(i)
  if i <= 2 then M.all = i == 2 elseif i == 4 then set("follow", 1) elseif i > 4 then set("when", i - 4) end
  pi.redraw()
end
local function turn(i, key, now, low, high, turns, per)
  local n = kit.steps("metre " .. key, turns, per or 12)
  if n ~= 0 then set(key, kit.clamp(now + n, low, high)) end
end
function M.knob(i, turns)
  local m = pi.metre()
  if i == 1 then turn(i, "grid", m.grid, 1, #m.grids, turns, 8)
  elseif i == 2 then turn(i, "tuplet", m.tuplet, 1, #m.tuplets, turns)
  elseif i == 3 then turn(i, "steps", m.steps, 1, 1024, turns, 24)
  elseif i == 4 then turn(i, "speed", m.speed, 1, #m.speeds, turns)
  elseif i == 5 then turn(i, "from_start", m.from_start and 2 or 1, 1, 2, turns, 6)
  elseif i == 6 then turn(i, "bars", m.bars, 1, 16, turns)
  elseif i == 7 then turn(i, "per_bar", m.per_bar, 1, 64, turns, 24) end
end
function M.busy() return pi.playing() end

local function number(x) return x == math.floor(x) and string.format("%d", x) or (string.format("%.2f", x):gsub("0+$", "")) end
-- How often the group goes round until both begin together
local function together(m)
  local r = m.beats / (m.bars * 4)
  for n = 1, 999 do if math.abs(n * r - math.floor(n * r + .5)) < 1e-6 then return math.floor(n * r + .5) * m.bars end end
end

local function ring(m, x, y, r, L)
  local n = math.min(m.steps, 128)
  local per = m.steps / n
  local dot = math.min(9, pi2 * r / n * .36)
  for i = 0, n - 1 do
    local a = pi2 * i / n
    local on = false
    for s = math.floor(i * per) + 1, math.max(math.floor(i * per) + 1, math.floor((i + 1) * per)) do on = on or m.on[s] end
    local px, py = x + r * sin(a), y - r * cos(a)
    if on then g.circle(px, py, dot, L.colours[1]) else g.circle(px, py, dot * .55, L.high) end
  end
  if m.at >= 0 then
    local a = pi2 * m.at / m.steps
    g.path({ x + (r - 26) * sin(a), y - (r - 26) * cos(a), x + (r - 12) * sin(a), y - (r - 12) * cos(a) }, L.text, 3)
  end
  g.text(x, y + 9, 30, m.steps, L.text, "center", true)
  g.text(x, y + 26, 12, m.steps == 1 and "step" or "steps", L.soft, "center")
end

function M.draw(side)
  local L, m = kit.look(), pi.metre()
  if side == 1 then
    kit.head(m.place .. (m.name ~= "" and ": " .. m.name or ""), M.all and "Metre of all pads" or m.own and "Its own metre" or "Follows the group")
    ring(m, 100, 138, 72, L)
    local y = 82
    local function say(text, colour) g.text(212, y, 14, text, colour or L.text, "left", false, 256); y = y + 22 end
    say(m.grids[m.grid] .. (m.tuplet > 1 and ", " .. m.tuplets[m.tuplet] or "") .. (m.speed ~= m.plain and ", " .. m.speeds[m.speed] or ""))
    say(number(m.beats) .. (m.beats == 1 and " beat long" or " beats long"))
    say("Group: " .. m.bars * 4 .. " beats", L.soft)
    local n = together(m)
    if math.abs(m.beats - m.bars * 4) < 1e-6 then say("Begins with the group each time", L.soft)
    elseif n then say("Together again every " .. (n == 1 and "bar" or n .. " bars"), L.soft)
    else say("Drifts against the group", L.soft) end
    kit.strip(1, { { "Grid", m.grids[m.grid], v = (m.grid - 1) / (#m.grids - 1) }, { "Tuplet", m.tuplets[m.tuplet], v = (m.tuplet - 1) / (#m.tuplets - 1) },
      { "Steps", m.steps, v = m.steps / 64 }, { "Speed", m.speeds[m.speed], v = (m.speed - 1) / (#m.speeds - 1) } }, L.colours[1])
    return
  end
  kit.head(m.cued ~= "" and "Next: " .. m.cued or "Group", "When another pattern is chosen")
  -- One line per pad, all on the same scale of time
  local span = m.bars * 4
  for _, p in ipairs(m.pads) do span = math.max(span, p.beats) end
  local rows = math.max(1, #m.pads)
  local h = math.min(20, 172 / rows)
  for i, p in ipairs(m.pads) do
    local y = 52 + (i - 1) * h
    g.text(8, y + h * .5 + 4, math.min(12, h), p.name, p.chosen and L.text or L.soft, "left", p.chosen, 84)
    local x, w = 96, 376 * p.beats / span
    while x < 471.5 do
      local first = x == 96
      local room = math.min(w, 472 - x)
      g.rect(x, y + 1, math.max(1, room - 1.5), h - 2, first and L.high or L.panel, 2)
      for _, n in ipairs(p.hits) do
        local px = x + w * n
        if px < 471 then g.rect(px, y + 2, math.max(2, math.min(5, w / p.steps - 1)), h - 4, first and L.colours[1] or L.soft, 1) end
      end
      x = x + w
    end
    if p.at >= 0 then g.rect(96 + w * p.at, y, 2, h, L.text) end
  end
  if #m.pads == 0 then g.text(240, 140, 16, "BROWSER puts a sample or a synth on a pad", L.soft, "center", false, 460) end
  kit.strip(2, { [5] = { "New pattern", m.from_start and "From step 1" or "Keep place", v = m.from_start and 1 or 0 }, [6] = { "Bars", m.bars, v = m.bars / 16 },
    [7] = { "Steps/Bar", m.per_bar, v = m.per_bar / 64 } }, L.colours[1])
end
return M
