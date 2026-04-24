/* Golden Hour — Hospital Coordination Panel */
let hospitalPollInterval = null;

document.addEventListener('DOMContentLoaded', () => {
    loadHospitals();
    hospitalPollInterval = setInterval(pollStatus, 3000);
    pollStatus();
});

function loadHospitals() {
    fetch('/api/hospitals').then(r => r.json()).then(hospitals => {
        const grid = document.getElementById('hospital-grid');
        grid.innerHTML = '';
        hospitals.forEach(h => {
            const card = document.createElement('div');
            card.className = `hospital-card ${h.status}`;
            card.id = `hospital-card-${h.id}`;
            card.innerHTML = `
                <div class="hospital-card-header">
                    <span class="hospital-name">${h.name}</span>
                    <span class="hospital-status ${h.status}">${h.status.toUpperCase()}</span>
                </div>
                <div class="hospital-stats">
                    <div class="hospital-stat">
                        <span class="hospital-stat-value">${h.beds_available}</span>
                        <span class="hospital-stat-label">Beds</span>
                    </div>
                    <div class="hospital-stat">
                        <span class="hospital-stat-value">${h.icu_available}</span>
                        <span class="hospital-stat-label">ICU</span>
                    </div>
                    <div class="hospital-stat">
                        <span class="hospital-stat-value">${h.distance_km}</span>
                        <span class="hospital-stat-label">km</span>
                    </div>
                </div>
                <div class="hospital-actions">
                    <button class="btn-alert-hospital" id="btn-alert-${h.id}" onclick="sendAlert(${h.id})" ${h.status === 'full' ? 'disabled style="opacity:.4;pointer-events:none"' : ''}>
                        ${h.status === 'preparing' ? '✓ Alert Sent' : 'Send Alert'}
                    </button>
                </div>
                <div style="margin-top:10px;font-size:11px;color:var(--text3)">📞 ${h.phone}</div>
            `;
            grid.appendChild(card);
        });
    });
}

async function sendAlert(hospitalId) {
    try {
        const data = await apiCall('/api/hospital/alert', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ hospital_id: hospitalId })
        });
        showToast(`🏥 ${data.hospital_name} alerted!`, 'success');
        loadHospitals();
    } catch (e) {}
}

function pollStatus() {
    fetch('/api/status').then(r => r.json()).then(data => {
        const alert = document.getElementById('incoming-alert');
        const banner = document.getElementById('ambulance-banner');
        if (data.emergency_active) {
            alert.style.display = 'flex';
            banner.style.display = 'block';
            // Update banner with tracking data
            fetch('/api/tracking').then(r => r.json()).then(t => {
                if (t.active) {
                    document.getElementById('banner-eta').textContent = t.remaining_eta_minutes + ' min';
                    document.getElementById('banner-distance').textContent = t.remaining_distance_km + ' km';
                    document.getElementById('banner-progress-bar').style.width = t.progress + '%';
                }
            });
        } else {
            alert.style.display = 'none';
            banner.style.display = 'none';
        }
    }).catch(() => {});
    // Refresh hospital cards
    loadHospitals();
}
