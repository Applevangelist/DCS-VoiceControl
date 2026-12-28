--- **Functional** - Voice control for player menu functions (AWACS, FLIGHTCONTROL, AIRBOSS).
--
-- Receives recognised voice commands as JSON over UDP from dcs_voice.py and calls the same
-- functions that the F10 menus call. Received text is never executed: only commands listed
-- in VOICECONTROL.Commands are accepted. For SRS it reports frequencies and players to the script.
--
-- Needs `require` and `package` de-sanitized in MissionScripting.lua. Load after Moose.lua.
--
--     local voice = VOICECONTROL:New(10310)
--     voice:AddAwacs(myawacs)            -- #AWACS
--     voice:AddFlightControl(myatc)      -- #FLIGHTCONTROL, more than one is fine
--     voice:AddAirboss(myairboss)        -- #AIRBOSS, more than one is fine
--     voice:Start()
--
-- @type VOICECONTROL
-- @field #string ClassName
-- @field #boolean verbose If true, show received commands to the player.
-- @extends Core.Base#BASE
VOICECONTROL = {
  ClassName = "VOICECONTROL",
  version   = "0.2.5",
  verbose   = true,
}

--- Allowed commands per facility: method name, optional argument, optional check.
-- @field Commands
VOICECONTROL.Commands = {
  AWACS = {
    CHECK_IN     = { "_CheckIn" },
    CHECK_OUT    = { "_CheckOut" },
    PICTURE      = { "_Picture" },
    BOGEY_DOPE   = { "_BogeyDope" },
    DECLARE      = { "_Declare" },
    SHOW_TASK    = { "_Showtask" },
    INFO         = { "_ShowAwacsInfo" },
    COMMIT       = { "_Commit",    nil, "cap" },
    UNABLE       = { "_Unable",    nil, "cap" },
    ABORT        = { "_TaskAbort", nil, "cap" },
    VID_HOSTILE  = { "_VID", "ENEMY",    "vid" },
    VID_NEUTRAL  = { "_VID", "NEUTRAL",  "vid" },
    VID_FRIENDLY = { "_VID", "FRIENDLY", "vid" },
  },
  ATC = {
    RADIO_CHECK     = { "_PlayerRadioCheck" },
    AIRBASE_INFO    = { "_PlayerInfoAirbase" },
    ATIS            = { "_PlayerInfoATIS" },
    TRAFFIC         = { "_PlayerInfoTraffic" },
    STARTUP         = { "_PlayerRequestStartup" },
    TAXI            = { "_PlayerRequestTaxi" },
    ABORT_TAXI      = { "_PlayerAbortTaxi" },
    TAKEOFF         = { "_PlayerRequestTakeoff" },
    ABORT_TAKEOFF   = { "_PlayerAbortTakeoff" },
    INBOUND         = { "_PlayerRequestInbound" },
    INBOUND_VISUAL  = { "_PlayerRequestVisual" },
    ABORT_INBOUND   = { "_PlayerAbortInbound" },
    VECTOR          = { "_PlayerVectorInbound" },
    HOLDING         = { "_PlayerHolding" },
    ABORT_HOLDING   = { "_PlayerAbortHolding" },
    DIRECT_APPROACH = { "_PlayerRequestDirectLanding" },
    CONFIRM_LANDING = { "_PlayerConfirmLanding" },
    ABORT_LANDING   = { "_PlayerAbortLanding" },
    PARKING         = { "_PlayerRequestParking" },
    CANCEL_PARKING  = { "_PlayerCancelParking" },
    ARRIVED         = { "_PlayerArrived" },
  },
  CARRIER = {
    MARSHAL             = { "_RequestMarshal" },
    COMMENCE            = { "_RequestCommence" },
    REFUELING           = { "_RequestRefueling" },
    SPINNING            = { "_RequestSpinning" },
    EMERGENCY           = { "_RequestEmergency" },
    LSO_RADIO_CHECK     = { "_LSORadioCheck" },
    MARSHAL_RADIO_CHECK = { "_MarshalRadioCheck" },
    CARRIER_INFO        = { "_DisplayCarrierInfo" },
    WEATHER             = { "_DisplayCarrierWeather" },
    STATUS              = { "_DisplayPlayerStatus" },
    GRADES              = { "_DisplayPlayerGrades" },
  },
}

