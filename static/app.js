document.addEventListener('DOMContentLoaded', () => {
    // 1. The cluster list (absolute URLs so we can switch nodes)
    const NODES = [
        'http://127.0.0.1:8101',
        'http://127.0.0.1:8102',
        'http://127.0.0.1:8103'
    ];
    let currentNodeIndex = 0; // Start at Node A

    const eventCountEl = document.getElementById('event-count');
    const nodeInfoEl = document.getElementById('node-info');
    const statusBadge = document.getElementById('connection-status');
    const tableBody = document.getElementById('events-table-body');
    const form = document.getElementById('report-form');
    const formMessage = document.getElementById('form-message');

    // 2. The Failover Fetch Engine
    async function fetchWithFailover(path, options = {}) {
        for (let i = 0; i < NODES.length; i++) {
            const testIndex = (currentNodeIndex + i) % NODES.length;
            const baseUrl = NODES[testIndex];
            
            try {
                const res = await fetch(`${baseUrl}${path}`, options);
                if (res.ok) {
                    currentNodeIndex = testIndex; // Stick to the healthy node
                    return res;
                }
            } catch (err) {
                // Network error (server is down), try the next node
                console.warn(`Node ${baseUrl} failed, trying next...`);
            }
        }
        throw new Error('All nodes are unreachable');
    }

    // 3. Fetch Health & Update UI
    async function updateHealth() {
        try {
            const res = await fetchWithFailover('/api/health');
            const data = await res.json();
            
            eventCountEl.textContent = data.event_count;
            nodeInfoEl.textContent = `Connected to Node: ${data.node_id}`;
            statusBadge.textContent = 'Connected';
            statusBadge.className = 'status-badge status-ok';
        } catch (err) {
            statusBadge.textContent = 'Cluster Offline';
            statusBadge.className = 'status-badge status-error';
            nodeInfoEl.textContent = 'No healthy nodes found';
        }
    }

    // 4. Fetch Events
    async function updateEvents() {
        try {
            const res = await fetchWithFailover('/api/events');
            const data = await res.json();
            
            tableBody.innerHTML = '';
            data.events.forEach(ev => {
                const tr = document.createElement('tr');
                const time = new Date(ev.hlc_time).toLocaleTimeString();
                tr.innerHTML = `
                    <td>${time}</td>
                    <td>${ev.origin_node}</td>
                    <td class="type-${ev.event_type}">${ev.event_type}</td>
                    <td>${ev.area_id}</td>
                `;
                tableBody.appendChild(tr);
            });
        } catch (err) {
            console.error("Could not fetch events", err);
        }
    }

    // 5. Form Submission (With Safe Retries)
    form.addEventListener('submit', async (e) => {
        e.preventDefault();
        const area = document.getElementById('area').value;
        const eventType = document.getElementById('event-type').value;
        
        // Generate idempotency key BEFORE the request, so it stays the same if we retry
        const idempotencyKey = crypto.randomUUID(); 

        formMessage.textContent = 'Submitting...';
        formMessage.className = 'message';

        try {
            const res = await fetchWithFailover('/api/reports', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-Idempotency-Key': idempotencyKey
                },
                body: JSON.stringify({ area_id: area, event_type: eventType })
            });

            const data = await res.json();
            formMessage.textContent = data.status === 'duplicate' ? 'Duplicate ignored!' : 'Report submitted successfully!';
            formMessage.className = 'message success';
            
            updateHealth();
            updateEvents();
        } catch (err) {
            formMessage.textContent = 'Error: all nodes are offline.';
            formMessage.className = 'message error';
        }

        setTimeout(() => { formMessage.textContent = ''; }, 3000);
    });

    // 6. Start polling
    updateHealth();
    updateEvents();
    setInterval(() => {
        updateHealth();
        updateEvents();
    }, 2000);
});