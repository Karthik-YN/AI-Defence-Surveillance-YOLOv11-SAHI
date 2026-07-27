"""
dashboard/server.py — Flask web dashboard for real-time monitoring.

Routes:
  GET /              → Dashboard HTML page
  GET /api/stats     → JSON system stats
  GET /img/<name>    → Serve detection images

The `stats` singleton is imported and mutated by the video pipeline.
"""
import threading
import logging
from pathlib import Path
from flask import Flask, jsonify, send_from_directory

from config import BASE_DIR

_IMAGES_DIR = BASE_DIR / "outputs" / "images"

# Silence Flask's default access log
log = logging.getLogger("werkzeug")
log.setLevel(logging.ERROR)

app = Flask(__name__)


# ---------------------------------------------------------------------------
# Shared stats singleton — thread-safe
# ---------------------------------------------------------------------------

class _Stats:
    def __init__(self):
        self._lock = threading.Lock()
        self.frames_processed = 0
        self.total_detections = 0
        self.total_alerts = 0
        self.current_fps = 0.0
        self.recent_alerts: list = []
        self.detection_images: list = []
        self.is_running = False
        self.source = ""
        self.model_name = ""
        self.gpu_available = False
        self.class_counts: dict = {}

    def update(self, **kw):
        with self._lock:
            for k, v in kw.items():
                setattr(self, k, v)

    def increment(self, field: str, amount: int = 1):
        with self._lock:
            setattr(self, field, getattr(self, field) + amount)

    def increment_class(self, label: str):
        with self._lock:
            self.class_counts[label] = self.class_counts.get(label, 0) + 1

    def add_alert(self, record: dict):
        with self._lock:
            self.recent_alerts.insert(0, record)
            if len(self.recent_alerts) > 100:
                self.recent_alerts.pop()

    def add_image(self, filename: str):
        with self._lock:
            self.detection_images.insert(0, filename)
            if len(self.detection_images) > 24:
                self.detection_images.pop()

    def to_dict(self) -> dict:
        with self._lock:
            return {
                "frames_processed": self.frames_processed,
                "total_detections": self.total_detections,
                "total_alerts": self.total_alerts,
                "current_fps": self.current_fps,
                "recent_alerts": list(self.recent_alerts[:20]),
                "detection_images": list(self.detection_images[:12]),
                "is_running": self.is_running,
                "source": self.source,
                "model_name": self.model_name,
                "gpu_available": self.gpu_available,
                "class_counts": dict(self.class_counts),
            }


stats = _Stats()


# ---------------------------------------------------------------------------
# Flask routes
# ---------------------------------------------------------------------------

@app.route("/")
def index():
    return _DASHBOARD_HTML


@app.route("/api/stats")
def api_stats():
    return jsonify(stats.to_dict())


@app.route("/img/<path:filename>")
def serve_image(filename):
    return send_from_directory(str(_IMAGES_DIR), filename)


# ---------------------------------------------------------------------------
# Dashboard HTML (self-contained, no external CDN dependencies)
# ---------------------------------------------------------------------------