--- FLIGHTCONTROL station a command belongs to. Without entry it is the station that is in charge of the flight.
-- @field Stations
VOICECONTROL.Stations = {
  STARTUP        = "Ground",
  TAXI           = "Ground",
  TAKEOFF        = "Tower",
  INBOUND        = "Approach",
  INBOUND_VISUAL = "Approach",
}

--- FLIGHTCONTROL commands accepted on every frequency: information, and what must never be refused.
-- @field AnyStation
VOICECONTROL.AnyStation = {
  AIRBASE_INFO = true, ATIS = true, TRAFFIC = true, CONFIRM_LANDING = true, CANCEL_PARKING = true, ABORT_TAXI = true,
  ABORT_TAKEOFF = true, ABORT_INBOUND = true, ABORT_HOLDING = true, ABORT_LANDING = true,
}

--- Create a new VOICECONTROL object.
-- @param #VOICECONTROL self
-- @param #number Port (Optional) UDP port. Default 10310.
-- @param #string Host (Optional) Address to listen on. Default "127.0.0.1", so only this PC can send.
-- @return #VOICECONTROL self
function VOICECONTROL:New(Port, Host)
  local self = BASE:Inherit(self, BASE:New()) -- #VOICECONTROL
  self.port = Port or 10310
  self.host = Host or "127.0.0.1"
  self.lid  = string.format("VOICECONTROL %d | ", self.port)
  self.infoport = 10311
  self.facilities = { AWACS = {}, ATC = {}, CARRIER = {} }
  return self
end

function VOICECONTROL:AddAwacs(Awacs)
  table.insert(self.facilities.AWACS, Awacs)
  return self
end

function VOICECONTROL:AddFlightControl(FlightControl)
  table.insert(self.facilities.ATC, FlightControl)
  return self
end

function VOICECONTROL:AddAirboss(Airboss)
  table.insert(self.facilities.CARRIER, Airboss)
  return self
end

--- Open the socket and start polling.
-- @param #VOICECONTROL self
-- @return #VOICECONTROL self
function VOICECONTROL:Start()
  if self.udp then return self end
  if not (require and package) then
    self:E(self.lid.."require/package are sanitized, see MissionScripting.lua")
    return self
  end
  if not string.find(package.path, ".\\LuaSocket\\?.lua", 1, true) then
    package.path = package.path..";.\\LuaSocket\\?.lua;"
  end
  if not string.find(package.cpath, ".\\LuaSocket\\?.dll", 1, true) then
    package.cpath = package.cpath..";.\\LuaSocket\\?.dll;"
  end
  local udp = require("socket").udp()
  udp:settimeout(0) -- never block the sim
  local ok, err = udp:setsockname(self.host, self.port)
  if not ok then
    self:E(self.lid.."cannot bind port: "..tostring(err))
    udp:close()
    return self
  end
  self.udp = udp
  -- Own socket for sending: if nobody listens, Windows reports that on the socket that sent.
  self.info = require("socket").udp()
  self.info:settimeout(0)
  self.timer = TIMER:New(self._Poll, self)
  self.timer:Start(1, 0.2)
  self.infotimer = TIMER:New(self._SendInfo, self)
  self.infotimer:Start(2, 5)
  -- Free the port when the mission ends, else a restart cannot bind it.
  self:HandleEvent(EVENTS.MissionEnd, self._OnMissionEnd)
  self:I(self.lid.."listening on "..self.host..", version "..self.version)
  return self
end

--- Stop polling and close the socket.
-- @param #VOICECONTROL self
-- @return #VOICECONTROL self
function VOICECONTROL:Stop()
  if self.timer then self.timer:Stop() self.timer = nil end
  if self.infotimer then self.infotimer:Stop() self.infotimer = nil end
  if self.udp then self.udp:close() self.udp = nil end
  if self.info then self.info:close() self.info = nil end
  return self
end

function VOICECONTROL:_OnMissionEnd(EventData)
  self:Stop()
end

--- [Internal] Read waiting packets, at most 10 per call.
function VOICECONTROL:_Poll()
  for _ = 1, 10 do
    local data = self.udp and self.udp:receive()
    if not data then return end
    local ok, err = pcall(self._OnPacket, self, data)
    if not ok then self:E(self.lid.."error: "..tostring(err)) end
  end
