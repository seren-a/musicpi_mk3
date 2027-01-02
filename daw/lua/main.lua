-- What the two displays show and what the controls do. Every page is a script of
-- its own (page_*.lua) with some of these functions:
--   keys()            eight labels above the displays, "*" in front = lit
--   draw(side)        1 = left, 2 = right
--   press(i)          a key above the displays
--   knob(i, turns)    1.0 is one revolution of the knob, less of one when it turns fast
--   touch(i, down)    a finger on a knob
--   pad(i, down)      1 is top left; pads() returns 16 {colour, bright}, or nil to keep playing notes
--   arrow(d)  wheel(d)  tick()
--   area()            x, y, width, height of what a mouse can take hold of; x runs over both displays
--   pointer(kind, x, y, amount, shift)   "down" (2 = double click), "move", "up", "wheel"
--   push(shift)       the big encoder pressed; pushed left or right it is arrow(d)
local kit = require "kit"
local state = require "state"
local pages = {}
for _, n in ipairs { "plugin", "macro", "map", "target", "lfo", "options", "auto", "store", "bluetooth", "channel", "metre", "arp", "stepfx", "presets", "scenes", "view", "groups", "chain", "pipes", "sync" } do pages[n] = require("page_" .. n) end

-- These need no plugin and look the same whichever one is loaded
local alone = { store = true, bluetooth = true, channel = true, metre = true, arp = true, scenes = true, view = true, groups = true, chain = true, pipes = true, sync = true }

local M = {}
-- StepFX has a page of its own in place of the plugin page
local function here()
  if state.view == "plugin" then local p = kit.plugin(); if p and p.look.page then return pages[p.look.page] end end
  return pages[state.view]
end
-- The pads are the steps of the pattern: also on pages that know nothing of steps, and
-- (loose) while no page of ours is on show at all. One with a use of its own for the pads
-- keeps them until STEP is pressed there.
local function own_steps() local p = here(); return p == pages.arp or p == pages.stepfx end
local function stepping()
  if M.loose then return pages.plugin end
  local p = here()
  if not state.steps or not p or p == pages.plugin or own_steps() then return nil end
  if not state.over and p.pads and p.pads() then return nil end
  return pages.plugin
end
function M.set_steps(on, loose, over)
  M.loose, state.over = loose, over
  if here() == pages.arp and not loose then if pages.arp.step_lamp() ~= on then pages.arp.step_key() end
  elseif (state.steps == true) ~= on then (here() == pages.stepfx and pages.stepfx or pages.plugin).step_key() end
end
M.own_steps = own_steps
local function on_pads(f, ...) local p = stepping() or here(); if p[f] then return p[f](...) end end
local function with(f, ...) local p = here(); if p[f] then return p[f](...) end end

function state.go(view)
  if view ~= "store" and view ~= "groups" then pi.chain("", "into") end   -- the browser fills the pad again
  if view == "lfo" or view == "options" then if state.kind ~= "lfo" then state.kind, state.slot = "lfo", 1 end
  elseif view == "macro" then if state.kind ~= "macro" then state.kind, state.slot = "macro", 1 end
  elseif view == "target" and state.kind == "auto" then state.kind, state.slot = "macro", 1 end
  state.view = view
  kit.dress = alone[view] and kit.neutral or nil
  kit.forget()
  with("enter")
  pi.redraw()
end

local function ready() return alone[state.view] or kit.plugin() end
function M.view() return state.view end
function M.open(view)
  local tab
  local rest = view:match("^chain%s+(%w+)$")
  if rest then pages.chain.show(rest); view = "chain" end
  local what = view:match("^channel%s+(%w+)$")
  if what then pages.channel.group = what == "group"; view = "channel" end
  view, tab = view:match("^(%a+)%s*(%d*)$")
  if view == "store" and tab ~= "" then pages.store.show(tonumber(tab)) end
  if view == "groups" and tab ~= "" then pages.groups.show(tonumber(tab)) end
  if view == "pipes" then pages.pipes.show(1) end
  if view == "map" and state.kind == "auto" then state.kind, state.slot = "macro", 1 end
  if pages[view] then state.go(view); state.before = nil end
