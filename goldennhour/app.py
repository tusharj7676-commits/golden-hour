"""
Golden Hour: Smart Ambulance Routing & Green Corridor System
=============================================================
Flask backend with SQLite database, REST APIs, and mock simulation engine.
"""

import sqlite3
import json
import math
import random
import time
from datetime import datetime
from flask import Flask, render_template, jsonify, request, g

app = Flask(__name__)
app.config['SECRET_KEY'] = 'goldenhour-secret-2026'

DATABASE = 'database.db'

# ─── Mock Data Constants ──────────────────────────────────────────────────────

# Delhi-area coordinates for simulation
AMBULANCE_START = [28.6139, 77.2090]  # Central Delhi

HOSPITALS = [
    {
        "id": 1,
        "name": "AIIMS Trauma Centre",
        "lat": 28.5672,
        "lng": 77.2100,
        "beds_available": 12,
        "icu_available": 3,
        "status": "available",
        "distance_km": 5.2,
        "phone": "+91-11-2658-8500"
    },
    {
        "id": 2,
        "name": "Safdarjung Hospital",
        "lat": 28.5685,
        "lng": 77.2065,
        "beds_available": 8,
        "icu_available": 1,
        "status": "available",
        "distance_km": 5.8,
        "phone": "+91-11-2616-5060"
    },
    {
        "id": 3,
        "name": "Max Super Speciality",
        "lat": 28.5836,
        "lng": 77.2588,
        "beds_available": 20,
        "icu_available": 5,
        "status": "available",
        "distance_km": 6.1,
        "phone": "+91-11-2651-5050"
    },
    {
        "id": 4,
        "name": "Apollo Hospital",
        "lat": 28.5402,
        "lng": 77.2830,
        "beds_available": 15,
        "icu_available": 4,
        "status": "available",
        "distance_km": 9.3,
        "phone": "+91-11-2692-5858"
    },
    {
        "id": 5,
        "name": "Sir Ganga Ram Hospital",
        "lat": 28.6382,
        "lng": 77.1900,
        "beds_available": 0,
        "icu_available": 0,
        "status": "full",
        "distance_km": 3.5,
        "phone": "+91-11-2575-7575"
    }
]

# Pre-defined route waypoints (ambulance start -> AIIMS)
ROUTE_WAYPOINTS = [
    [28.6139, 77.2090],
    [28.6120, 77.2095],
    [28.6085, 77.2100],
    [28.6050, 77.2098],
    [28.6015, 77.2095],
    [28.5980, 77.2092],
    [28.5950, 77.2090],
    [28.5920, 77.2095],
    [28.5890, 77.2100],
    [28.5860, 77.2098],
    [28.5830, 77.2095],
    [28.5800, 77.2092],
    [28.5775, 77.2095],
    [28.5750, 77.2098],
    [28.5725, 77.2100],
    [28.5700, 77.2098],
    [28.5672, 77.2100]
]

# Alternate (longer) route for comparison
ROUTE_ALT_WAYPOINTS = [
    [28.6139, 77.2090],
    [28.6130, 77.2150],
    [28.6110, 77.2200],
    [28.6080, 77.2250],
    [28.6040, 77.2280],
    [28.6000, 77.2260],
    [28.5960, 77.2230],
    [28.5920, 77.2200],
    [28.5880, 77.2180],
    [28.5840, 77.2160],
    [28.5800, 77.2150],
    [28.5770, 77.2140],
    [28.5740, 77.2130],
    [28.5710, 77.2120],
    [28.5690, 77.2110],
    [28.5672, 77.2100]
]

# Traffic congestion data per segment (0.0 = free flow, 1.0 = fully congested)
TRAFFIC_DATA = {
    "optimal": [0.1, 0.05, 0.2, 0.15, 0.1, 0.3, 0.05, 0.1, 0.15, 0.2, 0.1, 0.05, 0.1, 0.15, 0.1, 0.05],
    "alternate": [0.3, 0.5, 0.7, 0.6, 0.4, 0.3, 0.5, 0.4, 0.6, 0.7, 0.5, 0.3, 0.4, 0.2, 0.3, 0.2]
}


