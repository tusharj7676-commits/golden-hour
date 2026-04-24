/* Golden Hour — Control Center */
let controlMap, ctrlAmbMarker, ctrlRouteLine;
let ctrlTrackInterval = null;

document.addEventListener('DOMContentLoaded', () => {
    controlMap = createDarkMap('control-map', [28.5900, 77.2100], 13);
    setTimeout(() => controlMap.invalidateSize(), 200);
    updateClock();
    setInterval(updateClock, 1000);
    ctrlTrackInterval = setInterval(pollAll, 2500);
    pollAll();
    loadHospitalList();
});

function updateClock() {
    const now = new Date();
    document.getElementById('clock-time').textContent = now.toLocaleTimeString('en-IN', { hour12: false });
}

function pollAll() {
    // Status
    fetch('/api/status').then(r => r.json()).then(data => {
        const chip = document.getElementById('ctrl-status-chip');
        if (data.emergency_active) {
            chip.className = 'status-chip emergency';
            chip.textContent = 'EMERGENCY';
        } else {
            chip.className = 'status-chip idle';
            chip.textContent = 'IDLE';
        }
        // Corridor
        const icon = document.getElementById('ctrl-corridor-icon');
        const text = document.getElementById('ctrl-corridor-text');
        const sub = document.getElementById('ctrl-corridor-sub');
        if (data.corridor_active) {
            icon.className = 'corridor-icon-large active';
            text.className = 'corridor-status-text active';
            text.textContent = 'ACTIVE';
            sub.textContent = 'Activated at ' + (data.corridor_activated_at || '—');
        } else {
            icon.className = 'corridor-icon-large inactive';
            text.className = 'corridor-status-text';
            text.textContent = 'INACTIVE';
            sub.textContent = 'No active corridor';
        }
        // Progress
        const pct = data.route_progress || 0;
        document.getElementById('ctrl-progress-bar').style.width = pct + '%';
        document.getElementById('ctrl-progress-pct').textContent = Math.round(pct) + '%';
    }).catch(() => {});

    // Tracking
    fetch('/api/tracking').then(r => r.json()).then(data => {
        if (data.active) {
            const pos = data.position;
            if (!ctrlAmbMarker) {
                const icon = L.divIcon({
                    className: 'ambulance-icon',
                    html: '<div style="width:14px;height:14px;background:#ef4444;border:2px solid #fff;border-radius:50%;box-shadow:0 0 10px rgba(239,68,68,.5)"></div>',
                    iconSize: [14, 14], iconAnchor: [7, 7]
                });
                ctrlAmbMarker = L.marker(pos, { icon }).addTo(controlMap);
            } else {
                ctrlAmbMarker.setLatLng(pos);
            }
            document.getElementById('ctrl-speed').textContent = Math.round(data.speed_kmh) + ' km/h';
            document.getElementById('ctrl-eta').textContent = data.remaining_eta_minutes + ' min';
            // Draw route if not drawn
            if (!ctrlRouteLine) {
                fetch('/api/route').then(r => r.json()).then(rd => {
                    ctrlRouteLine = L.polyline(rd.optimal_route.waypoints, {
                        color: '#22c55e', weight: 3, opacity: 0.7
                    }).addTo(controlMap);
                    controlMap.fitBounds(ctrlRouteLine.getBounds(), { padding: [30, 30] });
                });
            }
        } else {
            document.getElementById('ctrl-speed').textContent = '— km/h';
            document.getElementById('ctrl-eta').textContent = '—';
            if (ctrlAmbMarker) { controlMap.removeLayer(ctrlAmbMarker); ctrlAmbMarker = null; }
            if (ctrlRouteLine) { controlMap.removeLayer(ctrlRouteLine); ctrlRouteLine = null; }
        }
    }).catch(() => {});

    // Alerts
    fetch('/api/alerts').then(r => r.json()).then(alerts => {
        const timeline = document.getElementById('ctrl-alerts-timeline');
        if (alerts.length === 0) {
            timeline.innerHTML = '<div class="timeline-empty"><svg width="32" height="32" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5"><circle cx="12" cy="12" r="10"/><line x1="12" y1="8" x2="12" y2="12"/><line x1="12" y1="16" x2="12.01" y2="16"/></svg><span>No events yet</span></div>';
            return;
        }
        timeline.innerHTML = alerts.map(a =>
            `<div class="alert-item"><span class="alert-time">${a.timestamp}</span><span class="alert-msg">${a.message}</span></div>`
        ).join('');
    }).catch(() => {});

    loadHospitalList();
}

function loadHospitalList() {
    fetch('/api/hospitals').then(r => r.json()).then(hospitals => {
        const list = document.getElementById('ctrl-hospital-list');
        list.innerHTML = hospitals.map(h => {
            const color = h.status === 'full' ? 'var(--red)' : h.status === 'preparing' ? 'var(--blue)' : 'var(--green)';
            return `<div class="hospital-list-item">
                <span class="hospital-item-name" style="color:${color}">● ${h.name}</span>
                <span class="hospital-item-beds">${h.beds_available} beds · ${h.icu_available} ICU</span>
            </div>`;
        }).join('');
    }).catch(() => {});
}
