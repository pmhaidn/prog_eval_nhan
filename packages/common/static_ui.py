"""Small shared front-end snippets (login page, consent modal, escaping, event buffer).

Inject ``COMMON_JS`` in every HTML page (inside <script>) to get:
  esc(s)                  HTML-escape untrusted text before innerHTML
  api(url, opts)          fetch with cookies + JSON + 401 -> /login redirect
  EventBuffer.push(type, objectId, payload)   batched POST /api/study/events
  ensureConsent()         shows the consent modal when a decision is needed
"""

COMMON_JS = r"""
function esc(s){return String(s===undefined||s===null?'':s).replace(/[&<>"'`]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;','`':'&#96;'}[c]));}
async function api(url, opts){
  opts = opts || {}; opts.credentials = 'same-origin';
  opts.headers = Object.assign({'Content-Type':'application/json'}, opts.headers||{});
  if (opts.body && typeof opts.body !== 'string') opts.body = JSON.stringify(opts.body);
  const r = await fetch(url, opts);
  if (r.status === 401) { location.href = '/login?next=' + encodeURIComponent(location.pathname); throw new Error('401'); }
  return r;
}
const EventBuffer = {
  sid: (crypto.randomUUID ? crypto.randomUUID() : String(Date.now()) + Math.random()),
  q: [],
  push(type, objectId, payload){ this.q.push({event_type:type, object_id: objectId||null, client_ts: new Date().toISOString(), payload: payload||{}}); if (this.q.length >= 25) this.flush(); },
  async flush(){ if (!this.q.length) return; const batch = this.q.splice(0, 200);
    try { await fetch('/api/study/events', {method:'POST', credentials:'same-origin', headers:{'Content-Type':'application/json'}, body: JSON.stringify({session_id:this.sid, events:batch}), keepalive:true}); } catch(e) { this.q = batch.concat(this.q).slice(-500); } }
};
setInterval(()=>EventBuffer.flush(), 10000);
window.addEventListener('beforeunload', ()=>EventBuffer.flush());
document.addEventListener('visibilitychange', ()=>{ EventBuffer.push(document.hidden ? 'page_blur' : 'page_focus', location.pathname); });
async function ensureConsent(){
  try {
    const r = await api('/api/study/consent'); if (!r.ok) return; const c = await r.json();
    if (!c.needs_decision) return;
    const w = document.createElement('div');
    w.style.cssText = 'position:fixed;inset:0;background:rgba(15,23,42,.6);z-index:9999;display:flex;align-items:center;justify-content:center;padding:16px';
    w.innerHTML = '<div style="background:#fff;max-width:640px;width:100%;border-radius:12px;padding:24px;font-family:system-ui,sans-serif;max-height:90vh;overflow:auto">'
      + '<h2 style="margin:0 0 12px;font-size:20px">Đồng thuận tham gia nghiên cứu (' + esc(c.version) + ')</h2>'
      + '<pre style="white-space:pre-wrap;font-family:inherit;font-size:14px;line-height:1.5">' + esc(c.text) + '</pre>'
      + '<div style="display:flex;gap:8px;justify-content:flex-end;margin-top:16px">'
      + '<button id="cs-no" style="padding:8px 14px;border:1px solid #cbd5e1;border-radius:8px;background:#fff">Không đồng ý</button>'
      + '<button id="cs-yes" style="padding:8px 14px;border:0;border-radius:8px;background:#2563eb;color:#fff">Tôi đồng ý tham gia</button></div></div>';
    document.body.appendChild(w);
    const send = async g => { await api('/api/study/consent', {method:'POST', body:{granted:g}}); w.remove(); };
    w.querySelector('#cs-yes').onclick = () => send(true);
    w.querySelector('#cs-no').onclick = () => send(false);
  } catch(e) {}
}
async function logout(){ await fetch('/api/auth/logout', {method:'POST', credentials:'same-origin'}); location.href = '/login'; }
"""


