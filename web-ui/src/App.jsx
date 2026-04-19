import React, { useState, useRef, useEffect } from 'react';
import {
  Youtube, FileText, Sparkles, Loader2, Video,
  MessageSquare, Scale, BookOpen, Mic, Send, Upload,
  CheckCircle, AlertCircle, X
} from 'lucide-react';

const API = 'http://localhost:8000';

const MODES = [
  { id: 'chat',    name: 'Chat',          icon: <MessageSquare size={18}/>, color: '#6e7aff', desc: 'Ask questions about the document' },
  { id: 'debate',  name: 'Debate',        icon: <Scale size={18}/>,         color: '#ff4b2b', desc: 'Challenge the AI on topics' },
  { id: 'summary', name: 'Summary',       icon: <BookOpen size={18}/>,      color: '#00d2ff', desc: 'Get a quick structured overview' },
  { id: 'audio',   name: 'Audio Podcast', icon: <Mic size={18}/>,           color: '#9d50bb', desc: 'High-quality MP3 voiceover' },
  { id: 'video',   name: 'Video Podcast', icon: <Video size={18}/>,         color: '#ffcc33', desc: 'Cinematic Alex & Sam video' },
];

function Toast({ msg, type, onClose }) {
  useEffect(() => {
    const t = setTimeout(onClose, 4000);
    return () => clearTimeout(t);
  }, []);
  return (
    <div className={`toast toast-${type}`}>
      {type === 'error' ? <AlertCircle size={16}/> : <CheckCircle size={16}/>}
      <span>{msg}</span>
      <button onClick={onClose}><X size={14}/></button>
    </div>
  );
}