# ─── In-Memory State ──────────────────────────────────────────────────────────

emergency_state = {
    "active": False,
    "started_at": None,
    "ambulance_id": "AMB-001",
    "driver_name": "Rajesh Kumar",
    "patient_info": "Unknown",
    "corridor_active": False,
    "corridor_activated_at": None,
    "current_position_index": 0,
    "target_hospital_id": 1,
    "hospital_alerted": False,
    "hospital_status": {},
    "alerts": [],
    "route_progress": 0
}


# ─── Database Helpers ─────────────────────────────────────────────────────────

def get_db():
    """Get database connection for current request context."""
    if 'db' not in g:
        g.db = sqlite3.connect(DATABASE)
        g.db.row_factory = sqlite3.Row
    return g.db


@app.teardown_appcontext
def close_db(exception):
    """Close database connection at end of request."""
    db = g.pop('db', None)
    if db is not None:
        db.close()


def init_db():
    """Initialize database with schema and mock data."""
    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()

    # Create tables
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS hospitals (
            id INTEGER PRIMARY KEY,
            name TEXT NOT NULL,
            lat REAL NOT NULL,
            lng REAL NOT NULL,
            beds_available INTEGER DEFAULT 0,
            icu_available INTEGER DEFAULT 0,
            status TEXT DEFAULT 'available',
            distance_km REAL DEFAULT 0,
            phone TEXT
        )
    ''')

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS ambulances (
            id TEXT PRIMARY KEY,
            driver_name TEXT,
            vehicle_number TEXT,
            status TEXT DEFAULT 'idle',
            lat REAL,
            lng REAL,
            current_emergency_id INTEGER
        )
    ''')

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS emergencies (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ambulance_id TEXT,
            hospital_id INTEGER,
            patient_info TEXT,
            started_at TEXT,
            ended_at TEXT,
            corridor_activated INTEGER DEFAULT 0,
            status TEXT DEFAULT 'active'
        )
    ''')

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS alerts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            type TEXT,
            message TEXT,
            timestamp TEXT,
            emergency_id INTEGER
        )
    ''')

    # Seed hospital data
    cursor.execute("SELECT COUNT(*) FROM hospitals")
    if cursor.fetchone()[0] == 0:
        for h in HOSPITALS:
            cursor.execute(
                "INSERT INTO hospitals (id, name, lat, lng, beds_available, icu_available, status, distance_km, phone) VALUES (?,?,?,?,?,?,?,?,?)",
                (h['id'], h['name'], h['lat'], h['lng'], h['beds_available'], h['icu_available'], h['status'], h['distance_km'], h['phone'])
            )

    # Seed ambulance data
    cursor.execute("SELECT COUNT(*) FROM ambulances")
    if cursor.fetchone()[0] == 0:
        cursor.execute(
            "INSERT INTO ambulances (id, driver_name, vehicle_number, status, lat, lng) VALUES (?,?,?,?,?,?)",
            ("AMB-001", "Rajesh Kumar", "DL-01-AB-1234", "idle", AMBULANCE_START[0], AMBULANCE_START[1])
        )

    conn.commit()
    conn.close()


# ─── Utility Functions ────────────────────────────────────────────────────────

def haversine(lat1, lng1, lat2, lng2):
    """Calculate distance between two GPS coordinates in km."""
    R = 6371  # Earth's radius in km
    dlat = math.radians(lat2 - lat1)
    dlng = math.radians(lng2 - lng1)
    a = math.sin(dlat/2)**2 + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(dlng/2)**2
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1-a))
    return R * c


def calculate_route_distance(waypoints):
    """Calculate total distance of a route in km."""
    total = 0
    for i in range(len(waypoints) - 1):
        total += haversine(waypoints[i][0], waypoints[i][1], waypoints[i+1][0], waypoints[i+1][1])
    return round(total, 2)


