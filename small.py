import time
import requests
from flask import Flask, jsonify, render_template_string, request

app = Flask(__name__)

# Firebase RTDB URL
FIREBASE_DATABASE_URL = "https://oksk-8f47f-default-rtdb.firebaseio.com"

# रियल-टाइम स्टेट ट्रैकर
latest_screen_data = {}
latest_frame_id = 0
last_sync_time = 0
DATA_TIMEOUT_SEC = 4.0
current_device_id = ""

WEB_UI = """
<!DOCTYPE html>
<html>
<head>
    <title>Phone Remote Controller (Ultra Fast)</title>
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <style>
        * { box-sizing: border-box; }
        body { background-color: #12181b; color: #f1f2f6; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; text-align: center; margin: 0; padding: 12px; }
        
        .device-selector-box { background: #1e272e; padding: 10px; border-radius: 8px; max-width: 380px; margin: 0 auto 10px auto; display: flex; gap: 8px; justify-content: center; align-items: center; border: 1px solid #2f3542; }
        .device-input { padding: 8px 12px; border-radius: 6px; border: 1px solid #485460; background: #0b0e11; color: #00d2d3; font-weight: bold; width: 68%; font-size: 13px; text-align: center; outline: none; }
        .device-btn { padding: 8px 14px; border: none; background: #00d2d3; color: #000; border-radius: 6px; cursor: pointer; font-weight: bold; font-size: 12px; }
        .device-btn:hover { background: #01a3a4; }

        #app-header { background: #1e272e; padding: 8px; font-weight: 600; font-size: 12px; border-radius: 6px; max-width: 380px; margin: 0 auto 10px auto; color: #00d2d3; border: 1px solid #2f3542; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }

        .phone-container { display: flex; flex-direction: column; align-items: center; justify-content: center; }
        .phone-frame { width: 360px; height: 740px; background: #000; border: 10px solid #2f3542; border-radius: 28px; margin: 0 auto; position: relative; box-shadow: 0 12px 35px rgba(0,0,0,0.6); display: flex; flex-direction: column; overflow: hidden; user-select: none; }
        
        #screen-area { flex: 1; background: #111417; position: relative; cursor: crosshair; overflow: hidden; }
        
        .nav-bar { height: 48px; background: #1e272e; display: flex; justify-content: space-around; align-items: center; border-top: 1px solid #2f3542; }
        .nav-btn { background: none; border: none; color: #a4b0be; font-size: 20px; cursor: pointer; padding: 10px; width: 100%; transition: color 0.15s; }
        .nav-btn:hover { color: #ffffff; background: rgba(255,255,255,0.06); }

        .control-panel { margin-top: 8px; display: flex; gap: 8px; justify-content: center; max-width: 380px; width: 100%; margin-left: auto; margin-right: auto; }
        .control-input { padding: 8px 12px; border-radius: 6px; border: 1px solid #485460; background: #1e272e; color: #fff; width: 68%; font-size: 13px; outline: none; }
        .control-btn { padding: 8px 14px; border: none; background: #1e90ff; color: white; border-radius: 6px; cursor: pointer; font-weight: bold; font-size: 12px; }
        .control-btn:hover { background: #3742fa; }
        .scroll-btn { background: #e67e22; flex: 1; }
        .scroll-btn:hover { background: #d35400; }

        .toggle-box { background: #1e272e; padding: 10px 14px; border-radius: 8px; max-width: 380px; width: 100%; margin: 10px auto 5px auto; display: flex; flex-direction: column; gap: 8px; border: 1px solid #2f3542; }
        .toggle-row { display: flex; justify-content: space-between; align-items: center; }
        .toggle-label { font-size: 12px; font-weight: bold; color: #f1f2f6; text-align: left; }
        .toggle-desc { font-size: 10px; color: #a4b0be; display: block; font-weight: normal; margin-top: 2px; }

        .switch { position: relative; display: inline-block; width: 42px; height: 22px; }
        .switch input { opacity: 0; width: 0; height: 0; }
        .slider { position: absolute; cursor: pointer; top: 0; left: 0; right: 0; bottom: 0; background-color: #57606f; transition: .2s; border-radius: 22px; }
        .slider:before { position: absolute; content: ""; height: 16px; width: 16px; left: 3px; bottom: 3px; background-color: white; transition: .2s; border-radius: 50%; }
        input:checked + .slider { background-color: #2ed573; }
        input:checked + .slider:before { transform: translateX(20px); }

        /* सिर्फ बटन और इनपुट फील्ड्स का सटीक डिस्प्ले */
        .ui-element { position: absolute; box-sizing: border-box; display: flex; align-items: center; justify-content: center; font-size: 10px; overflow: hidden; word-break: break-all; padding: 2px; text-align: center; font-weight: 600; cursor: pointer; border-radius: 4px; }
        .clickable-border { border: 1.5px solid #ffa502; background: rgba(255, 165, 2, 0.22); color: #ffa502; }
        .editable-border { border: 1.5px solid #00d2d3; background: rgba(0, 210, 211, 0.22); color: #00d2d3; }
        .ui-element:hover { background: rgba(255,255,255,0.3); outline: 2px solid #ffffff; }
    </style>
    <script>
        let currentPhoneWidth = 1080;
        let currentPhoneHeight = 2400;
        const WEB_WIDTH = 360;
        const WEB_HEIGHT = 692;
        let isManualDeviceSet = false;
        let lastRenderedFrameId = 0;

        function getActiveDeviceId() {
            let input = document.getElementById('target-device-id');
            return input ? input.value.trim() : "";
        }

        // 1. एक्टिव पैकेज नाम प्राप्त करना
        async function checkActiveApp() {
            let devId = getActiveDeviceId();
            if (devId) {
                try {
                    let res = await fetch(`/get_active_app?device_id=${encodeURIComponent(devId)}`);
                    let data = await res.json();
                    if (data && data.active_app) {
                        document.getElementById('app-header').innerText = "Active App: " + data.active_app;
                    }
                } catch(e) {}
            }
            setTimeout(checkActiveApp, 1000);
        }

        // 2. अल्ट्रा-फास्ट स्क्रीन पोलिंग लूप (बिना किसी नेटवर्क कतार के)
        async function fetchLiveScreen() {
            try {
                let res = await fetch(`/get_screen?last_id=${lastRenderedFrameId}`);
                let data = await res.json();

                let screen = document.getElementById('screen-area');
                let deviceInput = document.getElementById('target-device-id');

                if (!isManualDeviceSet && data.id && data.id !== "UnknownID") {
                    if (deviceInput.value !== data.id) {
                        deviceInput.value = data.id;
                        syncOverlayToggles(data.id);
                    }
                }

                if (data.is_stale) {
                    screen.innerHTML = "<div style='color:#747d8c; margin-top:200px; font-size:12px;'>Device Offline / Paused</div>";
                    setTimeout(fetchLiveScreen, 200);
                    return;
                }

                // अगर नया फ्रेम नहीं आया है तो DOM टच न करें
                if (!data.has_update || !data.items) {
                    setTimeout(fetchLiveScreen, 60);
                    return;
                }

                lastRenderedFrameId = data.frame_id;
                currentPhoneWidth = data.w || 1080;
                currentPhoneHeight = data.h || 2400;

                let scaleX = WEB_WIDTH / currentPhoneWidth;
                let scaleY = WEB_HEIGHT / currentPhoneHeight;

                // तेज़ रेंडरिंग के लिए DocumentFragment
                let fragment = document.createDocumentFragment();

                data.items.forEach((item) => {
                    // b: [left, top, right, bottom]
                    let left = item.b[0];
                    let top = item.b[1];
                    let right = item.b[2];
                    let bottom = item.b[3];
                    let width = right - left;
                    let height = bottom - top;

                    let targetX = item.c ? item.c[0] : Math.round(left + (width / 2));
                    let targetY = item.c ? item.c[1] : Math.round(top + (height / 2));

                    let div = document.createElement('div');
                    div.className = 'ui-element ' + (item.edt ? 'editable-border' : 'clickable-border');
                    div.style.left = Math.round(left * scaleX) + 'px';
                    div.style.top = Math.round(top * scaleY) + 'px';
                    div.style.width = Math.max(12, Math.round(width * scaleX)) + 'px';
                    div.style.height = Math.max(12, Math.round(height * scaleY)) + 'px';
                    div.innerText = item.t || (item.edt ? "Input Field" : "Button");

                    div.onclick = function(e) {
                        e.stopPropagation();
                        sendAdminAction('CLICK', targetX, targetY);
                    };

                    fragment.appendChild(div);
                });

                screen.innerHTML = "";
                screen.appendChild(fragment);

            } catch(err) {
                console.error("Fetch screen error:", err);
            }

            // रिस्पॉन्स पूरा होने पर ही अगला फ्रेम मंगवाएं
            setTimeout(fetchLiveScreen, 60);
        }

        document.addEventListener('DOMContentLoaded', () => {
            let screenArea = document.getElementById('screen-area');
            
            // स्क्रीन के खाली हिस्से पर क्लिक करने पर कोऑर्डिनेट क्लिक भेजना
            screenArea.addEventListener('click', function(event) {
                let rect = screenArea.getBoundingClientRect();
                let clickX = event.clientX - rect.left;
                let clickY = event.clientY - rect.top;

                if (clickX >= 0 && clickX <= WEB_WIDTH && clickY >= 0 && clickY <= WEB_HEIGHT) {
                    let realX = Math.round(clickX * (currentPhoneWidth / WEB_WIDTH));
                    let realY = Math.round(clickY * (currentPhoneHeight / WEB_HEIGHT));
                    sendAdminAction('CLICK', realX, realY);
                }
            });

            fetchLiveScreen();
            checkActiveApp();
        });

        function lockManualDeviceId() {
            let devId = getActiveDeviceId();
            if (devId !== "") {
                isManualDeviceSet = true;
                syncOverlayToggles(devId);
                alert("Target Device ID सेट: " + devId);
            } else {
                alert("पहले Device ID पेस्ट करें!");
            }
        }

        async function syncOverlayToggles(deviceId) {
            if (!deviceId) return;
            try {
                let res = await fetch(`/get_overlay_state?device_id=${encodeURIComponent(deviceId)}`);
                let state = await res.json();
                if (state) {
                    document.getElementById('toggle-overlay').checked = (state.is_overlay_enabled === true);
                    document.getElementById('toggle-clickable').checked = (state.is_clickable === true);
                }
            } catch(e) {}
        }

        async function updateOverlaySetting(key, isChecked) {
            let targetDeviceId = getActiveDeviceId();
            if (!targetDeviceId) {
                alert("कृपया पहले Device ID दर्ज करें!");
                document.getElementById('toggle-overlay').checked = false;
                document.getElementById('toggle-clickable').checked = false;
                return;
            }

            try {
                await fetch('/set_overlay_state', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({
                        device_id: targetDeviceId,
                        key: key,
                        value: Boolean(isChecked)
                    })
                });
            } catch(e) {}
        }

        function submitText() {
            let inputField = document.getElementById('text-input');
            if(inputField.value.trim() !== "") {
                sendAdminAction('TYPE', 0, 0, inputField.value);
                inputField.value = "";
            }
        }

        async function sendAdminAction(action, x=0, y=0, text="", direction="") {
            let targetDeviceId = getActiveDeviceId();
            if (!targetDeviceId) {
                alert("कृपया पहले Target Device ID दर्ज करें!");
                return;
            }

            let payload = { 
                device_id: targetDeviceId,
                action: action, 
                x: Math.round(Number(x)), 
                y: Math.round(Number(y)), 
                text: text, 
                direction: direction 
            };

            try {
                fetch('/send_command', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify(payload)
                });
            } catch(e) {}
        }
    </script>
</head>
<body>
    <div class="device-selector-box">
        <input type="text" id="target-device-id" class="device-input" placeholder="Device ID...">
        <button class="device-btn" onclick="lockManualDeviceId()">Lock</button>
    </div>

    <div id="app-header">Active App: Detecting...</div>

    <div class="phone-container">
        <div class="phone-frame">
            <div id="screen-area"></div>
            <div class="nav-bar">
                <button class="nav-btn" onclick="sendAdminAction('GLOBAL_BACK')">◀</button>
                <button class="nav-btn" onclick="sendAdminAction('GLOBAL_HOME')">●</button>
                <button class="nav-btn" onclick="sendAdminAction('GLOBAL_RECENTS')">■</button>
            </div>
        </div>
        
        <div class="control-panel">
            <input type="text" id="text-input" class="control-input" placeholder="Type text here...">
            <button class="control-btn" onclick="submitText()">Send</button>
        </div>
        <div class="control-panel">
            <button class="control-btn scroll-btn" onclick="sendAdminAction('SCROLL', 0, 0, '', 'UP')">▲ Scroll Up</button>
            <button class="control-btn scroll-btn" onclick="sendAdminAction('SCROLL', 0, 0, '', 'DOWN')">▼ Scroll Down</button>
        </div>

        <div class="toggle-box">
            <div class="toggle-row">
                <div class="toggle-label">
                    Blocking Overlay
                    <span class="toggle-desc">व्हाइट स्क्रीन लोडर चालू/बंद</span>
                </div>
                <label class="switch">
                    <input type="checkbox" id="toggle-overlay" onchange="updateOverlaySetting('is_overlay_enabled', this.checked)">
                    <span class="slider"></span>
                </label>
            </div>
            
            <div class="toggle-row" style="border-top: 1px solid rgba(255,255,255,0.06); padding-top: 6px;">
                <div class="toggle-label">
                    Block Touch Clicks
                    <span class="toggle-desc">टच ब्लॉक करें (Pass-through OFF)</span>
                </div>
                <label class="switch">
                    <input type="checkbox" id="toggle-clickable" onchange="updateOverlaySetting('is_clickable', this.checked)">
                    <span class="slider"></span>
                </label>
            </div>
        </div>

    </div>
</body>
</html>
"""

