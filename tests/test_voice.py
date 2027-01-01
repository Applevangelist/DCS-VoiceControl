import os,pathlib
ROOT=pathlib.Path(__file__).resolve().parent.parent
import sys,re,glob,socket,json,time
D=str(ROOT)+os.sep; sys.path.insert(0,D)
import pytest, dcs_voice as v
from lupa.lua51 import LuaRuntime
# Path of a MOOSE checkout (develop), to compare the method names with the real code.
M=os.path.join(os.environ.get("MOOSE_PATH",""),"Moose Development","Moose","Ops","")
src=open(D+"VoiceControl.lua",encoding="utf8").read()
def test_every_phrase():
    for f,c in v.PHRASES.items():
        for cmd,ps in c.items():
            for p in ps:
                for t in (p,"Darkstar, Enfield one one, "+p+".", p+", Enfield 1-1"):
                    assert v.parse(t,f)[0]==cmd,(f,t,v.parse(t,f),cmd)
@pytest.mark.parametrize("t,f,c",[("Magic, Colt 1-1, bogie dope","AWACS","BOGEY_DOPE"),("bogey dote","AWACS","BOGEY_DOPE"),
 ("Ready for take-off","ATC","TAKEOFF"),("thank you for watching","AWACS",None),("","ATC",None),("the weather is nice today","AWACS",None),
 ("picture and declare","AWACS",None),("abort holdin","ATC","ABORT_HOLDING"),("a bore holding","ATC",None),("a bored landing","ATC",None),("abort","ATC",None),("picture picture","AWACS","PICTURE"),("picture, bogey dope","AWACS",None),("check out","AWACS","CHECK_OUT"),
 ("request marshall","CARRIER","MARSHAL"),("Request refuelling","CARRIER","REFUELING")])
def test_cases(t,f,c): assert v.parse(t,f)[0]==c, v.parse(t,f)
@pytest.mark.skipif(not os.environ.get("MOOSE_PATH"),reason="MOOSE_PATH not set")
def test_names_match_moose():
    L=LuaRuntime(); L.execute("BASE={}"); L.execute(src); C=L.globals().VOICECONTROL.Commands
    for f,(file,cl) in {"AWACS":("Awacs","AWACS"),"ATC":("FlightControl","FLIGHTCONTROL"),"CARRIER":("Airboss","AIRBOSS")}.items():
        code=open(M+file+".lua",encoding="utf8",errors="replace").read()
        assert set(C[f].keys())==set(v.PHRASES[f])
        for k,e in C[f].items(): assert f"function {cl}:{e[1]}(" in code,(k,e[1])
    assert sorted([*C.CTLD.keys(),*C.CSAR.keys()])==sorted(v.CREW_PHRASES)
    for f in ("CTLD","CSAR"):
        code=open(M+f+".lua",encoding="utf8",errors="replace").read()
        for k,e in C[f].items(): assert f"function {f}:{e[1]}(" in code,(k,e[1])
    code=open(M+"CTLD.lua",encoding="utf8",errors="replace").read()
    for name in ("function CTLD:_GetUnitCapabilities(","function CTLD:IsC130J(","self.CtldUnits =","self.hoverautoloading","self.nobuildmenu"): assert name in code,name
    code=open(M+"CSAR.lua",encoding="utf8",errors="replace").read()
    for name in ("self.csarUnits =","self.AllowIRStrobe"): assert name in code,name
