"""WSGI entry point for a hosted HTTPS instance; local demo remains server.py."""
from io import BytesIO
from http import HTTPStatus
from pathlib import Path
import hmac, json, os, threading
import server
import google_login

init_lock=threading.Lock()
initialized=False
def ensure_initialized():
    global initialized
    if not initialized:
        with init_lock:
            if not initialized:
                server.init()
                initialized=True

class APIRequest(server.Handler):
    # Reuse API authorization and routes without a listening HTTP socket.
    def __init__(self,environ):
        self.path=environ.get('PATH_INFO','/')
        self.headers={k[5:].replace('_','-').title():v for k,v in environ.items() if k.startswith('HTTP_')}
        self.headers['Content-Type']=environ.get('CONTENT_TYPE','')
        self.headers['Content-Length']=environ.get('CONTENT_LENGTH','0') or '0'
        self.rfile=environ['wsgi.input']
        self.wfile=BytesIO()
        self.status=500
        self.response_headers=[]
        self.client_address=(environ.get('REMOTE_ADDR','unknown'),0)
    def send_response(self,code,message=None):self.status=code
    def send_header(self,key,value):self.response_headers.append((key,value))
    def end_headers(self):self.security_headers()

def reply(start,status,body,mime='application/json; charset=utf-8',headers=()):
    start(f'{status} {HTTPStatus(status).phrase}',[('Content-Type',mime),('Content-Length',str(len(body))),('Cache-Control','no-store'),('X-Content-Type-Options','nosniff'),*headers])
    return [body]

def application(environ,start_response):
    path=environ.get('PATH_INFO','/')
    method=environ.get('REQUEST_METHOD','GET')
    if path=='/api/auth/google/config' and method=='GET':
        return reply(start_response,200,json.dumps({'enabled':bool(google_login.config())}).encode())
    if path in (google_login.START_PATH,google_login.CALLBACK_PATH):
        return google_login.handle(environ,start_response,ensure_initialized)
    if path=='/api/jobs/notifications':
        # A user-controlled scheduler may call this. Never expose a public send trigger.
        secret=os.environ.get('CRON_SECRET','')
        auth=environ.get('HTTP_AUTHORIZATION','')
        if method not in ('GET','POST') or not secret or not hmac.compare_digest(auth,'Bearer '+secret):
            return reply(start_response,401,b'{"error":"Not authorized"}')
        if not (server.EMAIL_AUTOSEND and server.smtp_ready()):
            return reply(start_response,503,b'{"error":"Email worker is disabled"}')
        try:
            ensure_initialized()
            result=server.deliver_due(True)
            return reply(start_response,200,json.dumps(result).encode())
        except Exception:
            return reply(start_response,503,b'{"error":"Notification service unavailable"}')
    if path.startswith('/api/'):
        if method not in ('GET','POST','DELETE'):
            return reply(start_response,405,b'{"error":"Method not allowed"}')
        try:ensure_initialized()
        except Exception:return reply(start_response,503,b'{"error":"Database unavailable; check separate Capsule database settings"}')
        req=APIRequest(environ)
        req.api(method)
        start_response(f'{req.status} {HTTPStatus(req.status).phrase}',req.response_headers)
        return [req.wfile.getvalue()]
    static={'/':'index.html','/index.html':'index.html','/app.js':'app.js','/style.css':'style.css','/favicon.svg':'favicon.svg'}
    if path not in static or method not in ('GET','HEAD'):
        return reply(start_response,404,b'{"error":"Not found"}')
    p=server.ROOT/'static'/static[path]
    mime={'html':'text/html; charset=utf-8','js':'text/javascript; charset=utf-8','css':'text/css; charset=utf-8','svg':'image/svg+xml'}[p.suffix[1:]]
    req=APIRequest(environ);req.security_headers()
    body=p.read_bytes()
    start_response('200 OK',[('Content-Type',mime),('Content-Length',str(len(body))),('Cache-Control','no-cache'),*req.response_headers])
    return [body if method=='GET' else b'']
