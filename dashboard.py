from flask import Flask, render_template_string, current_app, request, jsonify, redirect, url_for
import json, os

app = Flask(__name__)

def load(f):
    return json.load(open(f, encoding='utf-8')) if os.path.exists(f) else {}

def save(f, d):
    json.dump(d, open(f, 'w', encoding='utf-8'), indent=2)

def xp_for_level(level):
    return 5*(level**2)+50*level+100

def total_xp_for_level(level):
    return sum(xp_for_level(i) for i in range(level))

def get_level_from_xp(xp):
    level = 0
    while xp >= total_xp_for_level(level+1):
        level += 1
        if level > 500: break
    return level

def get_gid():
    bot = current_app.config.get('BOT')
    if bot and hasattr(bot, 'cached_data'):
        for key in ['levels','counting','smashkarts','story']:
            d = bot.cached_data.get(key,{})
            if d: return list(d.keys())[0]
    return None

def resolve_name(uid, lvl_data):
    bot = current_app.config.get('BOT')
    if uid in lvl_data and 'name' in lvl_data[uid]:
        return lvl_data[uid]['name']
    if bot:
        user = bot.get_user(int(uid))
        if user: return user.display_name
    return f'User …{uid[-4:]}'

SIDEBAR = """
<div class="sidebar">
  <div class="sidebar-logo">🤖 Bot</div>
  <div class="sidebar-section-label">APPS</div>
  <a href="/moderation" class="sidebar-item {% if page=='moderation' %}active{% endif %}">
    <span>🛡️</span> Moderation
  </a>
  <a href="/levels" class="sidebar-item {% if page=='levels' %}active{% endif %}">
    <span>⭐</span> Leveling
  </a>
  <a href="/counting" class="sidebar-item {% if page=='counting' %}active{% endif %}">
    <span>🔢</span> Counting
  </a>
  <a href="/story" class="sidebar-item {% if page=='story' %}active{% endif %}">
    <span>📖</span> One Word Story
  </a>
  <div class="sidebar-section-label">GAMES</div>
  <a href="/smashkarts" class="sidebar-item {% if page=='smashkarts' %}active{% endif %}">
    <span>🏎️</span> Smash Karts
  </a>
  <div class="sidebar-section-label">OVERVIEW</div>
  <a href="/" class="sidebar-item {% if page=='home' %}active{% endif %}">
    <span>📊</span> Dashboard
  </a>
</div>
"""