def test_crew():
    L=LuaRuntime(); g=L.globals(); g.pyjson=lambda x: L.table_from(json.loads(x));
    L.execute(STUB+src+"\nVOICECONTROL.E=log VOICECONTROL.I=function() end radio={modulation={AM=0,FM=1}}")
    L.execute('''coalition.getPlayers=function(s) if s~=2 then return {} end local r={} for i,n in ipairs({"Huey","Hornet"}) do
        r[i]={getPlayerName=function() return "P"..i end,getName=function() return n end,getObjectID=function() return 500+i end} end return r end
      UNIT.FindByName=function(_,n) return {GetName=function() return n end,GetGroup=function() return group end,GetCoalition=function() return 2 end} end
      caps={troops=true,crates=true}
      ctld=fac("CTLD",2) ctld.CtldUnits={Huey="Huey"} ctld.hoverautoloading=true ctld._GetUnitCapabilities=function() return caps end ctld.IsC130J=function() return c130 end
      ctld._LoadCratesNearby=function(s,g,u) calls[#calls+1]="LOAD "..u:GetName().." "..tostring(s.hoverautoloading) end
      ctld._ExtractTroops=function() error("boom") end ctld.SmokePositionNow=function(s,u) calls[#calls+1]="SMOKE "..u:GetName() end
      other=fac("OTHER",2) other.CtldUnits={} csar=fac("CSAR",2) csar.csarUnits={Huey="Huey"}
      v=VOICECONTROL:New() v:AddCtld(other) v:AddCtld(ctld) v:AddCsar(csar) net.lua2json=function(t) sent=t return "" end v.info={sendto=function() end} v:_SendInfo()''')
    assert not list(g.errs.values()),list(g.errs.values())
    assert [(x.id,x.kind,x.mod,x.unit,x.side) for x in g.sent.channels.values()]==[("CREW 501","CREW",2,501,2)]   # not the Hornet
    say=lambda cmd,**k: g.v._OnPacket(g.v,json.dumps({"player":"P1","unitid":501,"channel":"CREW 501","cmd":cmd,**k}))
    for c in ("LOAD_CRATES","DROP_TROOPS","OWN_SMOKE","SURVIVORS"): say(c)
    assert list(g.calls.values())==["LOAD Huey false",list(g.calls.values())[1],"SMOKE Huey","CSAR_DisplayActiveSAR:Huey:nil"]
    assert list(g.calls.values())[1].startswith("CTLD_UnloadTroops:GROUP:") and L.eval("ctld.hoverautoloading")
    with pytest.raises(Exception,match="boom"): say("EXTRACT_TROOPS")
    assert L.eval("ctld.hoverautoloading")          # restored after an error, too
    n=len(list(g.calls.values()))
    say("STROBE"); L.execute("ctld.nobuildmenu=true"); say("BUILD_CRATES"); L.execute("c130=true"); say("LOAD_CRATES"); L.execute("caps={}"); say("DROP_TROOPS"); say("DROP_CRATES")
    say("LOAD_CRATES",player="P2",unitid=502)       # the Hornet has no CTLD
    say("PICTURE"); say("_Stop"); assert len(list(g.calls.values()))==n
    L.execute("csar.AllowIRStrobe=true"); say("STROBE"); assert len(list(g.calls.values()))==n+1
    L.execute("ctld.CtldUnits={} csar.csarUnits={} v:_SendInfo()"); assert not list(g.sent.channels.values())
