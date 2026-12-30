-- Get, update and remove plugins. The work is done by the program "musicpi";
-- store.run(action, ids ...) asks it, store.state() tells what it is doing.
-- BROWSER opens this page or the samples; the first four keys change between them.
-- Whatever is loaded goes into the chosen pad.
local kit, S = require "kit", require "state"
local identity = require "identity"
local G = require "groups"
local M = { tab = 2, row = 1, group = 0, only = 1, turns = {} }
local tabs = { "sample", "synth", "effect", "midi" }
local titles = { "Samples", "Synths", "Effects", "MIDI effects" }
local shows = { "All", "Installed", "Updates" }
local ROWS = 6

-- Icons and colours of the plugins identity.lua knows, by name
local looks = {}
for name, look in pairs(identity.plugins) do looks[name:lower()] = look; looks[look.title:lower()] = look end
local plain = {
  synth = { icon = "r2,4,20,16 !r7,4,1.2,16 !r11.4,4,1.2,16 !r15.8,4,1.2,16 !r5.8,4,3.6,9 !r10.2,4,3.6,9 !r14.6,4,3.6,9", colour = 0xe07fbd },
  effect = { icon = "^l1,12,23,12 r6,6,12,12 !^s7.5,12,9,3.4,1.5,0", colour = 0xa96fc4 },
  midi = { icon = "o12,12,10 c6.8,12.6,1.5 c8.6,8,1.5 c12,6.4,1.5 c15.4,8,1.5 c17.2,12.6,1.5", colour = 0xffb454 },
  app = { icon = "b2,4,20,16 r5,7,6,5 r13,7,6,5 r5,14,14,3", colour = 0xff4f8f },
}
local function face(p)
  local l = looks[p.name:lower()] or looks[p.id:lower()] or looks[p.name:lower() .. " one"]
  if l and l.icon then return l.icon, l.colours[1] end
  local f = plain[p.kind] or plain.app
  return f.icon, f.colour
end
M.face = face

