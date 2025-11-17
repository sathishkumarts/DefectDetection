// Force polling transport to avoid WebSocket frame issues on some Windows setups
const socket = io({ transports: ['polling'] });
console.log('[JS] Socket.IO initializing...');
let currentCategory = 'metal_nut';
let selectedFile = null;

// helper: write to visible log panel (if present) so users can see events without DevTools
function writeLog(msg) {
    console.log(msg);
    try {
        const panel = document.getElementById('logPanel');
        if (panel) {
            const p = document.createElement('div');
            p.textContent = new Date().toLocaleTimeString() + ' - ' + msg;
            panel.prepend(p);
            // keep only last 10
            while (panel.children.length > 10) panel.removeChild(panel.lastChild);
        }
    } catch (e) { /* ignore */ }
}

socket.on('connect', function() {
    writeLog('[JS] Socket connected to server');
    const st = document.getElementById('status'); if (st) st.textContent = 'Ready for analysis';
});

socket.on('disconnect', function() {
    writeLog('[JS] Socket disconnected from server');
    const st = document.getElementById('status'); if (st) st.textContent = 'Disconnected - refresh page';
});

socket.on('connect_error', function(error) {
    writeLog('[JS] Socket connection error: ' + (error && error.message ? error.message : error));
});

document.getElementById('categorySelect').addEventListener('change', function(e) {
    currentCategory = e.target.value;
    console.log('[JS] Category changed to:', currentCategory);
    socket.emit('set_category', {category: currentCategory});
});

document.getElementById('uploadCategory').addEventListener('change', function(e) {
    currentCategory = e.target.value;
    console.log('[JS] Upload category changed to:', currentCategory);
});

const uploadArea = document.getElementById('uploadArea');
['dragenter', 'dragover', 'dragleave', 'drop'].forEach(eventName => {
    uploadArea.addEventListener(eventName, preventDefaults, false);
});

function preventDefaults(e) { e.preventDefault(); e.stopPropagation(); }

['dragenter', 'dragover'].forEach(eventName => {
    uploadArea.addEventListener(eventName, () => uploadArea.classList.add('dragover'), false);
});

['dragleave', 'drop'].forEach(eventName => {
    uploadArea.addEventListener(eventName, () => uploadArea.classList.remove('dragover'), false);
});

uploadArea.addEventListener('drop', handleDrop, false);

function handleDrop(e) { const dt = e.dataTransfer; const files = dt.files; handleFileSelect(files); }

function handleFileSelect(files) {
    if (files.length > 0) {
        const file = files[0];
        selectedFile = file;
        if (file.type.startsWith('image/')) {
            // Try to set the file input (may be read-only in some browsers), but keep selectedFile as fallback
            try { document.getElementById('fileInput').files = files; } catch (e) { /* ignore */ }
            uploadArea.innerHTML = `<h3>✅ ${file.name}</h3><p>Ready for analysis</p>`;
        } else {
            alert('Please select an image file');
        }
    }
}

function startWebcam() { 
    console.log('[JS] startWebcam called');
    if (!socket.connected) {
        alert('Socket not connected. Refresh page.');
        return;
    }
    console.log('[JS] Emitting start_webcam event');
    socket.emit('start_webcam');
    updateStatus('Starting camera analysis...', 'realtime');
}

function stopDetection() { 
    console.log('[JS] stopDetection called');
    socket.emit('stop_detection');
    updateStatus('Analysis stopped', 'realtime');
    document.getElementById('videoFrame').src = '';
}

function analyzeImage() {
    writeLog('[JS] === ANALYZE IMAGE FUNCTION CALLED ===');
    const fileInput = document.getElementById('fileInput');
    // defensive: fileInput may be null in some cases, use selectedFile fallback
    const file = (fileInput && fileInput.files && fileInput.files[0]) ? fileInput.files[0] : selectedFile;
    const category = document.getElementById('uploadCategory').value;
    writeLog('[JS] file object: ' + (file ? file.name + ' (' + file.size + ' bytes)' : 'none'));
    writeLog('[JS] category: ' + category);
    writeLog('[JS] socket.connected: ' + socket.connected);
    // disable analyze button to prevent multiple clicks
    const analyzeBtn = document.getElementById('analyzeBtn');
    if (analyzeBtn) {
        analyzeBtn.disabled = true;
        analyzeBtn.style.opacity = '0.6';
    }
    if (file) {
        const reader = new FileReader();
        reader.onload = function(e) {
            writeLog('[JS] Emitting analyze_image event');
            socket.emit('analyze_image', { image: e.target.result, category: category });
            updateStatus('Analyzing image...', 'upload');
        };
        reader.readAsDataURL(file);
    } else {
        writeLog('[JS] No file available to analyze. selectedFile: ' + (selectedFile ? selectedFile.name : 'null'));
        alert('Please select an industrial image to analyze');
        if (analyzeBtn) { analyzeBtn.disabled = false; analyzeBtn.style.opacity = '1'; }
    }
}

