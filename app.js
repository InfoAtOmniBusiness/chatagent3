/**
 * Voice Agent Frontend Application
 */

class VoiceAgent {
    constructor() {
        this.ws = null;
        this.audioContext = null;
        this.mediaStream = null;
        this.audioWorkletNode = null;
        this.isRecording = false;
        this.audioQueue = [];
        this.isPlaying = false;
        this.currentAssistantText = '';
        
        // DOM elements
        this.statusEl = document.getElementById('status');
        this.statusTextEl = document.getElementById('status-text');
        this.conversationEl = document.getElementById('conversation');
        this.currentTranscriptEl = document.getElementById('current-transcript');
        this.talkBtn = document.getElementById('talk-btn');
        this.clearBtn = document.getElementById('clear-btn');
        
        // Bind event handlers
        this.talkBtn.addEventListener('mousedown', () => this.startRecording());
        this.talkBtn.addEventListener('mouseup', () => this.stopRecording());
        this.talkBtn.addEventListener('touchstart', (e) => {
            e.preventDefault();
            this.startRecording();
        });
        this.talkBtn.addEventListener('touchend', (e) => {
            e.preventDefault();
            this.stopRecording();
        });
        this.clearBtn.addEventListener('click', () => this.clearConversation());
        
        // Initialize
        this.init();
    }
    
    async init() {
        try {
            // Initialize audio context
            this.audioContext = new (window.AudioContext || window.webkitAudioContext)({
                sampleRate: 16000
            });
            
            // Request microphone access
            this.mediaStream = await navigator.mediaDevices.getUserMedia({
                audio: {
                    channelCount: 1,
                    sampleRate: 16000,
                    echoCancellation: true,
                    noiseSuppression: true,
                }
            });
            
            console.log('Microphone access granted');
            
            // Connect to WebSocket
            this.connect();
            
        } catch (error) {
            console.error('Initialization error:', error);
            this.updateStatus('Error: ' + error.message, 'error');
        }
    }
    
    connect() {
        const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
        const wsUrl = `${protocol}//${window.location.host}/voice/ws`;
        
        console.log('Connecting to:', wsUrl);
        this.updateStatus('Connecting...', 'connecting');
        
        this.ws = new WebSocket(wsUrl);
        
        this.ws.onopen = () => {
            console.log('WebSocket connected');
            this.updateStatus('Connected', 'connected');
            this.talkBtn.disabled = false;
        };
        
        this.ws.onmessage = (event) => {
            this.handleMessage(JSON.parse(event.data));
        };
        
        this.ws.onerror = (error) => {
            console.error('WebSocket error:', error);
            this.updateStatus('Connection error', 'error');
        };
        
        this.ws.onclose = () => {
            console.log('WebSocket disconnected');
            this.updateStatus('Disconnected', 'disconnected');
            this.talkBtn.disabled = true;
            
            // Attempt to reconnect after 3 seconds
            setTimeout(() => this.connect(), 3000);
        };
    }
    
    handleMessage(message) {
        console.log('Received:', message.type);
        
        switch (message.type) {
            case 'session_started':
                console.log('Session ID:', message.session_id);
                break;
            
            case 'transcript_partial':
                this.currentTranscriptEl.textContent = message.text;
                break;
            
            case 'transcript_final':
                this.addMessage('user', message.text);
                this.currentTranscriptEl.textContent = '';
                break;
            
            case 'assistant_text':
                if (!message.final) {
                    this.currentAssistantText += message.text;
                    this.updateAssistantMessage(this.currentAssistantText);
                } else {
                    this.currentAssistantText = '';
                }
                break;
            
            case 'audio':
                this.playAudio(message.data);
                break;
            
            case 'error':
                console.error('Server error:', message.message);
                this.updateStatus('Error: ' + message.message, 'error');
                break;
            
            case 'pong':
                // Keep-alive response
                break;
        }
    }
    
