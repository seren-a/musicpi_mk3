-- Eight macros to play with. The key above a macro opens its targets.
local kit, S = require "kit", require "state"
local M = {}
function M.name(i)
  local t = mod.targets("macro", i)
  return t[1] and kit.name(t[1].param) or ("Macro " .. i)
end
function M.keys() local k = {}; for i = 1, 8 do k[i] = #mod.targets("macro", i) > 0 and "Targets" or "Assign" end; return k end
function M.press(i) S.kind, S.slot, S.target = "macro", i, 1; S.go(#mod.targets("macro", i) > 0 and "target" or "map") end
local fingers = {}
function M.touch(i, down)
  if down then S.slot = i end
  fingers[i] = down or nil
  if not down then pi.let_go(-i) end
end
-- While recording, turning a macro writes a lane of its own (-1 to -8 for macro 1 to 8).
-- With a lane already there, turning moves all of it.
function M.turn(i, d)
  if pi.record(-i, d, fingers[i] == true) then return end
  local lane = mod.lane(-i)
  if lane then
    for _, q in ipairs(lane.points) do q.value = kit.clamp(q.value + d) end
    mod.lane(-i, lane)
  else mod.macro(i, kit.clamp(mod.macro(i) + d)) end
end
function M.knob(i, d) S.slot = i; M.turn(i, d) end
function M.arrow(d) S.slot = (S.slot - 1 + d) % 8 + 1; pi.redraw() end
M.wheel = M.arrow
function M.draw(side)
  local L, c = kit.look(), kit.source_colour("macro")
  kit.head(side == 1 and "Macros" or kit.plugin().name, side == 1 and "1 to 4" or "5 to 8", c)
  if side == 2 and pi.recording() then g.rect(424, 28, 48, 20, 0xe5304a, 3); g.text(448, 43, 13, "REC", 0xffffff, "center", true) end
  for k = 1, 4 do
    local i, x = (side - 1) * 4 + k, (k - 1) * 120 + 60
    local targets, v = mod.targets("macro", i), mod.macro(i)
    if i == S.slot then g.rect(x - 58, 48, 116, 222, L.panel, 4) end
    if k > 1 then g.line(x - 60, 54, x - 60, 264, L.line) end
    g.text(x, 64, 14, M.name(i), i == S.slot and L.text or L.soft, "center", true, 110)
    g.arc(x, 106, 33, -140, 140, L.line, 5)
    if #targets > 0 and v > .004 then g.arc(x, 106, 33, -140, kit.dial(v), c, 5) end
    g.circle(x, 106, 24, L.high)
    if mod.lane(-i) then g.circle(x + 44, 84, 9, kit.source_colour("auto")); g.text(x + 44, 88, 12, "A", kit.on_source(), "center", true) end
    local x1, y1 = kit.at(x, 106, 8, kit.dial(v)); local x2, y2 = kit.at(x, 106, 22, kit.dial(v)); g.line(x1, y1, x2, y2, L.text, 4)
    g.text(x, 155, 16, #targets > 0 and kit.percent(v) or "empty", #targets > 0 and L.text or L.soft, "center", true)
    for n = 1, math.min(4, #targets) do
      local t, y = targets[n], 172 + (n - 1) * 24
      local lo, hi = kit.range_of("macro", i, t)
      g.text(x - 51, y + 2, 12, kit.full(t.param), L.text, "left", false, 102)
      kit.bar(x - 51, y + 7, 102, 5, lo, hi, c, pi.live(t.param))
    end
    if #targets > 4 then g.text(x + 51, 155, 12, "+" .. #targets - 4, L.soft, "right") end
  end
end
return M
