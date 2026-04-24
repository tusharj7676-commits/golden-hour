/* Golden Hour — Shared Utilities */

function showToast(message, type = 'info') {
    const container = document.getElementById('toast-container');
    const toast = document.createElement('div');
    toast.className = `toast ${type}`;
    toast.textContent = message;
    container.appendChild(toast);
    setTimeout(() => { toast.style.opacity = '0'; setTimeout(() => toast.remove(), 300); }, 3500);
}

async function apiCall(url, options = {}) {
    try {
        const res = await fetch(url, options);
        const data = await res.json();
        if (!res.ok) throw new Error(data.error || 'Request failed');
        return data;
    } catch (err) {
        showToast(err.message, 'error');
        throw err;
    }
}

function updateSystemStatus() {
    fetch('/api/status')
        .then(r => r.json())
        .then(data => {
            const el = document.getElementById('system-status');
            if (!el) return;
            const dot = el.querySelector('.status-dot');
            const span = el.querySelector('span');
            if (data.emergency_active) {
                dot.className = 'status-dot active';
                span.textContent = 'Emergency Active';
            } else {
                dot.className = 'status-dot idle';
                span.textContent = 'System Idle';
            }
        }).catch(() => {});
}

setInterval(updateSystemStatus, 3000);
document.addEventListener('DOMContentLoaded', updateSystemStatus);

function createDarkMap(elementId, center = [28.6139, 77.2090], zoom = 13) {
    const map = L.map(elementId, { zoomControl: true }).setView(center, zoom);
    L.tileLayer('https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png', {
        attribution: '© OpenStreetMap © CARTO',
        maxZoom: 19
    }).addTo(map);
    return map;
}
