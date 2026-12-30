-- The groups in the browser: every plugin comes with one, all of it can be changed on the
-- page GROUPS. Kept for all projects. A plugin that arrives later follows its old group,
-- also when that has another name by now.
local G = { OTHER = "Other", revision = 0 }
local of, names, order = {}, {}, {}          -- plugin id -> group; group it came with -> new name; names in order

local function read(key, pairs_)
  local r = {}
  for part in ((pi.keep(key) or "") .. "\t"):gmatch("([^\t]*)\t") do
    if pairs_ then local a, b = part:match("^(.-)\31(.+)$"); if a then r[a] = b end elseif part ~= "" then r[#r + 1] = part end
  end
  return r
end
local function write()
  local function flat(t) local r = {}; for a, b in pairs(t) do r[#r + 1] = a .. "\31" .. b end; table.sort(r); return table.concat(r, "\t") end
  pi.keep("groupOf", flat(of)); pi.keep("groupNames", flat(names)); pi.keep("groupOrder", table.concat(order, "\t"))
  G.revision = G.revision + 1
end
of, names, order = read("groupOf", true), read("groupNames", true), read("groupOrder")

local short = { fm = "FM", fx = "FX", eq = "EQ" }
local function words(s) return (s:gsub("-", " "):gsub("%a+", short):gsub("^%l", string.upper)) end
local function given(p) local d = p.group or ""; return d == "" and G.OTHER or names[d] or words(d) end
function G.title(p) return of[p.id] or given(p) end
function G.moved(p) return of[p.id] ~= nil end

-- The groups of these plugins in order, "Other" last. With all plugins there are, also the
-- empty ones: made by hand, or left by all that came with it.
function G.list(plugins, all)
  local count, home, elsewhere, r, has, rest = {}, {}, {}, {}, {}, {}
  for _, p in ipairs(all or {}) do elsewhere[given(p)] = true end
  for _, p in ipairs(plugins) do local t = G.title(p); count[t] = (count[t] or 0) + 1; home[given(p)] = true end
  local function fits(n) return n ~= G.OTHER and (count[n] or all and (home[n] or not elsewhere[n])) end
  for _, n in ipairs(order) do if fits(n) and not has[n] then has[n] = true; r[#r + 1] = n end end
  for _, t in ipairs { count, home } do for n in pairs(t) do if fits(n) and not has[n] then has[n] = true; rest[#rest + 1] = n end end end
  table.sort(rest)
  for _, n in ipairs(rest) do r[#r + 1] = n end
  if count[G.OTHER] then r[#r + 1] = G.OTHER end
  return r, count
end
local function whole(plugins) order = G.list(plugins, plugins); if order[#order] == G.OTHER then order[#order] = nil end end
local function place(name) for i, n in ipairs(order) do if n == name then return i end end end
local function free(plugins, name)
  if name:lower() == "all" or name:lower() == G.OTHER:lower() or #name > 22 then return false end
  for _, n in ipairs((G.list(plugins, plugins))) do if n:lower() == name:lower() then return false end end
  return true
end
G.free = free

function G.create(plugins, name)
  if not free(plugins, name) then return false end
  whole(plugins); order[#order + 1] = name; write()
  return true
end
function G.rename(plugins, old, new)
  if old == G.OTHER or not (free(plugins, new) or old:lower() == new:lower()) then return false end
  whole(plugins)
  local at = place(old); if at then order[at] = new end
  for id, n in pairs(of) do if n == old then of[id] = new end end
  for _, p in ipairs(plugins) do local d = p.group or ""; if d ~= "" and (names[d] or words(d)) == old then names[d] = new end end
  for d, n in pairs(names) do if n == old then names[d] = new end end
  write()
  return true
end
-- What was put in goes back to where it came from, the rest to "Other"
function G.remove(plugins, name)
  if name == G.OTHER then return end
  whole(plugins)
  local at = place(name); if at then table.remove(order, at) end
  for id, n in pairs(of) do if n == name then of[id] = nil end end
  for _, p in ipairs(plugins) do local d = p.group or ""; if d ~= "" and (names[d] or words(d)) == name then names[d] = G.OTHER end end
  write()
end
function G.put(chosen, name) for _, p in ipairs(chosen) do of[p.id] = name ~= given(p) and name or nil end; write() end
-- Back to the group a plugin came with, and that one back if it was deleted
function G.original(chosen)
  for _, p in ipairs(chosen) do of[p.id] = nil; if names[p.group or ""] == G.OTHER then names[p.group] = nil end end
  write()
end
-- Before or after its neighbour among the ones on show
function G.shift(plugins, name, d, shown)
  local at
  for i, n in ipairs(shown) do if n == name then at = i end end
  local other = at and shown[at + d]
  if not other or other == G.OTHER or name == G.OTHER then return false end
  whole(plugins)
  local a = place(name); if not a or not place(other) then return false end
  table.remove(order, a); table.insert(order, place(other) + (d > 0 and 1 or 0), name)
  write()
  return true
end
return G
