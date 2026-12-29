-- How the pages look: their own colours, Nuendo's or Logic's way, or a pixel display with one
-- colour. Chosen with VARIATION, kept for all projects. Add your own to M.list.
local M = {}
local surface = { bg = 0x110812, panel = 0x1c0f1e, line = 0x3a2440, soft = 0xb496b3, high = 0x6b4870, text = 0xf3e6f0 }
local rose = { 0xe07fbd, 0xff4f8f, 0xffcfe0, 0xa96fc4 }
M.list = {
  { id = "own", name = "Original", about = "Every plugin as it was drawn" },
  { id = "console", name = "Console", about = "Dark, flat, thin lines", surface = surface },
  { id = "glass", name = "Glass", about = "Panes over a soft light", glass = true,
    surface = { bg = 0x0c060d, panel = 0x14ffffff, line = 0x40ffffff, soft = 0xcdb6cd, high = 0x8a6a8a, text = 0xffffff } },
  -- off, on, accent
  { id = "white", name = "White", about = "Pixels", pixel = { 0x0b0b0c, 0xf2f2ee, 0xf2f2ee } },
  { id = "grey", name = "Grey", about = "Pixels", pixel = { 0x14171a, 0xaab3b6, 0xaab3b6 } },
  { id = "yellow", name = "Yellow", about = "Pixels", pixel = { 0x0d0b03, 0xffd23a, 0xffd23a } },
  { id = "greyinv", name = "Grey, inverted", about = "Pixels", pixel = { 0xb9beb6, 0x1b1e1c, 0x1b1e1c } },
  { id = "orangeinv", name = "Orange, inverted", about = "Pixels", pixel = { 0xff8a1f, 0x2a1003, 0x2a1003 } },
  { id = "scream", name = "Scream", about = "Pixels", pixel = { 0xff2e93, 0x2b0014, 0xffffff } },
  { id = "bubblegum", name = "Bubblegum", about = "Pixels", pixel = { 0xffb3dc, 0x7a0046, 0xc40064 } },
  { id = "neonkiss", name = "Neon Kiss", about = "Pixels", pixel = { 0x14000c, 0xff4fb0, 0xffd9ee } },
  { id = "lipgloss", name = "Lipgloss", about = "Pixels", pixel = { 0xd90048, 0xfff0f6, 0x2b0014 } },
  { id = "alarm", name = "Pink Alarm", about = "Pixels", pixel = { 0xfff3f9, 0xd6006a, 0x2b0014 } },
}
-- A pixel display knows light and dark; greys become dots, pure red becomes the accent
local dots = { bg = 0x000000, panel = 0x000000, line = 0x606060, soft = 0xffffff, high = 0x909090, row = 0x000000, text = 0xffffff, on = 0x000000, colours = { 0xffffff, 0xff0000, 0xffffff, 0xa0a0a0 } }

local function light(c) return .3 * (c >> 16 & 255) + .59 * (c >> 8 & 255) + .11 * (c & 255) > 140 end
-- Colours made for a light front are too dark on a dark one
local function lift(c) return light(c) and c or g.mix(c, 0xffffff, .3) & 0xffffff end

function M.at() for i, l in ipairs(M.list) do if l.id == M.id then return i end end return 1 end
function M.now() return M.list[M.at()] end
local made = setmetatable({}, { __mode = "k" })
function M.choose(id) M.id = id; pi.keep("look", id); made = setmetatable({}, { __mode = "k" }) end
function M.colours(own) M.own = own; pi.keep("lookColours", own and "plugin" or "look"); made = setmetatable({}, { __mode = "k" }) end
M.id, M.own = pi.keep("look") or "own", pi.keep("lookColours") ~= "look"

-- The look of a plugin, in the chosen dress
function M.apply(L)
  local now = M.now()
  if now.id == "own" then return L end
  if made[L] then return made[L] end
  local r = setmetatable({ plain = L }, { __index = L })
  if now.pixel then
    for k, v in pairs(dots) do r[k] = v end
    r.pixel = now.pixel
  else
    for k, v in pairs(now.surface) do r[k] = v end
    r.glass = now.glass
    r.colours = {}
    for i = 1, 4 do r.colours[i] = M.own and lift(L.colours[(i - 1) % #L.colours + 1]) or rose[i] end
    r.on = light(r.colours[1]) and 0x1a0a14 or 0xffffff
  end
  made[L] = r
  return r
end
return M