    async startRecording() {
        if (this.isRecording || !this.ws || this.ws.readyState !== WebSocket.OPEN) {
            return;
        }
        
        console.log('Starting recording...');
        this.isRecording = true;
        this.talkBtn.classList.add('recording');
        this.talkBtn.querySelector('.talk-text').textContent = 'Recording...';
        this.updateStatus('Recording', 'recording');
        this.currentTranscriptEl.textContent = 'Listening...';
        
        try {
            // Create audio processor
            const source = this.audioContext.createMediaStreamSource(this.mediaStream);
            const processor = this.audioContext.createScriptProcessor(4096, 1, 1);
            
            processor.onaudioprocess = (e) => {
                if (!this.isRecording) return;
                
                const inputData = e.inputBuffer.getChannelData(0);
                
                // Convert float32 to int16 PCM
                const pcmData = new Int16Array(inputData.length);
                for (let i = 0; i < inputData.length; i++) {
                    const s = Math.max(-1, Math.min(1, inputData[i]));
                    pcmData[i] = s < 0 ? s * 0x8000 : s * 0x7FFF;
                }
                
                // Send to server
                const base64 = this.arrayBufferToBase64(pcmData.buffer);
                this.ws.send(JSON.stringify({
                    type: 'audio',
                    data: base64
                }));
            };
            
            source.connect(processor);
            processor.connect(this.audioContext.destination);
            
            // Store for cleanup
            this.audioProcessor = processor;
            this.audioSource = source;
            
        } catch (error) {
            console.error('Recording error:', error);
            this.stopRecording();
        }
    }
    
    stopRecording() {
        if (!this.isRecording) return;
        
        console.log('Stopping recording...');
        this.isRecording = false;
        this.talkBtn.classList.remove('recording');
        this.talkBtn.querySelector('.talk-text').textContent = 'Click to Talk';
        this.updateStatus('Processing...', 'processing');
        
        // Clean up audio processor
        if (this.audioProcessor) {
            this.audioProcessor.disconnect();
            this.audioSource.disconnect();
            this.audioProcessor = null;
            this.audioSource = null;
        }
        
        // Send end_turn message
        if (this.ws && this.ws.readyState === WebSocket.OPEN) {
            this.ws.send(JSON.stringify({ type: 'end_turn' }));
        }
    }
    
    async playAudio(base64Data) {
        try {
            // Decode base64 to array buffer
            const binaryString = atob(base64Data);
            const bytes = new Uint8Array(binaryString.length);
            for (let i = 0; i < binaryString.length; i++) {
                bytes[i] = binaryString.charCodeAt(i);
            }
            
            // Decode audio data
            const audioBuffer = await this.audioContext.decodeAudioData(bytes.buffer);
            
            // Create audio source
            const source = this.audioContext.createBufferSource();
            source.buffer = audioBuffer;
            source.connect(this.audioContext.destination);
            
            // Play
            source.start(0);
            
            console.log('Playing audio chunk');
            
        } catch (error) {
            console.error('Audio playback error:', error);
        }
    }
    
    addMessage(role, text) {
        // Remove placeholder if present
        const placeholder = this.conversationEl.querySelector('.message-placeholder');
        if (placeholder) {
            placeholder.remove();
        }
        
        const messageEl = document.createElement('div');
        messageEl.className = `message ${role}`;
        
        const labelEl = document.createElement('div');
        labelEl.className = 'message-label';
        labelEl.textContent = role === 'user' ? 'You' : 'Assistant';
        
        const textEl = document.createElement('div');
        textEl.className = 'message-text';
        textEl.textContent = text;
        
        messageEl.appendChild(labelEl);
        messageEl.appendChild(textEl);
        
        this.conversationEl.appendChild(messageEl);
        
        // Store reference if assistant message
        if (role === 'assistant') {
            this.currentAssistantMessageEl = textEl;
        }
        
        // Scroll to bottom
        this.conversationEl.scrollTop = this.conversationEl.scrollHeight;
    }
    
    updateAssistantMessage(text) {
        if (!this.currentAssistantMessageEl) {
            this.addMessage('assistant', text);
        } else {
            this.currentAssistantMessageEl.textContent = text;
            this.conversationEl.scrollTop = this.conversationEl.scrollHeight;
        }
    }
    
    clearConversation() {
        this.conversationEl.innerHTML = '<div class="message-placeholder">Click the microphone button below to start talking</div>';
        this.currentAssistantMessageEl = null;
        this.currentAssistantText = '';
    }
    
    updateStatus(text, state) {
        this.statusTextEl.textContent = text;
        this.statusEl.className = `status ${state}`;
    }
    
    arrayBufferToBase64(buffer) {
        const bytes = new Uint8Array(buffer);
        let binary = '';
        for (let i = 0; i < bytes.byteLength; i++) {
            binary += String.fromCharCode(bytes[i]);
        }
        return btoa(binary);
    }
}

// Initialize app when DOM is ready
if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', () => new VoiceAgent());
} else {
    new VoiceAgent();
}
