import logging
import threading
import time
from sqlalchemy import delete
from .db import Session, State, Login, now
from .posts import work_post
from .instagram import renew
from .automation import work_rule,work_event

def clean():
    with Session() as db:
        for cls in (State,Login):
            db.execute(delete(cls).where(cls.expires<=now()))
        db.commit()

def loop(fn,delay):
    while True:
        try:
            active = fn()
        except Exception as exc:
            logging.error("Worker %s: %s", fn.__name__,type(exc).__name__)
            active = False
        time.sleep(0.1 if active else delay)

def start():
    for fn,delay in ((lambda: work_post("linkedin"),2),(lambda: work_post("instagram"),2),
                     (renew,6*3600),(work_rule,10),(work_event,4),(clean,300)):
        threading.Thread(target=loop,args=(fn,delay),daemon=True).start()

if __name__=="__main__":
    start()
    while True:
        time.sleep(60)