socket.on('video_frame', data => {
    writeLog('[JS] video_frame received, updating display');
    const img = document.getElementById('videoFrame');
    img.src = 'data:image/jpeg;base64,' + data.image;
    updateAnalysisDisplay(data, 'realtime');
});

socket.on('analysis_result', data => {
    writeLog('[JS] analysis_result received: ' + data.defect_percent + '% ' + data.defect_type);
    const img = document.getElementById('uploadedImage');
    img.src = 'data:image/jpeg;base64,' + data.image;
    img.style.display = 'block';
    document.getElementById('uploadResults').style.display = 'block';
    updateAnalysisDisplay(data, 'upload');
    showResultAlert(data);
    // re-enable analyze button after result
    const analyzeBtn = document.getElementById('analyzeBtn');
    if (analyzeBtn) { analyzeBtn.disabled = false; analyzeBtn.style.opacity = '1'; }
});

socket.on('detection_status', data => { 
    writeLog('[JS] detection_status: ' + data.status);
    updateStatus(data.status, 'realtime'); 
});

socket.on('analysis_error', data => {
    writeLog('[JS] analysis_error: ' + data.error);
    alert('Analysis error: ' + data.error);
    // re-enable analyze button on error
    const analyzeBtn = document.getElementById('analyzeBtn');
    if (analyzeBtn) { analyzeBtn.disabled = false; analyzeBtn.style.opacity = '1'; }
});

socket.on('category_changed', data => { 
    console.log('[JS] category_changed:', data);
    if (data.status === 'ok') { 
        document.getElementById('currentCategory').textContent = data.category; 
    } 
});

function updateAnalysisDisplay(data, type) {
    if (type === 'realtime') {
        // IDs in the realtime panel use lowerCamelCase
        document.getElementById('currentCategory').textContent = data.category;
        document.getElementById('defectPercent').textContent = data.defect_percent + '%';
        document.getElementById('defectType').textContent = data.defect_type;
        document.getElementById('impactLevel').textContent = data.impact_level;
        document.getElementById('status').textContent = data.impact_level + ' IMPACT';
        updateDefectColor('defectPercent', data.defect_percent);
        updateImpactBadge('impactLevel', data.impact_level);
        updateImpactBadge('status', data.impact_level);
    } else {
        // Upload panel uses IDs prefixed with 'upload' (e.g. uploadDefectPercent)
        document.getElementById('uploadCatDisplay').textContent = data.category;
        document.getElementById('uploadDefectPercent').textContent = data.defect_percent + '%';
        document.getElementById('uploadDefectType').textContent = data.defect_type;
        document.getElementById('uploadImpactLevel').textContent = data.impact_level;
        document.getElementById('uploadStatus').textContent = data.impact_level + ' IMPACT';
        updateDefectColor('uploadDefectPercent', data.defect_percent);
        updateImpactBadge('uploadImpactLevel', data.impact_level);
        updateImpactBadge('uploadStatus', data.impact_level);
    }
}

function updateDefectColor(elementId, percent) {
    const element = document.getElementById(elementId);
    element.className = percent >= 30 ? 'defect-critical' : percent >= 15 ? 'defect-high' : percent >= 5 ? 'defect-medium' : 'defect-low';
}

function updateImpactBadge(elementId, impact) {
    const element = document.getElementById(elementId);
    element.className = impact === 'CRITICAL' ? 'impact-badge impact-critical' : impact === 'HIGH' ? 'impact-badge impact-high' : impact === 'MEDIUM' ? 'impact-badge impact-medium' : 'impact-badge impact-low';
}

function updateStatus(message, type) { document.getElementById(type === 'realtime' ? 'status' : 'uploadStatus').textContent = message; }

function showResultAlert(data) {
    const impact_msg = data.defect_percent >= 30 ? 'CRITICAL: Immediate attention required!' : data.defect_percent >= 15 ? 'HIGH: Schedule maintenance soon' : data.defect_percent >= 5 ? 'MEDIUM: Monitor closely' : 'LOW: Within acceptable limits';
    const alertMessage = `ANALYSIS COMPLETE\n\nDefect Percentage: ${data.defect_percent}%\nDefect Type: ${data.defect_type}\nImpact Level: ${data.impact_level}\n\n${impact_msg}`;
    alert(alertMessage);
}