end

--- [Internal] All radio channels: id, kind, side, freq (MHz), mod, facility.
-- @return #table
function VOICECONTROL:_GetChannels()
  local channels = {}
  local function add(id, kind, facility, side, freqs, mods, station)
    if type(freqs) ~= "table" then freqs = { freqs } end
    for i, freq in ipairs(freqs) do
      local mod = type(mods) == "table" and (mods[i] or mods[1]) or mods
      -- Stations of one airbase that share a frequency are one channel, the first one counts.
      local known = false
      for _, c in ipairs(channels) do
        known = known or (station and c.facility == facility and math.abs(c.freq - freq) < 0.001 and c.mod == (mod or radio.modulation.AM))
      end
      if not known then channels[#channels + 1] = { id = i == 1 and id or id.."/"..i, kind = kind, side = side,
        freq = freq, mod = mod or radio.modulation.AM, facility = facility, station = station } end
    end
  end
  for i, awacs in ipairs(self.facilities.AWACS) do
    add("AWACS"..i, "AWACS", awacs, awacs.coalition, awacs.MultiFrequency or awacs.Frequency, awacs.MultiModulation or awacs.Modulation)
  end
  for _, atc in ipairs(self.facilities.ATC) do
    add(atc.airbasename, "ATC", atc, atc:GetCoalition(), atc.frequency, atc.modulation, "Tower")
    -- Ground, approach and departure can have their own frequencies (FLIGHTCONTROL 0.9.0 and later).
    for _, name in ipairs({ "Ground", "Approach", "Departure" }) do
      local station = atc.stations and atc.stations[name]
      if station then
        add(atc.airbasename.." "..name, "ATC", atc, atc:GetCoalition(), station.frequency, station.modulation, name)
      end
    end
  end
  for i, airboss in ipairs(self.facilities.CARRIER) do
    add("MARSHAL"..i, "MARSHAL", airboss, airboss:GetCoalition(), airboss.MarshalFreq, airboss.MarshalModu)
    add("LSO"..i, "LSO", airboss, airboss:GetCoalition(), airboss.LSOFreq, airboss.LSOModu)
  end
  return channels
end

--- [Internal] Warn once about each pair of channels that cannot be told apart.
-- Stations of the same airbase may share a frequency, as the FLIGHTCONTROL is the same.
function VOICECONTROL:_CheckChannels(Channels)
  self.warned = self.warned or {}
  for i = 1, #Channels do
    for j = i + 1, #Channels do
      local a, b = Channels[i], Channels[j]
      local sameside = a.side == b.side or a.side == 0 or b.side == 0
      local pair = a.id.." and "..b.id
      local samefacility = a.facility == b.facility and a.kind == b.kind
      if sameside and not samefacility and a.mod == b.mod and math.abs(a.freq - b.freq) < 0.001 and not self.warned[pair] then
        self.warned[pair] = true
        self:E(self.lid..string.format("WARNING: %s share %.3f MHz, calls go to %s", pair, a.freq, a.id))
      end
    end
  end
end

--- [Internal] Tell the script which channels and players exist. Repeated, so start order does not matter.
function VOICECONTROL:_SendInfo()
  if not self.info then return end
  local ok, err = pcall(function()
    local channels = self:_GetChannels()
    self:_CheckChannels(channels)
    self.channels = {}
    local message = { type = "channels", channels = {}, players = {} }
    for _, c in ipairs(channels) do
      self.channels[c.id] = c
      table.insert(message.channels, { id = c.id, kind = c.kind, side = c.side, freq = c.freq, mod = c.mod })
    end
    for _, side in ipairs({ coalition.side.BLUE, coalition.side.RED, coalition.side.NEUTRAL }) do
      for _, dcsunit in pairs(coalition.getPlayers(side) or {}) do
        table.insert(message.players, dcsunit:getPlayerName())
        table.insert(message.players, self:_ObjectID(dcsunit))
      end
    end
    self.info:sendto(net.lua2json(message), "127.0.0.1", self.infoport)
  end)
  if not ok then self:E(self.lid.."error: "..tostring(err)) end
end

--- [Internal] SRS uses the runtime object ID of the unit, not the mission unit ID.
function VOICECONTROL:_ObjectID(DcsUnit)
  local ok, id = pcall(DcsUnit.getObjectID, DcsUnit)
  return ok and tonumber(id) or nil