STUB='''
calls={} msgs={} errs={}
BASE={} function BASE:New() return {} end
function BASE:Inherit(c,p) return setmetatable({}, {__index=c}) end
function log(s,m) errs[#errs+1]=m end
VC_I=function() end
EVENTS={MissionEnd=1} coalition={side={NEUTRAL=0,RED=1,BLUE=2}}
AWACS={IFF={ENEMY="Hostile"},ROE={POLICE="p",VID="v"}}
TIMER={} function TIMER:New(f,o) return {Start=function() end,Stop=function() end} end
MESSAGE={} function MESSAGE:New(t) return {ToGroup=function() msgs[#msgs+1]=t end} end
group={GetName=function() return "Enfield" end}
unit={GetName=function() return "Enfield11" end,GetGroup=function() return group end,GetCoalition=function() return 2 end,
 GetCoordinate=function() return {Get2DDistance=function(_,c) return c end} end}
UNIT={FindByName=function() return unit end}
coalition.getPlayers=function(s) if s==2 then return {{getPlayerName=function() return "Tömas" end,getName=function() return "Enfield11" end}} end return {} end
_DATABASE={GetOpsGroup=function() return {} end}
net={json2lua=function(s) return pyjson(s) end}
package={path="",cpath=""} require=function() return {udp=function() return sock end} end
function fac(n,side,dist,ctl) return setmetatable({coalition=side,GetCoalition=function() return side end,GetCoordinate=function() return dist end,IsControlling=function() return ctl end},
 {__index=function(t,k) if k:sub(1,1)=="_" then return function(self,a,b) calls[#calls+1]=n..k..":"..(type(a)=="table" and "GROUP" or tostring(a))..":"..tostring(b) end end end}) end
'''
def test_end_to_end():
    L=LuaRuntime(encoding=None if False else "utf-8"); g=L.globals()
    s=socket.socket(socket.AF_INET,socket.SOCK_DGRAM); s.bind(("127.0.0.1",0)); s.settimeout(.05)
    def conv(x): 
        o=json.loads(x); return L.table_from(o) if isinstance(o,dict) else o
    g.pyjson=conv
    def rec(self):
        try: return s.recv(8192).decode()
        except TimeoutError: return None
    g.rec=rec; L.execute(STUB+"sock={receive=function(x) return rec(x) end,settimeout=function() end,setsockname=function() return 1 end,close=function() end}")
    L.execute(src+"\nVOICECONTROL.E=log VOICECONTROL.I=function() end VOICECONTROL.HandleEvent=function() end")
    L.execute('v=VOICECONTROL:New() aw=fac("RED",1) v:AddAwacs(aw) ab=fac("AW",2) ab.AwacsROE="x" v:AddAwacs(ab) v:AddFlightControl(fac("NEAR",2,1)) v:AddFlightControl(fac("CTL",2,9,true)) v:AddAirboss(fac("FAR",2,9)) v:AddAirboss(fac("CVN",2,3)) v:Start()')
    S=v.Sender("127.0.0.1",s.getsockname()[1],"Tömas")
    for t,f in [("bogey dope","AWACS"),("request taxi","ATC"),("request marshal","CARRIER"),("commit","AWACS"),("hostile","AWACS"),("blah","AWACS")]: S.handle(t,f)
    for raw in (b"garbage",b'5',b'{"player":"Nobody","facility":"AWACS","cmd":"PICTURE"}','{"player":"Tömas","facility":"AWACS","cmd":"_Stop"}'.encode()): S.sock.sendto(raw,S.address)
    L.execute("v:_Poll()")
    assert list(g.calls.values())==["AW_BogeyDope:GROUP:nil","CTL_PlayerRequestTaxi:Enfield:nil","CVN_RequestMarshal:Enfield11:nil"]
    assert "Say again?" in list(g.msgs.values()); assert len(list(g.errs.values()))==4, list(g.errs.values())
    L.execute('ab.AwacsROE="v" ab.PlayerCapAssignment=true'); S.handle("hostile","AWACS"); S.handle("commit","AWACS"); L.execute("v:_Poll()")
    assert list(g.calls.values())[3:]==["AW_VID:GROUP:Hostile","AW_Commit:GROUP:nil"]

def test_wrong_frequency():
    L=LuaRuntime(); g=L.globals(); g.pyjson=lambda x: L.table_from(json.loads(x))
    L.execute(STUB+src+"\nVOICECONTROL.E=log VOICECONTROL.I=function() end radio={modulation={AM=0,FM=1}}")
    L.execute('''v=VOICECONTROL:New() atc=fac("ATC",2) atc.airbasename="Batumi" atc.alias="Batumi Tower" atc.frequency=261 atc.modulation=0
      atc.stations={Ground={frequency=262,modulation=0}} sent={}
      function atc:GetStationFrequency(s) local x=self.stations[s] or self return x.frequency,x.modulation end
      atc._GetStation=function() return "Ground" end atc._GetCallsignName=function() return "Ghost" end
      function atc:_GetContactText(f,a,b) return ", contact Batumi "..b.." on "..self:GetStationFrequency(b) end
      function atc:TransmissionTower(t,f,d,s) sent[#sent+1]=s..": "..t end
      v:AddFlightControl(atc) v.channels={} for _,c in ipairs(v:_GetChannels()) do v.channels[c.id]=c end''')
    say=lambda ch,cmd: g.v._OnPacket(g.v,json.dumps({"player":"Tömas","channel":ch,"cmd":cmd}))
    say("Batumi Ground","TAKEOFF"); say("Batumi","TAXI"); assert not list(g.calls.values())
    assert list(g.sent.values())==["Ground: Ghost, Batumi Tower, contact Batumi Tower on 261.","Tower: Ghost, Batumi Tower, contact Batumi Ground on 262."]
    for ch,cmd in (("Batumi","TAKEOFF"),("Batumi Ground","TAXI"),("Batumi Ground","ABORT_TAKEOFF"),("Batumi","ATIS")): say(ch,cmd)
    assert len(list(g.calls.values()))==4 and len(list(g.sent.values()))==2 and not list(g.errs.values())
    # All stations on one frequency: nothing to refuse.
    L.execute("atc.stations={}"); say("Batumi","TAXI"); assert len(list(g.calls.values()))==5

