-- SCENES: which group plays which pattern. A pad launches its scene, all groups change on the
-- same beat; a pad without one keeps what plays now. The display shows them as they lie on the pads.
-- pi.scenes() tells how it stands, pi.scenes(what, slot, a, b) changes it (UiHost::changeScene).
local kit, namer = require "kit", require "namer"
local M = { at = 1, bank = 0, view = "patterns" }
local whens = { "Now", "Next beat", "Next bar", "End" }
local thens = { "Stays", "Next one", "One before", "First one", "Any other" }
local LEAVE, SILENT = -2, -1
local min, max, floor = math.min, math.max, math.floor

local state, at_time = nil, -1
local function now()
  if not state or pi.time() - at_time > .02 then
    state, at_time = pi.scenes(), pi.time()
    state.by = {}
    for _, s in ipairs(state.list) do state.by[s.slot] = s end
  end
  return state
end
local function act(what, slot, a, b) local ok = pi.scenes(what, slot, a or 0, b or 0); state = nil; pi.redraw(); return ok end
local function chosen() return now().by[M.at] end
local function choose(slot) if slot ~= M.at then M.sure = nil end; M.at = kit.clamp(slot, 1, 64); M.bank = (M.at - 1) // 16 end
local function launch(slot) if not act("launch", slot) then pi.toast("The song is playing. Switch to pattern mode for scenes") end end

function M.enter() namer.close(); M.sure = nil; state = nil; local s = now(); if s.current > 0 then choose(s.current) end end
function M.keys()
  if namer.on() then return namer.keys() end
  local s, k = now(), chosen()
  local dirty = k and s.changed and s.current == M.at
  return { k and "Rename" or "", k and (dirty and "*" or "") .. "Update" or "Save here", k and "Copy" or "", k and (M.sure and "*Sure?" or "Delete") or "",
    (M.view == "patterns" and "*" or "") .. "Patterns", (M.view == "play" and "*" or "") .. "Playing", "", k and "Launch" or "" }
end
function M.press(i)
  if namer.on() then return namer.press(i) end
  local s, sure = now(), M.sure
  M.sure = nil
  if i == 1 then local slot = M.at; namer.open(chosen().name, function(new) act("rename", slot, new); return true end)
  elseif i == 2 then act("keep", M.at)
  elseif i == 3 then
    for slot = M.at + 1, 64 do if not s.by[slot] then act("copy", M.at, slot); choose(slot); return end end
    pi.toast("No free pad behind this one")
  elseif i == 4 then if sure then act("remove", M.at) else M.sure = true end
  elseif i == 5 then M.view = "patterns" elseif i == 6 then M.view = "play"
  elseif i == 8 then launch(M.at) end
end
function M.push() if namer.on() then namer.push() elseif chosen() then launch(M.at) else act("keep", M.at) end end
function M.wheel(d) if namer.on() then namer.wheel(d) else choose(M.at + d) end; pi.redraw() end
function M.arrow(d, nav)
  if namer.on() then namer.arrow(d) elseif nav then choose(M.at + d) else choose(kit.clamp(M.bank + d, 0, 3) * 16 + (M.at - 1) % 16 + 1) end
  pi.redraw()
end

local function part_name(group, part)
  return part == LEAVE and "As it is" or part == SILENT and "Silent" or group.patterns[part + 1] or "?"