BASE = """
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1.0">
<title>Bot Dashboard — {{ title }}</title>
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap" rel="stylesheet">
<style>
:root {
  --bg: #1e1f22; --surface: #2b2d31; --card: #313338; --border: #3f4147;
  --accent: #5865f2; --red: #ed4245; --green: #57f287; --yellow: #fee75c;
  --text: #dbdee1; --muted: #949ba4; --white: #ffffff;
}
* { margin:0; padding:0; box-sizing:border-box; }
body { background:var(--bg); color:var(--text); font-family:'Inter',sans-serif; display:flex; min-height:100vh; }

/* Sidebar */
.sidebar { width:240px; background:#1e1f22; border-right:1px solid var(--border); padding:16px 8px; display:flex; flex-direction:column; gap:2px; flex-shrink:0; height:100vh; position:sticky; top:0; overflow-y:auto; }
.sidebar-logo { font-size:18px; font-weight:700; color:var(--white); padding:8px 12px 20px; }
.sidebar-section-label { font-size:11px; font-weight:600; color:var(--muted); letter-spacing:.8px; text-transform:uppercase; padding:16px 12px 4px; }
.sidebar-item { display:flex; align-items:center; gap:10px; padding:8px 12px; border-radius:4px; color:var(--muted); text-decoration:none; font-size:14px; font-weight:500; transition:background .15s,color .15s; cursor:pointer; }
.sidebar-item:hover { background:#35373c; color:var(--text); }
.sidebar-item.active { background:#404249; color:var(--white); }
.sidebar-item span { font-size:16px; }

/* Main */
.main { flex:1; overflow-y:auto; }
.topbar { background:var(--card); border-bottom:1px solid var(--border); padding:16px 32px; display:flex; align-items:center; justify-content:space-between; }
.topbar h1 { font-size:20px; font-weight:700; color:var(--white); }
.topbar p { font-size:13px; color:var(--muted); }
.content { padding:24px 32px; max-width:960px; }

/* Cards */
.card { background:var(--card); border:1px solid var(--border); border-radius:8px; margin-bottom:16px; overflow:hidden; }
.card-header { padding:16px 20px; border-bottom:1px solid var(--border); display:flex; align-items:center; justify-content:space-between; }
.card-header h3 { font-size:15px; font-weight:600; color:var(--white); }
.card-header p { font-size:13px; color:var(--muted); margin-top:2px; }
.card-body { padding:20px; }
.section-label { font-size:11px; font-weight:700; letter-spacing:1px; color:var(--muted); text-transform:uppercase; margin-bottom:12px; margin-top:24px; }
.section-label:first-child { margin-top:0; }

/* Toggle */
.toggle-row { display:flex; align-items:center; justify-content:space-between; padding:12px 0; border-bottom:1px solid var(--border); }
.toggle-row:last-child { border-bottom:none; }
.toggle-info h4 { font-size:14px; font-weight:600; color:var(--text); }
.toggle-info p { font-size:12px; color:var(--muted); margin-top:2px; }
.toggle { position:relative; width:40px; height:22px; flex-shrink:0; }
.toggle input { opacity:0; width:0; height:0; }
.toggle-slider { position:absolute; inset:0; background:#4e505a; border-radius:22px; cursor:pointer; transition:.2s; }
.toggle-slider::before { content:''; position:absolute; width:16px; height:16px; left:3px; bottom:3px; background:white; border-radius:50%; transition:.2s; }
.toggle input:checked + .toggle-slider { background:var(--accent); }
.toggle input:checked + .toggle-slider::before { transform:translateX(18px); }

/* Input */
.field { margin-bottom:16px; }
.field label { display:block; font-size:12px; font-weight:600; color:var(--muted); margin-bottom:6px; text-transform:uppercase; letter-spacing:.5px; }
.field input, .field select { width:100%; background:#1e1f22; border:1px solid var(--border); border-radius:4px; color:var(--text); padding:8px 12px; font-size:14px; font-family:'Inter',sans-serif; outline:none; }
.field input:focus, .field select:focus { border-color:var(--accent); }
.field select option { background:#1e1f22; }

/* Color input */
.color-row { display:flex; align-items:center; gap:12px; }
.color-row input[type=color] { width:40px; height:32px; border:none; background:none; cursor:pointer; border-radius:4px; padding:0; }
.color-row input[type=text] { flex:1; background:#1e1f22; border:1px solid var(--border); border-radius:4px; color:var(--text); padding:6px 10px; font-size:13px; font-family:'Space Mono',monospace; }

/* Buttons */
.btn { display:inline-flex; align-items:center; gap:6px; padding:8px 20px; border-radius:4px; font-size:14px; font-weight:600; cursor:pointer; border:none; transition:opacity .15s; font-family:'Inter',sans-serif; }
.btn-primary { background:var(--accent); color:white; }
.btn-primary:hover { opacity:.85; }
.btn-danger { background:var(--red); color:white; }
.btn-danger:hover { opacity:.85; }
.btn-secondary { background:#4e505a; color:white; }
.btn-save-row { display:flex; justify-content:flex-end; gap:10px; margin-top:16px; }

/* Commands grid */
.cmd-grid { display:grid; grid-template-columns:1fr 1fr; gap:0; }
.cmd-item { display:flex; align-items:center; justify-content:space-between; padding:10px 16px; border-bottom:1px solid var(--border); border-right:1px solid var(--border); }
.cmd-item:nth-child(even) { border-right:none; }
.cmd-info h4 { font-size:13px; font-weight:600; color:var(--text); }
.cmd-info p { font-size:11px; color:var(--muted); }

/* Leaderboard */
.lb-row { display:flex; align-items:center; gap:14px; padding:10px 20px; border-bottom:1px solid var(--border); }
.lb-row:last-child { border-bottom:none; }
.lb-rank { font-size:13px; font-weight:700; width:30px; text-align:center; color:var(--muted); }
.lb-rank.g { color:#ffd700; } .lb-rank.s { color:#c0c0c0; } .lb-rank.b { color:#cd7f32; }
.lb-name { flex:1; font-size:14px; font-weight:600; }
.lb-val { font-size:12px; color:var(--muted); background:#1e1f22; padding:2px 8px; border-radius:4px; }
.lb-empty { padding:32px; text-align:center; color:var(--muted); font-size:14px; }

/* Stats row */
.stats-row { display:grid; grid-template-columns:repeat(auto-fit,minmax(160px,1fr)); gap:12px; margin-bottom:20px; }
.stat-box { background:#1e1f22; border:1px solid var(--border); border-radius:6px; padding:16px; }
.stat-box .sv { font-size:28px; font-weight:700; color:var(--white); }
.stat-box .sl { font-size:11px; color:var(--muted); margin-top:4px; text-transform:uppercase; letter-spacing:.5px; }

/* Status dot */
.dot-green { display:inline-block; width:8px; height:8px; background:var(--green); border-radius:50%; margin-right:6px; animation:pulse 2s infinite; }
@keyframes pulse { 0%,100%{opacity:1}50%{opacity:.4} }

/* Tag */
.tag { display:inline-flex; align-items:center; padding:2px 8px; border-radius:3px; font-size:12px; font-weight:600; }
.tag-green { background:rgba(87,242,135,.15); color:var(--green); }
.tag-red   { background:rgba(237,66,69,.15);  color:var(--red); }
.tag-blue  { background:rgba(88,101,242,.15); color:#7289da; }

/* Divider */
hr { border:none; border-top:1px solid var(--border); margin:20px 0; }

@media(max-width:768px){ .sidebar{display:none} .cmd-grid{grid-template-columns:1fr} }
</style>
</head>
<body>
""" + SIDEBAR + """
<div class="main">
<div class="topbar">
  <div>
    <h1>{{ title }}</h1>
    <p>{{ subtitle }}</p>
  </div>
  <div><span class="dot-green"></span><span style="font-size:13px;color:var(--muted)">Bot Online</span></div>
</div>
<div class="content">
{{ body }}
</div>
</div>
</body>
</html>
"""

