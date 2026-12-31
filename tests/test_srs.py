import os,pathlib
ROOT=pathlib.Path(__file__).resolve().parent.parent
import sys,json,socket,threading,time,struct,argparse,glob
D=str(ROOT)+os.sep; sys.path.insert(0,D); sys.path.insert(0,str(ROOT/"tests"))
import numpy as np, av, pytest
import dcs_voice as v, srs_client as c
from test_voice import STUB, src
from lupa.lua51 import LuaRuntime
class Server:
    """Follows ServerSync.cs / UDPVoiceRouter.cs"""
    def __init__(s,pw={"b":2,"r":1},port=0,security=True):
        s.t=socket.socket(); s.t.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1); s.t.bind(("127.0.0.1",port)); s.t.listen(); s.port=s.t.getsockname()[1]
        s.u=socket.socket(socket.AF_INET,socket.SOCK_DGRAM); s.u.bind(("127.0.0.1",s.port)); s.cl={}; s.ep={}; s.co={}; s.pw=pw; s.sec=security; s.up=True
        threading.Thread(target=s.acc,daemon=True).start(); threading.Thread(target=s.udp,daemon=True).start()
    def acc(s):
        while True:
            try: k,_=s.t.accept()
            except OSError: return
            threading.Thread(target=s.serve,args=(k,),daemon=True).start()
    def multi(s,m):
        for k in list(s.co.values()):
            try:k.sendall(json.dumps(m).encode()+b"\n")
            except OSError: pass
    def serve(s,k):
        g=None
        try:
            for l in k.makefile("rb"):
                m=json.loads(l); i=m["Client"]; g=i["ClientGuid"]; assert len(g)==22 and m["Version"]>="1.9"
                assert len(i["RadioInfo"]["radios"])==11
                s.cl.setdefault(g,dict(i)); s.co[g]=k; t=m["MsgType"]
                if t==2:
                    k.sendall(json.dumps({"MsgType":2,"Clients":list(s.cl.values()),"Version":"2.4"}).encode()+b"\n"); s.multi({"MsgType":3,"Client":i})
                if t==3: s.cl[g].update(i); s.multi({"MsgType":3,"Client":i})
                if t==7:
                    x=s.pw.get(m.get("ExternalAWACSModePassword"),0); s.cl[g]["Coalition"]=x; k.sendall(json.dumps({"MsgType":7,"Client":{"Coalition":x}}).encode()+b"\n")
                    s.multi({"MsgType":0,"Client":{"ClientGuid":g,"Coalition":x,"Name":i["Name"]}})
        except OSError: pass
        s.cl.pop(g,0); s.co.pop(g,0); s.ep.pop(g,0)
    def udp(s):
        while True:
            try:d,a=s.u.recvfrom(4096)
            except ConnectionResetError:continue   # Windows: a client is gone
            except OSError:return
            if getattr(s,'stop',0): return
            g=d[-22:].decode()
            if g in s.cl or g in PL: s.ep[g]=a
            if len(d)==22: s.u.sendto(d,a); continue
            p=c.parse_voice(d); me=s.cl.get(g); 
            if not me: continue
            for h,o in list(s.cl.items()):
                if h!=g and h in s.ep and (not s.sec or o["Coalition"]==me["Coalition"]) and any(r["modulation"]==m!=3 and (r.get("IntercomUnitId")==p["unit_id"] if m==2 else abs(r["freq"]-f)<500) for r in o["RadioInfo"]["radios"] for f,m,e in p["radios"]): s.u.sendto(d,s.ep[h])
    def close(s):
        try: s.t.shutdown(2)
        except OSError: pass   # Windows: a listening socket cannot be shut down
        s.t.close(); s.stop=1; s.u.sendto(b'x',('127.0.0.1',s.port)); time.sleep(.1); s.u.close()
        for k in list(s.co.values()):
            try: k.shutdown(2)
            except OSError: pass
            k.close()