end
function M.knob(i, turns)
  if namer.on() then return namer.knob(i, turns) end
  local s, k = now(), chosen()
  if M.view == "play" then
    if i == 1 then local n = kit.steps("scene when", turns, 12); if n ~= 0 then act("when", M.at, kit.clamp(s.when + n, 1, #whens)) end
    elseif i == 2 then local n = kit.steps("scene start", turns, 12); if n ~= 0 then act("from_start", M.at, n > 0 and 1 or 0) end
    elseif i == 5 and k then local n = kit.steps("scene bars", turns, 24); if n ~= 0 then act("bars", M.at, kit.clamp(k.bars + n, 1, 64)) end
    elseif i == 6 and k then local n = kit.steps("scene then", turns, 12); if n ~= 0 then act("then", M.at, kit.clamp(k.follow + n, 1, #thens)) end end
    return
  end
  local group = s.groups[i]
  if not k or not group.there then return end
  local n = kit.steps("scene part " .. i, turns, 12)
  local to = kit.clamp(k.parts[i] + n, LEAVE, #group.patterns - 1)
  if to ~= k.parts[i] then act("part", M.at, i, to) end
end

-- 1 is bottom left on the pads and on the display, pads count from the top left
local function slot_of(p) return M.bank * 16 + (3 - (p - 1) // 4) * 4 + (p - 1) % 4 + 1 end
function M.pads()
  local s, r, L = now(), {}, kit.look()
  local blink = pi.time() % .5 < .25
  for p = 1, 16 do
    local slot = slot_of(p)
    if not s.by[slot] then r[p] = { 0, false }
    elseif slot == s.cued then r[p] = { L.colours[1], blink }
    else r[p] = { L.colours[1], slot == s.current } end
  end
  return r
end
function M.pad_down(p)
  if namer.on() then return end
  local slot = slot_of(p)
  choose(slot)
  if now().by[slot] then launch(slot) else act("keep", slot) end
end
function M.busy() return pi.playing() or now().cued > 0 end

local X, Y, W, H = 4, 50, 118, 44
function M.area() if not namer.on() then return 0, Y, 480, H * 4 end end
function M.pointer(kind, x, y, amount)
  if kind == "wheel" then return M.wheel(amount > 0 and -1 or 1) end
  if kind ~= "down" then return end
  local p = kit.clamp((y - Y) // H, 0, 3) * 4 + kit.clamp((x - X) // W, 0, 3) + 1
  M.pad_down(floor(p))
end

function M.draw(side)
  local L, s, k = kit.look(), now(), chosen()
  if side == 1 then
    if namer.on() then kit.head("Scene " .. M.at, ""); return namer.draw() end
    local cur = s.by[s.current]
    kit.head(s.cued > 0 and s.by[s.cued] and "Next: " .. s.by[s.cued].name or cur and cur.name .. (s.changed and " (changed)" or "") or "Scenes",
      "Pads " .. M.bank * 16 + 1 .. "-" .. M.bank * 16 + 16)
    for p = 1, 16 do
      local slot = slot_of(p)
      local it = s.by[slot]
      local x, y = X + (p - 1) % 4 * W, Y + (p - 1) // 4 * H
      local on = slot == s.current
      if it then
        g.rect(x + 2, y + 2, W - 4, H - 4, on and L.colours[1] or L.high, 4)
        g.text(x + 9, y + 18, 14, it.name, on and L.on or L.text, "left", true, W - 18)
        -- One mark per group: a line for a pattern, a dot for silence, nothing where it stays as it is
        for i = 1, 8 do
          local px, part = x + 9 + (i - 1) * 13, it.parts[i]
          if s.groups[i].there then
            if part >= 0 then g.text(px + 4, y + 35, 11, part + 1, on and L.on or L.soft, "center")
            elseif part == SILENT then g.circle(px + 4, y + 31, 1.5, on and L.on or L.soft) end
          end
        end
        if on and it.follow > 1 and s.beat >= 0 then g.rect(x + 2, y + H - 5, (W - 4) * min(1, s.beat / (it.bars * 4)), 3, L.on) end
      else g.frame(x + 2, y + 2, W - 4, H - 4, L.line, 4, 1) end
      if slot == s.cued then g.frame(x + 1, y + 1, W - 2, H - 2, pi.time() % .5 < .25 and L.text or L.colours[1], 5, 2)
      elseif slot == M.at then g.frame(x + 1, y + 1, W - 2, H - 2, L.text, 5, 1.5) end
    end
  else
    kit.head(k and k.name or "Pad " .. M.at .. " is free", k and (k.follow > 1 and k.bars .. (k.bars == 1 and " bar, then: " or " bars, then: ") .. thens[k.follow] or "") or "")
    if not k then
      g.text(240, 124, 16, "Press the pad to keep what plays now", L.text, "center", true)
      g.text(240, 148, 14, "A scene remembers the pattern of every group.", L.soft, "center")
    else
      for i, group in ipairs(s.groups) do
        local y = 50 + (i - 1) * 22
        local part = k.parts[i]
        g.rect(6, y + 2, 20, 18, group.there and part ~= LEAVE and L.colours[1] or L.line, 3)
        g.text(16, y + 16, 13, group.name, group.there and part ~= LEAVE and L.on or L.soft, "center", true)
        g.text(36, y + 16, 14, group.there and part_name(group, part) or "No group", group.there and part ~= LEAVE and L.text or L.soft, "left", group.there and part >= 0, 220)
        if group.there and part ~= LEAVE and group.now ~= part and s.current == M.at and s.cued <= 0 then g.text(470, y + 16, 13, "plays " .. part_name(group, group.now), L.soft, "right", false, 200) end
      end
    end
  end
  local knobs = {}
  if namer.on() then
  elseif M.view == "play" then
    knobs[1] = { "Launch", whens[s.when], v = (s.when - 1) / (#whens - 1) }
    knobs[2] = { "Patterns", s.from_start and "From step 1" or "Keep place", v = s.from_start and 1 or 0 }
    if k then knobs[5] = { "Length", k.bars .. (k.bars == 1 and " bar" or " bars"), v = k.bars / 64 }; knobs[6] = { "Then", thens[k.follow], v = (k.follow - 1) / (#thens - 1) } end
  elseif k then
    for i, group in ipairs(s.groups) do
      if group.there then knobs[i] = { "Group " .. group.name, part_name(group, k.parts[i]), v = (k.parts[i] + 2) / max(1, #group.patterns + 1) } end
    end
  end
  kit.strip(side, knobs, L.colours[1])
end
return M