def render(page, title, subtitle, body):
    html = BASE.replace('{{ title }}', title).replace('{{ subtitle }}', subtitle).replace('{{ body }}', body)
    html = html.replace("{% if page=='"+page+"' %}active{% endif %}", 'active')
    import re
    html = re.sub(r"\{%[^%]*%\}", '', html)
    return html

# ══════════════════════════════════════════════════════════
#  HOME
# ══════════════════════════════════════════════════════════
@app.route('/')
def home():
    gid = get_gid()
    bot = current_app.config.get('BOT')
    cache = getattr(bot, 'cached_data', {}) if bot else {}
    lvl  = cache.get('levels',{}).get(gid,{}) if gid else {}
    cd   = cache.get('counting',{}).get(gid,{}) if gid else {}
    sk   = cache.get('smashkarts',{}).get(gid,{}) if gid else {}
    sd   = cache.get('story',{}).get(gid,{}) if gid else {}

    sorted_lvl = sorted(lvl.items(), key=lambda x:x[1]['xp'], reverse=True)[:8]
    sorted_sk  = sorted(sk.items(),  key=lambda x:x[1]['best'], reverse=True)[:8]
    words = sd.get('words',[])

    def lbrows(items, val_fn, val_label):
        if not items: return '<div class="lb-empty">No data yet</div>'
        html = ''
        ranks = ['🥇','🥈','🥉']
        cls   = ['g','s','b']
        for i,(uid,d) in enumerate(items):
            rk = ranks[i] if i<3 else f'#{i+1}'
            rc = cls[i] if i<3 else ''
            name = resolve_name(uid, lvl)
            html += f'<div class="lb-row"><div class="lb-rank {rc}">{rk}</div><div class="lb-name">{name}</div><div class="lb-val">{val_fn(d)}</div></div>'
        return html

    body = f"""
    <div class="stats-row">
      <div class="stat-box"><div class="sv">{cd.get('count',0)}</div><div class="sl">Current Count</div></div>
      <div class="stat-box"><div class="sv">{cd.get('high_score',0)}</div><div class="sl">Count High Score</div></div>
      <div class="stat-box"><div class="sv">{len(words)}</div><div class="sl">Story Words</div></div>
      <div class="stat-box"><div class="sv">{len(lvl)}</div><div class="sl">Ranked Players</div></div>
    </div>
    <div style="display:grid;grid-template-columns:1fr 1fr;gap:16px">
      <div class="card">
        <div class="card-header"><div><h3>⭐ Level Leaderboard</h3></div></div>
        {lbrows(sorted_lvl, lambda d: f"Lv {get_level_from_xp(d['xp'])} • {d['xp']:,} XP", 'xp')}
      </div>
      <div class="card">
        <div class="card-header"><div><h3>🏎️ Smash Karts</h3></div></div>
        {lbrows(sorted_sk, lambda d: f"{d['best']} pts", 'pts')}
      </div>
    </div>
    <div style="margin-top:16px" class="card">
      <div class="card-header"><h3>📖 Story Preview</h3><span class="tag tag-blue">{len(words)} words</span></div>
      <div class="card-body" style="font-size:14px;line-height:1.8;color:var(--text)">
        {'<em style="color:var(--muted)">Story hasn\'t started yet...</em>' if not words else ' '.join(words[-60:])}
      </div>
    </div>
    """
    return render('home','Dashboard','Overview of your server stats', body)

