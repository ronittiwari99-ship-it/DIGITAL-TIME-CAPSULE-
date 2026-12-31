"""Run the notification worker. By default never sends email."""
import argparse,json,server,time
p=argparse.ArgumentParser(description='SnapTask notification queue');p.add_argument('--send',action='store_true',help='Deliver pending reminders to verified users using configured SMTP');p.add_argument('--watch',action='store_true',help='Repeat every 60 seconds while this process is running');a=p.parse_args();server.init()
while True:
    print(json.dumps(server.deliver_due(a.send)),flush=True)
    if not a.watch:break
    time.sleep(60)
