-- GROUPS: all groups of the browser at a glance on the left, one on each pad, and what is
-- in them on the right. Plugins are ticked and moved, groups made, named, ordered, deleted.
local kit, G, namer = require "kit", require "groups", require "namer"
local M = { kind = 1, at = 1, row = 1, ticks = {} }
local kinds, titles = { "synth", "effect", "midi" }, { "Synths", "Effects", "MIDI effects" }
local ROWS, ALL = 6, "All"
local max, min = math.max, math.min
local all, mine, cards, count, list = {}, {}, {}, {}, {}

local function name() return cards[M.at] or ALL end
local function build(keep)
  keep = keep or name()
  all, mine = {}, {}
  for _, p in ipairs(store.plugins()) do all[#all + 1] = p end
  for _, p in ipairs(pi.known(true)) do all[#all + 1] = p end
  for _, p in ipairs(all) do if p.kind == kinds[M.kind] then mine[#mine + 1] = p end end
  cards, count = G.list(mine, all)
  table.insert(cards, 1, ALL); count[ALL] = #mine
  M.at = 1
  for i, n in ipairs(cards) do if n == keep then M.at = i end end
  list = {}
  for _, p in ipairs(mine) do if M.at == 1 or G.title(p) == cards[M.at] then list[#list + 1] = p end end
  table.sort(list, function(a, b) if a.name:lower() ~= b.name:lower() then return a.name:lower() < b.name:lower() end; return a.id < b.id end)
  M.row = kit.clamp(M.row, 1, max(1, #list))
  M.seen = store.revision() .. "/" .. pi.known()
end
local function choose(i) if i ~= M.at and cards[i] then M.sure = nil; M.row = 1; build(cards[i]) end; pi.redraw() end
local function kind(k) if k ~= M.kind then M.kind, M.at, M.row, M.ticks, M.moving, M.sure = k, 1, 1, {}, nil, nil; build(ALL) end; pi.redraw() end
local function ticked() local r = {}; for _, p in ipairs(mine) do if M.ticks[p.id] then r[#r + 1] = p end end; return r end
-- open("groups", tab of the store)
function M.show(tab) kind(kit.clamp(tab - 1, 1, 3)) end
function M.enter() namer.close(); M.moving, M.sure, M.ticks = nil, nil, {}; build() end
function M.tick() if M.seen ~= store.revision() .. "/" .. pi.known() then build(); pi.redraw() end end

local function done() M.moving, M.ticks, M.drag = nil, {}, nil end
local function put(i)
  local to = cards[i]
  if not to or to == ALL then return end
  local n = #M.moving
  G.put(M.moving, to); pi.toast((n == 1 and M.moving[1].name or n .. " plugins") .. ": " .. to)
  done(); build(M.stay); pi.redraw()
end
local function create(after)
  local n, base = 1, "My group"
  while not G.free(all, n == 1 and base or base .. " " .. n) do n = n + 1 end
  namer.open(n == 1 and base or base .. " " .. n, function(new)
    if not G.create(all, new) then return false end
    build(new); if after then after() end
    return true
  end)
  namer.always()
end

function M.keys()
  if namer.on() then return namer.keys() end
  if M.moving then return { "", "", "", "", M.at > 1 and "*Here" or "", "Original", "New group", "Cancel" } end
  local n, p, own = #ticked(), list[M.row], M.at > 1 and name() ~= G.OTHER
  return { "New group", own and "Rename" or "", own and (M.sure and "*Really?" or "Delete") or "", titles[M.kind] == "MIDI effects" and "MIDI" or titles[M.kind],
    p and (M.ticks[p.id] and "Untick" or "Tick") or "", #list > 0 and (n > 0 and "Untick all" or "Tick all") or "", n > 0 and "Move (" .. n .. ")" or p and "Move" or "", "Back" }
end
local function tick() local p = list[M.row]; if p then M.ticks[p.id] = not M.ticks[p.id] or nil end end
local function move(d) M.row = kit.clamp(M.row + d, 1, max(1, #list)); pi.redraw() end
function M.press(i)
  if namer.on() then namer.press(i); pi.redraw(); return end
  local sure = M.sure
  M.sure = nil
  if M.moving then
    if i == 5 then put(M.at)
    elseif i == 6 then G.original(M.moving); done(); build(M.stay)
    elseif i == 7 then local what = M.moving; create(function() M.moving = what; M.stay = name(); put(M.at) end)
    elseif i == 8 then done(); build(M.stay) end
  elseif i == 1 then create()
  elseif i == 2 then local old = name(); namer.open(old, function(new) if not G.rename(all, old, new) then return false end; build(new); return true end)
  elseif i == 3 then if sure then G.remove(all, name()); build(ALL) else M.sure = true end
  elseif i == 4 then kind(M.kind % 3 + 1)
  elseif i == 5 then tick()
  elseif i == 6 then if #ticked() > 0 then M.ticks = {} else for _, p in ipairs(list) do M.ticks[p.id] = true end end
  elseif i == 7 then local some = ticked(); M.moving, M.stay = #some > 0 and some or { list[M.row] }, name()
  elseif i == 8 then require("page_store").show(M.kind + 1); require("state").go("store") end
  pi.redraw()
end
function M.push() if namer.on() then namer.push() elseif M.moving then put(M.at) else tick(); move(1) end end
function M.wheel(d, shift) if namer.on() then namer.wheel(d) elseif M.moving then choose(kit.clamp(M.at + d, 1, #cards)) else M.sure = nil; move(shift and d * ROWS or d) end; pi.redraw() end
function M.arrow(d) if namer.on() then namer.arrow(d) elseif not M.moving then kind(kit.clamp(M.kind + d, 1, 3)) end end
function M.knob(i, turns)
  if namer.on() then return namer.knob(i, turns) end
  if i == 1 then local n = kit.steps("groups", turns, 16); if n ~= 0 then choose(kit.clamp(M.at + n, 1, #cards)) end
  elseif i == 2 and not M.moving then
    local n = kit.steps("group place", turns, 14)
    for _ = 1, math.abs(n) do
      local shown = {}
      for k = 2, #cards do shown[k - 1] = cards[k] end
      if not G.shift(all, name(), n > 0 and 1 or -1, shown) then break end
      build()
    end
    if n ~= 0 then pi.redraw() end
  elseif i == 5 and not M.moving then local n = kit.steps("group plugin", turns, 24); if n ~= 0 then move(n) end end
end
-- Sixteen at a time, laid out like the pads
local function first() return (M.at - 1) // 16 * 16 end
local function colour(i) local c = kit.look().colours; return c[(i - 1) % #c + 1] end
function M.pads()
  local r = {}
  for i = 1, 16 do local n = first() + i; r[i] = cards[n] and not namer.on() and { colour(n), n == M.at } or { 0, false } end
  return r
end
function M.pad_down(i)
  local n = first() + i
  if namer.on() or not cards[n] then return end
  if M.moving then put(n) else choose(n) end
end
local function top() M.first = kit.clamp(kit.clamp(M.first or 1, M.row - ROWS + 2, max(1, M.row - 1)), 1, max(1, #list - ROWS + 1)); return M.first end
local function card(x, y) if x < 480 and y >= 48 then local n = first() + (y - 48) // 44 * 4 + x // 120 + 1; if (y - 48) // 44 < 4 and cards[n] then return n end end end
-- With a mouse: a click on a card or a row, and rows can be pulled onto a card
function M.area() if namer.on() then return end; return 0, 48, 960, 180 end
function M.pointer(what, x, y, amount)
  x, y = math.floor(x), math.floor(y)
  if what == "wheel" then if x < 480 then choose(kit.clamp(M.at + (amount > 0 and -1 or 1), 1, #cards)) elseif not M.moving then move(amount > 0 and -1 or 1) end
  elseif what == "down" then
    if x < 480 then local n = card(x, y); if n then if M.moving then put(n) else choose(n) end end; return end
    if M.moving then return end
    local n = top() + (y - 48) // 28
    if not list[n] or y >= 48 + ROWS * 28 then return end
    M.row = n
    if x < 508 then tick() else M.drag = { at = n } end
  elseif M.drag then
    M.drag.over = card(x, y)
    if what == "up" then
      local to, p = M.drag.over, list[M.drag.at]
      M.drag = nil
      if to and to > 1 and p then M.moving, M.stay = M.ticks[p.id] and ticked() or { p }, name(); put(to) end
    end
  end
  pi.redraw()
end

local function draw_card(n, x, y)
  local L, on, c = kit.look(), n == M.at, colour(n)
  local target = M.drag and M.drag.over == n and n > 1
  g.rect(x + 3, y + 2, 114, 40, on and c or L.panel, 4)
  if target then g.frame(x + 3, y + 2, 114, 40, L.text, 4, 2) end
  if not on then g.rect(x + 3, y + 2, 4, 40, c, 2) end
  local ink = on and kit.on_source() or L.text
  g.text(x + 13, y + 18, 13, cards[n], ink, "left", true, 100)
  g.text(x + 13, y + 35, 12, tostring(count[cards[n]] or 0), on and ink or L.soft)
end
function M.draw(side)
  local L = kit.look()
  if side == 1 then
    kit.head(M.moving and "Where to?" or "Groups", titles[M.kind])
    if namer.on() then return namer.draw() end
    for i = 0, 15 do local n = first() + i + 1; if cards[n] then draw_card(n, i % 4 * 120, 48 + i // 4 * 44) end end
    local own = M.at > 1 and name() ~= G.OTHER and not M.moving
    kit.strip(1, { { "Group", name(), v = #cards > 1 and (M.at - 1) / (#cards - 1) or 0 }, own and { "Place", M.at - 1, v = #cards > 2 and (M.at - 2) / (#cards - 2) or 0 } or nil }, L.colours[1])
    return
  end
  if M.moving then
    kit.head(#M.moving == 1 and M.moving[1].name or #M.moving .. " plugins", M.at > 1 and "to " .. name() or "")
    for i = 1, min(#M.moving, 7) do local p = M.moving[i]; g.text(20, 72 + i * 20 - 6, 14, i == 7 and #M.moving > 7 and "and " .. #M.moving - 6 .. " more" or p.name, L.text, "left", true, 280); if i < 7 or #M.moving == 7 then g.text(462, 72 + i * 20 - 6, 13, G.title(p), L.soft, "right", false, 150) end end
    g.text(240, 250, 14, "A pad puts them there. Original: where they came from.", L.soft, "center")
    return
  end
  local n = #ticked()
  kit.head(name(), n > 0 and n .. " ticked" or #list .. (#list == 1 and " plugin" or " plugins"))
  kit.strip(2, { [5] = { "Plugin", #list > 0 and M.row .. " / " .. #list or "", v = #list > 1 and (M.row - 1) / (#list - 1) or 0 } }, L.colours[1])
  if #list == 0 then kit.note(#mine == 0 and "No plugins here yet" or "Empty. Tick plugins in another group and move them here.") return end
  local from, face = top(), require("page_store").face
  for i = 0, ROWS - 1 do
    local p = list[from + i]
    if p then
      local y, on = 48 + i * 28, from + i == M.row
      local icon, c = face(p)
      if on then kit.row(0, y, 474, 28) end
      if M.ticks[p.id] then g.rect(8, y + 7, 14, 14, L.colours[1], 3); g.path({ 11, y + 14.5, 14, y + 17.5, 19, y + 11 }, 0x1a0a14, 2)
      else g.frame(8, y + 7, 14, 14, on and L.text or L.soft, 3, 1.3) end
      kit.icon(30, y + 3, 22, icon, on and L.text or c, on and (L.row or L.high) or L.bg)
      g.text(62, y + 19, 15, p.name, on and L.text or L.soft, "left", true, 250)
      g.text(462, y + 19, 13, M.at == 1 and G.title(p) or G.moved(p) and "Moved" or "", L.colours[1], "right", M.at > 1, 140)
    end
  end
  if #list > ROWS then g.rect(476, 48 + 168 * (from - 1) / #list, 3, 168 * ROWS / #list, L.colours[1]) end
end
return M