# ══════════════════════════════════════════════════════════
#  MODERATION
# ══════════════════════════════════════════════════════════
@app.route('/moderation')
def moderation():
    cfg = load('mod_config.json')
    gid = get_gid() or 'default'
    mc  = cfg.get(gid, {})

    punch_color  = mc.get('punch_color','#ed4245')
    log_color    = mc.get('log_color','#57f287')
    logging_on   = 'checked' if mc.get('logging') else ''
    ghost_on     = 'checked' if mc.get('ghost_msg') else ''
    autopunch_on = 'checked' if mc.get('auto_punch') else ''
    ap_trigger   = mc.get('ap_trigger','warnings')
    ap_threshold = mc.get('ap_threshold', 3)
    ap_action    = mc.get('ap_action','timeout')
    ap_duration  = mc.get('ap_duration', 60)

    COMMANDS = [
        ('/ban','Ban a user'),('/kick','Kick a user'),('/mute','Mute a user'),('/unmute','Unmute'),
        ('/warn','Warn a user'),('/warnings','View warnings'),('/clearwarns','Clear warnings'),('/clear','Delete messages'),
        ('/role add','Give a role'),('/role remove','Remove a role'),('/userinfo','User info'),('/serverinfo','Server info'),
        ('/avatar','Show avatar'),('/poll','Create a poll'),('/rank','Level rank'),('/leaderboard','Level leaderboard'),
    ]
    cmd_rows = ''
    for cmd, desc in COMMANDS:
        key = cmd.replace('/','').replace(' ','_')
        chk = 'checked' if mc.get(f'cmd_{key}', True) else ''
        cmd_rows += f"""
        <div class="cmd-item">
          <div class="cmd-info"><h4>{cmd}</h4><p>{desc}</p></div>
          <label class="toggle"><input type="checkbox" {chk} onchange="saveCmd('{key}',this.checked)"><span class="toggle-slider"></span></label>
        </div>"""

    body = f"""
    <form id="modForm" onsubmit="saveMod(event)">
    <div class="card">
      <div class="card-header">
        <div><h3>Command Settings</h3><p>Configure default moderation behaviour</p></div>
      </div>
      <div class="card-body">
        <div class="toggle-row">
          <div class="toggle-info"><h4>Enable Moderation Logging</h4><p>Logs all mod actions to a channel</p></div>
          <label class="toggle"><input type="checkbox" id="logging" {logging_on}><span class="toggle-slider"></span></label>
        </div>
        <div class="toggle-row">
          <div class="toggle-info"><h4>Send Ghost Message</h4><p>Send a DM to the user when moderated</p></div>
          <label class="toggle"><input type="checkbox" id="ghost_msg" {ghost_on}><span class="toggle-slider"></span></label>
        </div>
      </div>
    </div>

    <div class="card">
      <div class="card-header"><div><h3>Visual Settings</h3></div></div>
      <div class="card-body">
        <div class="field">
          <label>Punishment Color</label>
          <div class="color-row">
            <input type="color" id="punch_color_pick" value="{punch_color}" oninput="document.getElementById('punch_color').value=this.value">
            <input type="text"  id="punch_color" value="{punch_color}" oninput="document.getElementById('punch_color_pick').value=this.value">
          </div>
        </div>
        <div class="field">
          <label>Logging Color</label>
          <div class="color-row">
            <input type="color" id="log_color_pick" value="{log_color}" oninput="document.getElementById('log_color').value=this.value">
            <input type="text"  id="log_color" value="{log_color}" oninput="document.getElementById('log_color_pick').value=this.value">
          </div>
        </div>
      </div>
    </div>

    <div class="card">
      <div class="card-header">
        <div><h3>Auto-Punishment Settings</h3><p>Automatically punish users based on warning count</p></div>
        <label class="toggle"><input type="checkbox" id="auto_punch" {autopunch_on}><span class="toggle-slider"></span></label>
      </div>
      <div class="card-body">
        <div class="field">
          <label>Trigger Type</label>
          <select id="ap_trigger">
            <option value="warnings" {'selected' if ap_trigger=='warnings' else ''}>Warnings</option>
          </select>
        </div>
        <div style="display:grid;grid-template-columns:1fr 1fr;gap:16px">
          <div class="field">
            <label>Warnings Needed</label>
            <input type="number" id="ap_threshold" value="{ap_threshold}" min="1" max="50">
          </div>
          <div class="field">
            <label>Punishment</label>
            <select id="ap_action">
              <option value="timeout"  {'selected' if ap_action=='timeout'  else ''}>Timeout</option>
              <option value="kick"     {'selected' if ap_action=='kick'     else ''}>Kick</option>
              <option value="ban"      {'selected' if ap_action=='ban'      else ''}>Ban</option>
            </select>
          </div>
        </div>
        <div class="field">
          <label>Timeout Duration (minutes)</label>
          <input type="number" id="ap_duration" value="{ap_duration}" min="1" max="40320">
        </div>
      </div>
    </div>

    <div class="btn-save-row">
      <button type="submit" class="btn btn-primary">Save Changes</button>
    </div>
    </form>

    <div class="card" style="margin-top:24px">
      <div class="card-header"><div><h3>Commands</h3><p>Enable or disable individual commands</p></div></div>
      <div class="cmd-grid">{cmd_rows}</div>
    </div>

    <div id="toast" style="display:none;position:fixed;bottom:24px;right:24px;background:#57f287;color:#000;padding:12px 20px;border-radius:6px;font-weight:600;font-size:14px;">✅ Saved!</div>
    <script>
    function showToast(){{
      var t=document.getElementById('toast');
      t.style.display='block';
      setTimeout(()=>t.style.display='none',2500);
    }}
    function saveMod(e){{
      e.preventDefault();
      fetch('/api/mod/save',{{method:'POST',headers:{{'Content-Type':'application/json'}},
        body:JSON.stringify({{
          logging: document.getElementById('logging').checked,
          ghost_msg: document.getElementById('ghost_msg').checked,
          punch_color: document.getElementById('punch_color').value,
          log_color: document.getElementById('log_color').value,
          auto_punch: document.getElementById('auto_punch').checked,
          ap_trigger: document.getElementById('ap_trigger').value,
          ap_threshold: parseInt(document.getElementById('ap_threshold').value),
          ap_action: document.getElementById('ap_action').value,
          ap_duration: parseInt(document.getElementById('ap_duration').value),
        }})
      }}).then(()=>showToast());
    }}
    function saveCmd(key,val){{
      fetch('/api/mod/cmd',{{method:'POST',headers:{{'Content-Type':'application/json'}},
        body:JSON.stringify({{key:key,val:val}})
      }}).then(()=>showToast());
    }}
    </script>
    """
    return render('moderation','Moderation','Moderation settings and auto-punishment', body)

