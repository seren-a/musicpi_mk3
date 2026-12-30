-- The plugin itself: eight knobs per page, with a ring for everything that moves them.
local kit, S, picture = require "kit", require "state", require "picture"
local M = {}
local function pages() return kit.plugin().pages end
local function here() local p = pages(); S.page = kit.clamp(S.page, 1, #p); return p[S.page] end
-- On one display there are four knobs, 5 to 8, and four pages to pick from
local function per() return pi.one() and 4 or 8 end
local function halves() return math.max(1, math.ceil(#here().params / per())) end
local function first() S.half = kit.clamp(S.half or 1, 1, halves()); return (S.half - 1) * per() end
local function param(i) if pi.one() then i = i - 4 end; return i > 0 and here().params[first() + i] or nil end
-- In place of the round knobs: the drawing of a plugin of our own, or pictures of what the knobs do
local pictures = { draw = function(side) picture.draw(side, S.page) end }
local function scene()
  local s = kit.look().scene
  return s and require("scene_" .. s) or S.picture and picture.has(S.page) and pictures or nil
end
local function bank() return math.floor((S.page - 1) / per()) end

function M.enter() S.half = 1; S.step = nil end
function M.keys()
  local k = {}
  if pi.one() then
    for i = 1, 4 do local n = bank() * 4 + i; k[i] = ""; k[i + 4] = pages()[n] and (n == S.page and "*" or "") .. pages()[n].name or "" end
    return k
  end
  for i = 1, 8 do local a = pages()[bank() * 8 + i]; k[i] = a and ((bank() * 8 + i == S.page and "*" or "") .. a.name) or "" end
  if S.steps and S.step and #mod.locks(S.step) > 0 then k[8] = "Clear step" end
  return k
end
function M.press(i)
  if i == 8 and M.keys()[8] == "Clear step" then pi.step("Step"); mod.unlock(S.step); return end
  local n = bank() * per() + (pi.one() and i - 4 or i)
  if n == S.page then S.half = S.half < halves() and S.half + 1 or 1 else S.page, S.half = n, 1 end
end
-- STEP: the pads are the steps of the pattern. A tap sets or clears one. Hold one and
-- turn a knob, and the knob stands there on this step only.
local function bars() return math.ceil(pi.steps().count / 16) end
function M.step_key() S.steps = not S.steps; S.step, S.bar = nil, 0; pi.redraw() end
local function step_of(pad) return (3 - (pad - 1) // 4) * 4 + (pad - 1) % 4 + 1 + (S.bar or 0) * 16 end
function M.pad_down(i) if S.steps and step_of(i) <= pi.steps().count then S.step = step_of(i) end end
function M.pad(i) local n = step_of(i); if S.steps and n <= pi.steps().count then pi.toggle_step(n) end end
function M.pad_up() if next(S.down) == nil then S.step = nil end end
function M.pads()
  if not S.steps then return nil end
  local s, r, c = pi.steps(), {}, kit.look().colours[1]
  for i = 1, 16 do
    local n = step_of(i)
    if n > s.count then r[i] = { 0, false }
    elseif n == S.step or n == s.now then r[i] = { 0xffffff, true }
    elseif kit.plugin() and #mod.locks(n) > 0 then r[i] = { kit.source_colour("auto"), true }
    else r[i] = { s.on[n] and c or kit.look().line, s.on[n] == true } end
  end
  return r
end
local fingers = {}
function M.touch(i, down)
  local p = param(i)
  if not p then return end
  if down then S.hot = i end
  fingers[p] = down or nil
  if not down then pi.let_go(p) end
end
-- The keys left and right go through the pages; so does the big encoder pushed sideways
function M.arrow(d, sideways)
  if S.steps and bars() > 1 and not sideways then S.bar = ((S.bar or 0) + d) % bars(); S.step = nil; pi.redraw(); return end
  local half = (S.half or 1) + d
  if half >= 1 and half <= halves() then S.half = half
  else
    S.page = (S.page - 1 + d) % #pages() + 1
    S.half = d > 0 and 1 or halves()
  end
  pi.redraw()
end
-- The big encoder pressed: over one display or both
-- With SHIFT: pictures or knobs
function M.push(shift)
  if shift then S.picture = not S.picture; pi.keep("picture", S.picture and "1" or "0"); pi.toast(S.picture and "Pictures" or "Knobs"); pi.redraw(); return end
  pi.command("span")
end
-- Up and down turn the parameter that was touched last, shift in fine steps
function M.wheel(d, shift)
  if not param(S.hot or 1) then S.hot = pi.one() and 5 or 1 end
  local p = param(S.hot or 1)
  if p then local n = pi.states(p); M.turn(p, -d * (n and 1.001 / math.max(20, math.min(n - 1, 200)) or shift and .005 or .02)) end
  pi.redraw()
end

-- A knob held by a macro or a lane moves the whole range instead of doing nothing
function M.turn(p, d)
  -- With a few positions only whole ones count, or it would never leave the one it is on
  local n = pi.states(p)
  if n then
    local k = kit.steps("state " .. p, d, math.max(20, math.min(n - 1, 200)))
    if k == 0 then return end
    d = k / (n - 1)
  end
  if S.steps and S.step then
    if S.held then S.held.done = true end      -- more than a tap
    local _, ok = mod.lock(p, S.step, d)
    if not ok then pi.toast("No room left in this lane") end
    return
  end
  if pi.record(p, d, fingers[p] == true) then return end
  for _, kind in ipairs { "lfo", "macro" } do for s = 8, 1, -1 do for _, t in ipairs(mod.targets(kind, s)) do
    if t.param == p and t.fixed then mod.assign(kind, s, p, { offset = kit.clamp(t.offset + d, -1, 1) }); return end
  end end end
  local lane = mod.lane(p)
  if lane then
    for _, q in ipairs(lane.points) do q.value = kit.clamp(q.value + d) end
    mod.lane(p, lane)
  else pi.set(p, kit.clamp(pi.base(p) + d)) end
end
function M.area() local s = scene(); if s and s.area then return s.area() end end
function M.pointer(...)
  local s = scene()
  if not (s and s.pointer) then return end
  local function turn(id, d)
    for i, p in ipairs(kit.plugin().params) do if p.id == id then M.turn(i, d); return end end
  end
  s.pointer(turn, ...)
end
function M.busy() local s = scene(); return s and s.busy and s.busy() end
function M.knob(i, d) S.hot = i; local p = param(i); if p then M.turn(p, d) end end

function M.draw(side)
  local L, P = kit.look(), kit.plugin()
  local one = pi.one()
  g.rect(0, 24, 480, 28, L.colours[1])
  if one then
    kit.icon(7, 26, 24, L.icon, L.on, L.colours[1])
    g.text(38, 44, 18, L.title ~= "" and L.title or P.name, L.on, "left", true, 230)
    g.text(470, 43, 13, here().name .. (halves() > 1 and "  " .. S.half .. " of " .. halves() or ""), L.on, "right", true, 190)
  elseif side == 1 then
    kit.icon(7, 26, 24, L.icon, L.on, L.colours[1])
    g.text(38, 44, 18, L.title ~= "" and L.title or P.name, L.on, "left", true, 230)
    g.text(470, 43, 13, L.about ~= "" and L.about or kit.family().name, L.on, "right", false, 190)
  else
    local n = halves()
    g.text(10, 43, 15, here().name, L.on, "left", true)
    local right = n > 1 and ("Page " .. S.half .. " of " .. n) or ""
    if S.steps then
      right = S.step and "Step " .. S.step .. (#mod.locks(S.step) > 0 and ", locked" or "") or "Tap: step on or off. Hold and turn: only this step"
      if bars() > 1 and not S.step then right = "Bar " .. (S.bar or 0) + 1 .. " of " .. bars() .. ": " .. right end
    end
    g.text(470, 43, 13, right, L.on, "right", true, 300)
    if pi.recording() and not S.steps then g.rect(424, 28, 48, 20, 0xe5304a, 3); g.text(448, 43, 13, "REC", 0xffffff, "center", true) end
  end
  if scene() then
    local knobs = {}
    for i = 1, 8 do
      local p = param(one and i + 4 or i)
      if p then
        local locked, by = S.steps and S.step and mod.lock(p, S.step), kit.movers(p)
        knobs[i] = { kit.name(p) .. (by[1] and "  " .. by[1].tag or ""), locked and pi.text(p, locked) or pi.text(p), v = locked or pi.live(p), colour = by[1] and by[1].colour or L.colours[1] }
      end
    end
    if one then side = 1 end
    scene().draw(side)
    kit.strip(side, knobs, L.colours[1])
    return
  end
  for i = 1, 4 do
    local p = param((side - 1) * 4 + i)
    local x = (i - 1) * 120 + 60
    if i > 1 then g.line(x - 60, 60, x - 60, 264, L.line) end
    if p then
      local live, by = pi.live(p), kit.movers(p)
      local locked = S.steps and S.step and mod.lock(p, S.step)
      if locked then live, by = locked, {} end
      local hot = (side - 1) * 4 + i == (S.hot or (one and 5 or 1))
      g.text(x, 72, 14, kit.name(p), hot and L.text or L.soft, "center", true, 114)
      if hot then g.rect(x - 14, 77, 28, 2, L.colours[1], 1) end      -- what up and down turn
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
      else g.text(x, 212, 17, locked and pi.text(p, locked) or pi.text(p), L.text, "center", true, 114) end
    end
  end
end
return M
