-- CHANNEL: what goes into the chosen pad, or its whole group, and where it goes.
-- pi.channel(group) tells how it stands, pi.channel(group, key, value) changes it.
local kit = require "kit"
local M = { group = false, audio = false }
local OFF = -60
local letters = { "A", "B", "C", "D" }

local function here() return pi.channel(M.group) end
local function set(key, value) pi.channel(M.group, key, value); pi.redraw() end
local function audio() return M.audio or M.group end
local function short(name)            -- ALSA says some names twice, and adds the number of the port
  name = name:gsub(" MIDI 1$", "")
  local half = #name // 2
  if #name % 2 == 1 and name:sub(1, half) == name:sub(half + 2) then name = name:sub(1, half) end
  return name
end
local function db(v) return v <= OFF and "Off" or string.format("%.1f dB", v) end
local function place(v) return kit.clamp((v - OFF) / 66) end
local function index(list, v) for i, x in ipairs(list or {}) do if x == v then return i end end return 1 end
local function name_in(c) return c.midi_in == "" and "When chosen" or c.midi_in == "Any" and "Any device" or short(c.midi_in) end
local function audio_name(c)
  if c.audio_in == "" then return "Off" end
  return c.choices.audio_names[index(c.choices.audio_in, c.audio_in)] or c.audio_in
end
local inputs = { [0] = "Left + right", "Left only", "Right only" }

function M.enter() pi.command("inputs") end
function M.keys()
  local c, k = here(), { (M.group and "" or "*") .. "Pad", (M.group and "*" or "") .. "Group", "", "" }
  if not M.group then k[3], k[4] = (M.audio and "" or "*") .. "MIDI", (M.audio and "*" or "") .. "Audio" end
  for i = 1, 4 do k[4 + i] = c.buses and c.buses[i] ~= "" and c.buses[i] or "Effect " .. letters[i] end
  return k
end
function M.press(i)
  if i == 1 then M.group = false elseif i == 2 then M.group = true
  elseif i == 3 then M.audio = false elseif i == 4 then M.audio = true
  else pi.command("send " .. i - 4) end
  pi.redraw()
end