@app.route('/api/mod/save', methods=['POST'])
def api_mod_save():
    gid = get_gid() or 'default'
    cfg = load('mod_config.json')
    cfg.setdefault(gid, {}).update(request.json)
    save('mod_config.json', cfg)
    return jsonify({'ok':True})

@app.route('/api/mod/cmd', methods=['POST'])
def api_mod_cmd():
    gid = get_gid() or 'default'
    cfg = load('mod_config.json')
    data = request.json
    cfg.setdefault(gid, {})[f"cmd_{data['key']}"] = data['val']
    save('mod_config.json', cfg)
    return jsonify({'ok':True})

# ══════════════════════════════════════════════════════════
#  LEVELS
# ══════════════════════════════════════════════════════════
@app.route('/levels')
def levels():
    gid = get_gid()
    bot = current_app.config.get('BOT')
    cache = getattr(bot,'cached_data',{}) if bot else {}
    lvl = cache.get('levels',{}).get(gid,{}) if gid else {}
    sorted_lvl = sorted(lvl.items(), key=lambda x:x[1]['xp'], reverse=True)[:15]
    lr = load('levelroles.json').get(gid or '',{})
    cfg = load('config.json').get(gid or '',{})

    rows = ''
    ranks = ['🥇','🥈','🥉']; cls=['g','s','b']
    for i,(uid,d) in enumerate(sorted_lvl):
        lv = get_level_from_xp(d['xp'])
        rk = ranks[i] if i<3 else f'#{i+1}'
        rc = cls[i] if i<3 else ''
        name = resolve_name(uid, lvl)
        from utils import xp_for_level as xfl, total_xp_for_level as txfl
        cur = d['xp'] - txfl(lv)
        needed = xfl(lv)
        pct = min(100, round(cur/needed*100)) if needed else 100
        rows += f"""<div class="lb-row">
          <div class="lb-rank {rc}">{rk}</div>
          <div class="lb-name">{name}</div>
          <div style="flex:1;margin:0 12px;background:#1e1f22;border-radius:4px;height:6px">
            <div style="width:{pct}%;background:#5865f2;height:6px;border-radius:4px"></div>
          </div>
          <div class="lb-val">Lv {lv}</div>
          <div class="lb-val" style="margin-left:6px">{d['xp']:,} XP</div>
        </div>"""

    lr_rows = ''.join(f'<div class="lb-row"><div class="lb-name">Level {lvl}</div><div class="lb-val"><@&{rid}></div></div>' for lvl,rid in sorted(lr.items(), key=lambda x:int(x[0]))) or '<div class="lb-empty">No level roles set</div>'

    body = f"""
    <div class="card">
      <div class="card-header"><h3>⭐ Level Leaderboard</h3><span class="tag tag-blue">{len(lvl)} players</span></div>
      {''.join([rows]) if rows else '<div class="lb-empty">No data yet</div>'}
    </div>
    <div class="card" style="margin-top:16px">
      <div class="card-header"><h3>🎭 Level Roles</h3></div>
      {lr_rows}
    </div>
    """
    return render('levels','Leveling','XP and level management', body)

