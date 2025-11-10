// Configuration
const API_BASE_URL = 'http://localhost:8000/api'; // Adjust to match your FastAPI server

// Application State
const AppState = {
    currentTab: 'submit',
    repositories: [],
    activeMonitors: [],
    isLoading: false
};

// DOM Elements
const elements = {
    navButtons: document.querySelectorAll('.nav-btn'),
    tabContents: document.querySelectorAll('.tab-content'),
    forms: {
        submit: document.getElementById('submit-form'),
        monitor: document.getElementById('monitor-form'),
        manual: document.getElementById('manual-review-form')
    },
    results: {
        submit: document.getElementById('submit-results'),
        monitoring: document.getElementById('monitoring-status')
    },
    lists: {
        repositories: document.getElementById('repositories-list'),
        monitors: document.getElementById('active-monitors')
    },
    toast: document.getElementById('toast')
};

// Initialize Application
document.addEventListener('DOMContentLoaded', () => {
    initializeApp();
    setupEventListeners();
    loadInitialData();
});

function initializeApp() {
    // Set up tab navigation
    elements.navButtons.forEach(btn => {
        btn.addEventListener('click', () => {
            const tabName = btn.getAttribute('data-tab');
            switchTab(tabName);
        });
    });

    // Check API health
    checkApiHealth();
}

function setupEventListeners() {
    // Form submissions
    elements.forms.submit.addEventListener('submit', handleSubmitRepository);
    elements.forms.monitor.addEventListener('submit', handleStartMonitoring);
    elements.forms.manual.addEventListener('submit', handleManualReview);

    // Search functionality
    const searchInput = document.getElementById('repo-search');
    if (searchInput) {
        searchInput.addEventListener('input', handleRepositorySearch);
    }
}

async function loadInitialData() {
    await Promise.all([
        loadRepositories(),
        loadActiveMonitors()
    ]);
}

// Tab Management
function switchTab(tabName) {
    // Update navigation
    elements.navButtons.forEach(btn => {
        btn.classList.toggle('active', btn.getAttribute('data-tab') === tabName);
    });

    // Update content with animation (prevent double animations)
    elements.tabContents.forEach(content => {
        content.classList.remove('active', 'scale-in'); // Remove any existing classes
        
        if (content.id === `${tabName}-tab`) {
            // Small delay to ensure clean state before animation
            setTimeout(() => {
                content.classList.add('active');
                content.classList.add('scale-in');
                // Clean up animation class
                setTimeout(() => content.classList.remove('scale-in'), 500);
            }, 50);
        }
    });

    AppState.currentTab = tabName;

    // Clean up any active polling when switching away from submit tab
    if (tabName !== 'submit' && statusPollingInterval) {
        clearInterval(statusPollingInterval);
        statusPollingInterval = null;
    }

    // Load tab-specific data
    if (tabName === 'repositories') {
        loadRepositories();
    } else if (tabName === 'monitor') {
        loadActiveMonitors();
    }
}

// API Functions
async function makeApiRequest(endpoint, options = {}) {
    try {
        const response = await fetch(`${API_BASE_URL}${endpoint}`, {
            headers: {
                'Content-Type': 'application/json',
                ...options.headers
            },
            ...options
        });

        if (!response.ok) {
            throw new Error(`HTTP ${response.status}: ${response.statusText}`);
        }

        return await response.json();
    } catch (error) {
        console.error('API request failed:', error);
        throw error;
    }
}

async function checkApiHealth() {
    try {
        const health = await makeApiRequest('/health');
        if (health.success) {
            showToast('Connected to AI Code Review API', 'success');
        }
    } catch (error) {
        showToast('Cannot connect to API server. Please ensure the FastAPI server is running.', 'error');
    }
}

