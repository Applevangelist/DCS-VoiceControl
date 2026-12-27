-- Dummy AWACS to test voice control in an empty mission.
-- Load after Moose.lua and VoiceControl.lua, instead of your own voice:... lines.
-- It only shows which function would be called. Frequency: 251.000 MHz AM.

local testawacs = setmetatable({
  coalition = coalition.side.BLUE, -- your side
  Frequency = 251,
  Modulation = radio.modulation.AM,
  PlayerCapAssignment = true,
  AwacsROE = AWACS.ROE.VID,
}, {
  __index = function(_, name)
    if type(name) == "string" and name:sub(1, 1) == "_" then
      return function(_, group, arg)
        MESSAGE:New(string.format("TEST AWACS %s for %s %s", name, group:GetName(), arg or ""), 10):ToAll():ToLog()
      end
    end
  end,
})

voice = VOICECONTROL:New(10310)
voice:AddAwacs(testawacs)
voice:Start()
