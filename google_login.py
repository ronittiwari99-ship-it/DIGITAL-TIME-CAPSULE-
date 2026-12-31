"""Hosted Google OpenID Connect, with explicit account linking."""
import base64, hashlib, hmac, os, re, secrets, urllib.parse, datetime as dt
from http.cookies import SimpleCookie
import server

CALLBACK_PATH='/api/auth/google/callback'
START_PATH='/api/auth/google/start'
CANONICAL='https://snaptask-ai-capsule.vercel.app'+CALLBACK_PATH

def config():
    cid=os.environ.get('GOOGLE_CLIENT_ID','').strip()
    secret=os.environ.get('GOOGLE_CLIENT_SECRET','').strip()
    callback=os.environ.get('GOOGLE_REDIRECT_URI',CANONICAL).strip()
    if not cid or not secret or callback!=CANONICAL:
        return None
    return cid,secret,callback

def cookie(env,key):
    try:
        val=SimpleCookie(env.get('HTTP_COOKIE','')).get(key)
        return val.value if val else ''
    except Exception:return ''

def cookie_header(key,value,path,age,samesite):
    return f'{key}={value}; Path={path}; Max-Age={age}; HttpOnly; SameSite={samesite}'+('; Secure' if server.SECURE else '')

def redirect(start,location,cookies=()):
    start('303 See Other',[('Location',location),('Cache-Control','no-store'),('Referrer-Policy','no-referrer'),('Content-Length','0'),*[('Set-Cookie',x) for x in cookies]])
    return [b'']

def result(start,outcome,session_token=None):
    cookies=[cookie_header('snaptask_oauth','',CALLBACK_PATH,0,'Lax')]
    if session_token:
        cookies.append(cookie_header('snaptask_session',session_token,'/',server.SESSION_HOURS*3600,'Strict'))
    return redirect(start,'/?google='+outcome,cookies)

def exchange(code,cfg,verifier,nonce):
    import requests
    from google.oauth2 import id_token
    from google.auth.transport.requests import Request
    cid,secret,callback=cfg
    res=requests.post('https://oauth2.googleapis.com/token',data={'code':code,'client_id':cid,'client_secret':secret,'redirect_uri':callback,'grant_type':'authorization_code','code_verifier':verifier},timeout=12)
    res.raise_for_status()
    claims=id_token.verify_oauth2_token(res.json()['id_token'],Request(),cid)
    if not hmac.compare_digest(str(claims.get('nonce','')),nonce):raise ValueError('Nonce mismatch')
    return claims

def handle(env,start,ready):
    cfg=config()
    if not cfg:return result(start,'unavailable')
    if env.get('REQUEST_METHOD')!='GET':return result(start,'invalid')
    query=urllib.parse.parse_qs(env.get('QUERY_STRING',''))
    val=lambda k:query.get(k,[''])[0]
    if env.get('HTTP_HOST')!='snaptask-ai-capsule.vercel.app':
        return result(start,'canonical')
    try:
        ready()
        if env.get('PATH_INFO')==START_PATH:
            state,nonce,verifier=(secrets.token_urlsafe(32) for _ in range(3))
            link_user=link_session=None
            with server.db() as c:
                server.throttle('google:'+env.get('REMOTE_ADDR','unknown'),c)
                if val('link')=='1':
                    raw=cookie(env,'snaptask_session')
                    if not raw:return result(start,'signin_required')
                    link_session=server.digest(raw)
                    u=server.one(c,'SELECT user_id FROM sessions WHERE token_hash=? AND expires>?',(link_session,server.iso(server.now())))
                    if not u:return result(start,'signin_required')
                    link_user=u['user_id']
                c.execute('DELETE FROM google_oauth_states WHERE expires<=?',(server.iso(server.now()),))
                c.execute('INSERT INTO google_oauth_states VALUES(?,?,?,?,?,?)',(server.digest(state),nonce,verifier,server.iso(server.now()+dt.timedelta(minutes=10)),link_user,link_session))
            challenge=base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip('=')
            url='https://accounts.google.com/o/oauth2/v2/auth?'+urllib.parse.urlencode({'client_id':cfg[0],'redirect_uri':cfg[2],'response_type':'code','scope':'openid email profile','state':state,'nonce':nonce,'code_challenge':challenge,'code_challenge_method':'S256','prompt':'select_account'})
            return redirect(start,url,[cookie_header('snaptask_oauth',state,CALLBACK_PATH,600,'Lax')])
        state=val('state'); browser=cookie(env,'snaptask_oauth')
        if not state or not browser or len(state)>128 or not hmac.compare_digest(state,browser):return result(start,'invalid')
        with server.db() as c:
            saved=server.one(c,'SELECT * FROM google_oauth_states WHERE state_hash=? AND expires>?',(server.digest(state),server.iso(server.now())))
            consumed=c.execute('DELETE FROM google_oauth_states WHERE state_hash=?',(server.digest(state),)).rowcount
            if not saved or consumed!=1:return result(start,'invalid')
        if val('error') or not val('code'):return result(start,'cancelled')
        claims=exchange(val('code'),cfg,saved['verifier'],saved['nonce'])
        sub=str(claims.get('sub',''));email=str(claims.get('email','')).strip().lower()
        if not sub or len(sub)>255 or len(email)>200 or not re.fullmatch(r'[^@\s]+@[^@\s]+\.[^@\s]+',email) or claims.get('email_verified') is not True:return result(start,'invalid')
        with server.db() as c:
            if server.PG_URL:c.execute('SELECT pg_advisory_xact_lock(469853320)')
            else:c.execute('BEGIN IMMEDIATE')
            linked=server.one(c,'SELECT user_id FROM google_identities WHERE sub=?',(sub,))
            if saved['link_user']:
                existing=server.one(c,'SELECT u.id,u.email FROM users u JOIN sessions s ON s.user_id=u.id WHERE u.id=? AND s.token_hash=? AND s.expires>?',(saved['link_user'],saved['link_session'],server.iso(server.now())))
                if not existing:return result(start,'signin_required')
                if existing['email']!=email:return result(start,'email_mismatch')
                other=server.one(c,'SELECT sub FROM google_identities WHERE user_id=?',(existing['id'],))
                if (linked and linked['user_id']!=existing['id']) or (other and other['sub']!=sub):return result(start,'already_linked')
                person=existing['id']
                if not linked:c.execute('INSERT INTO google_identities VALUES(?,?)',(sub,person))
                c.execute('UPDATE users SET verified=1 WHERE id=?',(person,))
            elif linked:
                person=linked['user_id']
            else:
                if server.one(c,'SELECT id FROM users WHERE email=?',(email,)):return result(start,'existing')
                person=server.uid();name=str(claims.get('name') or email.split('@')[0]).strip()[:60] or 'Google user'
                c.execute('INSERT INTO users VALUES(?,?,?,?,1)',(person,name,email,server.password_hash(secrets.token_urlsafe(48))))
                c.execute('INSERT INTO google_identities VALUES(?,?)',(sub,person))
            tok=server.session(c,person)
        return result(start,'linked' if saved['link_user'] else 'success',tok)
    except server.Problem:return result(start,'failed')
    except Exception as exc:
        print('Google sign-in failed:',type(exc).__name__)
        return result(start,'failed')