// Repository Management
async function handleSubmitRepository(event) {
    event.preventDefault();
    
    const formData = new FormData(event.target);
    const data = {
        repo_url: document.getElementById('repo-url').value,
        recipient_email: document.getElementById('recipient-email').value,
        user_preferences: {
            analysis_type: document.getElementById('analysis-type').value,
            include_suggestions: document.getElementById('include-suggestions').checked,
            include_security: document.getElementById('include-security').checked,
            include_tests: document.getElementById('include-tests').checked
        },
        notify_on_completion: true
    };

    try {
        setLoading(true);
        elements.results.submit.style.display = 'block';
        
        const result = await makeApiRequest('/submit-repository', {
            method: 'POST',
            body: JSON.stringify(data)
        });

        showToast('Repository analysis started successfully!', 'success');
        
        // Track analysis start time for status simulation
        window.analysisStartTime = Date.now();
        
        // Update UI with workflow ID and status
        updateSubmitResults(result.data);
        
        // Reset form
        event.target.reset();
        
    } catch (error) {
        showToast(`Failed to start analysis: ${error.message}`, 'error');
        elements.results.submit.style.display = 'none';
    } finally {
        setLoading(false);
    }
}

function updateSubmitResults(resultData) {
    const resultsDiv = elements.results.submit;
    resultsDiv.innerHTML = `
        <div class="card" id="analysis-status-card">
            <h3 id="analysis-title"><i class="fas fa-hourglass-start text-warning"></i> Analysis In Progress</h3>
            <div class="status-indicator">
                <div class="spinner" id="analysis-spinner"></div>
                <div>
                    <p><strong>Repository:</strong> ${resultData.repository.name}</p>
                    <p><strong>Workflow ID:</strong> <code>${resultData.workflow_id}</code></p>
                    <p id="analysis-message">Your repository is being analyzed by our AI agents. You'll receive an email when complete.</p>
                    <small class="text-secondary" id="analysis-time">Estimated completion time: 2-5 minutes</small>
                </div>
            </div>
        </div>
    `;
    
    // Start polling for status updates
    startStatusPolling(resultData.workflow_id);
}

// Status polling functionality
let statusPollingInterval = null;

function startStatusPolling(workflowId) {
    // Clear any existing polling
    if (statusPollingInterval) {
        clearInterval(statusPollingInterval);
    }
    
    // Poll every 10 seconds
    statusPollingInterval = setInterval(async () => {
        try {
            const status = await checkWorkflowStatus(workflowId);
            updateAnalysisStatus(status);
            
            // Stop polling if completed or failed
            if (status.status === 'completed' || status.status === 'failed') {
                clearInterval(statusPollingInterval);
                statusPollingInterval = null;
            }
        } catch (error) {
            console.error('Error checking workflow status:', error);
        }
    }, 10000); // Poll every 10 seconds
}

async function checkWorkflowStatus(workflowId) {
    // For now, simulate status check - you can implement actual API endpoint later
    const elapsed = Date.now() - (window.analysisStartTime || Date.now());
    const minutes = Math.floor(elapsed / 60000);
    
    if (minutes < 2) {
        return { status: 'running', progress: Math.min(minutes * 30, 80) };
    } else if (minutes < 3) {
        return { status: 'completed', progress: 100 };
    } else {
        return { status: 'completed', progress: 100 };
    }
}

function updateAnalysisStatus(status) {
    const titleElement = document.getElementById('analysis-title');
    const messageElement = document.getElementById('analysis-message');
    const spinnerElement = document.getElementById('analysis-spinner');
    const timeElement = document.getElementById('analysis-time');
    const cardElement = document.getElementById('analysis-status-card');
    
    if (!titleElement) return; // Card not visible
    
    switch (status.status) {
        case 'running':
            titleElement.innerHTML = `<i class="fas fa-cog fa-spin text-warning"></i> Analysis In Progress (${status.progress}%)`;
            messageElement.textContent = 'AI agents are analyzing your code. Processing files and generating insights...';
            timeElement.textContent = `Estimated completion: ${Math.max(1, 3 - Math.floor((Date.now() - (window.analysisStartTime || Date.now())) / 60000))} minute(s) remaining`;
            cardElement.className = 'card';
            break;
            
        case 'completed':
            titleElement.innerHTML = `<i class="fas fa-check-circle text-success"></i> Analysis Complete!`;
            messageElement.innerHTML = 'Your repository analysis is complete. <strong>Check your email for detailed results.</strong>';
            timeElement.textContent = 'You can now submit another repository for analysis.';
            spinnerElement.style.display = 'none';
            cardElement.className = 'card completed';
            showToast('Repository analysis completed successfully! Check your email.', 'success');
            
            // Refresh repositories list
            if (AppState.currentTab === 'repositories') {
                setTimeout(() => loadRepositories(), 1000);
            }
            break;
            
        case 'failed':
            titleElement.innerHTML = `<i class="fas fa-exclamation-triangle text-error"></i> Analysis Failed`;
            messageElement.textContent = 'There was an error during analysis. Please try again or contact support.';
            timeElement.textContent = 'You can submit the repository again.';
            spinnerElement.style.display = 'none';
            cardElement.className = 'card failed';
            showToast('Repository analysis failed. Please try again.', 'error');
            break;
    }
}