export default function App() {
  const [mode, setMode]               = useState('chat');
  const [youtubeUrl, setYoutubeUrl]   = useState('');
  const [pdfFile, setPdfFile]         = useState(null);
  const [pdfLoaded, setPdfLoaded]     = useState(false);
  const [message, setMessage]         = useState('');
  const [chatHistory, setChatHistory] = useState([]);
  const [loading, setLoading]         = useState(false);
  const [statusMsg, setStatusMsg]     = useState('');
  const [mediaResult, setMediaResult] = useState(null); // {type: 'audio'|'video', url}
  const [toast, setToast]             = useState(null);
  const chatEndRef = useRef(null);
  const fileInputRef = useRef(null);

  useEffect(() => {
    chatEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [chatHistory]);

  // ── Mode switch: clear chat history for non-chat modes
  const handleModeSwitch = (newMode) => {
    setMode(newMode);
    setMediaResult(null);
    if (!['chat','debate'].includes(newMode)) {
      setChatHistory([]);
    }
  };

  // ── PDF Upload ──────────────────────────────────────────────────────────────
  const handlePdfUpload = async (file) => {
    if (!file) return;
    setPdfFile(file);
    setPdfLoaded(false);
    setStatusMsg('Uploading & parsing PDF...');
    setLoading(true);

    const form = new FormData();
    form.append('file', file);

    try {
      const res = await fetch(`${API}/ingest-pdf`, { method: 'POST', body: form });
      if (!res.ok) {
        const err = await res.json();
        throw new Error(err.detail || 'Upload failed');
      }
      const data = await res.json();
      setPdfLoaded(true);
      setToast({ msg: `✅ PDF loaded: ${data.label}`, type: 'success' });
    } catch (e) {
      setToast({ msg: e.message, type: 'error' });
      setPdfFile(null);
    } finally {
      setLoading(false);
      setStatusMsg('');
    }
  };

  // ── Main Action ─────────────────────────────────────────────────────────────
  const handleAction = async () => {
    if (loading) return;
    if (!youtubeUrl.trim() && !pdfLoaded) {
      setToast({ msg: 'Please provide a YouTube URL or upload a PDF first.', type: 'error' });
      return;
    }

    const userMsg = message.trim();

    if (['chat','debate'].includes(mode) && !userMsg) {
      setToast({ msg: 'Please type a message first.', type: 'error' });
      return;
    }

    // Add user bubble to chat
    if (['chat','debate'].includes(mode)) {
      setChatHistory(h => [...h, { role: 'user', text: userMsg }]);
      setMessage('');
    }

    setLoading(true);
    setMediaResult(null);
    const statusMessages = {
      chat:    'Searching document...',
      debate:  'Building counter-argument...',
      summary: 'Summarizing content...',
      audio:   'Generating dialogue script & TTS...',
      video:   'Writing script → TTS → Rendering video...',
    };
    setStatusMsg(statusMessages[mode] || 'Processing...');

    try {
      const res = await fetch(`${API}/generate`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          url: youtubeUrl.trim(),
          mode,
          user_message: userMsg,
        }),
      });

      if (!res.ok) {
        const err = await res.json();
        throw new Error(err.detail || 'Server error');
      }

      const data = await res.json();

      if (data.type === 'text') {
        if (['chat','debate'].includes(mode)) {
          setChatHistory(h => [...h, { role: 'ai', text: data.content }]);
        } else {
          // summary
          setChatHistory([{ role: 'ai', text: data.content }]);
        }
      } else if (data.type === 'audio' || data.type === 'video') {
        setMediaResult({ type: data.type, url: data.content });
      }
    } catch (e) {
      setToast({ msg: e.message, type: 'error' });
      if (['chat','debate'].includes(mode)) {
        setChatHistory(h => [...h, { role: 'ai', text: `❌ Error: ${e.message}`, isError: true }]);
      }
    } finally {
      setLoading(false);
      setStatusMsg('');
    }
  };

  const handleKeyDown = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleAction();
    }
  };

  const isConversationMode = ['chat','debate'].includes(mode);
  const isMediaMode = ['audio','video'].includes(mode);
  const currentModeColor = MODES.find(m => m.id === mode)?.color || '#6e7aff';

  return (
    <div className="app fade-in">
      {toast && (
        <Toast msg={toast.msg} type={toast.type} onClose={() => setToast(null)} />
      )}

      <header className="header">
        <div className="header-glow" />
        <h1 className="logo">Sonic Nebula</h1>
        <p className="tagline">One Hub. Any Source. Unlimited Cinematic Insights.</p>
      </header>

      <div className="layout">
        {/* ── LEFT PANEL ──────────────────────────────────────── */}
        <aside className="left-panel">

          {/* Input Source */}
          <div className="card" id="input-source-card">
            <h2 className="card-title">
              <Sparkles size={20} color="#ffcc33" /> 1. Input Source
            </h2>

            <div className="source-tabs">
              <div className="source-group">
                <label className="source-label"><Youtube size={13}/> YouTube URL</label>
                <input
                  id="youtube-url-input"
                  type="text"
                  placeholder="https://www.youtube.com/watch?v=..."
                  value={youtubeUrl}
                  onChange={e => { setYoutubeUrl(e.target.value); setPdfLoaded(false); setPdfFile(null); }}
                  className="text-input"
                />
              </div>

              <div className="divider-or"><span>or</span></div>

              <div className="source-group">
                <label className="source-label"><FileText size={13}/> PDF Document</label>
                <div
                  className={`drop-zone ${pdfLoaded ? 'loaded' : ''}`}
                  onClick={() => fileInputRef.current?.click()}
                  onDragOver={e => e.preventDefault()}
                  onDrop={e => { e.preventDefault(); handlePdfUpload(e.dataTransfer.files[0]); }}
                >
                  <input
                    ref={fileInputRef}
                    type="file"
                    accept=".pdf"
                    style={{ display: 'none' }}
                    onChange={e => handlePdfUpload(e.target.files[0])}
                  />
                  {pdfLoaded ? (
                    <span className="drop-loaded"><CheckCircle size={14}/> {pdfFile?.name}</span>
                  ) : (
                    <span><Upload size={14}/> Drop PDF or click to browse</span>
                  )}
                </div>
              </div>
            </div>
          </div>

          {/* Mode Selection */}
          <div className="card" id="mode-selection-card">
            <h2 className="card-title" style={{ marginBottom: '14px' }}>
              🚀 2. Select Mode
            </h2>
            <div className="modes-list">
              {MODES.map(m => (
                <button
                  key={m.id}
                  id={`mode-btn-${m.id}`}
                  className={`mode-item ${mode === m.id ? 'mode-active' : ''}`}
                  style={{ '--accent': m.color }}
                  onClick={() => handleModeSwitch(m.id)}
                >
                  <span className="mode-icon">{m.icon}</span>
                  <span className="mode-text">
                    <span className="mode-name">{m.name}</span>
                    <span className="mode-desc">{m.desc}</span>
                  </span>
                </button>
              ))}
            </div>
          </div>
        </aside>

        {/* ── RIGHT PANEL ─────────────────────────────────────── */}
        <main className="right-panel">
          <div className="card hub-card">
            <h2 className="card-title">⚡ Live Production Hub</h2>

            {/* Chat / Result area */}
            <div className="output-area">
              {chatHistory.length === 0 && !mediaResult && !loading && (
                <div className="placeholder-msg">
                  <div className="placeholder-icon">🎙</div>
                  <p>Select a mode, load a source, and hit Generate.</p>
                </div>
              )}

              {/* Chat bubbles */}
              {chatHistory.map((msg, i) => (
                <div key={i} className={`bubble ${msg.role === 'user' ? 'bubble-user' : 'bubble-ai'} ${msg.isError ? 'bubble-error' : ''}`}>
                  <div className="bubble-label">{msg.role === 'user' ? 'You' : 'Nebula AI'}</div>
                  <div className="bubble-text">{msg.text}</div>
                </div>
              ))}

              {/* Loading spinner bubble */}
              {loading && isConversationMode && (
                <div className="bubble bubble-ai">
                  <div className="bubble-label">Nebula AI</div>
                  <div className="thinking">
                    <span/><span/><span/>
                  </div>
                </div>
              )}

              {/* Media result */}
              {mediaResult && (
                <div className="media-result">
                  {mediaResult.type === 'audio' && (
                    <div className="audio-player-wrapper">
                      <div className="audio-icon">🎵</div>
                      <p>Your Audio Podcast is ready!</p>
                      <audio controls src={mediaResult.url} className="audio-player" />
                      <a href={mediaResult.url} download className="download-btn">⬇ Download MP3</a>
                    </div>
                  )}
                  {mediaResult.type === 'video' && (
                    <div className="video-player-wrapper">
                      <video controls src={mediaResult.url} className="video-player" />
                      <a href={mediaResult.url} download className="download-btn">⬇ Download MP4</a>
                    </div>
                  )}
                </div>
              )}

              {/* Non-chat loading */}
              {loading && !isConversationMode && (
                <div className="loading-state">
                  <Loader2 size={32} className="spin" color={currentModeColor} />
                  <span>{statusMsg}</span>
                </div>
              )}

              <div ref={chatEndRef} />
            </div>

            {/* Input area */}
            <div className="input-bar" style={{ '--accent': currentModeColor }}>
              {isConversationMode ? (
                <>
                  <textarea
                    id="message-input"
                    className="msg-input"
                    placeholder={mode === 'chat' ? 'Ask anything about the document...' : 'State your position or topic...'}
                    value={message}
                    onChange={e => setMessage(e.target.value)}
                    onKeyDown={handleKeyDown}
                    rows={2}
                  />
                  <button
                    id="send-btn"
                    className="send-btn"
                    onClick={handleAction}
                    disabled={loading}
                    style={{ background: currentModeColor }}
                  >
                    {loading ? <Loader2 size={18} className="spin"/> : <Send size={18}/>}
                  </button>
                </>
              ) : (
                <button
                  id="generate-btn"
                  className="generate-btn"
                  onClick={handleAction}
                  disabled={loading}
                  style={{ '--accent': currentModeColor }}
                >
                  {loading
                    ? <><Loader2 size={18} className="spin"/> {statusMsg}</>
                    : `Generate ${MODES.find(m=>m.id===mode)?.name}`}
                </button>
              )}
            </div>
          </div>
        </main>
      </div>
    </div>
  );
}
