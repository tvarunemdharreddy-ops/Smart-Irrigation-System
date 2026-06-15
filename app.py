# ============================================================
#  Task 2 — Smart Irrigation System (IoT Simulation)
#  Tech: Python, Flask, ESP8266 simulation
#  Features: Soil moisture monitoring, auto pump control,
#            temperature/humidity tracking, live dashboard,
#            sensor history logs, alert system
# ============================================================

from flask import Flask, render_template, jsonify, request, redirect, url_for
import random
import math
import json
import os
import datetime
import time

app = Flask(__name__)
app.secret_key = 'smart_irrigation_2024'

# ════════════════════════════════════════════
#  SENSOR SIMULATION ENGINE
#  Mimics ESP8266 + Soil Moisture + DHT11
# ════════════════════════════════════════════

# Global system state (simulates hardware registers)
system_state = {
    'moisture'    : 45.0,   # %  — starts dry to trigger pump
    'temperature' : 28.0,   # °C
    'humidity'    : 60.0,   # %
    'pump_on'     : False,
    'mode'        : 'auto', # 'auto' or 'manual'
    'threshold_low' : 50,   # pump ON  below this
    'threshold_high': 56,   # pump OFF above this
    'uptime'      : 0,      # seconds since start
    'alerts'      : [],
    'history'     : [],     # last 50 readings
    'pump_cycles' : 0,
    'water_saved' : 0.0,    # litres (simulated)
    'start_time'  : time.time()
}

def simulate_sensors():
    """Simulate realistic sensor readings from ESP8266 NodeMCU."""
    state = system_state

    # Update uptime
    state['uptime'] = int(time.time() - state['start_time'])

    # ── Moisture simulation ──
    # If pump is ON → moisture rises gradually
    # If pump is OFF → moisture drops slowly (evaporation)
    if state['pump_on']:
        delta = random.uniform(0.8, 1.5)   # rising fast
        state['moisture'] = min(100, state['moisture'] + delta)
        state['water_saved'] += 0.05       # 50ml per tick
    else:
        delta = random.uniform(0.1, 0.4)   # drying slowly
        state['moisture'] = max(0, state['moisture'] - delta)

    # Add some sensor noise (like real analog sensors)
    state['moisture'] += random.uniform(-0.5, 0.5)
    state['moisture'] = round(max(0, min(100, state['moisture'])), 1)

    # ── Temperature simulation (day cycle) ──
    hour = datetime.datetime.now().hour
    base_temp = 28 + 8 * math.sin((hour - 6) * math.pi / 12)
    state['temperature'] = round(base_temp + random.uniform(-1, 1), 1)

    # ── Humidity simulation (inverse of temp) ──
    state['humidity'] = round(75 - (state['temperature'] - 20) * 1.2
                              + random.uniform(-2, 2), 1)
    state['humidity'] = max(20, min(100, state['humidity']))

    # ── Auto pump control (like the .ino code) ──
    if state['mode'] == 'auto':
        prev_pump = state['pump_on']
        if state['moisture'] < state['threshold_low']:
            state['pump_on'] = True
        elif state['moisture'] > state['threshold_high']:
            state['pump_on'] = False
        # Count pump activation cycles
        if state['pump_on'] and not prev_pump:
            state['pump_cycles'] += 1

    # ── Generate alerts ──
    state['alerts'] = []
    if state['moisture'] < 20:
        state['alerts'].append({'type': 'danger',  'msg': '🚨 CRITICAL: Soil extremely dry! Moisture < 20%'})
    elif state['moisture'] < 35:
        state['alerts'].append({'type': 'warning', 'msg': '⚠️ WARNING: Low soil moisture. Pump activating.'})
    if state['temperature'] > 40:
        state['alerts'].append({'type': 'danger',  'msg': '🌡️ HIGH TEMP: Temperature exceeds 40°C!'})
    if state['humidity'] < 30:
        state['alerts'].append({'type': 'warning', 'msg': '💧 LOW HUMIDITY: Consider misting crops.'})
    if state['moisture'] > 85:
        state['alerts'].append({'type': 'info',    'msg': '✅ Soil moisture is optimal. Pump OFF.'})

    # ── Save to history (last 60 readings) ──
    state['history'].append({
        'time'        : datetime.datetime.now().strftime('%H:%M:%S'),
        'moisture'    : state['moisture'],
        'temperature' : state['temperature'],
        'humidity'    : state['humidity'],
        'pump'        : state['pump_on']
    })
    if len(state['history']) > 60:
        state['history'].pop(0)

    return state

# ════════════════════════════════════════════
#  ROUTES
# ════════════════════════════════════════════

@app.route('/')
def index():
    return render_template('dashboard.html')

@app.route('/api/sensors')
def api_sensors():
    """Live sensor data — called every 2 seconds by dashboard JS."""
    data = simulate_sensors()
    return jsonify({
        'moisture'    : data['moisture'],
        'temperature' : data['temperature'],
        'humidity'    : data['humidity'],
        'pump_on'     : data['pump_on'],
        'mode'        : data['mode'],
        'threshold_low'  : data['threshold_low'],
        'threshold_high' : data['threshold_high'],
        'alerts'      : data['alerts'],
        'pump_cycles' : data['pump_cycles'],
        'water_saved' : round(data['water_saved'], 2),
        'uptime'      : data['uptime'],
        'time'        : datetime.datetime.now().strftime('%H:%M:%S'),
        'history'     : data['history'][-20:]   # last 20 for chart
    })

@app.route('/api/pump', methods=['POST'])
def api_pump():
    """Manual pump toggle."""
    action = request.json.get('action', 'toggle')
    system_state['mode'] = 'manual'
    if action == 'on':
        system_state['pump_on'] = True
        system_state['pump_cycles'] += 1
    elif action == 'off':
        system_state['pump_on'] = False
    return jsonify({'pump_on': system_state['pump_on'], 'mode': 'manual'})

@app.route('/api/mode', methods=['POST'])
def api_mode():
    """Switch between auto and manual mode."""
    mode = request.json.get('mode', 'auto')
    system_state['mode'] = mode
    return jsonify({'mode': mode})

@app.route('/api/threshold', methods=['POST'])
def api_threshold():
    """Update moisture thresholds."""
    low  = request.json.get('low',  50)
    high = request.json.get('high', 56)
    system_state['threshold_low']  = int(low)
    system_state['threshold_high'] = int(high)
    return jsonify({'threshold_low': low, 'threshold_high': high})

@app.route('/api/reset', methods=['POST'])
def api_reset():
    """Reset statistics."""
    system_state['pump_cycles'] = 0
    system_state['water_saved'] = 0.0
    system_state['start_time']  = time.time()
    system_state['history']     = []
    return jsonify({'status': 'reset'})

@app.route('/history')
def history():
    return render_template('history.html', history=system_state['history'])

@app.route('/settings')
def settings():
    return render_template('settings.html', state=system_state)

if __name__ == '__main__':
    # Pre-populate some history
    for _ in range(15):
        simulate_sensors()
    print("=" * 55)
    print("  SMART IRRIGATION SYSTEM — IoT Dashboard")
    print("=" * 55)
    print("  Open browser at: http://127.0.0.1:5000")
    print("  Press Ctrl+C to stop")
    print("=" * 55)
    app.run(debug=True, host='0.0.0.0', port=5000)