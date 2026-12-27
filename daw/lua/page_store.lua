-- Get, update and remove plugins. The work is done by the program "musicpi";
-- store.run(action, ids ...) asks it, store.state() tells what it is doing.
local kit, S = require "kit", require "state"
local identity = require "identity"
local M = { tab = 1, row = 1, group = 0, turn = 0 }
local tabs = { "synth", "effect", "midi", "mine" }
local titles = { "Synths", "Effects", "MIDI effects", "Installed" }
local ROWS = 8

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
local function words(s) return (s:gsub("-", " "):gsub("^%l", string.upper)) end

-- What the tab shows, made anew only when the list or the choice changes
local all, seen, list, groups, updates = {}, -1, {}, {}, 0
local function build()
  list, groups = {}, {}
  local has = {}
  for _, p in ipairs(all) do
    local here = tabs[M.tab] == "mine" and p.installed ~= "" or p.kind == tabs[M.tab]
    if here then
      if p.group and p.group ~= "" and not has[p.group] then has[p.group] = true; groups[#groups + 1] = p.group end
      if M.group == 0 or groups[M.group] == nil or p.group == M.name then list[#list + 1] = p end
    end
  end
  table.sort(groups)
  if tabs[M.tab] == "mine" then table.sort(list, function(a, b) if a.update ~= b.update then return a.update end return a.name:lower() < b.name:lower() end) end
  M.row = math.max(1, math.min(M.row, #list))
end
local function look_again()
  if seen == store.revision() then return end
  seen, all, updates = store.revision(), store.plugins(), 0
  for _, p in ipairs(all) do if p.update then updates = updates + 1 end end
  build()
end
local function chosen() look_again(); return list[M.row] end
local function busy() return store.state().busy == true end

function M.enter() if store.revision() == 0 then store.run("list"); store.run("refresh") end; look_again(); build() end
function M.keys()
  look_again()
  local p, k = list[M.row], {}
  for i, t in ipairs { "Synths", "Effects", "MIDI", updates > 0 and "Mine (" .. updates .. ")" or "Mine" } do k[i] = (i == M.tab and "*" or "") .. t end
  if busy() or not store.ready() then k[5], k[6], k[7] = "", "", "" else
    k[5] = p and (p.update and "Update" or p.installed == "" and "Install") or ""
    k[6] = p and p.installed ~= "" and p.kind ~= "app" and (M.sure == p.id and "*Really?" or "Remove") or ""
    k[7] = updates > 0 and "Update all" or "Refresh"
  end
  k[8] = "Close"
  return k
end
function M.press(i)
  local p = chosen()
  if i <= 4 then M.tab, M.row, M.group, M.sure = i, 1, 0, nil; build()
  elseif i == 5 and p then store.run(p.update and "update" or "install", p.id)
  elseif i == 6 and p then
    if M.sure == p.id then M.sure = nil; store.run("remove", p.id) else M.sure = p.id end
  elseif i == 7 then store.run(updates > 0 and "update" or "refresh")
  elseif i == 8 then pi.command("close") end
  pi.redraw()
end
local function move(d) M.row = math.max(1, math.min(#list, M.row + d)); M.sure = nil; pi.redraw() end
function M.wheel(d, shift) move(shift and d * ROWS or d) end
function M.arrow(d) M.press((M.tab - 1 + d) % 4 + 1) end
function M.knob(i, turns)
  if i == 1 then
    M.turn = M.turn + turns * 24
    local n = M.turn >= 0 and math.floor(M.turn) or math.ceil(M.turn)
    if n ~= 0 then M.turn = M.turn - n; move(n) end
  elseif i == 2 then
    M.turn2 = (M.turn2 or 0) + turns * 12
    local n = M.turn2 >= 0 and math.floor(M.turn2) or math.ceil(M.turn2)
    if n ~= 0 then
      M.turn2 = M.turn2 - n
      M.group = math.max(0, math.min(#groups, M.group + n)); M.name = groups[M.group]; M.row = 1; build(); pi.redraw()
    end
  end
end
function M.tick() if busy() then pi.redraw() end end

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
    kit.head(titles[M.tab], M.group > 0 and words(M.name or "") or #list .. (#list == 1 and " plugin" or " plugins"))
    if #list == 0 then
      local text = not store.ready() and "The musicpi program is not installed." or s.busy and "Fetching the list ..." or s.message or "Nothing here yet."
      kit.note(text) return
    end
    local first = math.max(1, math.min(M.row - 3, #list - ROWS + 1))
    for i = 0, ROWS - 1 do
      local p = list[first + i]
      if p then
        local y, on = 48 + i * 28, first + i == M.row
        local icon, colour = face(p)
        if on then g.rect(0, y, 480, 28, L.high) end
        kit.icon(10, y + 3, 22, icon, on and L.text or colour, on and L.high or L.bg)
        g.text(42, y + 19, 15, p.name, on and L.text or L.soft, "left", true, 260)
        local state = p.update and "Update" or p.installed ~= "" and "Installed" or ""
        if s.busy and s.id == p.id then state = s.part and kit.percent(s.part) or "..." end
        g.text(468, y + 19, 13, state, p.update and 0xffb454 or on and L.text or L.colours[1], "right", true, 150)
      end
    end
    if #list > ROWS then g.rect(476, 48 + 224 * (first - 1) / #list, 3, 224 * ROWS / #list, L.colours[1]) end
    return
  end
  local p = list[M.row]
  if s.failed and s.id and s.id ~= "" and p and s.id ~= p.id then s.failed = false end -- was about another one
  if s.busy then
    local what = { install = "Installing", update = "Updating", remove = "Removing", refresh = "Fetching the lists" }
    kit.head(what[s.action] or "Working", s.of and s.of > 1 and s.number .. " of " .. s.of or "")
  elseif s.failed then kit.head("That did not work", "", 0xffb454)
  else kit.head(p and p.name or "", p and p.version or "") end
  if s.busy then
    g.text(20, 90, 20, s.name or "", L.text, "left", true, 440)
    g.text(20, 116, 14, s.step or "Starting", L.soft)
    g.rect(20, 132, 440, 8, L.line, 4)
    if s.part then g.rect(20, 132, 440 * s.part, 8, L.colours[1], 4) end
    g.text(20, 170, 13, "You can keep playing while this runs.", L.soft)
    return
  end
  if s.failed and s.message then
    for i, t in ipairs(wrap(s.message, 14, 440, 3)) do g.text(20, 62 + i * 18, 14, t, L.text, "left", true) end
    if not p then return end
  end
  if not p then return end
  local icon, colour = face(p)
  local top = s.failed and s.message and 130 or 58
  g.rect(12, top, 64, 64, colour, 6); kit.icon(20, top + 8, 48, icon, 0x1a0a14, colour)
  g.text(90, top + 18, 14, "by " .. (p.author or "?"), L.soft, "left", true, 380)
  g.text(90, top + 38, 13, words(p.group ~= "" and p.group or p.kind), L.soft, "left", false, 380)
  g.text(90, top + 58, 13, ("%.1f MB, %s"):format((p.size or 0) / 1e6, p.license or "?"), L.soft, "left", false, 380)
  local y = top + 86
  for _, t in ipairs(wrap(p.about or "", 14, 452, s.failed and 1 or 4)) do g.text(14, y, 14, t, L.text); y = y + 18 end
  y = y + 6
  if p.needs then for _, t in ipairs(wrap("Needs: " .. p.needs, 13, 452, 2)) do g.text(14, y, 13, t, 0xffb454); y = y + 16 end end
  if p.installed ~= "" then g.text(14, 264, 13, p.update and p.installed .. " installed, " .. p.version .. " is out" or "Installed" .. (p.installed ~= "?" and ", " .. p.installed or ""), L.colours[1], "left", true)
  elseif p.test == "silent" then g.text(14, 264, 13, "Loads, but made no sound by itself in the test.", L.soft) end
end
return M