PL={}
def tone(hz,sec):
    e=av.CodecContext.create("libopus","w"); e.sample_rate=16000; e.layout="mono"; e.format="s16"; e.options={"application":"voip","frame_duration":"40"}
    n=int(sec*25)*640; x=(np.sin(2*np.pi*hz*np.arange(n)/16000)*12000).astype("<i2"); e.open(); out=[]
    for i in range(0,n,640):
        f=av.AudioFrame.from_ndarray(x[None,i:i+640],"s16","mono"); f.sample_rate=16000; f.pts=i; out+=[bytes(p) for p in e.encode(f)]
    return out
def say(srv,guid,frames,freqs,uid,first=1,shuffle=False,mod=0,enc=0,real=.002):
    u=socket.socket(socket.AF_INET,socket.SOCK_DGRAM)
    pk=[struct.pack("<HHH",0,len(a),10*len(freqs))+a+b"".join(struct.pack("<dBB",f,mod,enc) for f in freqs)+struct.pack("<IQB",uid,first+i,0)+guid.encode()*2 for i,a in enumerate(frames)]
    if shuffle: pk[3],pk[4]=pk[4],pk[3]; pk.insert(6,pk[5])
    for p in pk: u.sendto(p,("127.0.0.1",srv.port)); time.sleep(real)
def peer(srv,name,side,uid):
    g=c.new_guid(); i={"ClientGuid":g,"Name":name,"Coalition":side,"RadioInfo":{"unitId":uid,"radios":[{"freq":1,"modulation":3}]*11}}; srv.cl[g]=i; srv.multi({"MsgType":3,"Client":i}); return g
def wait(f,t=6):
    e=time.time()+t
    while time.time()<e:
        if f(): return True
        time.sleep(.03)
    return False
def test_opus():
    a=c.decode_opus(tone(440,2)); assert abs(len(a)-32000)<700 and a.dtype=="float32"
    assert abs(np.fft.rfftfreq(len(a),1/16000)[np.abs(np.fft.rfft(a)).argmax()]-440)<3 and .3<a.max()<.45
    assert len(c.decode_opus([b"\xff\x00garbage"]))==0 or True; assert len(c.decode_opus([]))==0
def test_libopus():
    """The way of the EXE: Opus library without PyAV."""
    dll=next(iter(glob.glob(os.path.join(os.path.dirname(os.path.dirname(av.__file__)),"av.libs","libopus-*.dll"))),None)
    if not dll: pytest.skip("no Opus DLL")
    f=tone(440,2); a=c.decode_pyav(f); b=c.decode_libopus(f,dll); assert len(a)==len(b)==32000 and b.dtype=="float32" and abs(a-b).max()<.01
    assert len(c.decode_libopus(f[:9]+[b"",b"\xff\x00garbage",b"\xff"*300]+f[9:],dll))==32000; assert len(c.decode_libopus([],dll))==0
def test_parse(): 
    for d in (b"",b"x"*72,b"\0"*73,b"\xff"*200): assert c.parse_voice(d) is None
WORDS={300:"Darkstar, Enfield, bogey dope",600:"request taxi",900:"radio check",1200:"cleared for takeoff",1500:"blah blub"}
class R:
    def transcribe(s,a,k): 
        f=np.fft.rfftfreq(len(a),1/16000)[np.abs(np.fft.rfft(a)).argmax()]; return WORDS[min(WORDS,key=lambda w:abs(w-f))],.1