def calculate_eta(waypoints, traffic, avg_speed_kmh=60):
    """Calculate estimated time of arrival considering traffic."""
    total_time = 0  # in minutes
    for i in range(len(waypoints) - 1):
        segment_dist = haversine(waypoints[i][0], waypoints[i][1], waypoints[i+1][0], waypoints[i+1][1])
        congestion = traffic[i] if i < len(traffic) else 0.1
        # Reduce speed based on congestion factor
        effective_speed = avg_speed_kmh * (1 - congestion * 0.7)
        effective_speed = max(effective_speed, 10)  # minimum 10 km/h
        segment_time = (segment_dist / effective_speed) * 60  # convert to minutes
        total_time += segment_time
    return round(total_time, 1)


def add_alert(alert_type, message):
    """Add an alert to the emergency state."""
    alert = {
        "type": alert_type,
        "message": message,
        "timestamp": datetime.now().strftime("%H:%M:%S")
    }
    emergency_state["alerts"].insert(0, alert)
    # Keep only last 20 alerts
    emergency_state["alerts"] = emergency_state["alerts"][:20]
    return alert


# ─── Page Routes ──────────────────────────────────────────────────────────────

@app.route('/')
def index():
    """Landing page with system overview."""
    return render_template('index.html')


@app.route('/driver')
def driver_dashboard():
    """Ambulance driver dashboard with map and controls."""
    return render_template('driver.html')


@app.route('/hospital')
def hospital_panel():
    """Hospital coordination panel."""
    return render_template('hospital.html')


@app.route('/control')
def control_center():
    """Admin control center dashboard."""
    return render_template('control.html')


# ─── API Routes ───────────────────────────────────────────────────────────────

@app.route('/api/status')
def api_status():
    """Get current system status."""
    return jsonify({
        "emergency_active": emergency_state["active"],
        "ambulance_id": emergency_state["ambulance_id"],
        "driver_name": emergency_state["driver_name"],
        "corridor_active": emergency_state["corridor_active"],
        "hospital_alerted": emergency_state["hospital_alerted"],
        "target_hospital_id": emergency_state["target_hospital_id"],
        "route_progress": emergency_state["route_progress"],
        "current_position_index": emergency_state["current_position_index"],
        "started_at": emergency_state["started_at"],
        "corridor_activated_at": emergency_state["corridor_activated_at"]
    })


