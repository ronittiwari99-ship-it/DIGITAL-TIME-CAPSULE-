import base64, datetime as dt, http.cookiejar, json, pathlib, sys, tempfile, threading, unittest, urllib.request, urllib.error
from unittest.mock import patch
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]))
import server
class Client:
    def __init__(self,base):self.base=base;self.opener=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
    def req(self,path,method='GET',data=None,status=200,raw=False):
        req=urllib.request.Request(self.base+'/api/'+path,method=method,data=json.dumps(data or {}).encode() if method!='GET' else None,headers={'Content-Type':'application/json'})
        try:r=self.opener.open(req,timeout=6)
        except urllib.error.HTTPError as e:r=e
        self.last_headers=r.headers;body=r.read();assert r.status==status,(path,r.status,body)
        return body if raw else json.loads(body)
class CapsuleTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();server.DB=pathlib.Path(self.tmp.name)/'demo.sqlite';server.init();server.auth_attempts.clear();self.clock=dt.datetime(2030,1,1,12,tzinfo=server.UTC);self.patch=patch.object(server,'now',lambda:self.clock);self.patch.start();self.http=server.ThreadingHTTPServer(('127.0.0.1',0),server.Handler);threading.Thread(target=self.http.serve_forever,daemon=True).start();self.base='http://127.0.0.1:'+str(self.http.server_port)
    def tearDown(self):self.http.shutdown();self.http.server_close();self.patch.stop();self.tmp.cleanup()
    def test_two_sessions_other_user_gate_summary_notifications(self):
        owner,phone,other,anon=[Client(self.base) for _ in range(4)]
        creds={'name':'Demo Owner','email':'owner@example.test','password':'safe-demo-password'}
        owner.req('register','POST',creds);phone.req('login','POST',creds);other.req('register','POST',{'name':'Other','email':'other@example.test','password':'test-password-2'})
        at=server.iso(self.clock+dt.timedelta(minutes=1));photo=base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+aB1sAAAAASUVORK5CYII=')
        payload={'title':'Future self','kind':'photo','body':'My private photo memory. Remember the day.','photo':base64.b64encode(photo).decode(),'unlock_at':at,'notify':True}
        cap=owner.req('capsules','POST',payload,status=201)['id'];url='capsules/'+cap
        self.assertEqual(other.req('capsules')['capsules'],[])
        for c in (owner,phone):
            m=c.req('capsules')['capsules'][0];self.assertTrue(m['locked']);self.assertNotIn('body',m);self.assertNotIn('photo',m);self.assertNotIn('private photo',str(m))
            c.req(url,status=423);c.req(url+'/photo',status=423);c.req(url+'/summary','POST',{},status=423)
        other.req(url,status=404);other.req(url+'/photo',status=404);anon.req(url,status=401)
        self.assertEqual(owner.req('notifications')['items'],[])
        self.clock+=dt.timedelta(seconds=59);phone.req(url,status=423)
        self.clock+=dt.timedelta(seconds=1)
        for c in (owner,phone):
            self.assertFalse(c.req('capsules')['capsules'][0]['locked']);self.assertEqual(c.req(url)['body'],payload['body']);self.assertEqual(c.req(url+'/photo',raw=True),photo);self.assertEqual(c.last_headers['Cache-Control'],'no-store');self.assertEqual(c.req(url+'/summary','POST',{})['mode'],'Local extractive summary')
        other.req(url,status=404);other.req(url+'/photo',status=404);other.req(url+'/summary','POST',{},status=404)
        self.assertEqual(len(owner.req('notifications')['items']),1);self.assertEqual(len(phone.req('notifications')['items']),1);self.assertEqual(other.req('notifications')['items'],[])
        self.assertEqual(server.deliver_due()['queued'],1);self.assertEqual(server.deliver_due()['sent'],0)
        with patch.object(server,'SMTP_HOST','smtp.example.invalid'),patch.object(server,'SMTP_FROM','from@example.test'),patch.object(server,'send_mail') as send:
            # The registration email is unverified: no real notification should send.
            self.assertEqual(server.deliver_due(True)['sent'],0);send.assert_not_called()
            # Simulate an explicitly verified owner and a configured sender without contacting anyone.
            with server.db() as c:c.execute('UPDATE users SET verified=1 WHERE email=?',('owner@example.test',))
            self.assertEqual(server.deliver_due(True)['sent'],1);send.assert_called_once();self.assertNotIn('private photo',str(send.call_args));self.assertEqual(server.deliver_due(True)['sent'],0)
        self.assertEqual(owner.req('notifications')['items'][0]['status'],'sent')
        other.req(url,'DELETE',status=404);owner.req(url,'DELETE');owner.req(url,status=404)
    def test_validation(self):
        c=Client(self.base);c.req('register','POST',{'name':'T','email':'t@example.test','password':'testpassword'})
        payload={'title':'T','kind':'message','body':'Keep this','unlock_at':server.iso(self.clock-dt.timedelta(seconds=1))};c.req('capsules','POST',payload,status=400)
        payload['unlock_at']=server.iso(self.clock+dt.timedelta(hours=1));c.req('capsules','POST',dict(payload,photo=base64.b64encode(b'<svg/>').decode()),status=415)
        c.req('capsules','POST',dict(payload,kind='photo'),status=400)
        c.req('capsules','POST',dict(payload,kind='goal',body='Study daily'),status=201)
        self.assertEqual(c.req('capsules')['capsules'][0]['kind'],'goal')
        c.req('logout','POST');c.req('capsules',status=401)
if __name__=='__main__':unittest.main()
