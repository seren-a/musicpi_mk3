-- VARIATION: how the plugin pages look. The right display shows the page itself.
local kit, looks, S = require "kit", require "looks", require "state"
local M = {}
local ROWS = 7
function M.keys()
  return { (S.picture and "*" or "") .. "Pictures", (S.picture and "" or "*") .. "Knobs", "", "", (looks.own and "*" or "") .. "Plugin colours", (looks.own and "" or "*") .. "Look colours", "", "" }
end
function M.press(i)
  if i <= 2 then S.picture = i == 1; pi.keep("picture", S.picture and "1" or "0") elseif i == 5 or i == 6 then looks.colours(i == 5) end
  pi.redraw()
end
local function go(d) looks.choose(looks.list[kit.clamp(looks.at() + d, 1, #looks.list)].id); pi.redraw() end
function M.wheel(d) go(d) end
function M.arrow(d) go(d) end
-- Back to the page it was opened from
function M.push() if S.before then S.go(S.before) else pi.command("close") end end
function M.knob(i, turns) local n = kit.steps("look", turns, 16); if n ~= 0 then go(n) end end
function M.area() return 0, 50, 480, ROWS * 31 end
local first = 1
function M.pointer(kind, x, y, amount)
  if kind == "wheel" then return go(amount > 0 and -1 or 1) end
  if kind == "down" then local l = looks.list[first + (y - 50) // 31]; if l then looks.choose(l.id); pi.redraw() end end
end
function M.draw(side)
  local L, at = kit.look(), looks.at()
  if side == 2 then
    local plugin = require "page_plugin"
    if not kit.plugin() then kit.head("No plugin on this pad", ""); kit.note("Load a synth or an effect to see it here"); return end
    kit.dress = nil
    g.rect(0, 24, 480, 248, kit.look().glass and 0 or kit.look().bg)
    plugin.draw(2)
    kit.dress = kit.neutral
    return
  end
  kit.head("Look", at .. " of " .. #looks.list)
  first = kit.clamp(at - 3, 1, #looks.list - ROWS + 1)
  for r = 0, ROWS - 1 do
    local l, y = looks.list[first + r], 50 + r * 31
    local on = first + r == at
    if on then kit.row(0, y, 472, 30) end
    if not L.pixel then
      local p = l.pixel or l.surface and { l.surface.bg, 0xe07fbd, 0xff4f8f } or { 0x120f08, 0xf4c63f, 0xff7a2e }
      g.rect(10, y + 6, 30, 18, p[1], 3); g.rect(14, y + 10, 10, 10, p[2]); g.rect(27, y + 10, 9, 10, p[3]); g.frame(10, y + 6, 30, 18, L.line, 3, 1)
    end
    g.text(L.pixel and 12 or 52, y + 20, 15, l.name, L.text, "left", on)
    g.text(462, y + 20, 12, l.about, on and L.text or L.soft, "right")
  end
  g.rect(475, 50, 3, 217, L.line, 1); g.rect(475, 50 + 217 * (first - 1) / #looks.list, 3, 217 * ROWS / #looks.list, L.colours[1], 1)
end
return M