end

--- [Internal] Find the living unit of a player.
-- @return Wrapper.Unit#UNIT
function VOICECONTROL:_FindPlayerUnit(PlayerName, ObjectID)
  if ObjectID and ObjectID ~= 0 then
    for _, side in ipairs({ coalition.side.BLUE, coalition.side.RED, coalition.side.NEUTRAL }) do
      for _, dcsunit in pairs(coalition.getPlayers(side) or {}) do
        if self:_ObjectID(dcsunit) == ObjectID then
          return UNIT:FindByName(dcsunit:getName())
        end
      end
    end
  end
  for _, side in ipairs({ coalition.side.BLUE, coalition.side.RED, coalition.side.NEUTRAL }) do
    for _, dcsunit in pairs(coalition.getPlayers(side) or {}) do
      if dcsunit:getPlayerName() == PlayerName then
        return UNIT:FindByName(dcsunit:getName())
      end
    end
  end
end

--- [Internal] Choose the facility: same coalition, then the ATC in control of the flight, then the nearest.
function VOICECONTROL:_FindFacility(Kind, Unit, Group)
  local side = Unit:GetCoalition()
  if Kind == "AWACS" then
    for _, awacs in ipairs(self.facilities.AWACS) do
      if awacs.coalition == side then return awacs end
    end
    return nil
  end
  local flight = Kind == "ATC" and _DATABASE:GetOpsGroup(Group:GetName()) or nil
  local best, bestdist
  for _, facility in ipairs(self.facilities[Kind]) do
    local fside = facility:GetCoalition()
    if fside == side or (Kind == "ATC" and fside == coalition.side.NEUTRAL) then
      if flight and facility:IsControlling(flight) then return facility end
      local dist = Unit:GetCoordinate():Get2DDistance(facility:GetCoordinate())
      if not bestdist or dist < bestdist then best, bestdist = facility, dist end
    end
  end
  return best
end

--- [Internal] Same conditions as the AWACS F10 menu.
function VOICECONTROL:_IsAllowed(Check, Awacs)
  if Check == "cap" then return Awacs.PlayerCapAssignment and true or false end
  if Check == "vid" then
    return Awacs.AwacsROE == AWACS.ROE.POLICE or Awacs.AwacsROE == AWACS.ROE.VID
  end
  return true
end

--- [Internal] Check if a FLIGHTCONTROL station can be heard on a channel.
function VOICECONTROL:_IsOnChannel(Facility, Station, Channel)
  local freqs, mods = Facility:GetStationFrequency(Station)
  if type(freqs) ~= "table" then freqs = { freqs } end
  for i, freq in ipairs(freqs) do
    local mod = type(mods) == "table" and (mods[i] or mods[1]) or mods or radio.modulation.AM
    if math.abs(freq - Channel.freq) < 0.001 and mod == Channel.mod then return true end
  end
  return false
end

--- [Internal] The answer comes on the frequency of the station in charge, so a call on another one would seem to be ignored.
-- Tell the player on the frequency he used which station to contact.
-- @return #boolean If true, the call was on the wrong frequency.
function VOICECONTROL:_IsWrongStation(Command, Channel, Facility, GroupName)
  -- Nothing to check without own station frequencies (also FLIGHTCONTROL before 0.9.0).
  if VOICECONTROL.AnyStation[Command] or type(Facility.stations) ~= "table" or not next(Facility.stations) then return false end
  local flight = _DATABASE:GetOpsGroup(GroupName)
  if not flight then return false end
  local station = VOICECONTROL.Stations[Command] or Facility:_GetStation(flight)
  if self:_IsOnChannel(Facility, station, Channel) then return false end
  local contact = Facility:_GetContactText(flight, Channel.station, station)
  if contact == "" then return false end
  Facility:TransmissionTower(string.format("%s, %s%s.", Facility:_GetCallsignName(flight), Facility.alias, contact), flight, nil, Channel.station)
  return true
end