def test_answer_on_used_frequency():
    L=LuaRuntime(); g=L.globals(); g.pyjson=lambda x: L.table_from(json.loads(x))
    L.execute(STUB+src+"\nVOICECONTROL.E=log VOICECONTROL.I=function() end radio={modulation={AM=0,FM=1}}")
    L.execute('''flight={} other={} _DATABASE.GetOpsGroup=function() return flight end sent={}
      v=VOICECONTROL:New() atc=fac("ATC",2) atc.airbasename="Batumi" atc.alias="Batumi Tower" atc.frequency=261 atc.modulation=0
      atc.stations={Ground={frequency=262,modulation=0},Departure={frequency=262,modulation=0}}
      FC={TransmissionTower=function(self,t,f,d,s) sent[#sent+1]=t..":"..tostring(s) end}
      setmetatable(atc,{__index=function(t,k) return FC[k] end})
      function FC:GetStationFrequency(s) local x=self.stations[s] or self return x.frequency,x.modulation end
      function FC:_GetStation() return charge end charge="Ground"
      function FC:_PlayerInfoATIS() self:TransmissionTower("atis",flight,10) self:TransmissionTower("all",other,10,"Ground") end
      function FC:_PlayerAbortTaxi() error("boom") end
      v:AddFlightControl(atc) v.channels={} ch=v:_GetChannels() for _,c in ipairs(ch) do v.channels[c.id]=c end v:_CheckChannels(ch)''')
    assert not list(g.errs.values())   # ground and departure of one airbase may share a frequency
    say=lambda c,cmd: g.v._OnPacket(g.v,json.dumps({"player":"Tömas","channel":c,"cmd":cmd}))
    say("Batumi","ATIS"); say("Batumi Ground","ATIS")
    assert list(g.sent.values())==["atis:Tower","all:Ground","atis:nil","all:Ground"]   # nil: already the right station
    # Departure shares the frequency of ground: one channel, and departure answers under its own name.
    assert [g.ch[i].id for i in g.ch]==["Batumi","Batumi Ground"]
    L.execute('sent={} charge="Departure"'); say("Batumi Ground","ATIS"); say("Batumi","ATIS")
    assert list(g.sent.values())==["atis:nil","all:Ground","atis:Tower","all:Ground"]
    with pytest.raises(Exception,match="boom"): say("Batumi","ABORT_TAXI")
    assert L.eval("rawget(atc,'TransmissionTower')==nil")
    L.execute("atc.stations={} b=setmetatable({airbasename='Kobuleti',frequency=261,modulation=0,stations={}},getmetatable(atc)) b.GetCoalition=atc.GetCoalition v:AddFlightControl(b) v:_CheckChannels(v:_GetChannels())")
    assert len(list(g.errs.values()))==1