local function step_list(key, list, now, turns, zero)
  local n = kit.steps("channel " .. key, turns, 12)
  if n == 0 or not list then return end
  local at = zero and now + 1 or index(list, now)
  local to = kit.clamp(at + n, 1, #list)
  if to ~= at then set(key, zero and to - 1 or list[to]) end
end
local function step_number(key, now, low, high, turns)
  local n = kit.steps("channel " .. key, turns, 12)
  if n ~= 0 then set(key, kit.clamp(now + n, low, high)) end
end
function M.knob(i, turns)
  local c = here()
  if i > 4 then
    local now = c.sends and c.sends[i - 4] or OFF
    set("send" .. i - 4, kit.clamp(now + turns * 66, OFF, 6))
  elseif not audio() then
    if i == 1 then step_list("midi_in", c.choices.midi_in, c.midi_in, turns)
    elseif i == 2 then if c.midi_in ~= "" then step_number("in_channel", c.in_channel, 0, 16, turns) end
    elseif i == 3 then step_list("midi_out", c.choices.midi_out, c.midi_out, turns)
    elseif c.midi_out ~= "" then step_number("out_channel", c.out_channel, 1, 16, turns) end
  elseif i == 3 then if c.volume then set("volume", kit.clamp(c.volume + turns * 40, OFF, 6)) end
  elseif M.group then if i == 4 then step_list("out", c.outs, c.out, turns, true) end
  elseif i == 1 then step_list("audio_in", c.choices.audio_in, c.audio_in, turns)
  elseif i == 2 and c.audio_in ~= "" then step_number("input", c.input, 0, 2, turns) end
end
function M.busy() return not M.group and here().audio_in ~= "" end
function M.tick() if M.busy() then pi.redraw() end end

-- The way the sound takes, as boxes in a row
local function chain(c, L)
  local boxes = {}
  if not M.group then
    if c.midi_in ~= "" then boxes[#boxes + 1] = { short(c.midi_in), "MIDI in" } end
    if c.audio_in ~= "" and c.source ~= "audio" then boxes[#boxes + 1] = { audio_name(c), "Audio in" } end
    boxes[#boxes + 1] = { c.empty and "Empty" or c.name, ({ sample = "Sample", synth = "Synth", midi = "Instrument", audio = "Audio in" })[c.source] or "Pad", true }
  else boxes[1] = { "16 pads", "Sounds", true } end
  if #c.effects > 0 then boxes[#boxes + 1] = { #c.effects == 1 and c.effects[1] or #c.effects .. " effects", "Effects" } end
  boxes[#boxes + 1] = M.group and { c.outs[c.out + 1] or "Main", "Output" } or { "Group " .. c.place:match("Pad (%a)"), "Mix" }
  local gap = 18
  local w = math.min(130, (460 - gap * (#boxes - 1)) / #boxes)
  local x = 10
  for i, b in ipairs(boxes) do
    g.rect(x, 62, w, 44, b[3] and L.high or L.panel, 5)
    g.text(x + w / 2, 79, 11, b[2], L.soft, "center", false, w - 8)
    g.text(x + w / 2, 97, 14, b[1], L.text, "center", true, w - 8)
    x = x + w
    if i < #boxes then g.path({ x + 4, 84, x + gap - 5, 84 }, L.colours[1], 2); g.path({ x + gap - 9, 80, x + gap - 5, 84, x + gap - 9, 88 }, L.colours[1], 2); x = x + gap end
  end
end

function M.draw(side)
  local L, c = kit.look(), here()
  if side == 2 then
    kit.head("Sends", "D5 to D8: the effect")
    local knobs = {}
    for i = 1, 4 do
      local v, x = c.sends and c.sends[i] or OFF, (i - 1) * 120
      if i > 1 then g.line(x, 54, x, 226, L.line) end
      g.text(x + 60, 78, 24, letters[i], v > OFF and L.text or L.soft, "center", true)
      local fx = c.buses and c.buses[i] or ""
      g.text(x + 60, 98, 13, fx ~= "" and fx or "No effect yet", L.soft, "center", false, 112)
      g.rect(x + 50, 110, 20, 108, L.panel, 3)
      local h = 108 * place(v)
      if v > OFF then g.rect(x + 50, 218 - h, 20, h, L.colours[1], 3) end
      g.line(x + 46, 218 - 108 * place(0), x + 74, 218 - 108 * place(0), L.soft)
      knobs[4 + i] = { "Send " .. letters[i], db(v), v = place(v) }
    end
    kit.strip(2, knobs, L.colours[1])
    return
  end
  kit.head(c.place .. (c.name ~= "" and ": " .. c.name or ""), M.group and "Output and level" or M.audio and "Audio" or "MIDI")
  chain(c, L)
  local y = 134
  local function say(text, colour) g.text(14, y, 14, text, colour or L.text, "left", false, 452); y = y + 21 end
  if M.group then
    say("The pads of a group are mixed here. A to H change the group.")
    if #c.outs < 2 then say("This audio device has one stereo output.", L.soft) elseif c.out > 0 then say("Past the master, straight to output " .. c.outs[c.out + 1] .. ".", L.soft) end
    kit.strip(1, { [3] = { "Volume", db(c.volume or 0), v = place(c.volume or 0) }, [4] = { "Output", c.outs[c.out + 1] or "Main", v = #c.outs > 1 and c.out / (#c.outs - 1) or 0 } }, L.colours[1])
  elseif M.audio then
    if c.audio_in == "" then
      say(#c.choices.audio_in > 1 and "Knob 1 puts a microphone or line input on this pad." or "No audio input found.")
      if c.source == "synth" then say("It goes into the plugin if that can listen, else next to it.", L.soft) end
    else
      say("Live from " .. audio_name(c) .. ". Mind the feedback, use headphones.")
      g.rect(14, y - 6, 452, 10, L.panel, 3)
      local lv = kit.clamp((20 * math.log(math.max(c.input_level, 1e-5), 10) + 60) / 60)
      if lv > 0 then g.rect(14, y - 6, 452 * lv, 10, lv > .97 and 0xff5a4f or L.colours[1], 3) end
    end
    kit.strip(1, { { "Audio in", audio_name(c), v = #c.choices.audio_in > 1 and (index(c.choices.audio_in, c.audio_in) - 1) / (#c.choices.audio_in - 1) or 0 },
      { "Input", c.audio_in ~= "" and inputs[c.input] or "", v = c.input / 2 }, { "Volume", db(c.volume or 0), v = place(c.volume or 0) } }, L.colours[1])
  else
    if c.midi_in == "" then say("In: keyboards play it while it is the chosen pad.") else say("In: always " .. (c.midi_in == "Any" and "any device" or short(c.midi_in)) .. (c.in_channel > 0 and ", channel " .. c.in_channel or "") .. ". Such notes go nowhere else.") end
    if c.midi_out == "" then say(#c.choices.midi_out > 1 and "Out: knob 3 sends its notes to an instrument." or "Out: no MIDI instrument connected.")
    else say("Out: its notes and steps play " .. short(c.midi_out) .. ", channel " .. c.out_channel .. ".") end
    say("Bluetooth instruments: SETTINGS, D1.", L.soft)
    kit.strip(1, { { "MIDI in", name_in(c), v = (index(c.choices.midi_in, c.midi_in) - 1) / math.max(1, #c.choices.midi_in - 1) },
      { "Channel", c.midi_in == "" and "" or c.in_channel == 0 and "All" or c.in_channel, v = c.in_channel / 16 },
      { "MIDI out", c.midi_out == "" and "Off" or short(c.midi_out), v = (index(c.choices.midi_out, c.midi_out) - 1) / math.max(1, #c.choices.midi_out - 1) },
      { "Channel", c.midi_out == "" and "" or c.out_channel, v = (c.out_channel - 1) / 15 } }, L.colours[1])
  end
end
return M
