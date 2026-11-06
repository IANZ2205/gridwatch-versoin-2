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

    // --- FIXED TAB NAVIGATION ---
    document.querySelectorAll('.nav-item').forEach(item => {
        item.addEventListener('click', (e) => {
            // Find the clicked item (handles clicks on inner text properly)
            const navItem = e.currentTarget;
            document.querySelectorAll('.nav-item').forEach(n => n.classList.remove('active'));
            navItem.classList.add('active');
            
            document.querySelectorAll('.page').forEach(p => p.classList.remove('active'));
            const targetId = navItem.getAttribute('data-target');
            if(targetId) {
                document.getElementById(targetId).classList.add('active');
            }
        });
    });

    // Helper for timeouts
    function fetchWithTimeout(url, options = {}, timeout = 2000) {
        return Promise.race([
            fetch(url, options),
            new Promise((_, reject) => setTimeout(() => reject(new Error('timeout')), timeout))
        ]);
    }

    // --- FAILOVER FETCH (For Overview) ---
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
            } catch (err) {
                console.warn(`Node ${baseUrl} failed, trying next...`);
            }
        }
        throw new Error('All nodes unreachable');
    }

    // --- LOCAL HEALTH & EVENTS (Overview) ---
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
                tr.innerHTML = `
                    <td>${time}</td>
                    <td>${ev.origin_node}</td>
                    <td class="type-${ev.event_type}">${ev.event_type}</td>
                    <td>${ev.area_id}</td>
                `;
                tableBody.appendChild(tr);
            });
        } catch (err) {}
    }

    // --- CLUSTER MONITOR LOGIC ---
    async function updateClusterMonitor() {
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
            card.innerHTML = `
                <h3>Node ${node.id}</h3>
                <div class="status-label">${node.online ? 'ONLINE' : 'UNREACHABLE'}</div>
                <div class="node-stats">
                    Events: ${node.count}<br>
                    Addr: ${NODES[node.id].replace('http://', '')}
                </div>
            `;
            clusterGrid.appendChild(card);
        });
    }

    // --- REPLICATION EXPLORER LOGIC ---
    async function updateReplicationExplorer() {
        let allEventsMap = {}; // event_id -> event data
        const nodeEventSets = { A: new Set(), B: new Set(), C: new Set() };
        
        // Fetch from all 3 nodes simultaneously
        const fetches = nodeKeys.map(async (key) => {
            try {
                const res = await fetchWithTimeout(`${NODES[key]}/api/events`);
                if (!res.ok) throw new Error();
                const data = await res.json();
                data.events.forEach(ev => {
                    nodeEventSets[key].add(ev.event_id);
                    allEventsMap[ev.event_id] = ev;
                });
            } catch (err) {
                // Node is offline, its set remains empty
            }
        });
        await Promise.all(fetches);

        // Sort events by HLC time descending
        const sortedEvents = Object.values(allEventsMap).sort((a, b) => {
            if (a.hlc_time !== b.hlc_time) return b.hlc_time - a.hlc_time;
            return b.hlc_counter - a.hlc_counter;
        });

        replicationBody.innerHTML = '';
        sortedEvents.forEach(ev => {
            const tr = document.createElement('tr');
            
            // Check which nodes have this event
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

    // --- FORM SUBMISSION ---
    form.addEventListener('submit', async (e) => {
        e.preventDefault();
        const area = document.getElementById('area').value;
        const eventType = document.getElementById('event-type').value;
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
            formMessage.textContent = data.status === 'duplicate' ? 'Duplicate ignored!' : 'Report submitted!';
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
    updateHealth();
    updateEvents();
    updateClusterMonitor();
    updateReplicationExplorer();

    setInterval(() => {
        updateHealth();
        updateEvents();
        updateClusterMonitor();
        updateReplicationExplorer();
    }, 2000);

      // --- FAILURE LAB LOGIC ---
    const logViewer = document.getElementById('log-viewer');

    async function updateLogs() {
        // Only fetch logs if we are on the admin page to save bandwidth
        if (!document.getElementById('page-admin').classList.contains('active')) return;
        
        try {
            const res = await fetchWithFailover('/api/logs');
            const data = await res.json();
            
            logViewer.innerHTML = '';
            if(data.logs.length === 0) {
                 logViewer.innerHTML = '<div style="color: #a0abc0;">No logs yet...</div>';
            } else {
                data.logs.forEach(log => {
                    const div = document.createElement('div');
                    div.textContent = log;
                    logViewer.appendChild(div);
                });
            }
        } catch(err) {}
    }

    // Global function for the kill buttons
    window.killNode = async function(nodeId) {
        if (!confirm(`Are you sure you want to forcefully crash Node ${nodeId}?`)) return;
        
        const url = NODES[nodeId];
        try {
            await fetch(`${url}/api/admin/kill`, { method: 'POST' });
            alert(`Kill command sent to Node ${nodeId}! Check the Cluster Monitor.`);
        } catch (err) {
            alert(`Node ${nodeId} is already dead or unreachable.`);
        }
    };

    // Add updateLogs to the polling interval
    setInterval(() => {
        updateHealth();
        updateEvents();
        updateClusterMonitor();
        updateReplicationExplorer();
        updateLogs(); // <-- Add this
    }, 2000);  
});