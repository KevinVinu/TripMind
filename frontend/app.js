document.addEventListener('DOMContentLoaded', () => {
    const planForm = document.getElementById('planForm');
    const swapBtn = document.getElementById('swapBtn');
    const prefBtns = document.querySelectorAll('.pref-btn');
    const preferenceInput = document.getElementById('preference');
    const submitBtn = document.getElementById('submitBtn');
    const btnText = submitBtn.querySelector('.btn-text');
    const btnLoading = submitBtn.querySelector('.btn-loading');

    const progressSection = document.getElementById('progressSection');
    const resultsSection = document.getElementById('resultsSection');
    const errorSection = document.getElementById('errorSection');

    const agentProgressItems = {
        scraper: document.getElementById('prog-scraper'),
        budget: document.getElementById('prog-budget'),
        time: document.getElementById('prog-time'),
        comfort: document.getElementById('prog-comfort'),
        manager: document.getElementById('prog-manager'),
        validator: document.getElementById('prog-validator')
    };

    // ── Preference Button Logic ──
    prefBtns.forEach(btn => {
        btn.addEventListener('click', () => {
            prefBtns.forEach(b => b.classList.remove('active'));
            btn.classList.add('active');
            preferenceInput.value = btn.dataset.value;
        });
    });

    // ── Swap Cities Logic ──
    swapBtn.addEventListener('click', () => {
        const srcInput = document.getElementById('source_city');
        const dstInput = document.getElementById('destination_city');
        const temp = srcInput.value;
        srcInput.value = dstInput.value;
        dstInput.value = temp;
    });

    // ── JSON Toggle ──
    document.getElementById('jsonToggle').addEventListener('click', () => {
        document.getElementById('rawJson').classList.toggle('hidden');
        const icon = document.querySelector('.json-toggle-icon');
        icon.textContent = icon.textContent === '▼' ? '▲' : '▼';
    });

    // ── Helper: Format Currency ──
    const formatINR = (val) => new Intl.NumberFormat('en-IN', {
        style: 'currency',
        currency: 'INR',
        maximumFractionDigits: 0
    }).format(val);

    // ── Helper: Update Progress Step ──
    const updateProgress = (stepId, status) => {
        const item = agentProgressItems[stepId];
        const stateEl = item.querySelector('.ap-state');
        const statusEl = item.querySelector('.ap-status');

        item.classList.remove('active');

        if (status === 'running') {
            item.classList.add('active');
            stateEl.className = 'ap-state running';
            stateEl.innerHTML = '<span class="mini-spinner"></span> Running';
        } else if (status === 'done') {
            stateEl.className = 'ap-state done';
            stateEl.innerHTML = '✓ Completed';
        } else if (status === 'error') {
            stateEl.className = 'ap-state error';
            stateEl.innerHTML = '⚠ Failed';
            stateEl.style.color = '#ef4444';
        }
    };

    const resetProgress = () => {
        Object.keys(agentProgressItems).forEach(key => {
            const item = agentProgressItems[key];
            const stateEl = item.querySelector('.ap-state');
            item.classList.remove('active');
            stateEl.className = 'ap-state pending';
            stateEl.innerHTML = 'Waiting';
        });
    };

    // ── Form Submission ──
    planForm.addEventListener('submit', async (e) => {
        e.preventDefault();

        // 1. Reset UI
        resultsSection.classList.add('hidden');
        errorSection.classList.add('hidden');
        progressSection.classList.remove('hidden');
        btnText.classList.add('hidden');
        btnLoading.classList.remove('hidden');
        submitBtn.disabled = true;
        resetProgress();

        const payload = {
            source_city: document.getElementById('source_city').value,
            destination_city: document.getElementById('destination_city').value,
            budget_inr: parseFloat(document.getElementById('budget_inr').value),
            nights: parseInt(document.getElementById('nights').value),
            preference: preferenceInput.value
        };

        try {
            // Simulated sequence for UX progress
            updateProgress('scraper', 'running');
            
            const response = await fetch('/api/v1/plan', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(payload)
            });

            if (!response.ok) throw new Error('Server responded with an error');
            
            const data = await response.json();
            
            if (!data.success && data.errors.length > 0 && !data.plan) {
                throw new Error(data.errors.join(', '));
            }

            const plan = data.plan;

            // Update remaining progress steps (sequence for visual effect)
            updateProgress('scraper', 'done');
            
            updateProgress('budget', 'running');
            await new Promise(r => setTimeout(r, 600));
            updateProgress('budget', 'done');

            updateProgress('time', 'running');
            await new Promise(r => setTimeout(r, 600));
            updateProgress('time', 'done');

            updateProgress('comfort', 'running');
            await new Promise(r => setTimeout(r, 600));
            updateProgress('comfort', 'done');

            updateProgress('manager', 'running');
            await new Promise(r => setTimeout(r, 800));
            updateProgress('manager', 'done');

            updateProgress('validator', 'running');
            await new Promise(r => setTimeout(r, 500));
            updateProgress('validator', 'done');

            // 2. Display Results
            setTimeout(() => {
                renderResults(data);
                progressSection.classList.add('hidden');
                resultsSection.classList.remove('hidden');
                window.scrollTo({ top: resultsSection.offsetTop - 100, behavior: 'smooth' });
            }, 500);

        } catch (err) {
            console.error(err);
            errorSection.classList.remove('hidden');
            progressSection.classList.add('hidden');
            document.getElementById('errorMsg').textContent = err.message;
        } finally {
            btnText.classList.remove('hidden');
            btnLoading.classList.add('hidden');
            submitBtn.disabled = false;
        }
    });

    const renderResults = (data) => {
        const plan = data.plan;

        // Banner
        const banner = document.getElementById('statusBanner');
        if (data.success) {
            banner.className = 'status-banner success';
            banner.innerHTML = '<span>✅</span> All constraints satisfied! Your optimal trip plan is ready.';
        } else {
            banner.className = 'status-banner warning';
            banner.innerHTML = `<span>⚠</span> Constraint conflict: ${data.message}`;
        }

        // Transport
        document.getElementById('res-transport-name').textContent = plan.chosen_transport.operator;
        document.getElementById('res-transport-mode').textContent = plan.chosen_transport.mode;
        document.getElementById('res-operator').textContent = plan.chosen_transport.operator;
        document.getElementById('res-duration').textContent = `${plan.chosen_transport.duration_hours.toFixed(1)}h`;
        document.getElementById('res-dep').textContent = plan.chosen_transport.departure;
        document.getElementById('res-arr').textContent = plan.chosen_transport.arrival;
        document.getElementById('res-transport-price').textContent = formatINR(plan.chosen_transport.price_inr);
        document.getElementById('res-transport-comfort').textContent = `${plan.chosen_transport.comfort_score}/10`;

        // Hotel
        document.getElementById('res-hotel-name').textContent = plan.chosen_hotel.name;
        document.getElementById('res-hotel-stars').textContent = '★'.repeat(plan.chosen_hotel.stars);
        document.getElementById('res-hotel-full').textContent = plan.chosen_hotel.name;
        document.getElementById('res-nights').textContent = plan.nights;
        document.getElementById('res-hotel-per-night').textContent = formatINR(plan.chosen_hotel.price_per_night_inr);
        document.getElementById('res-hotel-total').textContent = formatINR(plan.chosen_hotel.price_per_night_inr * plan.nights);
        document.getElementById('res-hotel-comfort').textContent = `${plan.chosen_hotel.comfort_score}/10`;
        document.getElementById('res-hotel-location').textContent = plan.chosen_hotel.location_note || 'N/A';

        // Cost Banner
        document.getElementById('res-total-cost').textContent = formatINR(plan.total_cost);
        document.getElementById('res-budget').textContent = formatINR(plan.budget_inr);
        const savings = plan.budget_inr - plan.total_cost;
        document.getElementById('res-savings').textContent = savings > 0 ? formatINR(savings) : '₹0';
        document.getElementById('res-replan').textContent = plan.replan_count;

        // Trade-offs
        const to = plan.trade_offs;
        document.getElementById('score-cost').textContent = `${to.cost_score}/10`;
        document.getElementById('bar-cost').style.width = `${to.cost_score * 10}%`;
        
        document.getElementById('score-time').textContent = `${to.time_score}/10`;
        document.getElementById('bar-time').style.width = `${to.time_score * 10}%`;

        document.getElementById('score-comfort').textContent = `${to.comfort_score}/10`;
        document.getElementById('bar-comfort').style.width = `${to.comfort_score * 10}%`;

        document.getElementById('score-overall').textContent = `${to.overall_score}/10`;
        document.getElementById('bar-overall').style.width = `${to.overall_score * 10}%`;

        document.getElementById('tradeoff-summary').textContent = to.summary;

        // Reasoning
        document.getElementById('res-reasoning').textContent = plan.reasoning;

        // Conflicts
        const conflictsList = document.getElementById('conflicts-list');
        conflictsList.innerHTML = '';
        if (plan.conflicts.length > 0) {
            plan.conflicts.forEach(c => {
                const item = document.createElement('div');
                item.className = 'conflict-item';
                item.innerHTML = `
                    <div class="conflict-agents">${c.conflicting_agents.join(' VS ')}</div>
                    <div class="conflict-desc">${c.conflict_description}</div>
                    <div class="conflict-res"><b>Resolution:</b> ${c.resolution}</div>
                `;
                conflictsList.appendChild(item);
            });
            document.getElementById('conflictsCard').classList.remove('hidden');
        } else {
            document.getElementById('conflictsCard').classList.add('hidden');
        }

        // Proposals
        const proposalsList = document.getElementById('proposals-list');
        proposalsList.innerHTML = '';
        plan.agent_proposals.forEach(p => {
            const item = document.createElement('div');
            item.className = 'proposal-item';
            item.innerHTML = `
                <h4>${p.agent_name.replace('_', ' ')}</h4>
                <p><b>Choice:</b> ${p.chosen_transport.operator} + ${p.chosen_hotel.name}</p>
                <p><b>Cost:</b> ${formatINR(p.total_cost)}</p>
                <div class="proposal-conf">Confidence: ${(p.confidence * 100).toFixed(0)}%</div>
            `;
            proposalsList.appendChild(item);
        });

        // Rejected
        const rejectedList = document.getElementById('rejected-list');
        rejectedList.innerHTML = '';
        if (plan.rejected_options.length > 0) {
            plan.rejected_options.forEach(r => {
                const item = document.createElement('div');
                item.className = 'rejected-item';
                item.innerHTML = `
                    <div class="rej-title">${r.agent.replace('_', ' ').toUpperCase()} Proposal</div>
                    <div class="rej-reason">${r.reason_rejected}</div>
                `;
                rejectedList.appendChild(item);
            });
            document.getElementById('rejectedCard').classList.remove('hidden');
        } else {
            document.getElementById('rejectedCard').classList.add('hidden');
        }

        // Validation
        const valList = document.getElementById('validation-checks');
        valList.innerHTML = '';
        Object.entries(plan.validation.constraint_checks).forEach(([key, pass]) => {
            const item = document.createElement('div');
            item.className = 'val-item';
            item.innerHTML = `
                <div class="val-icon ${pass ? 'pass' : 'fail'}">${pass ? '✓' : '✗'}</div>
                <div class="val-label">${key.replace(/_/g, ' ')}</div>
            `;
            valList.appendChild(item);
        });

        // Raw JSON
        document.getElementById('rawJson').textContent = JSON.stringify(data, null, 2);
    };

    // Initialize with example values if empty
    if (!document.getElementById('source_city').value) {
        document.getElementById('source_city').value = 'Delhi';
        document.getElementById('destination_city').value = 'Mumbai';
        document.getElementById('budget_inr').value = '15000';
    }
});
