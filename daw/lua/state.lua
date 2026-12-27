-- What is selected; shared by all pages and the E16.
local S = { view = "plugin", kind = "macro", slot = 1, area = 1, page = 1, half = 1, target = 1, down = {} }
S.advanced = pi.setting("lfoAdvanced") == "1"
function S.reset() S.area, S.page, S.half, S.target, S.lane, S.from, S.to = 1, 1, 1, 1, nil, 1, nil end
S.reset()
return S