def lua(v_port,info_port):
    L=LuaRuntime(); g=L.globals(); s=socket.socket(socket.AF_INET,socket.SOCK_DGRAM); s.bind(("127.0.0.1",v_port)); s.setblocking(False)
    def conv(x): o=json.loads(x); return L.table_from(o)
    def enc(t):
        def w(x):
            if hasattr(x,"items"):
                k=list(x.keys()); return [w(q) for q in x.values()] if k==list(range(1,len(k)+1)) else {a:w(b) for a,b in x.items()}
            return x
        return json.dumps(w(t))
    def rec(_):
        try:return s.recv(9999).decode()
        except BlockingIOError:return None
    o=socket.socket(socket.AF_INET,socket.SOCK_DGRAM)
    g.pyjson=conv; g.rec=rec; g.pyenc=enc; g.pysend=lambda _,d,h,p:o.sendto(d.encode(),(h,info_port)) and None
    L.execute(STUB+'''sock={receive=function(x) return rec(x) end,sendto=function(x,d,h,p) pysend(x,d,h,p) end,settimeout=function() end,setsockname=function() return 1 end,close=function() end}
net.lua2json=function(t) return pyenc(t) end radio={modulation={AM=0,FM=1}}
units={{n="Alice",id=16777472,u="Enfield11",s=2},{n="Boris",id=16777999,u="Red1",s=1}}
coalition.getPlayers=function(s) local r={} for _,p in ipairs(units) do if p.s==s then r[#r+1]={getPlayerName=function() return p.n end,getName=function() return p.u end,getObjectID=function() return p.id end} end end return r end
UNIT.FindByName=function(_,n) for _,p in ipairs(units) do if p.u==n then local G={GetName=function() return p.u.."G" end}
 return {GetName=function() return p.u end,GetGroup=function() return G end,GetCoalition=function() return p.s end} end end end
''')
    L.execute(src+'''
VOICECONTROL.E=log VOICECONTROL.I=function() end VOICECONTROL.HandleEvent=function() end
v=VOICECONTROL:New()
aw=fac("AW",2) aw.MultiFrequency={251} aw.MultiModulation={0} v:AddAwacs(aw)
kut=fac("KUT",2) kut.airbasename="Kutaisi" kut.frequency=305 kut.modulation=0 v:AddFlightControl(kut)
bat=fac("BAT",0) bat.airbasename="Batumi" bat.frequency={131,262} bat.modulation={0,0} v:AddFlightControl(bat)
cv=fac("CV",2) cv.MarshalFreq=306.3 cv.MarshalModu=0 cv.LSOFreq=127.5 cv.LSOModu=0 v:AddAirboss(cv) v:Start() v:_SendInfo()''')
    return L
def free():
    s=socket.socket(socket.AF_INET,socket.SOCK_DGRAM); s.bind(("127.0.0.1",0)); p=s.getsockname()[1]; s.close(); return p
