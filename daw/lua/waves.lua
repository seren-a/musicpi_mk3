-- Your own LFO waves, up to 16. They appear after the built-in ones.
-- f gets the position in the cycle (0 to 1) and the Shape knob (-1 to 1) and
-- returns -1 to 1. Put a copy into ~/maschinepi/lua/waves.lua to change it;
-- saving is enough, no restart.
local pi2 = 2 * math.pi
return {
  { name = "Bounce", f = function(p, s) local n = 3 + math.floor(s * 2 + .5); local q = p * n; return 2 * math.abs(math.cos(q * math.pi)) * (1 - p) - 1 end },
  { name = "Heartbeat", f = function(p, s)
      local function hit(at, w) return math.exp(-((p - at) / w) ^ 2) end
      return 2 * math.min(1, hit(.12, .035) + .6 * hit(.34 + s * .15, .05)) - 1 end },
  { name = "Ripple", f = function(p, s) return .65 * math.sin(pi2 * p) + .35 * math.sin(pi2 * p * (5 + math.floor(s * 3 + .5))) end },
  { name = "Stairs", f = function(p, s) local n = 4 + math.floor(s * 2 + .5); local k = math.floor(p * 2 * n); if k >= n then k = 2 * n - 1 - k end; return 2 * k / (n - 1) - 1 end },
}
