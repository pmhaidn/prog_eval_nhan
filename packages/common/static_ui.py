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
<style>
body{{margin:0;min-height:100vh;display:flex;align-items:center;justify-content:center;background:#f1f5f9;font-family:system-ui,-apple-system,'Segoe UI',sans-serif;color:#0f172a}}
form{{background:#fff;padding:32px;border-radius:14px;box-shadow:0 10px 30px rgba(15,23,42,.08);width:100%;max-width:380px}}
h1{{font-size:20px;margin:0 0 4px}} p{{margin:0 0 20px;color:#64748b;font-size:14px}}
label{{display:block;font-size:13px;font-weight:600;margin:12px 0 4px}}
input{{width:100%;box-sizing:border-box;padding:10px 12px;border:1px solid #cbd5e1;border-radius:8px;font-size:15px}}
button{{margin-top:20px;width:100%;padding:11px;border:0;border-radius:8px;background:#2563eb;color:#fff;font-size:15px;font-weight:600;cursor:pointer}}
#err{{color:#b91c1c;font-size:13px;margin-top:12px;min-height:18px}}
</style></head><body>
<form id="f"><h1>{escape(title)}</h1><p>{escape(subtitle)}</p>
<label for="u">Tên đăng nhập / Mã sinh viên</label><input id="u" autocomplete="username" required>
<label for="p">Mật khẩu</label><input id="p" type="password" autocomplete="current-password" required>
<button type="submit">Đăng nhập</button><div id="err" role="alert"></div></form>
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
