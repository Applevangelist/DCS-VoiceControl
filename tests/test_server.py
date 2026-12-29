
import sys,os,signal,subprocess,time,pathlib,shutil,datetime,pytest
D=pathlib.Path(__file__).resolve().parent.parent; sys.path.insert(0,str(D)); import server
def test_settings(tmp_path,monkeypatch):
    for k in ("SRS_BLUE_PASSWORD","SRS_RED_PASSWORD"): monkeypatch.delenv(k,raising=False)
    f=tmp_path/"server.ini"
    with pytest.raises(SystemExit): server.load_settings(f)
    shutil.copy(D/"server.example.ini",f)
    with pytest.raises(SystemExit,match="set blue"): server.load_settings(f)
    f.write_bytes(b"\xef\xbb\xbf"+f.read_bytes().replace(b"blue_password =",b"blue_password = a%b;#c"))
    c,e,d=server.load_settings(f); assert e["SRS_BLUE_PASSWORD"]=="a%b;#c" and "SRS_RED_PASSWORD" not in e and d==7 and "a%b" not in " ".join(c)
    import dcs_voice,argparse; assert c[2:]==["--srs","127.0.0.1:5002","--model","small.en","--threads","4","--port","10310","--info-port","10311"]
    t=f.read_bytes(); f.write_bytes(t.replace(b"\nport = 10310",b"\nport = 15310").replace(b"\ninfo_port = 10311",b"\ninfo_port = 15311")); assert server.load_settings(f)[0][8:]==["--port","15310","--info-port","15311"]
    f.write_bytes(t.replace(b"\nport = 10310",b"").replace(b"\ninfo_port = 10311",b"")); assert server.load_settings(f)[0][8:]==["--port","10310","--info-port","10311"]
    for bad in (b"port = 10311",b"port = abc",b"port = 80"):
        f.write_bytes(t.replace(b"\nport = 10310",b"\n"+bad))
        with pytest.raises(SystemExit,match="port"): server.load_settings(f)
def test_port_in_use():
    import socket,argparse,dcs_voice
    s=socket.socket(socket.AF_INET,socket.SOCK_DGRAM); s.bind(("127.0.0.1",0)); p=s.getsockname()[1]
    with pytest.raises(SystemExit,match="not available"): dcs_voice.SrsBridge(argparse.Namespace(info_port=p),{2:"x"},None)
    s.close()
@pytest.mark.skipif(os.name=="nt",reason="uses SIGINT")
def test_run(tmp_path):
    shutil.copy(D/"server.py",tmp_path); (tmp_path/"server.ini").write_text("[voice]\nblue_password=x\n")
    (tmp_path/"dcs_voice.py").write_text("import os,sys,time\nn=len(open('n','a+').read()) if 0 else (os.path.exists('n') and len(open('n').read()) or 0)\nopen('n','a').write('x')\nprint('Bj\u00f6rn',os.environ['SRS_BLUE_PASSWORD'],n)\nif n<2: sys.exit(3) if n else 1/0\ntime.sleep(60)")
    s=(tmp_path/"server.py").read_text().replace("FIRST_WAIT, LONGEST_WAIT = 5, 60","FIRST_WAIT, LONGEST_WAIT = .2, .3"); (tmp_path/"server.py").write_text(s)
    (tmp_path/"logs").mkdir(); t=datetime.date.today()
    for d in (6,7,30): (tmp_path/"logs"/f"voice_{t-datetime.timedelta(days=d):%Y%m%d}.log").write_text("o")
    p=subprocess.Popen([sys.executable,"server.py"],cwd=tmp_path,stdout=subprocess.PIPE); time.sleep(2.5); p.send_signal(signal.SIGINT); p.wait(5)
    l=(tmp_path/"logs"/f"voice_{t:%Y%m%d}.log").read_text(encoding="utf8"); print(l)
    assert l.count("--- starting")==3 and "ZeroDivisionError" in l and "code 3" in l and "Björn x 2" in l and l.rstrip().endswith("stopped by Ctrl+C"); assert len(list((tmp_path/"logs").iterdir()))==2