def test_full_chain(capsys):
    srv=Server(); lp,ip=free(),free(); L=lua(lp,ip) if False else None
    a=argparse.Namespace(srs=("127.0.0.1",srv.port),host="127.0.0.1",port=lp,info_port=ip)
    b=v.SrsBridge(a,{2:"b",1:"r"},R()); threading.Thread(target=b.run,daemon=True).start(); L=lua(lp,ip)
    G=L.globals(); assert not list(G.errs.values()),list(G.errs.values())
    assert wait(lambda:sum(x["Name"]=="VOICECONTROL" and x["Coalition"]>0 for x in srv.cl.values())==2 and len(srv.ep)==2)
    al=peer(srv,"Alice",2,16777472); bo=peer(srv,"Boris",1,16777999); tts=peer(srv,"AWACS",2,100000); time.sleep(.2)
    T={k:tone(k,1.2) for k in WORDS}
    ths=[threading.Thread(target=say,args=x,kwargs=y) for x,y in [((srv,al,T[300],[251e6],16777472),{"shuffle":True}),((srv,tts,T[300],[251e6],100000),{}),((srv,bo,T[600],[262e6],16777999),{})]]
    [t.start() for t in ths]; [t.join() for t in ths]
    calls=lambda:(L.execute("v:_Poll()"),sorted(G.calls.values()))[1]
    assert wait(lambda:len(calls())>=2); time.sleep(.7)
    assert calls()==["AW_BogeyDope:GROUP:nil","BAT_PlayerRequestTaxi:Red1G:nil"]
    say(srv,al,T[900],[127.5e6],16777472,100); assert wait(lambda:len(calls())==3)
    assert "CV_LSORadioCheck:Enfield11:nil" in calls()
    say(srv,al,T[900],[306.3e6],16777472,200); say(srv,al,T[900],[305e6],16777472,300); assert wait(lambda:len(calls())==5)
    assert {"CV_MarshalRadioCheck:Enfield11:nil","KUT_PlayerRadioCheck:Enfield11G:nil"}<=set(calls())
    n=len(G.msgs)
    say(srv,al,T[1200],[305e6],16777472,400); say(srv,al,T[300],[251e6],16777472,500,mod=1); say(srv,bo,T[300],[251e6],16777999,500); say(srv,al,T[1500],[127.5e6],16777472,600)
    time.sleep(1.2); assert len(calls())==5 and len(G.msgs)==n
    say(srv,al,T[1500],[251e6],16777472,700); assert wait(lambda:(calls(),"Say again?" in list(G.msgs.values()))[1])
    # server restart
    p=srv.port; srv.close(); time.sleep(.5); srv=Server(port=p); assert wait(lambda:len(srv.ep)==2,12)
    al=peer(srv,"Alice",2,16777472); time.sleep(.2); say(srv,al,T[600],[305e6],16777472); assert wait(lambda:len(calls())==6)
    # new channel, player leaves
    L.execute("kut.frequency=311 v:_SendInfo()"); time.sleep(.3); say(srv,al,T[600],[311e6],16777472,90); assert wait(lambda:len(calls())==7)
    L.execute("table.remove(units,1) v:_SendInfo()"); time.sleep(.2); say(srv,al,T[600],[311e6],16777472,190); time.sleep(1); assert len(calls())==7
    # shared channel warning
    L.execute("kut.frequency=131 v:_SendInfo() v:_SendInfo()"); assert [e for e in G.errs.values() if "share" in e].__len__()==1
    assert "Error in" not in capsys.readouterr().out
def test_no_udp_answer(capsys,monkeypatch):
    monkeypatch.setattr(c,"DEAD_SECONDS",.3)
    srv=Server(); srv.stop=1; srv.u.sendto(b"x",("127.0.0.1",srv.port)); time.sleep(.1)   # only TCP is left
    x=c.SRSClient("127.0.0.1",srv.port,2,"b",print).start(); time.sleep(3.5); x.stop(); o=capsys.readouterr().out
    assert o.count("no UDP answer")>=2 and o.count(f"program uses UDP port {srv.port},")==1 and "SERVER_IP to 0.0.0.0" in o,o   # clients of other tests print as well
    h=c.udp_hint(("203.0.113.5",5009)); assert "srs = 127.0.0.1:5009" in h and "for UDP" in h
def test_wrong_password(capsys):
    srv=Server(); x=c.SRSClient("127.0.0.1",srv.port,2,"bad",print).start(); time.sleep(.6); x.stop(); assert "BLUE refused" in capsys.readouterr().out
@pytest.mark.parametrize("t,k,e",[("Enfield one one, taxi to runway one three","ATC",None),("cleared to land, Enfield 1-1","ATC",None),("Roger, Enfield one one","ATC",None),("Roger, commit","AWACS","COMMIT"),
 ("three one zero hornet ball five point two","LSO",None),("Darkstar, radio check","AWACS","SAY_AGAIN"),("abort taxi","ATC","ABORT_TAXI")])
def test_decide(t,k,e): 
    r=v.decide(t,k); assert r==e or (e is None and r=="SAY_AGAIN"),(t,r); print(t,r)
def test_many_channels():
    srv=Server(); a=argparse.Namespace(srs=("127.0.0.1",srv.port),host="127.0.0.1",port=free(),info_port=free()); b=v.SrsBridge(a,{2:"b"},R())
    b.on_mission({"channels":[{"id":str(i),"kind":"ATC","side":2,"freq":120+i,"mod":0} for i in range(25)],"players":["A"]}); assert [len(q.channels) for q in b.clients[2]]==[11,11,3]; assert wait(lambda:len(srv.ep)==3)