@pytest.mark.parametrize("text,expected",[(t,None) for t in ("contacting tower two six one","switching to tower","switching to approach","contact departure 264",
    "Enfield one one, taxi to runway one three","taxi runway one three via Charlie, hold short","holding short runway one three","hold short runway 13","holding position",
    "vacate runway via Charlie","startup approved, runway one three, QNH two nine nine two","joining left downwind runway three one","cleared for takeoff",
    "hold position, inbound traffic","holding position, we got inbound traffic","holding position, one flight inbound","hold short, one inbound","inbound traffic, copied",
    "takeoff clearance cancelled, vacating the runway","takeoff clearance cancelled, request takeoff again when ready","left turn to final")]
    +[("holding short runway one three, ready for departure","TAKEOFF"),("request taxi to runway","TAXI"),("Batumi Ground, Enfield, ready to taxi","TAXI"),("ready to taxi via Charlie","TAXI"),
    ("holding","HOLDING"),("holding at angels five","HOLDING"),("established holding","HOLDING"),("abort holding","ABORT_HOLDING"),("abort taxi","ABORT_TAXI"),("confirm approach","CONFIRM_LANDING"),
    ("visual approach","INBOUND_VISUAL"),("direct approach","DIRECT_APPROACH"),("contact tower, request takeoff","TAKEOFF"),("blah blub","SAY_AGAIN"),
    ("Enfield one one, inbound","INBOUND"),("one flight inbound for landing","INBOUND"),("request traffic","TRAFFIC"),("cancel takeoff","ABORT_TAKEOFF"),("on final","CONFIRM_LANDING"),
    ("holding short, request takeoff","TAKEOFF"),("request takeoff again","TAKEOFF"),("clear of the runway, request parking","PARKING"),("abort inbound","ABORT_INBOUND")])
def test_readback(text,expected): assert v.decide(text,"ATC")==expected, v.parse(text,"ATC")

def test_prefix():
    for f,c in v.PHRASES.items():
        for cmd,ps in c.items():
            t=v.TEST_PREFIX[f]+" "+ps[0]; assert v.parse(t,f)[0]==cmd,(t,v.parse(t,f))
def test_testmode(tmp_path,monkeypatch,capsys):
    import numpy as np
    monkeypatch.chdir(tmp_path)
    class R:
        def __init__(s,a): pass
        def transcribe(s,a,f): 
            assert a.dtype=="float32" and abs(a.max()-.5)<.01
            return texts.pop(0),.25
    monkeypatch.setattr(v,"Recognizer",R); monkeypatch.setattr(v,"record_until_enter",lambda m:np.full(16000,.5,"float32"))
    ans=iter(["","","s","","q"]); monkeypatch.setattr("builtins.input",lambda *_:next(ans))
    T=["check in","checking out","garble"]; texts=list(T)
    monkeypatch.setattr(sys,"argv",["x","--test","awacs"]); v.main(); o=capsys.readouterr().out
    assert "1/3 correct, 1 say again, 1 wrong" in o or "2/3 correct, 1 say again, 0 wrong" in o,o
    d=glob.glob("recordings/*")[0]; assert len(glob.glob(d+"/*.wav"))==3
    texts[:]=T; monkeypatch.setattr(sys,"argv",["x","--replay",d,"--model","medium.en"]); v.main(); o2=capsys.readouterr().out
    assert "medium.en on cpu" in o2 and "/3 correct" in o2; assert len(glob.glob(d+"/*.csv"))==2
@pytest.mark.parametrize("name",["COMMANDS.md","COMMANDS.en.md"])
def test_command_list(name):
    """The list shows every command, and every example in it works on its channel."""
    parts=(ROOT/name).read_text(encoding="utf8").split("\n## ")[1:]
    for part,kind in zip(parts,("AWACS","ATC","MARSHAL","LSO","CREW")):
        rows=[re.findall('"([^"]+)"',l.split("|")[1]) for l in part.splitlines() if l.startswith('| "')]
        found=[{v.decide(p,kind) for p in r} for r in rows]
        assert all(len(f)==1 for f in found),(kind,rows,found)
        assert sorted(next(iter(f)) for f in found)==sorted(v.CHANNEL_PHRASES[kind]),kind
def test_second_port(monkeypatch):
    """Class and bot agree: the second port is the next one."""
    L=LuaRuntime(); L.execute(STUB+src); assert [L.eval(f"VOICECONTROL:New({p}).infoport") for p in ("","15310")]==[10311,15311]
    seen=[]; monkeypatch.setattr(v,"run_srs",lambda a:seen.append((a.port,a.info_port)))
    for extra in ([],["--port","15310"],["--port","15310","--info-port","15399"]): monkeypatch.setattr(sys,"argv",["x","--srs","127.0.0.1:5002",*extra]); v.main()
    assert seen==[(10310,10311),(15310,15311),(15310,15399)]
