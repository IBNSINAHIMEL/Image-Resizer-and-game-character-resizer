// Global state
let selectedFiles = [];
let currentTool = 'resizer';
let isProcessing = false;

// DOM Elements
const elements = {
    dropZone: document.getElementById('dropZone'),
    fileInput: document.getElementById('fileInput'),
    previewContainer: document.getElementById('previewContainer'),
    previewGrid: document.getElementById('previewGrid'),
    fileCount: document.getElementById('fileCount'),
    processBtn: document.getElementById('processBtn'),
    progressContainer: document.getElementById('progressContainer'),
    progressFill: document.getElementById('progressFill'),
    progressText: document.getElementById('progressText'),
    resultContainer: document.getElementById('resultContainer'),
    downloadLink: document.getElementById('downloadLink'),
    navButtons: document.querySelectorAll('.nav-btn'),
    toolOptions: document.querySelectorAll('.tool-options')
};

/**
 * 1. TOOL SWITCHING LOGIC
 */
elements.navButtons.forEach(btn => {
    btn.addEventListener('click', (e) => {
        const tool = btn.dataset.tool;
        if (currentTool === tool) return;

        // UI Updates
        elements.navButtons.forEach(b => b.classList.remove('active'));
        btn.classList.add('active');

        elements.toolOptions.forEach(opt => {
            opt.classList.toggle('active', opt.id === `${tool}-options`);
        });

        currentTool = tool;
    });
});

/**
 * 2. FILE HANDLING & DOUBLE-UPLOAD FIX
 */

// Click trigger - fixed to prevent double-triggering
elements.dropZone.addEventListener('click', (e) => {
    // Only trigger if the user didn't click the input directly (prevents recursion)
    if (e.target !== elements.fileInput) {
        elements.fileInput.click();
    }
});

// Drag & Drop visual feedback
['dragenter', 'dragover'].forEach(name => {
    elements.dropZone.addEventListener(name, (e) => {
        e.preventDefault();
        elements.dropZone.classList.add('drag-over');
    }, false);
});

['dragleave', 'drop'].forEach(name => {
    elements.dropZone.addEventListener(name, (e) => {
        e.preventDefault();
        elements.dropZone.classList.remove('drag-over');
    }, false);
});

elements.dropZone.addEventListener('drop', (e) => {
    handleFiles(e.dataTransfer.files);
});

elements.fileInput.addEventListener('change', (e) => {
    handleFiles(e.target.files);
    // Reset value so the same file can be uploaded again if deleted
    elements.fileInput.value = ''; 
});

function handleFiles(files) {
    const newFiles = Array.from(files).filter(file => file.type.startsWith('image/'));
    
    if (newFiles.length === 0) return;

    // Deduplication check
    const existingKeys = new Set(selectedFiles.map(f => `${f.name}-${f.size}`));
    
    newFiles.forEach(file => {
        const key = `${file.name}-${file.size}`;
        if (!existingKeys.has(key)) {
            selectedFiles.push(file);
        }
    });

    updateUI();
}

/**
 * 3. UI UPDATES (Preview & Counters)
 */
function updateUI() {
    elements.previewGrid.innerHTML = '';
    
    const hasFiles = selectedFiles.length > 0;
    elements.previewContainer.style.display = hasFiles ? 'block' : 'none';
    elements.processBtn.disabled = !hasFiles;
    
    if (elements.fileCount) {
        elements.fileCount.textContent = `${selectedFiles.length} file${selectedFiles.length !== 1 ? 's' : ''}`;
    }

    selectedFiles.forEach((file, index) => {
        const reader = new FileReader();
        const item = document.createElement('div');
        item.className = 'preview-item';
        
        reader.onload = (e) => {
            item.innerHTML = `
                <img src="${e.target.result}" alt="preview">
                <button class="remove-btn" onclick="removeFile(${index})">×</button>
            `;
        };
        reader.readAsDataURL(file);
        elements.previewGrid.appendChild(item);
    });
}

window.removeFile = (index) => {
    selectedFiles.splice(index, 1);
    updateUI();
};

/**
 * 4. SERVER PROCESSING
 */
elements.processBtn.addEventListener('click', async () => {
    if (isProcessing || selectedFiles.length === 0) return;

    isProcessing = true;
    toggleProcessingState(true);

    const formData = new FormData();
    selectedFiles.forEach(file => formData.append('files[]', file));
    
    formData.append('tool', currentTool);
    formData.append('format', document.getElementById('outputFormat').value);

    // Dynamic parameter gathering based on tool
    if (currentTool === 'resizer') {
        formData.append('width', document.getElementById('resize_width').value);
        formData.append('height', document.getElementById('resize_height').value);
        formData.append('resize_mode', document.getElementById('resizeMode').value);
    } else {
        formData.append('width', document.getElementById('game_width').value);
        formData.append('height', document.getElementById('game_height').value);
        formData.append('slim_option', document.getElementById('slimOption').value);
    }

    try {
        updateProgress(40, 'Processing on server...');
        
        const response = await fetch('/process', { method: 'POST', body: formData });
        const data = await response.json();

        if (!data.success) throw new Error(data.error || 'Server error');

        updateProgress(100, 'Complete!');
        showResults(data);

    } catch (error) {
        alert('Error: ' + error.message);
        toggleProcessingState(false);
    } finally {
        isProcessing = false;
    }
});

function toggleProcessingState(active) {
    elements.processBtn.disabled = active;
    elements.progressContainer.style.display = active ? 'block' : 'none';
    elements.resultContainer.style.display = 'none';
}

function updateProgress(percent, text) {
    elements.progressFill.style.width = `${percent}%`;
    elements.progressText.textContent = text;
}

function showResults(data) {
    elements.progressContainer.style.display = 'none';
    elements.resultContainer.style.display = 'block';
    elements.downloadLink.href = data.download_url;
}

window.resetApp = () => {
    selectedFiles = [];
    updateUI();
    elements.resultContainer.style.display = 'none';
    elements.progressContainer.style.display = 'none';
};