--- [Internal] Call a FLIGHTCONTROL method. The player has just said the call himself, so the TTS pilot stays silent.
-- Only for this call: AI flights and calls via the F10 menu keep their TTS voice.
function VOICECONTROL:_CallWithoutPilotVoice(Method, Facility, GroupName)
  local flight = _DATABASE:GetOpsGroup(GroupName)
  local playerdata = flight and flight._GetPlayerData and flight:_GetPlayerData()
  local myvoice = playerdata and playerdata.myvoice
  if playerdata then playerdata.myvoice = false end
  local ok, err = pcall(Method, Facility, GroupName)
  if playerdata then playerdata.myvoice = myvoice end
  if not ok then error(err, 0) end
end

--- [Internal] Call a FLIGHTCONTROL method and let it answer on the frequency the player used.
-- Otherwise, the answer to e.g. an ATIS request at tower comes on ground while the player is parking.
-- If the station in charge shares this frequency, it answers under its own name.
function VOICECONTROL:_CallOnStation(Channel, Method, Facility, GroupName)
  local flight = _DATABASE:GetOpsGroup(GroupName)
  local transmit = Facility.TransmissionTower
  local own = rawget(Facility, "TransmissionTower")
  Facility.TransmissionTower = function(fc, text, toflight, delay, station)
    if toflight and toflight == flight and not self:_IsOnChannel(fc, station or fc:_GetStation(flight), Channel) then
      station = Channel.station
    end
    return transmit(fc, text, toflight, delay, station)
  end
  local ok, err = pcall(self._CallWithoutPilotVoice, self, Method, Facility, GroupName)
  Facility.TransmissionTower = own
  if not ok then error(err, 0) end
end

--- [Internal] Handle one packet.
function VOICECONTROL:_OnPacket(Data)
  local ok, msg = pcall(net.json2lua, Data)
  if not ok or type(msg) ~= "table" or type(msg.player) ~= "string" then
    self:E(self.lid.."bad packet")
    return
  end
  local unit = self:_FindPlayerUnit(msg.player, tonumber(msg.unitid))
  if not unit then
    self:E(self.lid.."player not in a unit: "..msg.player)
    return
  end
  local group = unit:GetGroup()

  if msg.cmd == "SAY_AGAIN" then
    MESSAGE:New("Say again?", 5, "Voice"):ToGroup(group)
    return
  end

  -- From SRS: the frequency already names the exact facility.
  local channel = msg.channel and self.channels and self.channels[msg.channel]
  if msg.channel then
    if not channel then
      self:E(self.lid.."unknown channel")
      return
    end
    msg.facility = (channel.kind == "MARSHAL" or channel.kind == "LSO") and "CARRIER" or channel.kind
  end

  local commands = VOICECONTROL.Commands[msg.facility]
  local command  = commands and commands[msg.cmd]
  if not command then
    self:E(self.lid.."unknown command")
    return
  end

  local facility
  if channel then
    local side = channel.side
    facility = (side == unit:GetCoalition() or side == coalition.side.NEUTRAL) and channel.facility or nil
  else
    facility = self:_FindFacility(msg.facility, unit, group)
  end
  if not facility then
    MESSAGE:New("No "..msg.facility.." available.", 5, "Voice"):ToGroup(group)
    return
  end
  if not self:_IsAllowed(command[3], facility) then
    MESSAGE:New(msg.cmd.." is not available.", 5, "Voice"):ToGroup(group)
    return
  end

  if self.verbose then
    MESSAGE:New((channel and channel.id or msg.facility)..": "..msg.cmd, 5, "Voice"):ToGroup(group)
  end
  self:I(self.lid..msg.player.." -> "..msg.facility.." "..msg.cmd)

  -- AWACS takes the GROUP, FLIGHTCONTROL the group name, AIRBOSS the unit name.
  local method = facility[command[1]]
  if not method then
    -- Older MOOSE version.
    MESSAGE:New(msg.cmd.." is not available.", 5, "Voice"):ToGroup(group)
    return
  end
  if msg.facility == "AWACS" then
    method(facility, group, command[2] and AWACS.IFF[command[2]] or nil)
  elseif msg.facility == "ATC" then
    if channel and self:_IsWrongStation(msg.cmd, channel, facility, group:GetName()) then
      self:I(self.lid.."wrong frequency: "..channel.id)
      return
    end
    if channel and type(facility.stations) == "table" and next(facility.stations) then
      self:_CallOnStation(channel, method, facility, group:GetName())
    else
      self:_CallWithoutPilotVoice(method, facility, group:GetName())
    end
  else
    method(facility, unit:GetName())
  end
end
