import pathlib,sys,tempfile,threading,unittest,datetime as dt,os,base64
from unittest.mock import patch
from wsgiref.simple_server import make_server
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]))
import server,gateway
from test_capsule import Client
class GatewayTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.original=server.DB
        server.DB=pathlib.Path(self.tmp.name)/'test.sqlite'
        gateway.initialized=False
        server.auth_attempts.clear()
        self.t=dt.datetime(2030,1,1,tzinfo=server.UTC)
        self.clock=patch.object(server,'now',lambda:self.t);self.clock.start()
        self.http=make_server('127.0.0.1',0,gateway.application)
        threading.Thread(target=self.http.serve_forever,daemon=True).start()
        self.base='http://127.0.0.1:'+str(self.http.server_port)
    def tearDown(self):
        self.http.shutdown();self.http.server_close()
        self.clock.stop();server.DB=self.original;gateway.initialized=False;self.tmp.cleanup()
    def test_gateway_owner_gate_and_verified_delivery(self):
        owner,other=Client(self.base),Client(self.base)
        owner.req('register','POST',{'name':'Demo','email':'test@example.test','password':'testpassword'})
        other.req('register','POST',{'name':'Other','email':'other@example.test','password':'testpassword'})
        cap=owner.req('capsules','POST',{'title':'Goal','kind':'goal','body':'Study every day.','unlock_at':server.iso(self.t+dt.timedelta(seconds=60)),'notify':True},status=201)['id']
        path='capsules/'+cap
        owner.req(path,status=423);other.req(path,status=404)
        owner.req('jobs/notifications',status=401)
        with patch.object(server,'SMTP_HOST','smtp.example.invalid'),patch.object(server,'SMTP_FROM','sender@example.test'),patch.object(server,'send_mail') as mail:
            owner.req('verify-email/request','POST',{})
            mail.assert_called_once()
            code=mail.call_args.args[2].split('Your one-time code is ')[1][:6]
            owner.req('verify-email/confirm','POST',{'code':code})
            self.assertEqual(owner.req('me')['verified'],1)
            # The exact release boundary is enforced by the shared gateway.
            self.t+=dt.timedelta(seconds=60)
            self.assertEqual(owner.req(path)['body'],'Study every day.')
            other.req(path,status=404)
            owner.req(path+'/summary','POST',{})
            self.assertEqual(server.deliver_due()['queued'],1)
            # Two workers will not send the same already-sent item twice.
            self.assertEqual(server.deliver_due(True)['sent'],1)
            self.assertEqual(server.deliver_due(True)['sent'],0)
            self.assertEqual(mail.call_count,2)
            self.assertNotIn('Study every day',str(mail.call_args))
            self.assertEqual(owner.req('notifications')['items'][0]['status'],'sent')
    def test_relock_photo_across_sessions_and_reminder_reset(self):
        owner,phone,other=[Client(self.base) for _ in range(3)]
        account={'name':'Demo','email':'relock@example.test','password':'test-password'}
        owner.req('register','POST',account);phone.req('login','POST',account)
        other.req('register','POST',{'name':'Other','email':'outsider@example.test','password':'test-password'})
        photo=base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+aB1sAAAAASUVORK5CYII=')
        cap=owner.req('capsules','POST',{'title':'Relock photo','kind':'photo','body':'Same memory','photo':base64.b64encode(photo).decode(),'unlock_at':server.iso(self.t+dt.timedelta(seconds=60)),'notify':True},status=201)['id']
        path='capsules/'+cap
        target={'unlock_at':server.iso(self.t+dt.timedelta(minutes=4))}
        owner.req(path+'/relock','POST',target,status=423)
        other.req(path+'/relock','POST',target,status=404)
        self.t+=dt.timedelta(minutes=1)
        self.assertEqual(owner.req(path+'/photo',raw=True),photo)
        self.assertEqual(len(owner.req('notifications')['items']),1)
        owner.req(path+'/relock','POST',{'unlock_at':server.iso(self.t-dt.timedelta(seconds=1))},status=400)
        owner.req(path+'/relock','POST',target)
        self.assertEqual(owner.req('notifications')['items'],[])
        for c in (owner,phone):
            self.assertTrue(c.req('capsules')['capsules'][0]['locked'])
            c.req(path,status=423);c.req(path+'/photo',status=423);c.req(path+'/summary','POST',{},status=423)
        other.req(path+'/relock','POST',target,status=404)
        self.t+=dt.timedelta(minutes=3)
        self.assertEqual(phone.req(path+'/photo',raw=True),photo)
        self.assertEqual(phone.req(path)['body'],'Same memory')
        self.assertEqual(len(phone.req('notifications')['items']),1)
        self.assertEqual(phone.req('capsules')['capsules'][0]['id'],cap)
    def test_worker_runs_without_page_and_uncertain_delivery(self):
        c=Client(self.base)
        c.req('register','POST',{'name':'Demo','email':'demo@example.test','password':'testpassword'})
        c.req('capsules','POST',{'title':'Remind','kind':'message','body':'Private','unlock_at':server.iso(self.t+dt.timedelta(minutes=1)),'notify':True},status=201)
        self.t+=dt.timedelta(minutes=1)
        stop=threading.Event()
        with patch.object(server,'deliver_due',wraps=server.deliver_due) as delivery:
            worker=threading.Thread(target=server.notification_loop,args=(stop,0.01),daemon=True);worker.start()
            threading.Event().wait(.1);stop.set();worker.join(1)
            self.assertTrue(delivery.called)
        with server.db() as conn:
            self.assertEqual(server.one(conn,'SELECT COUNT(*) AS n FROM outbox')['n'],1)
            conn.execute('UPDATE users SET verified=1')
        with patch.object(server,'SMTP_HOST','smtp.example.invalid'),patch.object(server,'SMTP_FROM','sender@example.test'),patch.object(server,'send_mail',side_effect=server.DeliveryUncertain()):
            self.assertEqual(server.deliver_due(True)['sent'],0)
            self.assertEqual(server.deliver_due(True)['sent'],0)
        self.assertEqual(c.req('notifications')['items'][0]['status'],'sending')
if __name__=='__main__':unittest.main()
