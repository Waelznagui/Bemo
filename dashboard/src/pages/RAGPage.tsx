import React, { useCallback, useEffect, useRef, useState } from 'react';
import { motion, AnimatePresence } from 'motion/react';
import {
  CloudUpload, FileText, Trash2, Send, Bot, User,
  Loader2, ChevronDown, Sparkles, Plus, MessageSquare,
  BookOpen, X, CheckCircle2, AlertCircle, PanelLeft
} from 'lucide-react';
import { useDropzone } from 'react-dropzone';
import { toast, Toaster } from 'sonner';
import { API } from '../services/api';
import { ChatMessage, RagDocument } from '../types';
import { cn, generateId } from '../lib/utils';

// ── helpers ─────────────────────────────────────────────────────────────

function formatFileSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / 1024 / 1024).toFixed(2)} MB`;
}

function formatTime(iso: string): string {
  const d = new Date(iso);
  return d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
}

// ── Simple markdown renderer (bold, italic, bullet lists, code) ──────────
const MarkdownLine: React.FC<{ text: string }> = ({ text }) => {
  // Parse inline: **bold**, *italic*, `code`
  const parts: React.ReactNode[] = [];
  const regex = /(\*\*(.+?)\*\*|\*(.+?)\*|`(.+?)`)/g;
  let last = 0, match: RegExpExecArray | null;
  let key = 0;
  while ((match = regex.exec(text)) !== null) {
    if (match.index > last) parts.push(text.slice(last, match.index));
    if (match[2]) parts.push(<strong key={key++}>{match[2]}</strong>);
    else if (match[3]) parts.push(<em key={key++}>{match[3]}</em>);
    else if (match[4]) parts.push(
      <code key={key++}
        style={{ background: 'var(--surface-2)', padding: '1px 5px', borderRadius: 4, fontSize: '0.85em', fontFamily: 'monospace' }}>
        {match[4]}
      </code>
    );
    last = match.index + match[0].length;
  }
  if (last < text.length) parts.push(text.slice(last));
  return <>{parts}</>;
};

const MarkdownBody: React.FC<{ content: string }> = ({ content }) => {
  const lines = content.split('\n');
  const nodes: React.ReactNode[] = [];
  let bulletBuffer: string[] = [];
  let key = 0;

  const flushBullets = () => {
    if (bulletBuffer.length) {
      nodes.push(
        <ul key={key++} style={{ paddingLeft: 20, margin: '4px 0' }}>
          {bulletBuffer.map((b, i) => (
            <li key={i} style={{ marginBottom: 2 }}><MarkdownLine text={b} /></li>
          ))}
        </ul>
      );
      bulletBuffer = [];
    }
  };

  for (const raw of lines) {
    const line = raw.trimEnd();

    // Heading
    const h3 = line.match(/^###\s+(.*)/);
    const h2 = line.match(/^##\s+(.*)/);
    const h1 = line.match(/^#\s+(.*)/);
    if (h3) { flushBullets(); nodes.push(<h3 key={key++} style={{ fontSize: '0.95em', fontWeight: 700, margin: '10px 0 2px' }}><MarkdownLine text={h3[1]} /></h3>); continue; }
    if (h2) { flushBullets(); nodes.push(<h2 key={key++} style={{ fontSize: '1.05em', fontWeight: 700, margin: '12px 0 4px' }}><MarkdownLine text={h2[1]} /></h2>); continue; }
    if (h1) { flushBullets(); nodes.push(<h1 key={key++} style={{ fontSize: '1.15em', fontWeight: 800, margin: '12px 0 4px' }}><MarkdownLine text={h1[1]} /></h1>); continue; }

    // Bullet
    const bullet = line.match(/^[-*•]\s+(.*)/);
    if (bullet) { bulletBuffer.push(bullet[1]); continue; }

    // Numbered list
    const num = line.match(/^\d+\.\s+(.*)/);
    if (num) { bulletBuffer.push(num[1]); continue; }

    flushBullets();

    if (line === '') { nodes.push(<br key={key++} />); continue; }

    nodes.push(<p key={key++} style={{ margin: '3px 0' }}><MarkdownLine text={line} /></p>);
  }
  flushBullets();
  return <div style={{ lineHeight: 1.65 }}>{nodes}</div>;
};

// ── Source chip expandable ───────────────────────────────────────────────
const SourceCitation: React.FC<{ sources: Array<{ page: number; similarity_score: number }> }> = ({ sources }) => {
  const [open, setOpen] = useState(false);
  if (!sources || sources.length === 0) return null;
  return (
    <div className="mt-2">
      <button onClick={() => setOpen(v => !v)}
        className="flex items-center gap-1 text-[10px] font-semibold uppercase tracking-widest transition-opacity hover:opacity-80"
        style={{ color: 'var(--text-3)' }}>
        <ChevronDown className={cn('w-3 h-3 transition-transform', open && 'rotate-180')} />
        {sources.length} source{sources.length > 1 ? 's' : ''}
      </button>
      <AnimatePresence>
        {open && (
          <motion.div initial={{ height: 0, opacity: 0 }} animate={{ height: 'auto', opacity: 1 }}
            exit={{ height: 0, opacity: 0 }} className="overflow-hidden mt-1.5">
            <div className="flex flex-wrap gap-1.5">
              {sources.map((s, i) => (
                <span key={i} className="px-2 py-0.5 rounded text-[10px] font-mono"
                  style={{ background: 'var(--surface-2)', color: 'var(--text-3)' }}>
                  p.{s.page} · {(s.similarity_score * 100).toFixed(0)}%
                </span>
              ))}
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
};

// ── Chat bubble ─────────────────────────────────────────────────────────
const ChatBubble: React.FC<{ msg: ChatMessage }> = ({ msg }) => {
  const isUser = msg.role === 'user';
  return (
    <motion.div
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.25 }}
      className={cn('flex gap-3', isUser ? 'flex-row-reverse' : '')}>
      {/* Avatar */}
      <div className="w-7 h-7 rounded-full flex-shrink-0 flex items-center justify-center mt-0.5"
        style={{
          background: isUser ? 'var(--text-1)' : 'var(--gradient)',
          boxShadow: isUser ? 'none' : '0 0 10px var(--accent-glow)'
        }}>
        {isUser
          ? <User className="w-3.5 h-3.5" style={{ color: 'var(--bg)' }} />
          : <Bot className="w-3.5 h-3.5 text-white" />}
      </div>

      {/* Bubble */}
      <div className={cn('max-w-[75%] rounded-2xl px-4 py-3 text-[13.5px]', isUser ? 'rounded-tr-sm' : 'rounded-tl-sm')}
        style={{
          background: isUser ? 'var(--text-1)' : 'var(--surface-2)',
          color: isUser ? 'var(--bg)' : 'var(--text-1)',
          border: isUser ? 'none' : '1px solid var(--border)',
        }}>
        {isUser
          ? <p>{msg.content}</p>
          : <MarkdownBody content={msg.content} />}
        {!isUser && msg.sources && <SourceCitation sources={msg.sources} />}
        <p className="mt-1.5 text-[10px] opacity-40 text-right">{formatTime(msg.timestamp)}</p>
      </div>
    </motion.div>
  );
};

// ── Typing indicator ────────────────────────────────────────────────────
const TypingIndicator: React.FC = () => (
  <div className="flex gap-3">
    <div className="w-7 h-7 rounded-full flex items-center justify-center flex-shrink-0"
      style={{ background: 'var(--gradient)' }}>
      <Bot className="w-3.5 h-3.5 text-white" />
    </div>
    <div className="flex items-center gap-1 rounded-2xl rounded-tl-sm px-4 py-3"
      style={{ background: 'var(--surface-2)', border: '1px solid var(--border)' }}>
      {[0, 1, 2].map(i => (
        <motion.div key={i} className="w-1.5 h-1.5 rounded-full"
          style={{ background: 'var(--text-3)' }}
          animate={{ y: [0, -4, 0] }}
          transition={{ duration: 0.5, repeat: Infinity, delay: i * 0.13 }} />
      ))}
    </div>
  </div>
);

// ── Upload Panel ─────────────────────────────────────────────────────────
const UploadPanel: React.FC<{
  documents: RagDocument[];
  onDrop: (files: File[]) => void;
  onDelete: (doc: RagDocument) => void;
  isUploading: boolean;
  onClose: () => void;
}> = ({ documents, onDrop, onDelete, isUploading, onClose }) => {
  const { getRootProps, getInputProps, isDragActive } = useDropzone({
    onDrop,
    accept: { 'application/pdf': ['.pdf'], 'text/plain': ['.txt'], 'text/markdown': ['.md'] },
    multiple: true,
  } as any);

  return (
    <motion.div
      initial={{ x: '100%', opacity: 0 }}
      animate={{ x: 0, opacity: 1 }}
      exit={{ x: '100%', opacity: 0 }}
      transition={{ type: 'spring', stiffness: 300, damping: 30 }}
      className="absolute right-0 top-0 bottom-0 z-20 flex flex-col"
      style={{ width: 280, background: 'var(--surface)', border: '1px solid var(--border)', borderRadius: 16, overflow: 'hidden' }}>

      {/* Header */}
      <div className="flex items-center justify-between px-4 py-3"
        style={{ borderBottom: '1px solid var(--border)' }}>
        <div className="flex items-center gap-2">
          <BookOpen className="w-4 h-4" style={{ color: 'var(--text-2)' }} />
          <span className="text-[13px] font-semibold" style={{ color: 'var(--text-1)' }}>Knowledge Base</span>
        </div>
        <button onClick={onClose} className="p-1 rounded-lg hover:opacity-70 transition-opacity">
          <X className="w-4 h-4" style={{ color: 'var(--text-3)' }} />
        </button>
      </div>

      {/* Drop zone */}
      <div {...getRootProps()} className="mx-3 mt-3 rounded-xl border-2 border-dashed p-4 text-center cursor-pointer transition-all flex flex-col items-center gap-2"
        style={{
          borderColor: isDragActive ? 'var(--accent)' : 'var(--border-2)',
          background: isDragActive ? 'var(--accent-soft)' : 'transparent'
        }}>
        <input {...getInputProps()} />
        {isUploading
          ? <Loader2 className="w-6 h-6 animate-spin" style={{ color: 'var(--accent)' }} />
          : <CloudUpload className="w-6 h-6" style={{ color: isDragActive ? 'var(--accent)' : 'var(--text-3)' }} />}
        <p className="text-[11px]" style={{ color: isDragActive ? 'var(--accent)' : 'var(--text-3)' }}>
          {isDragActive ? 'Drop to upload' : isUploading ? 'Uploading…' : 'Drop PDF / TXT / MD or click'}
        </p>
      </div>

      {/* File list */}
      <div className="flex-1 overflow-y-auto px-3 py-2 space-y-1 mt-1">
        {documents.length === 0 ? (
          <p className="text-center text-[11px] py-8 opacity-40" style={{ color: 'var(--text-3)' }}>No documents yet</p>
        ) : documents.map(doc => (
          <div key={doc.id}
            className="group flex items-center gap-2 px-2.5 py-2 rounded-xl transition-all cursor-default"
            style={{ background: 'transparent' }}
            onMouseEnter={e => (e.currentTarget.style.background = 'var(--accent-soft)')}
            onMouseLeave={e => (e.currentTarget.style.background = 'transparent')}>
            <div className="w-7 h-7 rounded-lg flex items-center justify-center flex-shrink-0"
              style={{ background: 'var(--accent-soft)' }}>
              <FileText className="w-3.5 h-3.5" style={{ color: 'var(--accent)' }} />
            </div>
            <div className="flex-1 min-w-0">
              <p className="text-[12px] font-medium truncate" style={{ color: 'var(--text-1)' }}>{doc.name}</p>
              <p className="text-[10px]" style={{ color: 'var(--text-3)' }}>{formatFileSize(doc.size)}</p>
            </div>
            <button onClick={() => onDelete(doc)}
              className="opacity-0 group-hover:opacity-100 p-1 rounded transition-opacity hover:text-red-400"
              style={{ color: 'var(--text-3)' }}>
              <Trash2 className="w-3.5 h-3.5" />
            </button>
          </div>
        ))}
      </div>

      {/* Status bar */}
      <div className="px-4 py-2.5 flex items-center gap-2"
        style={{ borderTop: '1px solid var(--border)' }}>
        {documents.length > 0
          ? <><CheckCircle2 className="w-3.5 h-3.5" style={{ color: '#22c55e' }} />
            <span className="text-[11px]" style={{ color: 'var(--text-3)' }}>{documents.length} document{documents.length > 1 ? 's' : ''} indexed</span></>
          : <><AlertCircle className="w-3.5 h-3.5" style={{ color: '#f59e0b' }} />
            <span className="text-[11px]" style={{ color: 'var(--text-3)' }}>Upload a document to start</span></>}
      </div>
    </motion.div>
  );
};

// ── Conversation sidebar ─────────────────────────────────────────────────
interface Conversation {
  id: string;
  title: string;
  messages: ChatMessage[];
  createdAt: string;
}

const ConvSidebar: React.FC<{
  conversations: Conversation[];
  activeId: string | null;
  onSelect: (id: string) => void;
  onNew: () => void;
}> = ({ conversations, activeId, onSelect, onNew }) => (
  <div className="w-52 flex-shrink-0 flex flex-col gap-2 overflow-hidden"
    style={{ borderRight: '1px solid var(--border)', paddingRight: 12, marginRight: 4 }}>

    <button onClick={onNew}
      className="flex items-center gap-2 px-3 py-2 rounded-xl text-[12px] font-medium transition-all w-full"
      style={{ background: 'var(--surface-2)', color: 'var(--text-1)', border: '1px solid var(--border)' }}
      onMouseEnter={e => (e.currentTarget.style.borderColor = 'var(--accent)')}
      onMouseLeave={e => (e.currentTarget.style.borderColor = 'var(--border)')}>
      <Plus className="w-3.5 h-3.5" style={{ color: 'var(--accent)' }} />
      New chat
    </button>

    <div className="flex-1 overflow-y-auto space-y-0.5">
      {conversations.length === 0 ? (
        <p className="text-[11px] text-center py-6 opacity-40" style={{ color: 'var(--text-3)' }}>No conversations yet</p>
      ) : conversations.map(conv => (
        <button key={conv.id} onClick={() => onSelect(conv.id)}
          className="w-full flex items-center gap-2 px-2.5 py-2 rounded-xl text-left transition-all"
          style={{
            background: conv.id === activeId ? 'var(--accent-soft)' : 'transparent',
            border: conv.id === activeId ? '1px solid var(--accent-glow)' : '1px solid transparent',
          }}
          onMouseEnter={e => { if (conv.id !== activeId) e.currentTarget.style.background = 'var(--surface-2)'; }}
          onMouseLeave={e => { if (conv.id !== activeId) e.currentTarget.style.background = 'transparent'; }}>
          <MessageSquare className="w-3.5 h-3.5 flex-shrink-0" style={{ color: conv.id === activeId ? 'var(--accent)' : 'var(--text-3)' }} />
          <span className="truncate text-[12px]" style={{ color: 'var(--text-1)' }}>{conv.title}</span>
        </button>
      ))}
    </div>
  </div>
);

// ── Suggested questions ──────────────────────────────────────────────────
const SUGGESTIONS = [
  'Summarize the main topics',
  'What are the key concepts?',
  'Explain the first chapter',
  'List the important points',
];

// ── Main RAGPage ─────────────────────────────────────────────────────────
const RAGPage: React.FC = () => {
  const [conversations, setConversations] = useState<Conversation[]>(() => {
    try {
      const saved = localStorage.getItem('rag_conversations');
      return saved ? JSON.parse(saved) : [];
    } catch { return []; }
  });
  const [activeConvId, setActiveConvId] = useState<string | null>(() => {
    return localStorage.getItem('rag_active_conv') || null;
  });

  const [documents, setDocuments] = useState<RagDocument[]>([]);
  const [input, setInput] = useState('');
  const [isAsking, setIsAsking] = useState(false);
  const [isUploading, setIsUploading] = useState(false);
  const [showUpload, setShowUpload] = useState(false);
  const chatEndRef = useRef<HTMLDivElement>(null);
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  // Active conversation messages
  const activeConv = conversations.find(c => c.id === activeConvId) ?? null;
  const messages = activeConv?.messages ?? [];

  // Load docs on mount
  const loadDocs = useCallback(async () => {
    try { setDocuments(await API.getRagFiles()); } catch {}
  }, []);
  useEffect(() => { loadDocs(); }, [loadDocs]);

  // Auto-scroll
  useEffect(() => {
    chatEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, isAsking]);

  // Auto-resize textarea
  useEffect(() => {
    if (textareaRef.current) {
      textareaRef.current.style.height = 'auto';
      textareaRef.current.style.height = Math.min(textareaRef.current.scrollHeight, 120) + 'px';
    }
  }, [input]);

  // Create new conversation
  const createNewConv = useCallback(() => {
    const id = generateId();
    const conv: Conversation = {
      id,
      title: 'New chat',
      messages: [],
      createdAt: new Date().toISOString(),
    };
    setConversations(prev => [conv, ...prev]);
    setActiveConvId(id);
    setInput('');
  }, []);

  // Save to localStorage whenever conversations or activeConvId change
  useEffect(() => {
    localStorage.setItem('rag_conversations', JSON.stringify(conversations));
  }, [conversations]);

  useEffect(() => {
    if (activeConvId) {
      localStorage.setItem('rag_active_conv', activeConvId);
    }
  }, [activeConvId]);

  // Ensure there's always a conversation
  useEffect(() => {
    if (conversations.length === 0) createNewConv();
  }, []); // eslint-disable-line

  // Update messages in a conversation
  const updateConvMessages = (id: string, updater: (prev: ChatMessage[]) => ChatMessage[]) => {
    setConversations(prev => prev.map(c =>
      c.id === id ? { ...c, messages: updater(c.messages) } : c
    ));
  };

  // Update conversation title from first user message
  const setConvTitle = (id: string, title: string) => {
    setConversations(prev => prev.map(c =>
      c.id === id ? { ...c, title: title.slice(0, 40) + (title.length > 40 ? '…' : '') } : c
    ));
  };

  // Send message
  const handleSend = async (overrideQuery?: string) => {
    const q = (overrideQuery ?? input).trim();
    if (!q || isAsking) return;
    setInput('');

    // Make sure we have an active conversation
    let convId = activeConvId;
    if (!convId) {
      const id = generateId();
      const conv: Conversation = { id, title: q.slice(0, 40), messages: [], createdAt: new Date().toISOString() };
      setConversations(prev => [conv, ...prev]);
      setActiveConvId(id);
      convId = id;
    }

    const userMsg: ChatMessage = {
      id: generateId(),
      role: 'user',
      content: q,
      timestamp: new Date().toISOString(),
    };

    updateConvMessages(convId, prev => {
      if (prev.length === 0) setConvTitle(convId!, q);
      return [...prev, userMsg];
    });

    setIsAsking(true);
    try {
      const result = await API.askRag(q);
      const assistantMsg: ChatMessage = {
        id: generateId(),
        role: 'assistant',
        content: result.answer,
        sources: result.sources,
        timestamp: new Date().toISOString(),
      };
      updateConvMessages(convId, prev => [...prev, assistantMsg]);
    } catch {
      updateConvMessages(convId, prev => [...prev, {
        id: generateId(),
        role: 'assistant',
        content: "❌ Couldn't reach the backend. Is the server running?",
        timestamp: new Date().toISOString(),
      }]);
    } finally {
      setIsAsking(false);
    }
  };

  // File upload
  const onDrop = useCallback(async (files: File[]) => {
    setIsUploading(true);
    for (const file of files) {
      try {
        await API.uploadRagFile(file);
        toast.success(`"${file.name}" uploaded — indexing in background…`);
      } catch {
        toast.error(`Failed to upload "${file.name}"`);
      }
    }
    setIsUploading(false);
    await loadDocs();
  }, [loadDocs]);

  const handleDelete = async (doc: RagDocument) => {
    try {
      await API.deleteRagFile(doc.id);
      toast.info(`Removed "${doc.name}"`);
      await loadDocs();
    } catch {
      toast.error('Delete failed');
    }
  };

  return (
    <div className="flex flex-col" style={{ height: 'calc(100vh - 96px)' }}>
      <Toaster position="bottom-right" theme="dark" />

      {/* Header */}
      <header className="flex items-center justify-between mb-4 flex-shrink-0">
        <div>
          <h1 className="text-lg font-semibold" style={{ color: 'var(--text-1)' }}>Knowledge Chat</h1>
          <p className="text-[13px]" style={{ color: 'var(--text-3)' }}>Ask questions about your uploaded documents</p>
        </div>
      </header>

      {/* Main layout */}
      <div className="flex flex-1 gap-4 overflow-hidden min-h-0 relative">

        {/* Conversation sidebar */}
        <ConvSidebar
          conversations={conversations}
          activeId={activeConvId}
          onSelect={setActiveConvId}
          onNew={createNewConv}
        />

        {/* Chat area */}
        <div className="flex-1 flex flex-col overflow-hidden min-w-0">

          {/* Messages */}
          <div className="flex-1 overflow-y-auto px-1 py-2 space-y-4">
            {messages.length === 0 ? (
              <motion.div
                initial={{ opacity: 0, y: 12 }}
                animate={{ opacity: 1, y: 0 }}
                className="h-full flex flex-col items-center justify-center text-center gap-4">
                <div className="w-14 h-14 rounded-2xl flex items-center justify-center"
                  style={{ background: 'var(--gradient)', boxShadow: '0 8px 24px var(--accent-glow)' }}>
                  <Sparkles className="w-7 h-7 text-white" />
                </div>
                <div>
                  <p className="text-[15px] font-semibold mb-1" style={{ color: 'var(--text-1)' }}>Ask your documents anything</p>
                  <p className="text-[12px]" style={{ color: 'var(--text-3)' }}>
                    {documents.length === 0
                      ? 'Upload a document using the button above to get started'
                      : `${documents.length} document${documents.length > 1 ? 's' : ''} ready — start asking`}
                  </p>
                </div>
                <div className="flex flex-wrap gap-2 justify-center max-w-sm mt-2">
                  {SUGGESTIONS.map(s => (
                    <button key={s} onClick={() => handleSend(s)}
                      className="px-3 py-1.5 rounded-full text-[11px] font-medium transition-all"
                      style={{ border: '1px solid var(--border-2)', color: 'var(--text-3)', background: 'var(--surface-2)' }}
                      onMouseEnter={e => { e.currentTarget.style.borderColor = 'var(--accent)'; e.currentTarget.style.color = 'var(--accent)'; }}
                      onMouseLeave={e => { e.currentTarget.style.borderColor = 'var(--border-2)'; e.currentTarget.style.color = 'var(--text-3)'; }}>
                      {s}
                    </button>
                  ))}
                </div>
              </motion.div>
            ) : (
              <>
                {messages.map(msg => <ChatBubble key={msg.id} msg={msg} />)}
                {isAsking && <TypingIndicator />}
                <div ref={chatEndRef} />
              </>
            )}
          </div>

          {/* Input bar */}
          <div className="pt-3 pb-1 flex-shrink-0">
            <div className="flex items-end gap-2 rounded-2xl pl-2 pr-4 py-2 transition-all"
              style={{
                background: 'var(--surface-2)',
                border: '1px solid var(--border)',
                boxShadow: '0 0 0 0 transparent',
              }}
              onFocusCapture={e => (e.currentTarget.style.borderColor = 'var(--accent)')}
              onBlurCapture={e => (e.currentTarget.style.borderColor = 'var(--border)')}>
              
              {/* "+ Add Context / Upload File" Button */}
              <button
                onClick={() => setShowUpload(true)}
                title="Add Context / Upload File"
                className="w-8 h-8 rounded-full flex items-center justify-center transition-all flex-shrink-0 mb-0.5"
                style={{
                  background: 'var(--surface)',
                  color: 'var(--text-2)',
                  border: '1px solid var(--border)',
                }}
                onMouseEnter={e => e.currentTarget.style.background = 'var(--surface-2)'}
                onMouseLeave={e => e.currentTarget.style.background = 'var(--surface)'}
              >
                <Plus className="w-5 h-5 flex-shrink-0" />
              </button>

              <textarea
                ref={textareaRef}
                value={input}
                onChange={e => setInput(e.target.value)}
                onKeyDown={e => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); handleSend(); } }}
                placeholder="Ask a question about your documents… (Enter to send, Shift+Enter for newline)"
                rows={1}
                className="flex-1 bg-transparent text-[13px] resize-none focus:outline-none mb-1.5 ml-2"
                style={{ color: 'var(--text-1)', maxHeight: 120, lineHeight: 1.5 }} />
              <button
                onClick={() => handleSend()}
                disabled={!input.trim() || isAsking}
                className="p-2 rounded-xl transition-all flex-shrink-0 mb-0.5"
                style={{
                  background: input.trim() && !isAsking ? 'var(--gradient)' : 'var(--surface)',
                  color: input.trim() && !isAsking ? 'white' : 'var(--text-3)',
                  boxShadow: input.trim() && !isAsking ? '0 4px 12px var(--accent-glow)' : 'none',
                }}>
                {isAsking ? <Loader2 className="w-4 h-4 animate-spin" /> : <Send className="w-4 h-4" />}
              </button>
            </div>
            <p className="text-center text-[10px] mt-1.5 opacity-40" style={{ color: 'var(--text-3)' }}>
              Answers are based strictly on your uploaded documents
            </p>
          </div>
        </div>

        {/* Upload panel (slide-in from right) */}
        <AnimatePresence>
          {showUpload && (
            <UploadPanel
              documents={documents}
              onDrop={onDrop}
              onDelete={handleDelete}
              isUploading={isUploading}
              onClose={() => setShowUpload(false)}
            />
          )}
        </AnimatePresence>
      </div>
    </div>
  );
};

export default RAGPage;
