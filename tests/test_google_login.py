import io,json,os,pathlib,sys,tempfile,unittest,urllib.parse,datetime as dt
from unittest.mock import patch
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]))
import gateway,server,google_login

class GoogleTest(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.original=server.DB; server.DB=pathlib.Path(self.tmp.name)/'test.sqlite'
        gateway.initialized=False;server.auth_attempts.clear()
        self.env=patch.dict(os.environ,{'GOOGLE_CLIENT_ID':'mock-client','GOOGLE_CLIENT_SECRET':'mock-secret'});self.env.start()
    def tearDown(self):
        self.env.stop();server.DB=self.original;gateway.initialized=False;self.tmp.cleanup()
    def req(self,path,method='GET',body=None,cookie=''):
        url=urllib.parse.urlsplit(path);data=json.dumps(body).encode() if body is not None else b''
        env={'PATH_INFO':url.path,'QUERY_STRING':url.query,'REQUEST_METHOD':method,'HTTP_HOST':'snaptask-ai-capsule.vercel.app','HTTP_COOKIE':cookie,'CONTENT_LENGTH':str(len(data)),'CONTENT_TYPE':'application/json','wsgi.input':io.BytesIO(data),'REMOTE_ADDR':'mock-test'}
        out=[]
        result=b''.join(gateway.application(env,lambda status,headers:out.extend([status,headers])))
        return int(out[0].split()[0]),out[1],json.loads(result) if result else None
    def start(self,link=False,cookie=''):
        code,header,_=self.req('/api/auth/google/start'+('?link=1' if link else ''),cookie=cookie)
        self.assertEqual(code,303)
        self.assertTrue(dict(header)['Location'].startswith('https://accounts.google.com/'))
        q=urllib.parse.parse_qs(urllib.parse.urlsplit(dict(header)['Location']).query)
        self.assertEqual(q['scope'],['openid email profile'])
        self.assertEqual(q['code_challenge_method'],['S256'])
        c=next(v.split(';')[0] for k,v in header if k=='Set-Cookie')
        return '/api/auth/google/callback?code=mock&state='+q['state'][0],c
    def finish(self,p,c,sub='verified-sub',email='owner@example.test',verified=True):
        with patch.object(google_login,'exchange',return_value={'sub':sub,'email':email,'email_verified':verified,'name':'Demo'}):
            code,headers,_=self.req(p,cookie=c)
        self.assertEqual(code,303)
        session=next((v.split(';')[0] for k,v in headers if k=='Set-Cookie' and v.startswith('snaptask_session=')),'')
        return dict(headers)['Location'],session
    def test_existing_password_needs_explicit_link_and_preserves_vault(self):
        _,headers,_=self.req('/api/register','POST',{'name':'Owner','email':'owner@example.test','password':'test-password'})
        s=next(v.split(';')[0] for k,v in headers if k=='Set-Cookie')
        _,_,m=self.req('/api/me',cookie=s)
        self.assertFalse(m['google_linked'])
        _,_,cap=self.req('/api/capsules','POST',{'title':'Safe','kind':'message','body':'private','unlock_at':server.iso(server.now()+dt.timedelta(days=1))},s)
        self.assertEqual(self.finish(*self.start())[0],'/?google=existing')
        self.assertEqual(self.finish(*self.start(True,s),email='wrong@example.test')[0],'/?google=email_mismatch')
        p,c=self.start(True,s);result,new=self.finish(p,c)
        self.assertEqual(result,'/?google=linked')
        self.assertEqual(self.finish(p,c)[0],'/?google=invalid')
        result,fresh=self.finish(*self.start())
        self.assertEqual(result,'/?google=success')
        _,_,me=self.req('/api/me',cookie=fresh)
        self.assertEqual(me['id'],m['id']);self.assertTrue(me['google_linked'])
        self.assertEqual(self.req('/api/capsules/'+cap['id'],cookie=fresh)[0],423)
        self.assertEqual(self.req('/api/capsules',cookie=fresh)[2]['capsules'][0]['id'],cap['id'])
    def test_state_cookie_and_unverified_identity(self):
        p,c=self.start();self.assertEqual(self.finish(p,'')[0],'/?google=invalid')
        self.assertEqual(self.finish(p,c,email='new@example.test',verified=False)[0],'/?google=invalid')
        result,s=self.finish(*self.start(),email='new@example.test')
        self.assertEqual(result,'/?google=success')
        self.assertEqual(self.req('/api/me',cookie=s)[2]['verified'],1)
if __name__=='__main__':unittest.main()