@app.route('/')
def index():
    return render_template_string(WEB_UI)

@app.route('/sync', methods=['POST'])
def sync():
    global latest_screen_data, last_sync_time, current_device_id, latest_frame_id
    data = request.get_json(silent=True)
    if data:
        latest_frame_id += 1
        data["frame_id"] = latest_frame_id
        latest_screen_data = data
        last_sync_time = time.time()
        current_device_id = data.get("id", current_device_id)
    return jsonify({"status": "synced", "frame_id": latest_frame_id})

@app.route('/get_screen')
def get_screen():
    global latest_screen_data, last_sync_time, current_device_id, latest_frame_id
    now = time.time()

    if now - last_sync_time > DATA_TIMEOUT_SEC:
        return jsonify({"is_stale": True, "items": [], "id": current_device_id})

    client_last_id = int(request.args.get("last_id", 0))

    # अगर क्लाइंट के पास पहले से ही लेटेस्ट फ्रेम है
    if client_last_id >= latest_frame_id:
        return jsonify({"has_update": False})

    res = dict(latest_screen_data)
    res["has_update"] = True
    return jsonify(res)

@app.route('/get_active_app', methods=['GET'])
def get_active_app():
    global current_device_id
    target_id = request.args.get("device_id") or current_device_id
    if target_id and target_id != "UnknownID":
        firebase_url = f"{FIREBASE_DATABASE_URL}/devices/{target_id}/active_app.json"
        try:
            r = requests.get(firebase_url, timeout=0.8)
            if r.status_code == 200:
                return jsonify({"active_app": r.json() or "Unknown"})
        except Exception:
            pass
    return jsonify({"active_app": None})

