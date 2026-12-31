"""Optional local launcher: enter provider credentials privately, never saved to disk."""
import os, getpass
def ask(text):return input(text).strip()
def yes(text):return ask(text+' [y/N] ').lower() in ('y','yes')
# Always use separate local data when launched interactively.
os.environ.pop('CAPSULE_DATABASE_URL',None)
os.environ.pop('VERCEL',None)
os.environ['CAPSULE_HOST']='127.0.0.1'
os.environ['PORT']='8001'
os.environ.pop('CAPSULE_HTTPS',None)
for k in ('CAPSULE_SMTP_HOST','CAPSULE_SMTP_FROM','CAPSULE_SMTP_USER','CAPSULE_SMTP_PASSWORD','CAPSULE_EMAIL_AUTOSEND','CAPSULE_OPENAI_API_KEY'):
    os.environ.pop(k,None)
print('SnapTask provider setup. Credentials are used only during this session. Never share keys in chat.')
if yes('Enable real email notifications?'):
    os.environ['CAPSULE_SMTP_HOST']=ask('SMTP hostname: ')
    os.environ['CAPSULE_SMTP_PORT']=ask('STARTTLS port [587]: ') or '587'
    os.environ['CAPSULE_SMTP_FROM']=ask('Authorized sender email: ')
    os.environ['CAPSULE_SMTP_USER']=ask('SMTP username (often the sender email): ')
    os.environ['CAPSULE_SMTP_PASSWORD']=getpass.getpass('SMTP app password (hidden while typing): ')
    os.environ['CAPSULE_EMAIL_AUTOSEND']='1'
if yes('Enable external AI text summary (provider charges may apply)?'):
    os.environ['CAPSULE_OPENAI_API_KEY']=getpass.getpass('API key (hidden while typing): ')
import server
import threading, webbrowser
threading.Timer(2,lambda:webbrowser.open('http://127.0.0.1:8001')).start()
server.run()