end
function M.keys() return ready() and with("keys") or {} end
function M.draw(side)
  local L = kit.look()
  if L.pixel then g.pixel(table.unpack(L.pixel)) end
  g.rect(0, 0, kit.W, kit.H, L.bg)
  if L.glass then g.glow(374, 196, 250, g.mix(L.bg, L.colours[2], .42)); g.glow(125, 169, 220, g.mix(L.bg, L.colours[4], .42)) end
  if not ready() then
    local place, name = pi.focus()
    local side = pi.one() and 1 or side
    if side == 1 and place and name ~= "" and name ~= "Empty" then
      g.text(240, 130, 17, name .. " did not start", L.text, "center", true)
      g.text(240, 154, 14, "Is it installed? BROWSER > Synths shows it, and can load another one.", L.soft, "center")
    elseif side == 1 then g.text(240, 130, 17, "No plugin on this pad", L.text, "center", true); g.text(240, 154, 14, "BROWSER loads a synth or an effect into the chosen pad.", L.soft, "center") end
    return
  end
  kit.keys(side, M.keys())
  with("draw", side)
end
function M.press(i) if ready() and (M.keys()[i] or "") ~= "" then if not alone[state.view] then pi.step("Modulation") end; with("press", i); kit.forget() end end
function M.knob(i, turns, shift, gain)
  if not ready() then return end
  kit.gain = gain or 1                             -- how much the speed has added
  with("knob", i, shift and turns / 4 or turns, shift)
  kit.gain = 1
  kit.forget()
end
function M.touch(i, down) if down and not alone[state.view] then pi.step("Knob") end; if kit.plugin() then with("touch", i, down) end end
function M.pads() return (ready() or M.loose) and on_pads("pads") or nil end
-- Do the pads show steps?
function M.step_lamp()
  if here() == pages.arp and not M.loose then return pages.arp.step_lamp() end
  return state.steps == true and (stepping() ~= nil or state.view == "plugin")
end
function M.wheel(d, shift) if ready() then with("wheel", d, shift) end end
function M.area() if ready() then return with("area") end end
function M.pointer(kind, ...) if ready() then if kind == "down" and not alone[state.view] then pi.step("Mouse") end; with("pointer", kind, ...); kit.forget() end end
function M.tick()
  if state.held and not state.held.done and pi.time() - state.held.since > 0.45 then
    state.held.done = true
    if kit.plugin() and not stepping() then with("hold", state.held.pad) end
  end
  with("tick")
  -- Moving parts need repainting all the time, the rest only on change. Four times a
  -- second is enough to notice a preset or a hand on the plugin's own window.
  local busy = state.view == "lfo" or state.view == "auto" or (kit.plugin() and kit.moving()) or ready() and with("busy")
  pi.animate(busy == true)
  if not busy and pi.time() - (M.last or 0) > .25 then M.last = pi.time(); pi.redraw() end
end
function M.pad(i, down)
  if not ready() and not M.loose then return end
  if down then
    state.down[i] = true
    state.held = { pad = i, since = pi.time() }
    if not alone[state.view] then pi.step("Pad") end
    on_pads("pad_down", i)
  else
    state.down[i] = nil
    local h = state.held
    if h and h.pad == i then state.held = nil; if not h.done then on_pads("pad", i) end end
    on_pads("pad_up", i)
  end
  kit.forget()
end
function M.button(name, shift)
  if name == "navPush" then with("push", shift)
  elseif name == "navLeft" or name == "navRight" then with("arrow", name == "navRight" and 1 or -1, true)
  elseif (state.view == "store" or state.view == "pipes") and shift and name:sub(1, 5) == "arrow" then with("arrow", name == "arrowRight" and 1 or -1)
  elseif name == "macro" then
    if state.view == "macro" then state.kind = "macro"; state.go("map") else state.go("macro") end
  elseif name == "mod" then
    if state.view == "lfo" then state.kind = "lfo"; state.go("map") else state.go("lfo") end
  elseif name == "auto" then state.go("auto")
  elseif name == "arp" then if state.view == "arp" then pi.command("close") else state.go("arp") end
  elseif name == "channel" and shift then if state.view == "chain" then pi.command("close") else state.go("chain") end
  elseif name == "channel" then if state.view == "channel" then pi.command("close") else state.go("channel") end
  elseif name == "view" then if state.view == "view" then pages.view.push() else local from = state.view; state.go("view"); state.before = from end
  elseif name == "scene" then if state.view == "scenes" then pi.command("close") else state.go("scenes") end
  elseif name == "plugin" then
    if shift then if state.view == "presets" then state.go("plugin") else state.go("presets") end elseif state.view == "plugin" then pi.command("close") else state.go("plugin") end
  elseif name == "arrowLeft" or name == "arrowRight" then
    local d = name == "arrowRight" and 1 or -1
    if shift then pi.next_plugin(d); state.reset(); pi.redraw() elseif stepping() and pi.steps().count > 16 then pages.plugin.arrow(d) else with("arrow", d) end
  end
end
return M