# ══════════════════════════════════════════════════════════
#  COUNTING
# ══════════════════════════════════════════════════════════
@app.route('/counting')
def counting():
    gid = get_gid()
    bot = current_app.config.get('BOT')
    cache = getattr(bot,'cached_data',{}) if bot else {}
    cd = cache.get('counting',{}).get(gid,{}) if gid else {}
    lvl = cache.get('levels',{}).get(gid,{}) if gid else {}
    stats = cd.get('user_stats',{})
    sorted_c = sorted(stats.items(), key=lambda x:x[1]['correct'], reverse=True)[:10]
    sorted_f = sorted(stats.items(), key=lambda x:x[1]['fails'], reverse=True)[:5]

    shame_on = 'checked' if cd.get('shame_role') else ''
    same_on  = 'checked' if cd.get('allow_same_user') else ''

    lb_rows = ''
    ranks=['🥇','🥈','🥉']; cls=['g','s','b']
    for i,(uid,s) in enumerate(sorted_c):
        rk=ranks[i] if i<3 else f'#{i+1}'; rc=cls[i] if i<3 else ''
        name=resolve_name(uid,lvl)
        acc=round(s['correct']/(s['correct']+s['fails'])*100) if s['correct']+s['fails']>0 else 0
        lb_rows+=f'<div class="lb-row"><div class="lb-rank {rc}">{rk}</div><div class="lb-name">{name}</div><div class="lb-val">{s["correct"]} ✅</div><div class="lb-val" style="margin-left:6px">{s["fails"]} 💀</div><div class="lb-val" style="margin-left:6px">{acc}%</div></div>'

    fail_rows=''
    for i,(uid,s) in enumerate(sorted_f):
        rk=['💀','☠️','🩻'][i] if i<3 else f'#{i+1}'; rc=cls[i] if i<3 else ''
        fail_rows+=f'<div class="lb-row"><div class="lb-rank">{rk}</div><div class="lb-name">{resolve_name(uid,lvl)}</div><div class="lb-val">{s["fails"]} ruins</div></div>'

    body = f"""
    <div class="stats-row">
      <div class="stat-box"><div class="sv" style="color:#5865f2">{cd.get('count',0)}</div><div class="sl">Current Count</div></div>
      <div class="stat-box"><div class="sv" style="color:#ffd700">{cd.get('high_score',0)}</div><div class="sl">High Score</div></div>
      <div class="stat-box"><div class="sv" style="color:#57f287">{cd.get('goal','—')}</div><div class="sl">Goal</div></div>
      <div class="stat-box"><div class="sv" style="color:{'#57f287' if cd.get('enabled') else '#ed4245'}">{'ON' if cd.get('enabled') else 'OFF'}</div><div class="sl">Status</div></div>
    </div>
    <div class="card">
      <div class="card-header"><h3>Settings</h3></div>
      <div class="card-body">
        <div class="toggle-row">
          <div class="toggle-info"><h4>Shame Role</h4><p>Give a role to users who ruin the count</p></div>
          <label class="toggle"><input type="checkbox" {shame_on} disabled><span class="toggle-slider"></span></label>
        </div>
        <div class="toggle-row">
          <div class="toggle-info"><h4>Allow Same User</h4><p>Allow counting twice in a row</p></div>
          <label class="toggle"><input type="checkbox" {same_on} disabled><span class="toggle-slider"></span></label>
        </div>
      </div>
    </div>
    <div style="display:grid;grid-template-columns:1fr 1fr;gap:16px;margin-top:16px">
      <div class="card">
        <div class="card-header"><h3>🏆 Leaderboard</h3></div>
        {lb_rows or '<div class="lb-empty">No data yet</div>'}
      </div>
      <div class="card">
        <div class="card-header"><h3>💀 Hall of Shame</h3></div>
        {fail_rows or '<div class="lb-empty">No data yet</div>'}
      </div>
    </div>
    """
    return render('counting','Counting','Counting game statistics', body)