@app.route('/send_command', methods=['POST'])
def send_command():
    global current_device_id
    data = request.get_json(silent=True) or {}
    target_id = data.get("device_id") or current_device_id

    if target_id and target_id != "UnknownID":
        data["cmd_id"] = int(time.time() * 1000)
        firebase_url = f"{FIREBASE_DATABASE_URL}/devices/{target_id}/current_command.json"
        try:
            requests.put(firebase_url, json=data, timeout=1.0)
        except Exception as e:
            print(f"Firebase write error for {target_id}:", e)

    return jsonify({"status": "sent_to_firebase"})

@app.route('/set_overlay_state', methods=['POST'])
def set_overlay_state():
    global current_device_id
    data = request.get_json(silent=True) or {}
    target_id = data.get("device_id") or current_device_id
    key = data.get("key")
    val = bool(data.get("value", False))

    if target_id and key in ["is_overlay_enabled", "is_clickable"]:
        firebase_url = f"{FIREBASE_DATABASE_URL}/devices/{target_id}/{key}.json"
        try:
            requests.put(firebase_url, json=val, timeout=1.5)
            return jsonify({"status": "success", "key": key, "value": val})
        except Exception as e:
            return jsonify({"status": "error", "message": str(e)}), 500

    return jsonify({"status": "invalid_request"}), 400

@app.route('/get_overlay_state', methods=['GET'])
def get_overlay_state():
    global current_device_id
    target_id = request.args.get("device_id") or current_device_id
    if target_id:
        firebase_url = f"{FIREBASE_DATABASE_URL}/devices/{target_id}.json"
        try:
            res = requests.get(firebase_url, timeout=1.5)
            if res.status_code == 200 and res.json():
                device_data = res.json()
                return jsonify({
                    "is_overlay_enabled": device_data.get("is_overlay_enabled", False),
                    "is_clickable": device_data.get("is_clickable", False)
                })
        except Exception:
            pass
    return jsonify({"is_overlay_enabled": False, "is_clickable": False})

if __name__ == '__main__':
    # threaded=True अनिवार्य है ताकि Android का /sync और ब्राउज़र का /get_screen एक दूसरे को ब्लॉक न करें
    app.run(host='0.0.0.0', port=5000, debug=False, threaded=True)
