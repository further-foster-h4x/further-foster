from flask import Flask, request, jsonify, render_template_string

app = Flask(__name__)

latest_screen_data = {}
pending_command = {}

# नोड.जीएस वाला सुपर-फास्ट फ्रंटएंड (हमेशा सीधे नाम दिखने वाले लॉजिक के साथ)
WEB_UI = """
<!DOCTYPE html>
<html>
<head>
    <title>Phone Remote Controller (Optimized Engine)</title>
    <style>
        body { background-color: #1e272e; color: white; font-family: Arial, sans-serif; text-align: center; margin: 0; padding: 10px; }
        #app-header { background: #2f3542; padding: 10px; font-weight: bold; font-size: 14px; border-radius: 10px; max-width: 380px; margin: 0 auto 10px auto; color: #00d2d3; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
        .phone-container { display: flex; flex-direction: column; align-items: center; justify-content: center; }
        .phone-frame { width: 360px; height: 740px; background: #000; border: 12px solid #2f3542; border-radius: 30px; margin: 0 auto; position: relative; box-shadow: 0 10px 30px rgba(0,0,0,0.5); display: flex; flex-direction: column; overflow: hidden; user-select: none; }
        #screen-area { flex: 1; background: #ffffff; position: relative; cursor: pointer; }
        .nav-bar { height: 50px; background: #2f3542; display: flex; justify-content: space-around; align-items: center; border-top: 1px solid #57606f; }
        .nav-btn { background: none; border: none; color: #a4b0be; font-size: 22px; cursor: pointer; padding: 10px; width: 100%; transition: color 0.2s; }
        .nav-btn:hover { color: #ffffff; background: rgba(255,255,255,0.05); }
        .control-panel { margin-top: 15px; display: flex; gap: 10px; justify-content: center; max-width: 380px; margin-left: auto; margin-right: auto; }
        .control-input { padding: 8px; border-radius: 5px; border: none; width: 60%; font-size: 14px; color: black; }
        .control-btn { padding: 8px 15px; border: none; background: #1e90ff; color: white; border-radius: 5px; cursor: pointer; font-weight: bold; }
        .control-btn:hover { background: #3742fa; }
        .scroll-btn { background: #ffa502; }
        .scroll-btn:hover { background: #ff7f50; }
        .ui-element { position: absolute; box-sizing: border-box; display: flex; align-items: center; justify-content: center; font-size: 10px; overflow: hidden; word-break: break-all; padding: 2px; text-align: center; font-weight: bold; }
        .clickable-border { border: 1px solid #ffa502; background: rgba(255, 165, 2, 0.15); color: #d35400; }
        .editable-border { border: 1px solid #1e90ff; background: rgba(30, 144, 255, 0.15); color: #0984e3; }
        .text-only { border: 1px dashed #6f11d1; background: rgba(111, 17, 209, 0.05); color: #6f11d1; }
        .ui-element:hover { background: rgba(0,0,0,0.2); box-shadow: inset 0 0 5px rgba(0,0,0,0.5); }
    </style>
    <script>
        let currentPhoneWidth = 1080;
        let currentPhoneHeight = 2400;
        const WEB_WIDTH = 360;
        const WEB_HEIGHT = 690; 

        // स्क्रीन रिफ्रेश रेट को 500ms पर सेट किया ताकि बिना अटके तेज़ी से सिंक हो
        setInterval(async () => {
            try {
                let res = await fetch('/get_screen');
                let data = await res.json();
                
                if(data.active_app) {
                    document.getElementById('app-header').innerText = "Active App: " + data.active_app;
                }

                if (!data.visible_items) return;

                currentPhoneWidth = data.screen_width || 1080;
                currentPhoneHeight = data.screen_height || 2400;

                let screen = document.getElementById('screen-area');
                screen.innerHTML = ''; 

                let scaleX = WEB_WIDTH / currentPhoneWidth;
                let scaleY = WEB_HEIGHT / currentPhoneHeight;

                data.visible_items.forEach(item => {
                    let div = document.createElement('div');
                    div.className = 'ui-element';
                    
                    div.style.left = (item.exact_location.left * scaleX) + 'px';
                    div.style.top = (item.exact_location.top * scaleY) + 'px';
                    div.style.width = (item.width * scaleX) + 'px';
                    div.style.height = (item.height * scaleY) + 'px';
                    
                    let displayName = item.text_or_title || item.what_is_this.split('.').pop();
                    div.innerText = displayName;

                    if (item.can_click) div.classList.add('clickable-border');
                    else if (item.can_type) div.classList.add('editable-border');
                    else div.classList.add('text-only');

                    div.onclick = (e) => {
                        e.stopPropagation(); 
                        sendAdminAction('CLICK', item.click_x, item.click_y);
                    };
                    screen.appendChild(div);
                });
            } catch(e) {}
        }, 500);

        document.addEventListener('DOMContentLoaded', () => {
            document.getElementById('screen-area').addEventListener('click', function(event) {
                if(event.target !== this) return;
                let rect = this.getBoundingClientRect();
                let clickX = event.clientX - rect.left;
                let clickY = event.clientY - rect.top;
                
                let realX = clickX * (currentPhoneWidth / WEB_WIDTH);
                let realY = clickY * (currentPhoneHeight / WEB_HEIGHT);
                
                sendAdminAction('CLICK', realX, realY);
            });
        });

        function submitText() {
            let inputField = document.getElementById('text-input');
            if(inputField.value.trim() !== "") {
                sendAdminAction('TYPE', 0, 0, inputField.value);
                inputField.value = "";
            }
        }

        async function sendAdminAction(action, x=0, y=0, text="", direction="") {
            // फ्लास्क को ठीक उसी फॉर्मैट में डेटा भेजने के लिए जो उसे पसंद है
            let formData = new FormData();
            formData.append('action', action);
            formData.append('x', Math.round(x));
            formData.append('y', Math.round(y));
            formData.append('text', text);
            formData.append('direction', direction);

            // यह फ़ॉर्म डेटा सीधे बिना नोड के सीधे फ्लास्क इंजन में जाएगा
            await fetch('/send_command', {
                method: 'POST',
                body: JSON.stringify({ action: action, x: Math.round(x), y: Math.round(y), text: text, direction: direction }),
                headers: { 'Content-Type': 'application/json' }
            });
        }
    </script>
</head>
<body>
    <h2>लाइव स्क्रीन कंट्रोलर पैनल (फ्लास्क कोर इंजन)</h2>
    <div id="app-header">Connecting...</div>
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
            <button class="control-btn" onclick="submitText()">Send Text</button>
        </div>
        <div class="control-panel" style="margin-top: 5px;">
            <button class="control-btn scroll-btn" onclick="sendAdminAction('SCROLL', 0, 0, '', 'UP')">▲ Scroll Up</button>
            <button class="control-btn scroll-btn" onclick="sendAdminAction('SCROLL', 0, 0, '', 'DOWN')">▼ Scroll Down</button>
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
    global latest_screen_data
    latest_screen_data = request.json
    return jsonify({"status": "synced"})

@app.route('/get_screen')
def get_screen(): 
    return jsonify(latest_screen_data)

@app.route('/send_command', methods=['POST'])
def send_command():
    global pending_command
    # JSON और Form दोनों टाइप के डेटा सपोर्ट के लिए बैकअप लॉजिक
    if request.is_json:
        pending_command = request.json
    else:
        pending_command = request.form.to_dict()
    print(f"Flask Successfully Processed Click: {pending_command}")
    return jsonify({"status": "queued"})

@app.route('/get_command')
def get_command():
    global pending_command
    cmd = pending_command.copy()
    pending_command = {} 
    return jsonify(cmd)

if __name__ == '__main__':
    # इसे इसके ओरिजिनल डिफ़ॉल्ट पोर्ट 5000 पर वापस डाल दिया है
    app.run(host='0.0.0.0', port=5000, debug=False)