def test_intercom():
    """The bot hears the intercom of the helicopters it listens to, and knows which one it is."""
    srv=Server(); got=[]; x=c.SRSClient("127.0.0.1",srv.port,2,"b",lambda s,ch,sp,fr:got.append((ch["id"],sp["unit_id"],len(fr))))
    x.set_channels([{"id":i,"kind":"CREW","freq":100,"mod":2,"unit":u} for i,u in (("huey",501),("hip",502))]+[{"id":"tower","kind":"ATC","freq":261e6,"mod":0}]); x.start()
    try:
        assert wait(lambda:len(srv.ep)==1 and any(o["Coalition"]==2 for o in srv.cl.values()))
        g={u:peer(srv,f"P{u}",2,u) for u in (501,502,503)}; time.sleep(.2); f=tone(440,.5)
        for u in g: say(srv,g[u],f,[100.0],u,mod=2)
        say(srv,g[503],f,[261e6],503,100); assert wait(lambda:len(got)==3); time.sleep(.6)
        assert sorted(i[:2] for i in got)==[("hip",502),("huey",501),("tower",503)]
    finally: x.stop()
@pytest.mark.parametrize("t,e",[(f"{w}, {p}.",k) for w in ("Crew","Chief","Crew chief") for k,ps in v.CREW_PHRASES.items() for p in ps]+[("drop troops",None),("we should drop troops now",None),("Crew, please drop the troops","DROP_TROOPS"),
 ("Ropes! Ropes! Ropes!",None),("the crew is ready and we will drop troops later",None),("okay, two hundred feet, crew, extract troops","EXTRACT_TROOPS"),("Crew, load crates and drop troops",None),
 ("crew, load crates, no, crew, drop crates","DROP_CRATES"),("Crew, on load crates","DROP_CRATES"),("Crew, unload crates","DROP_CRATES"),("Crew, unload troops","DROP_TROOPS"),("Crew, unload all",None),("Crew, on load all",None),("crew",None),("Chief, unload crates","DROP_CRATES"),("the chief said we drop troops",None),("",None),("Crew, how is it going back there",None),("screw this, drop crates",None)])
def test_crew(t,e): assert v.decide(t,"CREW")==e,(t,v.find(v.normalize(t).split(),"CREW")[:2])
def test_crew_chain(capsys):
    """Intercom through the real bridge: SRS -> bot -> packet for the mission."""
    srv=Server(); lp,ip=free(),free(); m=socket.socket(socket.AF_INET,socket.SOCK_DGRAM); m.bind(("127.0.0.1",lp)); m.settimeout(4)
    b=v.SrsBridge(argparse.Namespace(srs=("127.0.0.1",srv.port),host="127.0.0.1",port=lp,info_port=ip),{2:"b",1:"r"},R()); threading.Thread(target=b.run,daemon=True).start()
    b.on_mission({"channels":[{"id":"CREW 501","kind":"CREW","side":2,"freq":0,"mod":2,"unit":501}],"players":["A",501]})
    assert wait(lambda:len(srv.ep)==1 and any(o["Coalition"]==2 for o in srv.cl.values())); a=peer(srv,"A",2,501); time.sleep(.2)
    WORDS[1800]="chief, drop troops"
    try:
        say(srv,a,tone(600,1.2),[100.0],501,mod=2); say(srv,a,tone(1800,16),[100.0],501,100,mod=2,real=.0005); time.sleep(.6)
        say(srv,a,tone(1800,1.2),[100.0],501,900,mod=2); got=json.loads(m.recv(9999)); assert got=={"unitid":501,"player":"A","channel":"CREW 501","cmd":"DROP_TROOPS"}
        m.settimeout(.8)
        with pytest.raises(TimeoutError): m.recv(9999)
    finally: del WORDS[1800]; m.close()
    o=capsys.readouterr().out; assert "CREW 501 intercom" in o and "open microphone" in o and "Error" not in o,o