# ══════════════════════════════════════════════════════════
#  STORY
# ══════════════════════════════════════════════════════════
@app.route('/story')
def story():
    gid = get_gid()
    bot = current_app.config.get('BOT')
    cache = getattr(bot,'cached_data',{}) if bot else {}
    sd  = cache.get('story',{}).get(gid,{}) if gid else {}
    lvl = cache.get('levels',{}).get(gid,{}) if gid else {}
    words = sd.get('words',[])
    stats = sd.get('user_stats',{})
    sorted_s = sorted(stats.items(), key=lambda x:x[1]['words'], reverse=True)[:10]

    rows=''
    ranks=['🥇','🥈','🥉']; cls=['g','s','b']
    for i,(uid,s) in enumerate(sorted_s):
        rk=ranks[i] if i<3 else f'#{i+1}'; rc=cls[i] if i<3 else ''
        pct=round(s['words']/len(words)*100,1) if words else 0
        rows+=f'<div class="lb-row"><div class="lb-rank {rc}">{rk}</div><div class="lb-name">{resolve_name(uid,lvl)}</div><div class="lb-val">{s["words"]} words</div><div class="lb-val" style="margin-left:6px">{pct}%</div><div class="lb-val" style="margin-left:6px">{s.get("violations",0)} ⚠️</div></div>'

    body = f"""
    <div class="stats-row">
      <div class="stat-box"><div class="sv" style="color:#5865f2">{len(words)}</div><div class="sl">Total Words</div></div>
      <div class="stat-box"><div class="sv" style="color:{'#57f287' if sd.get('enabled') else '#ed4245'}">{'ON' if sd.get('enabled') else 'OFF'}</div><div class="sl">Status</div></div>
      <div class="stat-box"><div class="sv" style="color:#fee75c">{len(stats)}</div><div class="sl">Contributors</div></div>
    </div>
    <div class="card">
      <div class="card-header"><h3>📜 Story Preview</h3><span class="tag tag-blue">Last 60 words</span></div>
      <div class="card-body" style="font-size:14px;line-height:1.9;color:var(--text)">
        {'<em style="color:var(--muted)">Story hasn\'t started yet...</em>' if not words else ' '.join(words[-60:])}
      </div>
    </div>
    <div class="card" style="margin-top:16px">
      <div class="card-header"><h3>📖 Leaderboard</h3></div>
      {rows or '<div class="lb-empty">No data yet</div>'}
    </div>
    """
    return render('story','One Word Story','Story statistics and leaderboard', body)

