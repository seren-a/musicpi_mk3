-- Writing a name with the wheel and two knobs. One at a time:
--   namer.open(name, done)    done(new) returns true if the name can be used
-- A page with a name in work hands everything on: if namer.on() then return namer.press(i) end
local kit = require "kit"
local N = {}
local LETTERS = " ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_&+#!()."
local max, min = math.max, math.min
local e

function N.open(name, done) e = { old = name, text = name ~= "" and name or "A", at = max(1, #name), done = done } end
function N.close() e = nil end
function N.always() e.always = true end              -- done() is asked even if the name was left as it is
function N.on() return e ~= nil end
function N.keys() return { "", "", "", "", "*Done", "Cancel", "Delete letter", "" } end
function N.press(i)
  if i == 5 then
    local name = e.text:gsub("^%s+", ""):gsub("%s+$", "")
    if name == e.old and not e.always then e = nil; return end
    local done = e.done
    if name == "" or not done(name) then pi.toast("This name is taken or cannot be used") else e = nil end
  elseif i == 6 then e = nil
  elseif i == 7 and #e.text > 1 then e.text = e.text:sub(1, e.at - 1) .. e.text:sub(e.at + 1); e.at = max(1, min(e.at, #e.text)) end
end
function N.push() e.at = e.at + 1; if e.at > #e.text then e.text = e.text .. " " end; pi.redraw() end
function N.arrow(d) e.at = kit.clamp(e.at + d, 1, #e.text); pi.redraw() end
function N.wheel(d)
  local at = LETTERS:find(e.text:sub(e.at, e.at), 1, true) or 1
  local c = (at - 1 + d) % #LETTERS + 1
  e.text = e.text:sub(1, e.at - 1) .. LETTERS:sub(c, c) .. e.text:sub(e.at + 1)
  pi.redraw()
end
function N.knob(i, d)
  if (i - 1) % 4 == 0 then local n = kit.steps("name place", d, 16); if n ~= 0 then N.arrow(n) end
  elseif (i - 1) % 4 == 1 then local n = kit.steps("name letter", d, 40); if n ~= 0 then N.wheel(n) end end
end
function N.draw()
  local L = kit.look()
  g.text(240, 92, 14, "Name", L.soft, "center")
  local x = 240 - g.width(e.text, 26, true) / 2
  for i = 1, #e.text do
    local c = e.text:sub(i, i)
    local w = g.width(c == " " and "_" or c, 26, true)
    if i == e.at then g.rect(x - 1, 112, w + 2, 36, L.colours[1], 3) end
    g.text(x, 140, 26, c, i == e.at and L.on or L.text, "left", true)
    x = x + w
  end
  g.text(240, 184, 14, "Wheel or knob 2: letter. Press, arrows or knob 1: place.", L.soft, "center")
end
return N