@app.route('/api/emergency/start', methods=['POST'])
def start_emergency():
    """Start a new emergency session."""
    if emergency_state["active"]:
        return jsonify({"error": "Emergency already active"}), 400

    data = request.get_json() or {}
    emergency_state["active"] = True
    emergency_state["started_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    emergency_state["patient_info"] = data.get("patient_info", "Critical — Road Accident")
    emergency_state["corridor_active"] = False
    emergency_state["corridor_activated_at"] = None
    emergency_state["current_position_index"] = 0
    emergency_state["hospital_alerted"] = False
    emergency_state["hospital_status"] = {}
    emergency_state["route_progress"] = 0
    emergency_state["alerts"] = []

    # Reset hospitals to available
    db = get_db()
    db.execute("UPDATE hospitals SET status = 'available' WHERE status = 'preparing'")
    db.execute("UPDATE hospitals SET status = 'full' WHERE beds_available = 0")
    db.commit()

    add_alert("emergency", "🚨 Emergency activated — AMB-001 dispatched")
    add_alert("route", "📍 Route calculated — Heading to AIIMS Trauma Centre")

    return jsonify({
        "success": True,
        "message": "Emergency started",
        "ambulance_id": "AMB-001",
        "started_at": emergency_state["started_at"]
    })


@app.route('/api/emergency/end', methods=['POST'])
def end_emergency():
    """End current emergency session."""
    if not emergency_state["active"]:
        return jsonify({"error": "No active emergency"}), 400

    emergency_state["active"] = False
    emergency_state["corridor_active"] = False
    emergency_state["route_progress"] = 100
    emergency_state["current_position_index"] = 0

    # Reset hospital statuses
    db = get_db()
    db.execute("UPDATE hospitals SET status = 'available' WHERE status = 'preparing'")
    db.execute("UPDATE hospitals SET status = 'full' WHERE beds_available = 0")
    db.commit()

    add_alert("success", "✅ Emergency completed — Patient delivered")

    return jsonify({"success": True, "message": "Emergency ended"})


@app.route('/api/corridor/activate', methods=['POST'])
def activate_corridor():
    """Activate the virtual green corridor."""
    if not emergency_state["active"]:
        return jsonify({"error": "No active emergency"}), 400

    if emergency_state["corridor_active"]:
        return jsonify({"error": "Corridor already active"}), 400

    emergency_state["corridor_active"] = True
    emergency_state["corridor_activated_at"] = datetime.now().strftime("%H:%M:%S")

    add_alert("corridor", "🟢 Green Corridor ACTIVATED")
    add_alert("corridor", "🚦 Traffic signals cleared ahead on route")
    add_alert("corridor", "📢 Traffic authorities notified — Route priority enabled")

    return jsonify({
        "success": True,
        "message": "Green Corridor activated",
        "activated_at": emergency_state["corridor_activated_at"]
    })


@app.route('/api/corridor/deactivate', methods=['POST'])
def deactivate_corridor():
    """Deactivate the green corridor."""
    emergency_state["corridor_active"] = False
    add_alert("info", "🔴 Green Corridor deactivated")
    return jsonify({"success": True})


@app.route('/api/route')
def get_route():
    """
    Get optimized route with comparison data.
    Mock route optimization: compares two routes and returns the faster one.
    """
    optimal_distance = calculate_route_distance(ROUTE_WAYPOINTS)
    alt_distance = calculate_route_distance(ROUTE_ALT_WAYPOINTS)

    optimal_eta = calculate_eta(ROUTE_WAYPOINTS, TRAFFIC_DATA["optimal"])
    alt_eta = calculate_eta(ROUTE_ALT_WAYPOINTS, TRAFFIC_DATA["alternate"])

    time_saved = round(alt_eta - optimal_eta, 1)

    return jsonify({
        "optimal_route": {
            "waypoints": ROUTE_WAYPOINTS,
            "distance_km": optimal_distance,
            "eta_minutes": optimal_eta,
            "traffic_level": "low",
            "label": "Via Aurobindo Marg (Optimized)"
        },
        "alternate_route": {
            "waypoints": ROUTE_ALT_WAYPOINTS,
            "distance_km": alt_distance,
            "eta_minutes": alt_eta,
            "traffic_level": "high",
            "label": "Via Ring Road (Congested)"
        },
        "time_saved_minutes": time_saved,
        "optimization_score": round(random.uniform(87, 96), 1)
    })


@app.route('/api/tracking')
def get_tracking():
    """
    Get current ambulance position.
    Simulates movement by advancing position index.
    """
    if not emergency_state["active"]:
        return jsonify({
            "active": False,
            "position": AMBULANCE_START,
            "progress": 0,
            "heading": 0
        })

    # Advance position along route
    idx = emergency_state["current_position_index"]
    max_idx = len(ROUTE_WAYPOINTS) - 1

    if idx < max_idx:
        emergency_state["current_position_index"] = idx + 1
        emergency_state["route_progress"] = round((idx + 1) / max_idx * 100, 1)

    current_pos = ROUTE_WAYPOINTS[min(idx, max_idx)]

    # Calculate heading (direction of movement)
    heading = 0
    if idx < max_idx:
        next_pos = ROUTE_WAYPOINTS[idx + 1]
        heading = math.degrees(math.atan2(next_pos[1] - current_pos[1], next_pos[0] - current_pos[0]))

    # Calculate remaining distance and ETA
    remaining_waypoints = ROUTE_WAYPOINTS[min(idx, max_idx):]
    remaining_distance = calculate_route_distance(remaining_waypoints)
    remaining_traffic = TRAFFIC_DATA["optimal"][min(idx, len(TRAFFIC_DATA["optimal"])-1):]
    remaining_eta = calculate_eta(remaining_waypoints, remaining_traffic)

    return jsonify({
        "active": True,
        "position": current_pos,
        "progress": emergency_state["route_progress"],
        "heading": heading,
        "remaining_distance_km": remaining_distance,
        "remaining_eta_minutes": remaining_eta,
        "speed_kmh": round(random.uniform(45, 75), 1),
        "corridor_active": emergency_state["corridor_active"]
    })


@app.route('/api/hospitals')
def get_hospitals():
    """Get all hospitals with current status."""
    db = get_db()
    rows = db.execute("SELECT * FROM hospitals ORDER BY distance_km ASC").fetchall()
    hospitals = []
    for row in rows:
        hospitals.append({
            "id": row["id"],
            "name": row["name"],
            "lat": row["lat"],
            "lng": row["lng"],
            "beds_available": row["beds_available"],
            "icu_available": row["icu_available"],
            "status": row["status"],
            "distance_km": row["distance_km"],
            "phone": row["phone"]
        })
    return jsonify(hospitals)


@app.route('/api/hospital/alert', methods=['POST'])
def alert_hospital():
    """Send alert to a specific hospital."""
    data = request.get_json() or {}
    hospital_id = data.get("hospital_id", 1)

    db = get_db()
    hospital = db.execute("SELECT * FROM hospitals WHERE id = ?", (hospital_id,)).fetchone()

    if not hospital:
        return jsonify({"error": "Hospital not found"}), 404

    if hospital["status"] == "full":
        return jsonify({"error": "Hospital is full"}), 400

    # Update hospital status to preparing
    db.execute("UPDATE hospitals SET status = 'preparing' WHERE id = ?", (hospital_id,))
    db.commit()

    emergency_state["hospital_alerted"] = True
    emergency_state["target_hospital_id"] = hospital_id

    add_alert("hospital", f"🏥 Alert sent to {hospital['name']}")
    add_alert("hospital", f"🛏️ Hospital preparing — {hospital['beds_available']} beds, {hospital['icu_available']} ICU available")

    return jsonify({
        "success": True,
        "message": f"Alert sent to {hospital['name']}",
        "hospital_name": hospital["name"],
        "status": "preparing"
    })


@app.route('/api/traffic')
def get_traffic():
    """Get simulated traffic data for the route."""
    # Generate slightly varying traffic each request
    current_traffic = []
    for base in TRAFFIC_DATA["optimal"]:
        variation = random.uniform(-0.05, 0.05)
        current_traffic.append(round(max(0, min(1, base + variation)), 2))

    return jsonify({
        "segments": current_traffic,
        "average_congestion": round(sum(current_traffic) / len(current_traffic), 2),
        "congestion_level": "low" if sum(current_traffic)/len(current_traffic) < 0.3 else "moderate",
        "updated_at": datetime.now().strftime("%H:%M:%S")
    })


@app.route('/api/alerts')
def get_alerts():
    """Get recent alert messages."""
    return jsonify(emergency_state["alerts"])


@app.route('/api/ambulances')
def get_ambulances():
    """Get all ambulance data."""
    idx = emergency_state["current_position_index"]
    current_pos = ROUTE_WAYPOINTS[min(idx, len(ROUTE_WAYPOINTS) - 1)] if emergency_state["active"] else AMBULANCE_START

    return jsonify([{
        "id": "AMB-001",
        "driver_name": "Rajesh Kumar",
        "vehicle_number": "DL-01-AB-1234",
        "status": "en_route" if emergency_state["active"] else "idle",
        "lat": current_pos[0],
        "lng": current_pos[1],
        "corridor_active": emergency_state["corridor_active"]
    }])


# ─── Application Entry Point ─────────────────────────────────────────────────

if __name__ == '__main__':
    init_db()
    print("\n" + "="*60)
    print("  [+] Golden Hour - Smart Ambulance Routing System")
    print("="*60)
    print("  Dashboard:  http://127.0.0.1:5000/")
    print("  Driver:     http://127.0.0.1:5000/driver")
    print("  Hospital:   http://127.0.0.1:5000/hospital")
    print("  Control:    http://127.0.0.1:5000/control")
    print("="*60 + "\n")
    app.run(debug=True, port=5000)
