"""Web authorization and argument boundary for the two Zero 2W menus."""
import webui_server as web

def test_interfaces(monkeypatch):
    monkeypatch.setenv("OPI_WEB_OPERATOR_TOKEN","write")
    seen = []
    def invoke(helpers, args, operator, read_only):
        seen.append((args,operator,read_only))
        return {"selected":"pal", "saved":"acm+ncm"}
    monkeypatch.setattr(web.bus_panel,"invoke",invoke)
    client = web.create_app(token="read").test_client()
    base = "/api/interfaces/"
    owner = {"Authorization":"Bearer write","X-OPi-Panel":"1"}
    viewer = {"Authorization":"Bearer read","X-OPi-Panel":"1"}
    for device, target in (("usb0","acm+ncm"),("cvbs","ntsc")):
        url = base + device
        assert client.get(url).status_code == 401
        assert client.get(url,headers=viewer).json and seen[-1] == ([device,"status"],False,True)
        assert client.post(url,json={"profile":target},headers=viewer).status_code == 403
        assert client.post(url,json={"profile":target},headers=owner | {"Origin":"https://other.invalid"}).status_code == 403
        assert client.post(url,json={"profile":target},headers={"Authorization":"Bearer write"}).status_code == 400
        for payload in ({"profile":"other"}, {"profile":target,"path":"/tmp/x"}, {"profile":[]}):
            assert client.post(url,json=payload,headers=owner).status_code == 400
        assert client.post(url,json={"profile":target},headers=owner).status_code == 200
        assert seen[-1] == ([device,"set",target],True,False)
    assert client.post(base+"cvbs",json={"action":"undo"},headers=owner).status_code == 200
    assert seen[-1] == (["cvbs","undo"],True,False)
    assert client.post(base+"usb0",json={"action":"undo"},headers=owner).status_code == 400
    assert b'data-action="set"' not in client.get("/interfaces",headers=viewer).data
    assert b'data-action="set"' in client.get("/interfaces",headers=owner).data