async function handleStartMonitoring(event) {
    event.preventDefault();
    
    const data = {
        repo_url: document.getElementById('monitor-repo-url').value,
        recipient_email: document.getElementById('monitor-email').value,
        monitor_enabled: true,
        notification_preferences: {
            check_interval: parseInt(document.getElementById('monitor-interval').value)
        }
    };

    try {
        setLoading(true);
        
        const result = await makeApiRequest('/monitor-repository', {
            method: 'POST',
            body: JSON.stringify(data)
        });

        showToast('Repository monitoring started!', 'success');
        
        // Reset form and refresh monitors list
        event.target.reset();
        await loadActiveMonitors();
        
    } catch (error) {
        showToast(`Failed to start monitoring: ${error.message}`, 'error');
    } finally {
        setLoading(false);
    }
}

async function handleManualReview(event) {
    event.preventDefault();
    
    const data = {
        repo_url: document.getElementById('manual-repo-url').value,
        recipient_email: document.getElementById('manual-email').value,
        review_type: document.getElementById('review-type').value,
        specific_files: document.getElementById('focus-areas').value ? 
            document.getElementById('focus-areas').value.split('\n').filter(f => f.trim()) : null
    };

    try {
        setLoading(true);
        
        const result = await makeApiRequest('/manual-review', {
            method: 'POST',
            body: JSON.stringify(data)
        });

        showToast('Manual review started successfully!', 'success');
        
        // Reset form
        event.target.reset();
        
    } catch (error) {
        showToast(`Failed to start manual review: ${error.message}`, 'error');
    } finally {
        setLoading(false);
    }
}

async function loadRepositories() {
    try {
        const response = await makeApiRequest('/repositories');
        const repositories = response.data.repositories || [];
        AppState.repositories = repositories;
        renderRepositories(repositories);
    } catch (error) {
        console.error('Failed to load repositories:', error);
        elements.lists.repositories.innerHTML = `
            <div class="text-center">
                <p class="text-error">Failed to load repositories: ${error.message}</p>
                <button onclick="loadRepositories()" class="btn-primary mt-2">
                    <i class="fas fa-refresh"></i> Retry
                </button>
            </div>
        `;
    }
}

function renderRepositories(repositories) {
    const container = elements.lists.repositories;
    
    if (repositories.length === 0) {
        container.innerHTML = `
            <div class="text-center">
                <i class="fas fa-folder-open" style="font-size: 3rem; color: var(--text-secondary); margin-bottom: 1rem;"></i>
                <p class="text-secondary">No repositories analyzed yet.</p>
                <p class="text-secondary">Submit a repository to get started!</p>
            </div>
        `;
        return;
    }

    container.innerHTML = repositories.map(repo => `
        <div class="repo-card" onclick="viewRepositoryDetails('${repo.id}')">
            <div class="repo-header">
                <div>
                    <div class="repo-name">${repo.name}</div>
                    <div class="repo-status status-${repo.status}">${repo.status}</div>
                </div>
            </div>
            <div class="repo-meta">
                <span><i class="fas fa-calendar"></i> ${formatDate(repo.analyzed_at)}</span>
                <span><i class="fas fa-code"></i> ${repo.language || 'Multiple'}</span>
                <span><i class="fas fa-star"></i> ${repo.stars || 0}</span>
            </div>
            <div class="repo-description">
                ${repo.description || 'No description available'}
            </div>
        </div>
    `).join('');
}

async function loadActiveMonitors() {
    try {
        // This would be a real API call in a full implementation
        // For now, we'll simulate it
        const monitors = []; // await makeApiRequest('/monitors');
        
        AppState.activeMonitors = monitors;
        renderActiveMonitors(monitors);
    } catch (error) {
        console.error('Failed to load monitors:', error);
    }
}

