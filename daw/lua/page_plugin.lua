-- The plugin itself: eight knobs per page, with a ring for everything that moves them.
local kit, S = require "kit", require "state"
local M = {}
local function pages() return kit.plugin().pages end
local function here() local p = pages(); S.page = kit.clamp(S.page, 1, #p); return p[S.page] end
local function first() return ((S.half or 1) - 1) * 8 end
local function param(i) return here().params[first() + i] end
local function bank() return math.floor((S.page - 1) / 8) end

function M.enter() S.half = 1 end
function M.keys()
  local k = {}
  for i = 1, 8 do local a = pages()[bank() * 8 + i]; k[i] = a and ((bank() * 8 + i == S.page and "*" or "") .. a.name) or "" end
  return k
end
function M.press(i)
  local n = bank() * 8 + i
  if n == S.page then S.half = first() + 8 < #here().params and S.half + 1 or 1 else S.page, S.half = n, 1 end
end
function M.arrow(d)
  local b = kit.clamp(bank() + d, 0, math.floor((#pages() - 1) / 8))
  if b ~= bank() then S.page, S.half = b * 8 + 1, 1 end
end
function M.wheel(d) S.page, S.half = (S.page - 1 + d) % #pages() + 1, 1; pi.redraw() end

-- A knob held by a macro or a lane moves the whole range instead of doing nothing
function M.turn(p, d)
  for _, kind in ipairs { "lfo", "macro" } do for s = 8, 1, -1 do for _, t in ipairs(mod.targets(kind, s)) do
    if t.param == p and t.fixed then mod.assign(kind, s, p, { offset = kit.clamp(t.offset + d, -1, 1) }); return end
  end end end
  local lane = mod.lane(p)
  if lane then
    for _, q in ipairs(lane.points) do q.value = kit.clamp(q.value + d) end
    mod.lane(p, lane)
  else pi.set(p, kit.clamp(pi.base(p) + d)) end
end
function M.knob(i, d) local p = param(i); if p then M.turn(p, d) end end

function M.draw(side)
  local L, P = kit.look(), kit.plugin()
  g.rect(0, 24, 480, 28, L.colours[1])
  if side == 1 then
    kit.icon(7, 26, 24, L.icon, L.on, L.colours[1])
    g.text(38, 44, 18, L.title ~= "" and L.title or P.name, L.on, "left", true, 230)
    g.text(470, 43, 13, L.about ~= "" and L.about or kit.family().name, L.on, "right", false, 190)
  else
    local n = math.ceil(#here().params / 8)
    g.text(10, 43, 15, here().name, L.on, "left", true)
    g.text(470, 43, 13, n > 1 and ("Page " .. S.half .. " of " .. n) or "", L.on, "right", true)
  end
  for i = 1, 4 do
    local p = param((side - 1) * 4 + i)
    local x = (i - 1) * 120 + 60
    if i > 1 then g.line(x - 60, 60, x - 60, 264, L.line) end
    if p then
      local live, by = pi.live(p), kit.movers(p)
      g.text(x, 72, 14, kit.name(p), L.soft, "center", true, 114)
      if #by > 0 then
        for k = 1, math.min(2, #by) do g.arc(x, 134, 50 - (k - 1) * 5, kit.dial(by[k].low), math.max(kit.dial(by[k].high), kit.dial(by[k].low) + 3), by[k].colour, 4) end
        local px, py = kit.at(x, 134, 50, kit.dial(live)); g.circle(px, py, 5, L.text)
        kit.knob(x, 134, 27, pi.rest(p), L.colours[i])
        local w = math.min(#by, 4) * 28 - 4
        for k = 1, math.min(#by, 4) do
          local bx = x - w / 2 + (k - 1) * 28
          g.rect(bx, 226, 24, 15, by[k].colour, 3); g.text(bx + 12, 238, 12, by[k].tag, kit.on_source(), "center", true)
        end
        kit.bar(x - 50, 252, 100, 6, by[1].low, by[1].high, by[1].colour, live)
      else kit.knob(x, 138, 34, live, L.colours[i]) end
      if kit.family().knob == "balken" then
        local t = pi.text(p)
        g.text(x, #by > 0 and 140 or 146, #t < 6 and 30 or #t < 9 and 21 or 15, t, L.text, "center", true, 114)
      else g.text(x, 212, 17, pi.text(p), L.text, "center", true, 114) end
    end
  end
end
return M