# ══════════════════════════════════════════════════════════
#  SMASH KARTS
# ══════════════════════════════════════════════════════════
@app.route('/smashkarts')
def smashkarts():
    gid = get_gid()
    bot = current_app.config.get('BOT')
    cache = getattr(bot,'cached_data',{}) if bot else {}
    sk  = cache.get('smashkarts',{}).get(gid,{}) if gid else {}
    sorted_sk = sorted(sk.items(), key=lambda x:x[1]['best'], reverse=True)[:15]

    rows=''
    ranks=['🥇','🥈','🥉']; cls=['g','s','b']
    for i,(uid,d) in enumerate(sorted_sk):
        rk=ranks[i] if i<3 else f'#{i+1}'; rc=cls[i] if i<3 else ''
        rows+=f'<div class="lb-row"><div class="lb-rank {rc}">{rk}</div><div class="lb-name">{d["name"]}</div><div class="lb-val">{d["best"]} pts</div><div class="lb-val" style="margin-left:6px">{d.get("games",1)} games</div></div>'

    body = f"""
    <div class="stats-row">
      <div class="stat-box"><div class="sv" style="color:#ffd700">{sorted_sk[0][1]['best'] if sorted_sk else 0}</div><div class="sl">Top Score</div></div>
      <div class="stat-box"><div class="sv" style="color:#5865f2">{len(sk)}</div><div class="sl">Players</div></div>
    </div>
    <div class="card">
      <div class="card-header"><h3>🏎️ Smash Karts Leaderboard</h3></div>
      {rows or '<div class="lb-empty">No scores yet! Use /sk add</div>'}
    </div>
    """
    return render('smashkarts','Smash Karts','Score leaderboard', body)

if __name__ == '__main__':
    port = int(os.environ.get('PORT',5000))
    app.run(host='0.0.0.0', port=port, debug=False)
