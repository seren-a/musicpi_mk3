-- OXI E16 as a remote: sixteen knobs with rings and names for the plugin on show.
-- Change the table, save, done. Layouts: a list of up to 16 entries each,
--   "param"  the parameter at this place in the current area (same place as its pad in the Map)
--   "macro3" "lfo3"  a macro or the depth of an LFO
--   "=cutoff"        always this parameter, by the name in identity.lua
local setup = {
  device = "E16",                                  -- part of the MIDI device's name
  layouts = {
    { "param", "param", "param", "param", "param", "param", "param", "param", "param", "param", "param", "param", "param", "param", "param", "param" },
    { "macro1", "macro2", "macro3", "macro4", "macro5", "macro6", "macro7", "macro8", "lfo1", "lfo2", "lfo3", "lfo4", "lfo5", "lfo6", "lfo7", "lfo8" },
  },
  clicks = 128,                                    -- clicks from one end to the other
  fine = 6,                                        -- with Shift held: this much finer
}
-- Shift + push an encoder: choose that area. Shift alone: next layout.
-- Push: back to the default. With the Map open: assign or release.

local kit, S = require "kit", require "state"
local surface = {}
local HEAD = "\xF0\x00\x21\x5B\x02\x01"

-- Seven bytes travel as eight: first their top bits, then the rest
local function pack7(b)
  local out = {}
  for i = 1, #b, 7 do
    local n, top, part = math.min(7, #b - i + 1), 0, {}
    for k = 0, n - 1 do if b[i + k] >= 128 then top = top | (1 << k) end; part[k + 1] = string.char(b[i + k] & 127) end
    out[#out + 1] = string.char(top) .. table.concat(part)
  end
  return table.concat(out)
end
local function send(id, bytes) midi.send(HEAD .. id .. (bytes and pack7(bytes) or "") .. "\xF7") end
local ENTER, EXIT, RINGS, SCREEN = "\x06\x55", "\x06\x00", "\x06\x04", "\x06\x02"

-- 3 x 5 letters, three bits per row, top first
local font = { A = "75755", B = "65656", C = "74447", D = "65556", E = "74647", F = "74644", G = "74557", H = "55755", I = "72227", J = "11157",
  K = "55655", L = "44447", M = "57755", N = "65555", O = "75557", P = "75744", Q = "75571", R = "75655", S = "74717", T = "72222", U = "55557",
  V = "55552", W = "55775", X = "55255", Y = "55222", Z = "71247", ["0"] = "75557", ["1"] = "26227", ["2"] = "71747", ["3"] = "71717", ["4"] = "55711",
  ["5"] = "74717", ["6"] = "74757", ["7"] = "71222", ["8"] = "75757", ["9"] = "75717", ["."] = "00002", ["-"] = "00700", ["+"] = "02720", ["%"] = "51245",
  ["/"] = "11244", [":"] = "02020", ["#"] = "57575", ["<"] = "12421", [">"] = "42124", ["="] = "07070", ["("] = "12221", [")"] = "42224" }

local pixels
local function dot(x, y, on) local i = (y >> 3) * 128 + x + 1; local b = 1 << (y & 7); if on then pixels[i] = pixels[i] | b else pixels[i] = pixels[i] & ~b & 255 end end
local function box(x, y, w, h) for j = y, y + h - 1 do for i = x, x + w - 1 do dot(i, j, true) end end end
local function write(x, y, text, chars, dark)
  text = text:upper():gsub("±", "+-")
  local n = 0
  for ch in text:gmatch("[%g ]") do
    if n == chars then break end
    local f = font[ch]
    if f then for r = 1, 5 do local bits = tonumber(f:sub(r, r)); for c = 0, 2 do if bits & (4 >> c) ~= 0 then dot(x + n * 4 + c, y + r - 1, not dark) end end end end
    n = n + 1
  end
end

local on, heard, asked, shift, used = false, 0, -10, false, false
local layout, rings, screen, screen_at, title_until = 1, {}, nil, 0, 0

-- What encoder i does: { name, value 0..1, text, colour, set(v), default(), centre }
local function slot(i)
  local p = kit.plugin()
  if not p then return end
  local L = kit.look()
  local what = (setup.layouts[layout] or {})[i]
  if not what then return end
  local index
  if what == "param" then local a = p.areas[kit.clamp(S.area, 1, #p.areas)]; index = a and a.params[i]
  elseif what:sub(1, 1) == "=" then for k, q in ipairs(p.params) do if q.id == what:sub(2) or q.id == "p_" .. what:sub(2) then index = k end end
  else
    local kind, n = what:match("^(%a+)(%d)$")
    n = tonumber(n)
    if kind == "macro" then
      return { name = require "page_macro".name(n), value = mod.macro(n), text = "M" .. n .. " " .. kit.round(mod.macro(n) * 100), colour = 0xff4f8f, set = function(v) require "page_macro".turn(n, v - mod.macro(n)) end, default = 0 }
    elseif kind == "lfo" then
      local l = mod.lfo(n)
      return { name = "LFO " .. n, value = l.depth, text = mod.waves()[l.wave], colour = 0xffb454, set = function(v) l.depth = v; mod.lfo(n, l) end, default = 0 }
    end
    return
  end
  if not index then return end
  local by = kit.movers(index)
  return { name = kit.name(index), value = pi.live(index), text = pi.text(index), param = index, colour = by[1] and by[1].colour or L.colours[(i - 1) % 4 + 1],
           turn = function(d) require "page_plugin".turn(index, d) end, default = pi.default(index) }
end

local function paint()
  local p, now = kit.plugin(), pi.time()
  -- Rings: only those that changed
  local bytes = {}
  for i = 1, 16 do
    local s, c, v = nil, 0, 0
    if shift and p then if p.areas[i] then c = kit.look().colours[1]; v = i == S.area and 1 or .12 end
    else s = slot(i); if s then c, v = s.colour, s.value end end
    local amount = kit.round(kit.clamp(v) * 16383)
    local key = c .. ":" .. (amount >> 5)
    if rings[i] ~= key then
      rings[i] = key
      for _, b in ipairs { i - 1, (c >> 17) & 127, (c >> 9) & 127, (c >> 1) & 127, amount >> 7, amount & 127, 0 } do bytes[#bytes + 1] = b end
    end
  end
  if #bytes > 0 then send(RINGS, bytes) end
  -- Screen: 1 KB each time, so at most ten a second and only on change
  if now - screen_at < .1 then return end
  pixels = {}
  for i = 1, 1024 do pixels[i] = 0 end
  if not p then write(20, 28, "NO PLUGIN HERE", 22)
  elseif now < title_until and not shift then
    write(4, 14, kit.look().title ~= "" and kit.look().title or p.name, 30)
    box(4, 24, 120, 11); write(8, 27, layout == 1 and p.areas[kit.clamp(S.area, 1, #p.areas)].name or "MACROS AND LFOS", 28, true)
    write(4, 42, layout == 1 and "AREA " .. S.area .. " OF " .. #p.areas or "", 30)
  else
    for i = 1, 16 do
      local x, y = (i - 1) % 4 * 32, (i - 1) // 4 * 16
      if shift then
        local a = p.areas[i]
        if a then if i == S.area then box(x, y, 31, 15) end; write(x + 1, y + 5, a.name, 7, i == S.area) end
      else
        local s = slot(i)
        if s then write(x, y + 1, s.name:gsub(" ", ""), 8); write(x, y + 8, tostring(s.text):gsub(" ", ""), 8) end
      end
    end
  end
  for i = 1, 1024 do pixels[i] = string.char(pixels[i]) end
  local now_shown = table.concat(pixels)
  if now_shown ~= screen then
    screen, screen_at = now_shown, now
    local raw = { now_shown:byte(1, 512) }
    for _, b in ipairs { now_shown:byte(513, 1024) } do raw[#raw + 1] = b end
    send(SCREEN, raw)
  end
end
local function fresh() rings, screen, screen_at = {}, nil, 0 end
local function title() title_until = pi.time() + .9 end

function surface.plugged() on, asked = false, -10; fresh() end
function surface.unplugged() on = false end
function surface.goodbye() if on then send(EXIT) end end

local seen
function surface.tick()
  if not midi.connected() then return end
  local now = pi.time()
  if now - asked > 2 then asked = now; send(ENTER) end
  if on and now - heard > 6 then on = false end
  if not on then return end
  local here = tostring(select(2, pi.plugin())) .. ":" .. S.area .. ":" .. layout
  if seen ~= here then seen = here; title(); screen_at = 0 end
  paint()
end

function surface.midi(m)
  local a, b, c = m:byte(1, 3)
  if a == 0xF0 then
    if m == HEAD .. "\x53\xF7" or m == HEAD .. "\x06\x53\xF7" then
      heard = pi.time()
      if not on then on = true; fresh() end
    end
    return
  end
  if (a & 15) ~= 0 then return end
  local status, i = a & 0xF0, nil
  if status == 0xB0 and b >= 1 and b <= 16 then
    if shift then used = true end
    local s = slot(b)
    if not s then return end
    local d = (c < 64 and c or c - 128) / setup.clicks / (shift and setup.fine or 1)
    if s.turn then s.turn(d) else s.set(kit.clamp(s.value + d)) end
    kit.forget(); pi.redraw()
  elseif status == 0x90 or status == 0x80 then
    local down = status == 0x90 and c > 0
    if b == 16 then
      if not down and not used then layout = layout % #setup.layouts + 1; title() end
      shift, used = down, false
      screen_at = 0
      pi.redraw()
    elseif b < 16 and down then
      pi.step("E16")
      local p = kit.plugin()
      if not p then return end
      if shift then
        used = true
        if p.areas[b + 1] then S.area = b + 1 end
      else
        local s = slot(b + 1)
        if s and s.param and S.view == "map" then require "page_map".pad(b + 1)
        elseif s and s.param then pi.set(s.param, s.default) elseif s then s.set(s.default) end
      end
      kit.forget(); pi.redraw()
    end
  end
end

midi.claim(setup.device)
return surface