-- What the tab shows, made anew only when the list or the choice changes
local all, seen, list, groups, updates = {}, "", {}, {}, 0
local function mine() return M.only > 1 end
local build
function build()
  list = {}
  local here_now = {}
  for _, p in ipairs(all) do
    local here = p.kind == tabs[M.tab] or p.kind == "app" and mine()   -- the DAW itself can have an update, too
    if here and (M.only == 1 or M.only == 2 and p.installed ~= "" or M.only == 3 and p.update) then
      if p.kind ~= "app" then here_now[#here_now + 1] = p end
      if M.group == 0 or G.title(p) == M.name then list[#list + 1] = p end
    end
  end
  groups = G.list(here_now)
  if M.group > 0 then
    M.group = 0
    for i, n in ipairs(groups) do if n == M.name then M.group = i end end
    if M.group == 0 then return build() end        -- that one is gone
  end
  table.sort(list, function(a, b)
    if mine() and (a.update == true) ~= (b.update == true) then return a.update == true end
    if a.name:lower() ~= b.name:lower() then return a.name:lower() < b.name:lower() end
    return a.id < b.id
  end)
  M.row = math.max(1, math.min(M.row, #list))
end
local function look_again()
  local now = store.revision() .. "/" .. pi.known() .. "/" .. G.revision
  if seen == now then return end
  seen, all, updates = now, store.plugins(), 0
  for _, p in ipairs(pi.known(true)) do all[#all + 1] = p end   -- what came from elsewhere, and what is built in
  for _, p in ipairs(all) do if p.update then updates = updates + 1 end end
  build()
end
local function chosen() look_again(); return list[M.row] end
local function busy() return store.state().busy == true end

-- Ticked plugins: what to get, and in the last tab what to update or remove
M.ticks = { get = {}, mine = {} }
M.waiting = {}                       -- asked for, and not dealt with yet
local function open_to(p) return p.installed == "" or p.update end
local function ticked(test)          -- in the order of the whole list
  local r, set, bytes = {}, mine() and M.ticks.mine or M.ticks.get, 0
  for _, p in ipairs(all) do if set[p.id] and test(p) then r[#r + 1] = p.id; bytes = bytes + (p.size or 0) end end
  return r, bytes
end
local function waits(p) return M.waiting[p.id] and (store.state().results or {})[p.id] == nil end
local function can_tick(p) return not p.known and (mine() and p.kind ~= "app" or not mine() and open_to(p) and not M.waiting[p.id]) end
local function rest_of_tab()         -- what "All" would add
  local r = {}
  for _, p in ipairs(list) do if can_tick(p) and not M.ticks.get[p.id] then r[#r + 1] = p end end
  return r
end
local function order(action, ids)    -- several can wait in line
  if #ids == 0 then return end
  for _, id in ipairs(ids) do M.waiting[id] = true; M.ticks.get[id] = nil; M.ticks.mine[id] = nil end
  store.run(action, table.unpack(ids))
end
local function number(word, n) return n > 0 and word .. " (" .. n .. ")" or word end

function M.enter() if store.revision() == 0 then store.run("list"); store.run("refresh") end; look_again(); build() end
function M.keys()
  look_again()
  local p, k = list[M.row], {}
  for i, t in ipairs { "Samples", "Synths", "Effects", "MIDI" } do k[i] = (i == M.tab and "*" or "") .. t end
  k[5], k[6], k[7], k[8] = "", "", "", "Groups"
  local loads = p and p.installed ~= "" and p.kind ~= "app" and "Load" or ""
  if not store.ready() then k[5] = loads; return k end
  if mine() then
    local some = #ticked(function() return true end)
    local new = some > 0 and #ticked(function(q) return q.update end) or 0
    k[5] = some > 0 and (new > 0 and number("Update", new) or "") or loads
    k[6] = busy() and "" or some > 0 and (M.sure == "all" and "*Really?" or number("Remove", some)) or loads ~= "" and not p.known and (M.sure == p.id and "*Really?" or "Remove") or ""
    k[7] = busy() and "Stop" or updates > 0 and "Update all" or "Refresh"
  else
    local n = #ticked(open_to)
    k[5] = n > 0 and "*" .. number("Install", n) or p and waits(p) and "" or p and p.installed == "" and "Install" or loads
    k[6] = p and can_tick(p) and (M.ticks.get[p.id] and "Untick" or "Tick") or ""
    k[7] = busy() and "Stop" or #rest_of_tab() > 0 and "Tick all" or n > 0 and "Untick all" or #all == 0 and "Refresh" or ""
  end
  return k
end
local function tick(p)
  if not p or not can_tick(p) then return end
  local set = mine() and M.ticks.mine or M.ticks.get
  set[p.id] = not set[p.id] or nil
end
local top
local function move(d) M.row = math.max(1, math.min(#list, M.row + d)); M.sure = nil; pi.redraw() end
function M.push() tick(chosen()); move(1) end
function M.press(i)
  local p, sure = chosen(), M.sure
  M.sure = nil
  if i == 1 then pi.command("samples")
  elseif i <= 4 then if i ~= M.tab then M.tab, M.row, M.group = i, 1, 0; build() end
  elseif i == 8 then require("page_groups").show(M.tab); S.go("groups")
  elseif i == 7 and busy() then store.run("stop"); M.waiting = {}
  elseif mine() then
    local some = ticked(function() return true end)
    if i == 5 then
      if #some > 0 then order("update", (ticked(function(q) return q.update end)))
      elseif p then pi.command("load " .. p.id) end
    elseif i == 6 then
      local what = #some > 0 and "all" or p and p.id
      if what and sure == what then order("remove", #some > 0 and some or { p.id }) else M.sure = what end
    elseif updates > 0 then
      local ids = {}
      for _, q in ipairs(all) do if q.update and q.id ~= "daw" then ids[#ids + 1] = q.id end end
      if #ids > 0 then order("update", ids) else pi.toast("In a terminal: musicpi update daw") end
    else store.run("refresh") end
  elseif i == 5 then
    local some = ticked(open_to)
    if #some > 0 then order("install", some)
    elseif p and p.installed == "" then order("install", { p.id })
    elseif p then pi.command("load " .. p.id) end
  elseif i == 6 then tick(p)
  elseif i == 7 then
    local more = rest_of_tab()
    if #all == 0 then store.run("refresh") end
    for _, q in ipairs(more) do M.ticks.get[q.id] = true end
    if #more == 0 then M.ticks.get = {} end
  end
  pi.redraw()
end
-- The list only scrolls when the chosen row would leave it
function top()
  local t = math.max(M.row - ROWS + 2, math.min(M.first or 1, M.row - 1))
  M.first = math.max(1, math.min(t, #list - ROWS + 1))
  return M.first
end
-- A click picks a row, one on its box ticks it, a double click loads or ticks
function M.area() return 0, 48, 480, 168 end
function M.pointer(kind, x, y, amount)
  if kind == "wheel" then move(amount > 0 and -1 or 1); return end
  if kind ~= "down" then return end
  local n = top() + (y - 48) // 28
  if not list[n] then return end
  local again = n == M.row and amount >= 2
  M.row, M.sure = n, nil
  local p = list[n]
  if x < 28 then tick(p)
  elseif again then if p.installed ~= "" and p.kind ~= "app" then pi.command("load " .. p.id) else tick(p) end end
  pi.redraw()
end
function M.wheel(d, shift) move(shift and d * ROWS or d) end
function M.arrow(d) local t = M.tab + d; if t >= 1 and t <= 4 then M.press(t) end end
-- Knob 1 walks through the list, 2 picks a group, 3 what to show
local function steps(i, turns, per_turn) return kit.steps("store " .. i, turns, per_turn) end
function M.knob(i, turns)
  if i == 1 then
    local n = steps(1, turns, 24)
    if n ~= 0 then move(n) end
  elseif i == 2 or i == 3 then
    local n = steps(i, turns, 12)
    if n == 0 then return end
    if i == 2 then M.group = kit.clamp(M.group + n, 0, #groups); M.name = groups[M.group]
    else M.only, M.sure = kit.clamp(M.only + n, 1, #shows), nil end
    M.row = 1; build(); pi.redraw()
  end
end
-- open("store", tab)
function M.show(tab) if tab >= 2 and tab <= 4 and tab ~= M.tab then M.tab, M.row, M.group = tab, 1, 0; build() end end
function M.tick() if busy() then pi.redraw() elseif next(M.waiting) then M.waiting = {}; pi.redraw() end end

local function wrap(text, size, width, most)
  local lines, now = {}, ""
  for w in text:gmatch("%S+") do
    local try = now == "" and w or now .. " " .. w
    if g.width(try, size) > width and now ~= "" then
      lines[#lines + 1] = now; now = w
      if #lines == most then lines[most] = lines[most] .. " ..."; return lines end
    else now = try end
  end
  if now ~= "" then lines[#lines + 1] = now end
  return lines
end

function M.draw(side)
  look_again()
  local L, s = kit.look(), store.state()
  if side == 1 then
    local some, bytes = ticked(function(p) return mine() or open_to(p) end)
    some = #some
    kit.head(titles[M.tab], some > 0 and some .. " ticked, " .. ("%.1f MB"):format(bytes / 1e6) or M.group > 0 and M.name or #list .. (#list == 1 and " plugin" or " plugins"))
    kit.strip(1, {
      { "Browse", #list > 0 and M.row .. " / " .. #list or "", v = #list > 1 and (M.row - 1) / (#list - 1) or 0 },
      { "Group", M.group > 0 and M.name or "All", v = #groups > 0 and M.group / #groups or 0 },
      { "Show", shows[M.only] .. (updates > 0 and M.only ~= 2 and " (" .. updates .. " new)" or ""), v = (M.only - 1) / (#shows - 1) } }, L.colours[1])
    if #list == 0 then
      local text = not store.ready() and "Only installed plugins: the musicpi program is not there." or s.busy and "Fetching the list ..." or s.message or "Nothing here yet."
      kit.note(text) return
    end
    local first = top()
    for i = 0, ROWS - 1 do
      local p = list[first + i]
      if p then
        local y, on = 48 + i * 28, first + i == M.row
        local icon, colour = face(p)
        if on then kit.row(0, y, 480, 28) end
        if can_tick(p) then
          local set = (mine() and M.ticks.mine or M.ticks.get)[p.id]
          if set then
            g.rect(8, y + 7, 14, 14, L.colours[1], 3); g.path({ 11, y + 14.5, 14, y + 17.5, 19, y + 11 }, 0x1a0a14, 2)
          else g.frame(8, y + 7, 14, 14, on and L.text or L.soft, 3, 1.3) end
        end
        kit.icon(30, y + 3, 22, icon, on and L.text or colour, on and (L.row or L.high) or L.bg)
        g.text(62, y + 19, 15, p.name, on and L.text or L.soft, "left", true, 250)
        local state, result = p.update and "Update" or p.installed ~= "" and "Installed" or "", (s.results or {})[p.id]
        if s.busy and M.waiting[p.id] then
          if result == true then state = "Done" elseif result == false then state = "Failed"
          elseif s.id == p.id then state = s.part and kit.percent(s.part) or "..." else state = "Waiting" end
        end
        g.text(468, y + 19, 13, state, p.update and 0xffb454 or on and L.text or L.colours[1], "right", true, 150)
      end
    end
    if #list > ROWS then g.rect(476, 48 + 168 * (first - 1) / #list, 3, 168 * ROWS / #list, L.colours[1]) end
    return
  end
  local p = list[M.row]
  local failed = {}                  -- after several at once, say which ones did not work
  for id, ok in pairs(s.results or {}) do if ok == false then failed[#failed + 1] = id end end
  if s.failed and #failed < 2 and s.id and s.id ~= "" and p and s.id ~= p.id then s.failed = false end -- was about another one
  if s.busy then
    local what = { install = "Installing", update = "Updating", remove = "Removing", refresh = "Fetching the lists" }
    kit.head(what[s.action] or "Working", s.of and s.of > 1 and s.number .. " of " .. s.of or "")
  elseif s.failed then kit.head("That did not work", "", 0xffb454)
  else
    local place, name = pi.focus()
    kit.head(p and p.name or "", place and place .. ": " .. name or "")
  end
  if s.busy then
    g.text(20, 90, 20, s.name or "", L.text, "left", true, 440)
    g.text(20, 116, 14, s.step or "Starting", L.soft)
    g.rect(20, 132, 440, 8, L.line, 4)
    if s.part then g.rect(20, 132, 440 * s.part, 8, L.colours[1], 4) end
    local left = 0
    for id in pairs(M.waiting) do if (s.results or {})[id] == nil then left = left + 1 end end
    if left > 1 then g.text(20, 170, 14, left .. " to go", L.text, "left", true) end
    g.text(20, 196, 13, "You can keep playing, and tick more in the meantime.", L.soft)
    return
  end
  if s.failed and s.message then
    table.sort(failed)
    local text = #failed > 1 and #failed .. " did not work: " .. table.concat(failed, ", ") .. ". The last one said: " .. s.message or s.message
    for i, t in ipairs(wrap(text, 14, 440, 3)) do g.text(20, 62 + i * 18, 14, t, L.text, "left", true) end
    if not p then return end
  end
  if not p then return end
  local icon, colour = face(p)
  local top = s.failed and s.message and 130 or 58
  g.rect(12, top, 64, 64, colour, 6); kit.icon(20, top + 8, 48, icon, 0x1a0a14, colour)
  g.text(90, top + 18, 14, "by " .. (p.author or "?"), L.soft, "left", true, 380)
  g.text(90, top + 38, 13, p.kind == "app" and "App" or G.title(p), L.soft, "left", false, 380)
  if not p.known then g.text(90, top + 58, 13, ("%s, %.1f MB, %s"):format(p.version or "?", (p.size or 0) / 1e6, p.license or "?"), L.soft, "left", false, 380) end
  local y = top + 86
  for _, t in ipairs(wrap(p.about or "", 14, 452, s.failed and 1 or 4)) do g.text(14, y, 14, t, L.text); y = y + 18 end
  y = y + 6
  if p.needs then for _, t in ipairs(wrap("Needs: " .. p.needs, 13, 452, 2)) do g.text(14, y, 13, t, 0xffb454); y = y + 16 end end
  if p.known then g.text(14, 264, 13, "Installed", L.colours[1], "left", true)
  elseif p.installed ~= "" then g.text(14, 264, 13, p.update and p.installed .. " installed, " .. p.version .. " is out" or "Installed" .. (p.installed ~= "?" and ", " .. p.installed or ""), L.colours[1], "left", true)
  elseif p.test == "silent" then g.text(14, 264, 13, "Loads, but made no sound by itself in the test.", L.soft) end
end
return M
