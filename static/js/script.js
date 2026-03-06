const socket = io();

const captionModeSelect = document.getElementById('caption-mode');
const captionLabel = document.getElementById('caption-label');
const captionOutput = document.getElementById('caption-output');

const sourceModeSelect = document.getElementById('source-mode');
const videoFileInput = document.getElementById('video-file');
const applySourceButton = document.getElementById('apply-source');
const statusText = document.getElementById('status-text');
const videoFeed = document.getElementById('video-feed');

const latestCaption = {
    label: 'Loading...',
    morse: 'Loading...'
};

function renderCaption() {
    const mode = captionModeSelect.value;

    if (mode === 'morse') {
        captionLabel.innerText = 'Morse Code:';
        captionOutput.innerText = latestCaption.morse;
        return;
    }

    captionLabel.innerText = 'Detected Object:';
    captionOutput.innerText = latestCaption.label;
}

function notifyCaptionMode(mode) {
    socket.emit('set_caption_mode', { mode });
}

function setStatus(message, isError = false) {
    statusText.innerText = message;
    statusText.style.color = isError ? '#ffb3b3' : '#c9ffd2';
}

function toggleFileInput() {
    const isUploadMode = sourceModeSelect.value === 'upload';
    videoFileInput.disabled = !isUploadMode;
}

async function applySource() {
    const formData = new FormData();
    formData.append('mode', sourceModeSelect.value);

    if (sourceModeSelect.value === 'upload') {
        const file = videoFileInput.files[0];
        if (!file) {
            setStatus('Please choose a video file before applying.', true);
            return;
        }
        formData.append('video_file', file);
    }

    applySourceButton.disabled = true;
    setStatus('Switching source...');

    try {
        const response = await fetch('/set_source', {
            method: 'POST',
            body: formData
        });

        const payload = await response.json();
        if (!response.ok || !payload.ok) {
            setStatus(payload.error || 'Failed to switch source.', true);
            return;
        }

        videoFeed.src = `/video_feed?t=${Date.now()}`;
        setStatus(
            sourceModeSelect.value === 'upload'
                ? 'Uploaded video source activated.'
                : 'Webcam source activated.'
        );
    } catch (error) {
        setStatus('Failed to reach server while switching source.', true);
    } finally {
        applySourceButton.disabled = false;
    }
}

sourceModeSelect.addEventListener('change', toggleFileInput);
applySourceButton.addEventListener('click', applySource);

captionModeSelect.addEventListener('change', function () {
    notifyCaptionMode(captionModeSelect.value);
    renderCaption();
});

socket.on('connect', function () {
    notifyCaptionMode(captionModeSelect.value);
    toggleFileInput();
    setStatus('Connected. Select webcam or upload a video, then click Apply Source.');
});

socket.on('update_caption', function (data){
    latestCaption.label = data.label || 'None';
    latestCaption.morse = data.morse || '';
    renderCaption();
});