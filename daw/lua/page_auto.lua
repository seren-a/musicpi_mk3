-- Automation with few points instead of sixteen fixed steps.
-- Tap a pad: choose that point. Hold one and press another: choose the stretch
-- between them, then turn Distance. The pad after the last point adds one.
local kit, S = require "kit", require "state"
local M = {}
local grids = { { "off", 0 }, { "1/32", .125 }, { "1/16 T", 1 / 6 }, { "1/16", .25 }, { "1/8 T", 1 / 3 }, { "1/8", .5 }, { "1/4", 1 }, { "1/2", 2 }, { "1 bar", 4 } }
S.grid = kit.clamp(math.floor(tonumber(pi.setting("autoGrid") or "") or 4), 1, #grids)
S.follow = pi.setting("autoPush") ~= "0"

function M.this()
  local all, is = mod.lanes(), false
  for _, p in ipairs(all) do if p == S.lane then is = true end end
  if not is then S.lane, S.from, S.to = all[1], 1, nil end
  local l = S.lane and mod.lane(S.lane)
  if l then S.from = kit.clamp(S.from or 1, 1, #l.points); if S.to and (S.to <= S.from or S.to > #l.points) then S.to = nil end end
  return l, all
end
local function save(l) mod.lane(S.lane, l) end
local function beats(b)
  local s = b * 4
  return math.abs(s - kit.round(s)) < .01 and kit.round(s) .. "/16" or string.format("%.2f/16", s)
end
local function gap(l, a, b) return (l.points[b] and l.points[b].beat or l.length) - l.points[a].beat end

function M.keys()
  local l, all = M.this()
  if not l then return { "", "", "", "", "+ Lane", "", "", "" } end
  local glide = l.points[S.from].glide
  return { (glide and "*" or "") .. "Curve", (S.follow and "*" or "") .. "Rest follows", "Add point", #l.points > 1 and "Remove" or "",
           "+ Lane", (l.all and "*" or "") .. "All patterns", #l.points > 1 and "Even out" or "", "Delete lane" }
end
function M.enter() M.this() end
function M.next(d)
  local _, all = M.this()
  for i, p in ipairs(all) do if p == S.lane then S.lane = all[(i - 1 + d) % #all + 1]; S.from, S.to = 1, nil; pi.redraw(); return end end
end
function M.add()
  local l = M.this()
  if not l then return end
  local n = #l.points
  local r, i = mod.lane_add(l, n > 1 and l.points[n].beat - l.points[n - 1].beat or 1, l.points[n].value)
  if i == 0 then pi.toast(n >= 64 and "64 points are the maximum" or "No room left") else save(r); S.from, S.to = i, nil end
end
function M.press(i)
  local l = M.this()
  if i == 5 then S.kind = "auto"; S.go "map"; return end
  if not l then return end
  if i == 1 then
    local on = not l.points[S.from].glide
    for k = S.from, S.to and S.to - 1 or S.from do l.points[k].glide = on end
    save(l)
  elseif i == 2 then S.follow = not S.follow; pi.setting("autoPush", S.follow and "1" or "0")
  elseif i == 3 then M.add()
  elseif i == 4 then table.remove(l.points, S.from); save(l); S.to = nil; S.from = math.max(1, S.from - 1)
  elseif i == 6 then mod.lane_all(S.lane, not l.all)
  elseif i == 7 then for k, p in ipairs(l.points) do p.beat = (k - 1) * l.length / #l.points end; save(l)
  elseif i == 8 then mod.lane(S.lane, false); S.lane = nil end
end

-- Distance from a to b. With a grid it moves in whole grid steps, without one freely.
function M.distance(a, b, d)
  local l = M.this()
  if not l or #l.points < 1 then return end
  local grid, want = grids[S.grid][2], nil
  if grid > 0 then
    local n = kit.steps("distance", d, 24)
    if n == 0 then return end
    want = gap(l, a, b) + n * grid
  else want = gap(l, a, b) + d * 4 end
  local r, ok = mod.lane_gap(l, a, b, want, grid, S.follow)
  if ok then save(r) end
end
function M.knob(i, d)
  local l = M.this()
  if not l then return end
  local a, b = S.from, S.to or S.from + 1
  local p = l.points[a]
  if i == 1 then for k = a, S.to or a do l.points[k].value = kit.clamp(l.points[k].value + d) end; save(l)
  elseif i == 2 then M.distance(a, b, d)
  elseif i == 3 or i == 4 then
    local f = i == 3 and "out" or "into"
    for k = a, b - 1 do local q = l.points[k]; q[f] = kit.clamp(q[f] + 2 * d, -1, 1); q.glide = true end
    save(l)
  elseif i == 5 then -- slides the point between its neighbours, everything else stays
    if a > 1 then
      local grid = grids[S.grid][2]
      local was, follow = gap(l, a - 1, a), S.follow
      local want = grid > 0 and was + kit.steps("place", d, 24) * grid or was + d * 4
      if math.abs(want - was) > 1e-9 then local r, ok = mod.lane_gap(l, a - 1, a, want, grid, false); if ok then save(r) end end
    end
  elseif i == 6 then S.grid = kit.clamp(S.grid + kit.steps("grid", d, 14), 1, #grids); pi.setting("autoGrid", tostring(S.grid))
  elseif i == 7 then
    local n = kit.steps("length", d, 24)
    if n ~= 0 then save(mod.lane_length(l, l.length + n * math.max(.125, grids[S.grid][2]))) end
  elseif i == 8 then for _, q in ipairs(l.points) do q.value = kit.clamp(q.value + d) end; save(l) end
end
function M.wheel(d)
  local l = M.this()
  if l then S.from, S.to = (S.from - 1 + d) % #l.points + 1, nil; pi.redraw() end
end
M.arrow = M.next
function M.pad_down(i)
  local l = M.this()
  if not l then return end
  if i > #l.points then return end
  for k in pairs(S.down) do
    if k ~= i and k <= #l.points then S.from, S.to = math.min(i, k), math.max(i, k); S.paired = true; return end
  end
  S.from, S.to, S.paired = i, nil, false
end
function M.pad(i) local l = M.this(); if l and i == #l.points + 1 then M.add() end end
local function now(l)
  local b = mod.beat(S.lane) % l.length
  local n = #l.points
  for k, p in ipairs(l.points) do if p.beat <= b + 1e-6 then n = k end end
  return b, n
end
function M.pads()
  local l, r = M.this(), {}
  if not l then for i = 1, 16 do r[i] = { 0, false } end; return r end
  local c, _, n = kit.source_colour("auto"), now(l)
  for i = 1, 16 do
    if i <= #l.points then
      local chosen = i == S.from or S.to and i >= S.from and i <= S.to
      r[i] = { pi.playing() and i == n and 0xffffff or c, chosen or (pi.playing() and i == n) }
    else r[i] = { i == #l.points + 1 and kit.look().line or 0, false } end
  end
  return r
end
local function curve(l, x, y, w, h, n)
  local pts = {}
  for i, v in ipairs(mod.lane_curve(l, 0, n)) do pts[#pts + 1] = x + w * (i - 1) / n; pts[#pts + 1] = y + h * (1 - v) end
  return pts
end
local function strip(l)
  local a, b = S.from, S.to or S.from + 1
  local p = l.points[a]
  local which = l.points[b] and a .. " to " .. b or a .. " to end"
  return { { S.to and "Points " .. a .. " to " .. b or "Point " .. a, pi.text(S.lane, p.value), v = p.value },
    { "Distance " .. which, beats(gap(l, a, b)), v = gap(l, a, b) / l.length },
    { "Curve start", p.glide and kit.signed(p.out) or "holds", v = (p.out + 1) / 2, centre = true }, { "Curve end", p.glide and kit.signed(p.into) or "holds", v = (p.into + 1) / 2, centre = true },
    { "Place", a > 1 and beats(p.beat) or "fixed", v = p.beat / l.length }, { "Grid", grids[S.grid][1], v = (S.grid - 1) / (#grids - 1) },
    { "Length", string.format("%.4g beats", kit.round(l.length * 100) / 100), v = l.length / 64 }, { "All values", "up or down", v = .5, centre = true } }
end
function M.draw(side)
  local L, c, l, all = kit.look(), kit.source_colour("auto"), M.this()
  if side == 1 then
    kit.head(l and kit.area_of(S.lane) .. "  >  " .. kit.name(S.lane) or "Automation", l and pi.text(S.lane) or "", c)
    if not l then kit.note("\"+ Lane\" opens the map.") return end
    local x, y, w, h = 10, 54, 460, 146
    local a, b = S.from, S.to or S.from + 1
    local X = function(t) return x + w * t / l.length end
    g.rect(X(l.points[a].beat), y, math.max(1, X((l.points[b] or { beat = l.length }).beat) - X(l.points[a].beat)), h, L.line)
    local grid = grids[S.grid][2]
    if grid > 0 and l.length / grid <= 64 then for t = 0, math.floor(l.length / grid + 1e-6) do g.line(X(t * grid), y, X(t * grid), y + h, L.line) end end
    for t = 0, math.floor(l.length + 1e-6) do g.line(X(t), y, X(t), y + h, t % 4 == 0 and L.high or g.mix(L.line, L.high, .4), t % 4 == 0 and 2 or 1) end
    local pts = curve(l, x, y, w, h, 230)
    local body = { x, y + h }; for _, v in ipairs(pts) do body[#body + 1] = v end; body[#body + 1] = x + w; body[#body + 1] = y + h
    g.fill(body, g.alpha(c, .16)); g.path(pts, c, 3)
    for k, p in ipairs(l.points) do
      local chosen = k == S.from or S.to and k >= S.from and k <= S.to
      local px, py = X(p.beat), y + h * (1 - p.value)
      g.circle(px, py, chosen and 7 or 5, chosen and L.text or L.bg); g.circle(px, py, chosen and 7 or 5, chosen and c or L.text, 2)
      if #l.points <= 16 or chosen then g.text(kit.clamp(px, x + 5, x + w - 5), y + h + 18, 12, k, chosen and L.text or L.soft, "center", chosen) end
    end
    -- The distance being turned
    local x1, x2, by = X(l.points[a].beat), X((l.points[b] or { beat = l.length }).beat), y + h + 24
    g.line(x1, by, x2, by, L.text, 2); g.line(x1, by - 4, x1, by + 4, L.text, 2); g.line(x2, by - 4, x2, by + 4, L.text, 2)
    local at = X(now(l)); g.line(at, y, at, y + h, L.text, 1.5)
  else
    kit.head((#all == 1 and "1 lane" or #all .. " lanes") .. " in pattern " .. pi.pattern(), l and #l.points .. " points" or "", c)
    for i, p in ipairs(all) do
      local q, y, on = mod.lane(p), 49 + (i - 1) * 22.5, p == S.lane
      if on then g.rect(2, y - 1, 476, 22, L.panel, 3); g.frame(2, y - 1, 476, 22, L.high, 3, 1) end
      g.text(10, y + 14, 13, kit.name(p), on and L.text or L.soft, "left", true, 112)
      g.rect(130, y + 1, 240, 18, L.line, 2); g.path(curve(q, 130, y + 3, 240, 14, 80), c, 1.8)
      local at = 130 + 240 * (mod.beat(p) % q.length) / q.length; g.line(at, y + 1, at, y + 19, L.text)
      g.text(470, y + 14, 13, pi.text(p), L.text, "right", true, 92)
    end
  end
  if l then kit.strip(side, strip(l), c) end
end
return M