def login_page(title: str, subtitle: str = "") -> str:
    from html import escape
    return f"""<!DOCTYPE html><html lang="vi"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Đăng nhập · {escape(title)}</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Be+Vietnam+Pro:wght@400;500;600;700;800&display=swap">
<style>
:root{{--primary:#1F2537;--primary-600:#181D2C;--copper:#B4703E;--copper-50:#FBF4EE;--ink:#171B26;--muted:#5D6575;--line:#E4E7EC;--bg:#F5F6F8;--card:#FFFFFF;}}
*{{box-sizing:border-box}}
body{{margin:0;min-height:100vh;display:flex;align-items:center;justify-content:center;padding:20px;background:var(--bg);font-family:'Be Vietnam Pro',system-ui,-apple-system,'Segoe UI',sans-serif;color:var(--ink);-webkit-font-smoothing:antialiased}}
.card{{background:var(--card);border:1px solid var(--line);border-radius:16px;box-shadow:0 4px 12px rgba(16,24,40,.06),0 16px 32px -8px rgba(16,24,40,.08);width:100%;max-width:410px;overflow:hidden}}
.brand-bar{{height:4px;background:linear-gradient(90deg,var(--primary) 0%,var(--copper) 100%)}}
form{{padding:30px 32px 28px}}
.eyebrow{{display:inline-block;padding:4px 10px;border-radius:999px;background:var(--copper-50);color:var(--copper);font-size:11.5px;font-weight:700;letter-spacing:.02em;margin-bottom:10px}}
h1{{font-size:20px;font-weight:700;line-height:1.3;margin:0 0 6px;color:var(--ink)}}
p{{margin:0 0 22px;color:var(--muted);font-size:13.5px;line-height:1.5}}
label{{display:block;font-size:13px;font-weight:600;color:var(--ink);margin:14px 0 6px}}
input{{width:100%;padding:10px 13px;border:1.5px solid var(--line);border-radius:10px;font-size:14.5px;font-family:inherit;color:var(--ink);background:#fff;transition:border-color .15s,box-shadow .15s}}
input:focus{{outline:none;border-color:var(--primary);box-shadow:0 0 0 3px rgba(31,37,55,.12)}}
button{{margin-top:22px;width:100%;height:44px;border:0;border-radius:10px;background:var(--primary);color:#fff;font-size:14.5px;font-weight:600;font-family:inherit;cursor:pointer;transition:background .15s,transform .1s}}
button:hover{{background:var(--primary-600)}}
button:active{{transform:scale(.99)}}
#err{{color:#D0372D;font-size:13px;margin-top:12px;min-height:18px;font-weight:500}}
</style></head><body>
<div class="card"><div class="brand-bar"></div>
<form id="f"><span class="eyebrow">HỆ THỐNG NGHIÊN CỨU &amp; ĐÀO TẠO</span><h1>{escape(title)}</h1><p>{escape(subtitle)}</p>
<label for="u">Tên đăng nhập / Mã sinh viên</label><input id="u" autocomplete="username" placeholder="Nhập tài khoản của bạn" required>
<label for="p">Mật khẩu</label><input id="p" type="password" autocomplete="current-password" placeholder="Nhập mật khẩu" required>
<button type="submit">Đăng nhập</button><div id="err" role="alert"></div></form></div>
<script>
document.getElementById('f').onsubmit = async e => {{
  e.preventDefault(); const err = document.getElementById('err'); err.textContent = '';
  const r = await fetch('/api/auth/login', {{method:'POST', credentials:'same-origin', headers:{{'Content-Type':'application/json'}},
    body: JSON.stringify({{username: document.getElementById('u').value.trim(), password: document.getElementById('p').value}})}});
  const d = await r.json().catch(()=>({{}}));
  if (!r.ok) {{ err.textContent = d.detail || 'Đăng nhập thất bại.'; return; }}
  const next = new URLSearchParams(location.search).get('next');
  location.href = (next && next.startsWith('/') && !next.startsWith('//') && !next.startsWith('/\\\\')) ? next : (d.home || '/');
}};
</script></body></html>"""
