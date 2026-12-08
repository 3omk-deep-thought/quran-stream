import os, sys, time, threading, subprocess, urllib.request, urllib.error
from http.server import BaseHTTPRequestHandler, HTTPServer

KEY = os.environ.get("STREAM_KEY", "")
RTMP = os.environ.get("RTMP_URL", "rtmp://a.rtmp.youtube.com/live2")
BASE = os.environ.get("AUDIO_BASE", "https://server10.mp3quran.net/minsh")
OUT = os.environ.get("TEST_OUT", "")  # for local tests: write to a file instead
PORT = int(os.environ.get("PORT", "10000"))
SELF = os.environ.get("RENDER_EXTERNAL_URL", "")
START = time.time()
state = {"sura": 0, "restarts": 0, "cycles": 0, "status": "starting"}

def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)

def fetch(url, start, retries=8):
    for i in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0", "Range": f"bytes={start}-"})
            return urllib.request.urlopen(req, timeout=30)
        except Exception as e:
            log("fetch error", url, e)
            time.sleep(min(30, 2 ** i))
    return None

def feeder(stdin, stop):
    # endless loop over the full Quran, gapless, resumes broken downloads
    while not stop.is_set():
        for n in range(1, 115):
            state["sura"] = n
            url = f"{BASE}/{n:03d}.mp3"
            sent = 0
            while not stop.is_set():
                r = fetch(url, sent)
                if r is None:
                    break
                total = None
                try:
                    while True:
                        b = r.read(65536)
                        if not b:
                            break
                        stdin.write(b)
                        sent += len(b)
                    stdin.flush()
                    break  # sura done
                except (BrokenPipeError, OSError):
                    return
                except Exception as e:
                    log("read error", e, "resuming at", sent)
                    continue
        state["cycles"] += 1
        log("khatma complete, restarting from sura 1")

def run_ffmpeg():
    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "warning",
           "-re", "-loop", "1", "-framerate", "2", "-i", "/app/bg.jpg",
           "-re", "-f", "mp3", "-i", "pipe:0",
           "-c:v", "libx264", "-preset", "ultrafast", "-tune", "stillimage", "-pix_fmt", "yuv420p",
           "-r", "2", "-g", "4", "-keyint_min", "4", "-sc_threshold", "0", "-b:v", "60k", "-maxrate", "80k", "-bufsize", "160k",
           "-c:a", "aac", "-b:a", "96k", "-ar", "44100", "-ac", "2", "-map", "0:v", "-map", "1:a"]
    if OUT:
        cmd += ["-t", os.environ.get("TEST_SECS", "20"), "-f", "flv", OUT]
    else:
        cmd += ["-f", "flv", f"{RTMP}/{KEY}"]
    return subprocess.Popen(cmd, stdin=subprocess.PIPE)

def supervisor():
    while True:
        if not KEY and not OUT:
            state["status"] = "no stream key set"
            time.sleep(30)
            continue
        stop = threading.Event()
        p = run_ffmpeg()
        t = threading.Thread(target=feeder, args=(p.stdin, stop), daemon=True)
        t.start()
        state["status"] = "streaming"
        log("ffmpeg started pid", p.pid)
        rc = p.wait()
        stop.set()
        state["status"] = f"restarting (ffmpeg exit {rc})"
        state["restarts"] += 1
        log("ffmpeg exited", rc, "restarting in 5s")
        if OUT:
            return
        time.sleep(5)

def selfping():
    while True:
        time.sleep(240)
        if SELF:
            try:
                urllib.request.urlopen(SELF + "/health", timeout=20).read()
            except Exception as e:
                log("selfping error", e)

class H(BaseHTTPRequestHandler):
    def do_GET(self):
        body = f"ok {state} uptime={int(time.time()-START)}s\n".encode()
        self.send_response(200); self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)
    def do_HEAD(self):
        self.send_response(200); self.end_headers()
    def log_message(self, *a): pass

if __name__ == "__main__":
    threading.Thread(target=supervisor, daemon=True).start()
    threading.Thread(target=selfping, daemon=True).start()
    if OUT:
        time.sleep(float(os.environ.get("TEST_SECS", "20")) + 8); sys.exit(0)
    HTTPServer(("0.0.0.0", PORT), H).serve_forever()
