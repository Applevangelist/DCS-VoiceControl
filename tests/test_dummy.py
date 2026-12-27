import test_srs as t, dcs_voice as v, time, argparse, threading
def test_dummy():
    srv=t.Server(); lp,ip=t.free(),t.free()
    b=v.SrsBridge(argparse.Namespace(srs=("127.0.0.1",srv.port),host="127.0.0.1",port=lp,info_port=ip,debug=True),{2:"b"},t.R()); threading.Thread(target=b.run,daemon=True).start()
    L=t.lua(lp,ip); G=L.globals()
    L.execute("v:Stop() MESSAGE.New=function(_,t) local m={} for _,k in ipairs{'ToGroup','ToAll','ToLog'} do m[k]=function(s) if k~='ToLog' then msgs[#msgs+1]=t end return s end end return m end")
    L.execute(open(t.D+"TestAwacs.lua",encoding="utf8").read()+" voice:_SendInfo()")
    assert t.wait(lambda:srv.ep); al=t.peer(srv,"Alice",2,16777472); time.sleep(.2)
    t.say(srv,al,t.tone(300,1.2),[251e6],16777472)
    assert t.wait(lambda:(L.execute("voice:_Poll()"),any("TEST AWACS _BogeyDope for Enfield11G" in m for m in G.msgs.values()))[1]),list(G.msgs.values())
    assert [c.channels[0]["freq"] for c in b.clients[2]]==[251000000] and not list(G.errs.values())

def test_spectator_single_player():
    srv=t.Server(security=False); lp,ip=t.free(),t.free()
    b=v.SrsBridge(argparse.Namespace(srs=("127.0.0.1",srv.port),host="127.0.0.1",port=lp,info_port=ip),{2:"b",1:"r"},t.R()); threading.Thread(target=b.run,daemon=True).start()
    L=t.lua(lp,ip); G=L.globals(); assert t.wait(lambda:len(srv.ep)==2)
    al=t.peer(srv,"Client",0,16777472); x=t.peer(srv,"Alice",0,100000); time.sleep(.2)
    t.say(srv,x,t.tone(300,1.2),[251e6],100000); t.say(srv,al,t.tone(300,1.2),[251e6],16777472); t.say(srv,al,t.tone(600,1.2),[131e6],16777472,100)
    f=lambda:(L.execute("v:_Poll()"),sorted(G.calls.values()))[1]
    assert t.wait(lambda:len(f())>=2); time.sleep(1); assert f()==["AW_BogeyDope:GROUP:nil","BAT_PlayerRequestTaxi:Enfield11G:nil"]