_DASHBOARD_HTML = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8"/>
<meta name="viewport" content="width=device-width,initial-scale=1"/>
<title>DRDO Surveillance Dashboard</title>
<style>
  :root{--bg:#080c14;--card:#0d1421;--border:#1e3a5f;--accent:#00d4ff;
        --red:#ff3333;--orange:#ff8800;--yellow:#ffcc00;--green:#00ff88;
        --text:#cde4f0;--sub:#607d9a}
  *{box-sizing:border-box;margin:0;padding:0}
  body{background:var(--bg);color:var(--text);font-family:'Courier New',monospace;min-height:100vh}
  header{background:var(--card);border-bottom:2px solid var(--accent);padding:14px 24px;
         display:flex;align-items:center;gap:16px}
  header h1{font-size:1.25rem;letter-spacing:.12em;color:var(--accent)}
  header .badge{background:#ff3333;color:#fff;border-radius:4px;padding:2px 8px;
                font-size:.7rem;letter-spacing:.1em;animation:blink 1.4s infinite}
  @keyframes blink{0%,100%{opacity:1}50%{opacity:.3}}
  .status-dot{width:10px;height:10px;border-radius:50%;background:#555;display:inline-block}
  .status-dot.running{background:var(--green);box-shadow:0 0 6px var(--green)}
  main{padding:20px 24px;max-width:1400px;margin:0 auto}
  .grid4{display:grid;grid-template-columns:repeat(4,1fr);gap:14px;margin-bottom:20px}
  .card{background:var(--card);border:1px solid var(--border);border-radius:8px;padding:16px}
  .card h3{font-size:.7rem;letter-spacing:.15em;color:var(--sub);text-transform:uppercase;margin-bottom:6px}
  .card .val{font-size:2rem;font-weight:700;color:var(--accent)}
  .card .unit{font-size:.75rem;color:var(--sub);margin-top:2px}
  .row2{display:grid;grid-template-columns:1fr 1fr;gap:14px;margin-bottom:20px}
  .panel{background:var(--card);border:1px solid var(--border);border-radius:8px;padding:16px}
  .panel h2{font-size:.8rem;letter-spacing:.12em;color:var(--accent);
             text-transform:uppercase;margin-bottom:12px;border-bottom:1px solid var(--border);padding-bottom:6px}
  table{width:100%;border-collapse:collapse;font-size:.78rem}
  th{text-align:left;color:var(--sub);font-weight:normal;padding:4px 8px;
     border-bottom:1px solid var(--border)}
  td{padding:5px 8px;border-bottom:1px solid #111d2e;vertical-align:middle}
  tr:hover td{background:#0f1c2e}
  .level-CRITICAL{color:var(--red);font-weight:700}
  .level-HIGH{color:var(--orange)}
  .level-MEDIUM{color:var(--yellow)}
  .level-LOW{color:var(--green)}
  .img-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(120px,1fr));gap:8px}
  .img-grid img{width:100%;height:80px;object-fit:cover;border-radius:4px;
                border:1px solid var(--border);cursor:pointer;transition:.15s}
  .img-grid img:hover{border-color:var(--accent);transform:scale(1.04)}
  .sysinfo{font-size:.75rem;color:var(--sub);line-height:1.7}
  .sysinfo span{color:var(--text)}
  .bar-row{display:flex;align-items:center;gap:8px;margin-bottom:5px}
  .bar-label{width:90px;font-size:.72rem;color:var(--sub);flex-shrink:0;
             white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
  .bar-track{flex:1;background:#131e2e;border-radius:4px;height:12px;overflow:hidden}
  .bar-fill{height:100%;background:var(--accent);border-radius:4px;transition:.4s}
  .bar-count{width:36px;font-size:.7rem;color:var(--sub);text-align:right}
  footer{text-align:center;padding:14px;font-size:.65rem;color:var(--sub)}
  a{color:var(--accent)}
  @media(max-width:900px){.grid4{grid-template-columns:1fr 1fr}.row2{grid-template-columns:1fr}}
  @media(max-width:500px){.grid4{grid-template-columns:1fr}}
</style>
</head>
<body>
<header>
  <span class="status-dot" id="dot"></span>
  <h1>&#128064; DRDO SURVEILLANCE DASHBOARD</h1>
  <span class="badge">LIVE</span>
  <span style="margin-left:auto;font-size:.72rem;color:var(--sub)" id="last-update"></span>
</header>

<main>
  <!-- Stats cards -->
  <div class="grid4">
    <div class="card">
      <h3>Frames Processed</h3>
      <div class="val" id="frames">0</div>
      <div class="unit">total frames</div>
    </div>
    <div class="card">
      <h3>Detections</h3>
      <div class="val" id="detects">0</div>
      <div class="unit">objects found</div>
    </div>
    <div class="card">
      <h3>Alerts Fired</h3>
      <div class="val" id="alerts" style="color:var(--red)">0</div>
      <div class="unit">threat alerts</div>
    </div>
    <div class="card">
      <h3>Processing FPS</h3>
      <div class="val" id="fps" style="color:var(--green)">0.0</div>
      <div class="unit">frames / sec</div>
    </div>
  </div>

  <div class="row2">
    <!-- System info -->
    <div class="panel">
      <h2>&#9881; System Info</h2>
      <div class="sysinfo">
        <div>Status  &nbsp;&nbsp;: <span id="st-status">–</span></div>
        <div>Source  &nbsp;&nbsp;: <span id="st-source" style="font-size:.68rem">–</span></div>
        <div>Model   &nbsp;&nbsp;: <span id="st-model">–</span></div>
        <div>GPU     &nbsp;&nbsp;: <span id="st-gpu">–</span></div>
      </div>
      <br/>
      <h2 style="margin-top:4px">&#128200; Detection Classes</h2>
      <div id="class-bars"></div>
    </div>

    <!-- Recent detection images -->
    <div class="panel">
      <h2>&#128247; Recent Detections</h2>
      <div class="img-grid" id="img-grid">
        <div style="color:var(--sub);font-size:.78rem">No detections yet.</div>
      </div>
    </div>
  </div>

  <!-- Alert log -->
  <div class="panel">
    <h2>&#9888;&#65039; Alert Log</h2>
    <div style="overflow-x:auto">
      <table>
        <thead>
          <tr>
            <th>Time</th>
            <th>Threat Object</th>
            <th>Level</th>
            <th>Confidence</th>
            <th>Location</th>
            <th>Telegram</th>
          </tr>
        </thead>
        <tbody id="alert-body">
          <tr><td colspan="6" style="color:var(--sub);text-align:center">No alerts yet.</td></tr>
        </tbody>
      </table>
    </div>
  </div>
</main>

<footer>DRDO Real-Time Surveillance System &mdash; YOLOv11 + SAHI &mdash;
  <a href="/api/stats" target="_blank">/api/stats</a>
</footer>

<script>
const $=id=>document.getElementById(id);

function levelClass(lv){return'level-'+(lv||'LOW')}

async function refresh(){
  try{
    const r=await fetch('/api/stats');
    const d=await r.json();

    $('frames').textContent=d.frames_processed.toLocaleString();
    $('detects').textContent=d.total_detections.toLocaleString();
    $('alerts').textContent=d.total_alerts;
    $('fps').textContent=d.current_fps.toFixed(1);

    const dot=$('dot');
    dot.className='status-dot'+(d.is_running?' running':'');
    $('st-status').textContent=d.is_running?'&#128994; RUNNING':'&#128308; STOPPED';
    $('st-status').innerHTML=$('st-status').textContent;
    $('st-source').textContent=d.source||'–';
    $('st-model').textContent=d.model_name||'–';
    $('st-gpu').textContent=d.gpu_available?'Available (CUDA)':'CPU only';

    // Class bars
    const cc=d.class_counts||{};
    const max=Math.max(1,...Object.values(cc));
    const bars=$('class-bars');
    if(Object.keys(cc).length===0){
      bars.innerHTML='<div style="color:var(--sub);font-size:.75rem">No detections yet.</div>';
    }else{
      const sorted=Object.entries(cc).sort((a,b)=>b[1]-a[1]).slice(0,10);
      bars.innerHTML=sorted.map(([k,v])=>`
        <div class="bar-row">
          <div class="bar-label" title="${k}">${k}</div>
          <div class="bar-track"><div class="bar-fill" style="width:${(v/max*100).toFixed(1)}%"></div></div>
          <div class="bar-count">${v}</div>
        </div>`).join('');
    }

    // Images
    const ig=$('img-grid');
    if(d.detection_images&&d.detection_images.length){
      ig.innerHTML=d.detection_images.map(f=>
        `<img src="/img/${f}" alt="${f}" title="${f}"
              onerror="this.style.display='none'">`
      ).join('');
    }

    // Alerts table
    const tbody=$('alert-body');
    if(d.recent_alerts&&d.recent_alerts.length){
      tbody.innerHTML=d.recent_alerts.map(a=>`
        <tr>
          <td>${a.time}</td>
          <td>${a.object}</td>
          <td class="${levelClass(a.level)}">${a.level}</td>
          <td>${a.confidence}</td>
          <td><a href="${a.maps_url}" target="_blank">${a.location}</a></td>
          <td>${a.telegram_sent?'&#10003; Sent':'&#8211; Local'}</td>
        </tr>`).join('');
    }

    $('last-update').textContent='Updated '+new Date().toLocaleTimeString();
  }catch(e){console.warn('Dashboard fetch failed:',e)}
}

refresh();
setInterval(refresh,3000);
</script>
</body>
</html>
"""


# ---------------------------------------------------------------------------
# Start function (called from main.py in a daemon thread)
# ---------------------------------------------------------------------------

def start_dashboard(host: str = "0.0.0.0", port: int = 5000):
    import torch
    stats.update(gpu_available=torch.cuda.is_available())
    app.run(host=host, port=port, debug=False, threaded=True, use_reloader=False)
