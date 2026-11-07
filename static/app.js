document.addEventListener('DOMContentLoaded', () => {
    const NODES = {
        'A': 'http://127.0.0.1:8101',
        'B': 'http://127.0.0.1:8102',
        'C': 'http://127.0.0.1:8103'
    };
    let currentNodeIndex = 0; 
    const nodeKeys = Object.keys(NODES);

    // UI Elements
    const eventCountEl = document.getElementById('event-count');
    const nodeInfoEl = document.getElementById('node-info');
    const statusBadge = document.getElementById('connection-status');
    const tableBody = document.getElementById('events-table-body');
    const form = document.getElementById('report-form');
    const formMessage = document.getElementById('form-message');
    const clusterGrid = document.getElementById('cluster-grid');
    const replicationBody = document.getElementById('replication-table-body');
    const logViewer = document.getElementById('log-viewer');

    // --- TAB NAVIGATION ---
    document.querySelectorAll('.nav-item').forEach(item => {
        item.addEventListener('click', (e) => {
            const navItem = e.currentTarget;
            document.querySelectorAll('.nav-item').forEach(n => n.classList.remove('active'));
            navItem.classList.add('active');
            
            document.querySelectorAll('.page').forEach(p => p.classList.remove('active'));
            const targetId = navItem.getAttribute('data-target');
            if(targetId) document.getElementById(targetId).classList.add('active');
        });
    });

    // Helper for timeouts
    function fetchWithTimeout(url, options = {}, timeout = 1500) {
        return Promise.race([
            fetch(url, options),
            new Promise((_, reject) => setTimeout(() => reject(new Error('timeout')), timeout))
        ]);
    }

    // --- FAILOVER FETCH ---
    async function fetchWithFailover(path, options = {}) {
        for (let i = 0; i < nodeKeys.length; i++) {
            const testIndex = (currentNodeIndex + i) % nodeKeys.length;
            const baseUrl = NODES[nodeKeys[testIndex]];
            try {
                const res = await fetchWithTimeout(`${baseUrl}${path}`, options);
                if (res.ok) {
                    currentNodeIndex = testIndex; 
                    return res;
                }
            } catch (err) {}
        }
        throw new Error('All nodes unreachable');
    }

    // --- OVERVIEW LOGIC ---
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

    async function updateEvents() {
        try {
            const res = await fetchWithFailover('/api/events');
            const data = await res.json();
            tableBody.innerHTML = '';
            data.events.forEach(ev => {
                const tr = document.createElement('tr');
                const time = new Date(ev.hlc_time).toLocaleTimeString();
                
                let actionBtn = '';
                if (ev.event_type === 'POWER_LOST') {
                    actionBtn = `<button onclick="acknowledgeIncident('${ev.area_id}')" style="background:var(--primary); color:white; border:none; padding:5px 10px; border-radius:4px; cursor:pointer;">Ack</button>`;
                }

                tr.innerHTML = `
                    <td>${time}</td>
                    <td>${ev.origin_node}</td>
                    <td class="type-${ev.event_type}">${ev.event_type}</td>
                    <td>${ev.area_id}</td>
                    <td>${actionBtn}</td>
                `;
                tableBody.appendChild(tr);
            });
        } catch (err) {}
    }

    // --- CLUSTER MONITOR & ADMIN ACTIONS ---
    async function updateClusterMonitor() {
        // Clear the grid to prevent duplication
        clusterGrid.innerHTML = ''; 
        
        const checks = nodeKeys.map(async (key) => {
            try {
                const res = await fetchWithTimeout(`${NODES[key]}/api/health`);
                if (!res.ok) throw new Error('Error');
                const data = await res.json();
                return { id: key, online: true, count: data.event_count };
            } catch (err) {
                return { id: key, online: false, count: 0 };
            }
        });

        const results = await Promise.all(checks);

        results.forEach(node => {
            const card = document.createElement('div');
            card.className = `node-card ${node.online ? 'online' : 'offline'}`;
            
                        const actionBtn = node.online 
                ? `<button class="btn-kill" onclick="killNode('${node.id}')" style="margin-bottom:5px;">🔴 Kill</button>
                   <button class="btn-start" style="background:#eab308;" onclick="partitionNode('${node.id}')">⚡ Partition</button>`
                : `<button class="btn-start" onclick="startNode('${node.id}')">🟢 Start Node</button>`;

            card.innerHTML = `
                <h3>Node ${node.id}</h3>
                <div class="status-label">${node.online ? 'ONLINE' : 'UNREACHABLE'}</div>
                <div class="node-stats">
                    Events: ${node.count}<br>
                    Addr: ${NODES[node.id].replace('http://', '')}
                </div>
                <div class="node-actions">
                    ${actionBtn}
                </div>
            `;
            clusterGrid.appendChild(card);
        });
    }

    // Global functions for buttons
    window.killNode = async function(nodeId) {
        if (!confirm(`Force crash Node ${nodeId}?`)) return;
        try { await fetch(`${NODES[nodeId]}/api/admin/kill`, { method: 'POST' }); } catch(e){}
        setTimeout(updateClusterMonitor, 500);
    };

    window.startNode = async function(nodeId) {
        if (!confirm(`Send command to start Node ${nodeId}?`)) return;
        try {
            // Send command to a healthy node to spawn the dead one
            await fetchWithFailover('/api/admin/start', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ node_id: nodeId })
            });
            alert(`Start command sent for Node ${nodeId}. Check your taskbar for a new terminal!`);
        } catch (err) {
            alert("Cannot start node: Cluster completely offline.");
        }
        setTimeout(updateClusterMonitor, 2000);
    };

    window.acknowledgeIncident = async function(areaId) {
        if (!confirm(`Acknowledge incident in ${areaId}?`)) return;
        try {
            await fetchWithFailover('/api/incidents/acknowledge', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ area_id: areaId })
            });
            updateEvents();
        } catch (err) {}
    };

    // --- REPLICATION EXPLORER ---
    async function updateReplicationExplorer() {
        let allEventsMap = {}; 
        const nodeEventSets = { A: new Set(), B: new Set(), C: new Set() };
        
        const fetches = nodeKeys.map(async (key) => {
            try {
                const res = await fetchWithTimeout(`${NODES[key]}/api/events`);
                const data = await res.json();
                data.events.forEach(ev => {
                    nodeEventSets[key].add(ev.event_id);
                    allEventsMap[ev.event_id] = ev;
                });
            } catch (err) {}
        });
        await Promise.all(fetches);

        const sortedEvents = Object.values(allEventsMap).sort((a, b) => {
            if (a.hlc_time !== b.hlc_time) return b.hlc_time - a.hlc_time;
            return b.hlc_counter - a.hlc_counter;
        }).slice(0, 50); // Only show last 50 to save performance

        replicationBody.innerHTML = '';
        sortedEvents.forEach(ev => {
            const tr = document.createElement('tr');
            const checkA = nodeEventSets['A'].has(ev.event_id) ? '✔' : '✘';
            const checkB = nodeEventSets['B'].has(ev.event_id) ? '✔' : '✘';
            const checkC = nodeEventSets['C'].has(ev.event_id) ? '✔' : '✘';
            
            tr.innerHTML = `
                <td style="font-family: monospace; font-size:12px;">${ev.event_id.substring(0,8)}...</td>
                <td>${ev.origin_node}</td>
                <td>${ev.area_id}</td>
                <td class="type-${ev.event_type}">${ev.event_type}</td>
                <td style="text-align:center; color:${checkA==='✔'?'var(--success)':'var(--danger)'}">${checkA}</td>
                <td style="text-align:center; color:${checkB==='✔'?'var(--success)':'var(--danger)'}">${checkB}</td>
                <td style="text-align:center; color:${checkC==='✔'?'var(--success)':'var(--danger)'}">${checkC}</td>
            `;
            replicationBody.appendChild(tr);
        });
    }

    // --- LOGS ---
    async function updateLogs() {
        if (!document.getElementById('page-admin').classList.contains('active')) return;
        try {
            const res = await fetchWithFailover('/api/logs');
            const data = await res.json();
            logViewer.innerHTML = '';
            if(data.logs.length === 0) logViewer.innerHTML = '<div style="color: #a0abc0;">No logs yet...</div>';
            else data.logs.forEach(log => { logViewer.innerHTML += `<div>${log}</div>`; });
        } catch(err) {}
    }

    // --- FORM SUBMISSION ---
    form.addEventListener('submit', async (e) => {
        e.preventDefault();
        const area = document.getElementById('area').value;
        const eventType = document.getElementById('event-type').value;
        const idempotencyKey = crypto.randomUUID(); 

        formMessage.textContent = 'Submitting...';
        try {
            const res = await fetchWithFailover('/api/reports', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json', 'X-Idempotency-Key': idempotencyKey },
                body: JSON.stringify({ area_id: area, event_type: eventType })
            });
            formMessage.textContent = 'Report submitted!';
            formMessage.className = 'message success';
            updateHealth();
            updateEvents();
        } catch (err) {
            formMessage.textContent = 'Error: all nodes offline.';
            formMessage.className = 'message error';
        }
        setTimeout(() => { formMessage.textContent = ''; }, 3000);
    });

    // --- INITIALIZE & POLL ---
    updateHealth(); updateEvents(); updateClusterMonitor(); updateReplicationExplorer(); updateLogs();
    setInterval(() => {
        updateHealth(); updateEvents(); updateClusterMonitor(); updateReplicationExplorer(); updateLogs();
    }, 2000);
});
    window.partitionNode = async function(nodeId) {
        try { await fetch(`${NODES[nodeId]}/api/admin/partition`, { method: 'POST' }); } catch(e){}
        setTimeout(updateClusterMonitor, 500);
    };