/* Golden Hour — Driver Dashboard */
let driverMap, ambulanceMarker, routeLine, altRouteLine, hospitalMarkers = [];
let trackingInterval = null;

document.addEventListener('DOMContentLoaded', () => {
    driverMap = createDarkMap('driver-map', [28.5900, 77.2100], 13);
    setTimeout(() => driverMap.invalidateSize(), 200);
    loadHospitals();
    checkExistingEmergency();
});

function loadHospitals() {
    fetch('/api/hospitals').then(r => r.json()).then(hospitals => {
        hospitals.forEach(h => {
            const color = h.status === 'full' ? '#ef4444' : '#3b82f6';
            const marker = L.circleMarker([h.lat, h.lng], {
                radius: 8, fillColor: color, fillOpacity: 0.8,
                color: '#fff', weight: 1
            }).addTo(driverMap).bindPopup(`<b>${h.name}</b><br>Beds: ${h.beds_available} | ICU: ${h.icu_available}`);
            hospitalMarkers.push(marker);
        });
    });
}

function checkExistingEmergency() {
    fetch('/api/status').then(r => r.json()).then(data => {
        if (data.emergency_active) activateUI(data);
    });
}

async function startEmergency() {
    try {
        const data = await apiCall('/api/emergency/start', {
            method: 'POST', headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ patient_info: 'Critical — Road Accident' })
        });
        showToast('🚨 Emergency started!', 'success');
        activateUI(data);
        loadRoute();
    } catch (e) {}
}

async function endEmergency() {
    try {
        await apiCall('/api/emergency/end', { method: 'POST' });
        showToast('✅ Emergency ended', 'success');
        deactivateUI();
    } catch (e) {}
}

function activateUI() {
    document.getElementById('btn-start-emergency').style.display = 'none';
    document.getElementById('btn-end-emergency').style.display = 'flex';
    document.getElementById('route-optimization-card').style.display = 'block';
    document.getElementById('corridor-card').style.display = 'block';
    document.getElementById('progress-card').style.display = 'block';
    document.getElementById('route-info-overlay').style.display = 'block';
    document.getElementById('speed-display').style.display = 'block';
    const ind = document.getElementById('emergency-indicator');
    ind.classList.add('active');
    ind.querySelector('span').textContent = 'ACTIVE';
    loadRoute();
    startTracking();
    alertHospital();
}

function deactivateUI() {
    document.getElementById('btn-start-emergency').style.display = 'flex';
    document.getElementById('btn-end-emergency').style.display = 'none';
    document.getElementById('route-optimization-card').style.display = 'none';
    document.getElementById('corridor-card').style.display = 'none';
    document.getElementById('progress-card').style.display = 'none';
    document.getElementById('route-info-overlay').style.display = 'none';
    document.getElementById('corridor-status-overlay').style.display = 'none';
    document.getElementById('speed-display').style.display = 'none';
    const ind = document.getElementById('emergency-indicator');
    ind.classList.remove('active');
    ind.querySelector('span').textContent = 'IDLE';
    if (trackingInterval) clearInterval(trackingInterval);
    if (routeLine) driverMap.removeLayer(routeLine);
    if (altRouteLine) driverMap.removeLayer(altRouteLine);
    if (ambulanceMarker) driverMap.removeLayer(ambulanceMarker);
}

function loadRoute() {
    fetch('/api/route').then(r => r.json()).then(data => {
        const opt = data.optimal_route;
        const alt = data.alternate_route;
        if (altRouteLine) driverMap.removeLayer(altRouteLine);
        altRouteLine = L.polyline(alt.waypoints, { color: '#ef4444', weight: 3, opacity: 0.3, dashArray: '8,8' }).addTo(driverMap);
        if (routeLine) driverMap.removeLayer(routeLine);
        routeLine = L.polyline(opt.waypoints, { color: '#22c55e', weight: 4, opacity: 0.9 }).addTo(driverMap);
        driverMap.fitBounds(routeLine.getBounds(), { padding: [40, 40] });
        document.getElementById('route-distance').textContent = opt.distance_km;
        document.getElementById('route-eta').textContent = opt.eta_minutes;
        document.getElementById('route-saved').textContent = data.time_saved_minutes;
        document.getElementById('route-label').textContent = opt.label;
        document.getElementById('optimal-detail').textContent = `${opt.distance_km} km · ${opt.eta_minutes} min`;
        document.getElementById('alternate-detail').textContent = `${alt.distance_km} km · ${alt.eta_minutes} min`;
        const score = data.optimization_score;
        document.getElementById('optimization-score').textContent = score + '%';
        const circle = document.getElementById('optimization-circle');
        const offset = 264 - (264 * score / 100);
        circle.style.strokeDashoffset = offset;
    });
}

function startTracking() {
    if (trackingInterval) clearInterval(trackingInterval);
    trackingInterval = setInterval(updateTracking, 2000);
    updateTracking();
}

function updateTracking() {
    fetch('/api/tracking').then(r => r.json()).then(data => {
        if (!data.active) return;
        const pos = data.position;
        if (!ambulanceMarker) {
            const icon = L.divIcon({
                className: 'ambulance-icon',
                html: '<div style="width:16px;height:16px;background:#ef4444;border:3px solid #fff;border-radius:50%;box-shadow:0 0 12px rgba(239,68,68,.6)"></div>',
                iconSize: [16, 16], iconAnchor: [8, 8]
            });
            ambulanceMarker = L.marker(pos, { icon }).addTo(driverMap);
        } else {
            ambulanceMarker.setLatLng(pos);
        }
        document.getElementById('current-speed').textContent = Math.round(data.speed_kmh);
        document.getElementById('route-eta').textContent = data.remaining_eta_minutes;
        document.getElementById('route-distance').textContent = data.remaining_distance_km;
        document.getElementById('route-progress-bar').style.width = data.progress + '%';
        document.getElementById('progress-percent').textContent = Math.round(data.progress) + '%';
        if (data.progress >= 100) {
            clearInterval(trackingInterval);
            showToast('🏥 Arrived at hospital!', 'success');
        }
    });
}

async function activateCorridor() {
    try {
        await apiCall('/api/corridor/activate', { method: 'POST' });
        showToast('🟢 Green Corridor activated!', 'success');
        document.getElementById('corridor-status-overlay').style.display = 'block';
        const btn = document.getElementById('btn-activate-corridor');
        btn.classList.add('active');
        btn.textContent = '✓ CORRIDOR ACTIVE';
        document.getElementById('corridor-signals').style.display = 'block';
        if (routeLine) routeLine.setStyle({ color: '#22c55e', weight: 6, opacity: 1 });
    } catch (e) {}
}

function alertHospital() {
    apiCall('/api/hospital/alert', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ hospital_id: 1 })
    }).then(() => showToast('🏥 Hospital alerted', 'success')).catch(() => {});
}
