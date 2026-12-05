import socket
import threading
import time
import urllib.request
import webbrowser

import uvicorn
from market import FILE, app, db


def open_ready(url):
    for _ in range(50):
        try:
            with urllib.request.urlopen(url+'api/health',timeout=1):
                webbrowser.open(url)
                return
        except OSError:
            time.sleep(.12)


def main():
    # Confirm the copied database is writable before opening the classroom page.
    with db(True) as connection:
        connection.execute('SELECT id FROM Users LIMIT 1')
    with socket.socket() as listener:
        try:
            listener.bind(('127.0.0.1',18128))
        except OSError:
            listener.bind(('127.0.0.1',0))
        url=f'http://127.0.0.1:{listener.getsockname()[1]}/'
        print(f'校园集市 SQLite 版\n网页　{url}\n查询　{url}sql\n数据　{FILE}\n保留此窗口，结束时按 Ctrl+C。',flush=True)
        threading.Thread(target=open_ready,args=(url,),daemon=True).start()
        uvicorn.Server(uvicorn.Config(app,access_log=False)).run(sockets=[listener])


if __name__=='__main__':
    try: main()
    except KeyboardInterrupt: pass
    except Exception as err:
        print('启动失败，请确认文件夹已全部解压、data 目录及数据库可写。',err)
        raise SystemExit(1)