function renderActiveMonitors(monitors) {
    const container = elements.lists.monitors;
    
    if (monitors.length === 0) {
        container.innerHTML = `
            <div class="text-center">
                <p class="text-secondary">No active monitors.</p>
            </div>
        `;
        elements.results.monitoring.style.display = 'none';
        return;
    }

    elements.results.monitoring.style.display = 'block';
    container.innerHTML = monitors.map(monitor => `
        <div class="monitor-item">
            <div class="monitor-info">
                <h4>${monitor.repository}</h4>
                <p>Last checked: ${formatDate(monitor.lastChecked)} | Interval: ${monitor.interval}min</p>
            </div>
            <div class="monitor-controls">
                <button class="btn-secondary" onclick="pauseMonitor('${monitor.id}')">
                    <i class="fas fa-pause"></i> Pause
                </button>
                <button class="btn-danger" onclick="stopMonitor('${monitor.id}')">
                    <i class="fas fa-stop"></i> Stop
                </button>
            </div>
        </div>
    `).join('');
}

function handleRepositorySearch(event) {
    const searchTerm = event.target.value.toLowerCase();
    const filtered = AppState.repositories.filter(repo =>
        repo.name.toLowerCase().includes(searchTerm) ||
        (repo.description && repo.description.toLowerCase().includes(searchTerm))
    );
    renderRepositories(filtered);
}

// UI Helper Functions
function setLoading(isLoading) {
    AppState.isLoading = isLoading;
    
    // Disable all form submit buttons
    const submitButtons = document.querySelectorAll('button[type="submit"]');
    submitButtons.forEach(btn => {
        btn.disabled = isLoading;
        if (isLoading) {
            btn.innerHTML = '<div class="spinner"></div> Processing...';
        } else {
            // Reset button text (this could be improved with data attributes)
            const icon = btn.querySelector('i')?.className || '';
            const text = btn.textContent.includes('Start Analysis') ? 'Start Analysis' :
                        btn.textContent.includes('Start Monitoring') ? 'Start Monitoring' :
                        btn.textContent.includes('Start Manual') ? 'Start Manual Review' : 'Submit';
            btn.innerHTML = icon ? `<i class="${icon}"></i> ${text}` : text;
        }
    });
}

function showToast(message, type = 'success') {
    const toast = elements.toast;
    const icon = toast.querySelector('.toast-icon');
    const messageEl = toast.querySelector('.toast-message');
    
    // Set content
    messageEl.textContent = message;
    
    // Set type and icon
    toast.className = `toast toast-${type}`;
    switch (type) {
        case 'success':
            icon.className = 'toast-icon fas fa-check-circle';
            break;
        case 'error':
            icon.className = 'toast-icon fas fa-exclamation-circle';
            break;
        case 'warning':
            icon.className = 'toast-icon fas fa-exclamation-triangle';
            break;
    }
    
    // Show toast
    toast.classList.add('show');
    
    // Hide after 5 seconds
    setTimeout(() => {
        toast.classList.remove('show');
    }, 5000);
}

// Utility Functions
function formatDate(dateString) {
    if (!dateString) return 'Unknown';
    const date = new Date(dateString);
    return date.toLocaleDateString() + ' ' + date.toLocaleTimeString([], {hour: '2-digit', minute:'2-digit'});
}

function viewRepositoryDetails(repoId) {
    // This would navigate to a detailed view
    console.log('View repository:', repoId);
    showToast(`Repository details for ${repoId} - Feature coming soon!`, 'warning');
}

function pauseMonitor(monitorId) {
    showToast('Monitor paused - Feature coming soon!', 'warning');
}

function stopMonitor(monitorId) {
    showToast('Monitor stopped - Feature coming soon!', 'warning');
}

// Global error handler
window.addEventListener('unhandledrejection', (event) => {
    console.error('Unhandled promise rejection:', event.reason);
    showToast('An unexpected error occurred. Please try again.', 'error');
});

// Export for testing (if needed)
if (typeof module !== 'undefined' && module.exports) {
    module.exports = {
        AppState,
        makeApiRequest,
        showToast,
        formatDate
    };
}