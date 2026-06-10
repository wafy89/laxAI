import { useState, useEffect, useRef, useCallback } from 'react';
import { useSearchParams } from 'react-router-dom';
import { clsx } from 'clsx';
import { Document, Page, pdfjs } from 'react-pdf';
import 'react-pdf/dist/Page/TextLayer.css';
import 'react-pdf/dist/Page/AnnotationLayer.css';
import { ChatMessage } from '../components/chat/ChatMessage';
import { ChatInput } from '../components/chat/ChatInput';
import { NeedsInfoDialog } from '../components/chat/NeedsInfoDialog';
import { FileViewer } from '../components/chat/FileViewer';
import { Spinner } from '../components/ui/Spinner';
import { Badge } from '../components/ui/Badge';
import * as chatApi from '../api/chat';
import type { ChatResponse, ChatHistoryMessage, ChatSession, Fact } from '../types';

pdfjs.GlobalWorkerOptions.workerSrc = new URL(
  'pdfjs-dist/build/pdf.worker.min.mjs',
  import.meta.url,
).toString();

type Message = {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  citations?: ChatResponse['citations'];
  fileContent?: string | null;
};

export function Chat() {
  const [searchParams, setSearchParams] = useSearchParams();
  const sessionId = searchParams.get('session_id') || '';

  const [messages, setMessages] = useState<Message[]>([]);
  const [loading, setLoading] = useState(false);
  const [mode, setMode] = useState<'legacy' | 'agentic'>('legacy');
  const [needsInfo, setNeedsInfo] = useState<string[] | null>(null);
  const [needsDialogOpen, setNeedsDialogOpen] = useState(false);
  const [historyLoaded, setHistoryLoaded] = useState(false);
  const [sessionReady, setSessionReady] = useState(false);
  const bottomRef = useRef<HTMLDivElement>(null);
  const [aiHealthy, setAiHealthy] = useState<boolean | null>(null);
  const [viewerFile, setViewerFile] = useState<{
    fileId: string;
    fileName: string;
    pageNumber: number | null;
    highlightText: string;
  } | null>(null);

  const [previewFile, setPreviewFile] = useState<File | null>(null);
  const [previewNumPages, setPreviewNumPages] = useState<number | null>(null);
  const [previewError, setPreviewError] = useState<string | null>(null);
  const [previewText, setPreviewText] = useState<string | null>(null);

  const [sessions, setSessions] = useState<ChatSession[]>([]);
  const [dropdownOpen, setDropdownOpen] = useState(false);
  const [renamingId, setRenamingId] = useState<string | null>(null);
  const [renameValue, setRenameValue] = useState('');
  const dropdownRef = useRef<HTMLDivElement>(null);

  // Facts panel state
  const [factsOpen, setFactsOpen] = useState(false);
  const [facts, setFacts] = useState<Fact[]>([]);
  const [excludedFactIds, setExcludedFactIds] = useState<string[]>([]);

  // Private mode state
  const [isPrivate, setIsPrivate] = useState(false);
  const [privateDialogOpen, setPrivateDialogOpen] = useState(false);
  const [privateDialogFacts, setPrivateDialogFacts] = useState<Fact[]>([]);
  const [privateDialogLoading, setPrivateDialogLoading] = useState(false);
  const [shouldDeleteSessionFacts, setShouldDeleteSessionFacts] = useState(true);
  // Track which session we've already fetched facts for in this toggle flow
  const pendingPrivateSessionRef = useRef<string | null>(null);

  // Load facts + exclusions when session changes (preload even before panel opens)
  useEffect(() => {
    if (!sessionId) return;
    chatApi.listFacts().then(setFacts).catch(() => {});
    chatApi.getSessionExclusions(sessionId).then(setExcludedFactIds).catch(() => {});
  }, [sessionId]);

  const toggleFactExclusion = async (factId: string) => {
    if (!sessionId) return;
    const newExcluded = excludedFactIds.includes(factId)
      ? excludedFactIds.filter((id) => id !== factId)
      : [...excludedFactIds, factId];
    setExcludedFactIds(newExcluded);
    try {
      await chatApi.setSessionExclusions(sessionId, newExcluded);
    } catch {
      setExcludedFactIds(excludedFactIds);
    }
  };

  const prevSessionRef = useRef(sessionId);

  const isPreviewPdf = previewFile?.name?.toLowerCase().endsWith('.pdf') ?? false;

  useEffect(() => {
    if (!previewFile) return;
    setPreviewNumPages(null);
    setPreviewError(null);
    setPreviewText(null);
    if (!isPreviewPdf) {
      previewFile.text().then(setPreviewText);
    }
  }, [previewFile, isPreviewPdf]);

  const onPreviewDocumentLoad = useCallback(({ numPages: n }: { numPages: number }) => {
    setPreviewNumPages(n);
  }, []);

  // Close dropdown on click outside
  useEffect(() => {
    const handleClick = (e: MouseEvent) => {
      if (dropdownRef.current && !dropdownRef.current.contains(e.target as Node)) {
        setDropdownOpen(false);
        setRenamingId(null);
      }
    };
    if (dropdownOpen) {
      document.addEventListener('mousedown', handleClick);
    }
    return () => document.removeEventListener('mousedown', handleClick);
  }, [dropdownOpen]);

  useEffect(() => {
    chatApi.checkAiHealth().then(setAiHealthy);
  }, []);

  // Ensure we have a session — if none in URL, create/get default and redirect
  useEffect(() => {
    if (sessionId) {
      setSessionReady(true);
      return;
    }
    chatApi.listSessions()
      .then((sessions) => {
        if (sessions.length > 0) {
          setSearchParams({ session_id: sessions[0].id }, { replace: true });
        } else {
          return chatApi.createSession();
        }
      })
      .then((session) => {
        if (session) {
          setSearchParams({ session_id: session.id }, { replace: true });
        }
        setSessionReady(true);
      })
      .catch(() => {
        setSessionReady(true);
      });
  }, []); // only on mount

  // Load history when session changes
  useEffect(() => {
    if (!sessionId) return;

    if (prevSessionRef.current !== sessionId) {
      setMessages([]);
      setHistoryLoaded(false);
      prevSessionRef.current = sessionId;
    }

    chatApi.getChatHistory(sessionId)
      .then((data) => {
        const mapped: Message[] = data.messages.map((m: ChatHistoryMessage) => ({
          id: m.id,
          role: m.role as 'user' | 'assistant',
          content: m.content,
          citations: m.citations,
          fileContent: m.file_content,
        }));
        setMessages(mapped);
        setHistoryLoaded(true);
      })
      .catch(() => {
        setHistoryLoaded(true);
      });
  }, [sessionId]);

  // Refresh session list when dropdown opens
  useEffect(() => {
    if (dropdownOpen) {
      chatApi.listSessions().then(setSessions).catch(() => {});
    }
  }, [dropdownOpen]);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages]);

  const handleSend = useCallback(async (prompt: string, file?: File) => {
    if (!sessionId) return;
    setNeedsInfo(null);

    const userMsg: Message = {
      id: `user-${Date.now()}`,
      role: 'user',
      content: prompt,
    };
    setMessages((prev) => [...prev, userMsg]);

    const assistantPlaceholder: Message = {
      id: `assistant-${Date.now()}`,
      role: 'assistant',
      content: '',
    };
    setMessages((prev) => [...prev, assistantPlaceholder]);
    setLoading(true);

    try {
      let result: ChatResponse;
      if (mode === 'agentic') {
        result = await chatApi.sendAgenticChatMessage(prompt, file, sessionId);
      } else {
        result = await chatApi.sendChatMessage(prompt, file, sessionId);
      }

      setMessages((prev) => {
        const updated = [...prev];
        const last = updated[updated.length - 1];
        if (last.id === assistantPlaceholder.id) {
          updated[updated.length - 1] = {
            ...last,
            content: result.answer,
            citations: result.citations,
          };
        }
        return updated;
      });

      if (result.needs_more_info && result.needed_info.length > 0) {
        setNeedsInfo(result.needed_info);
      }
    } catch (err: any) {
      const msg = err?.response?.data?.detail || err?.message || 'Something went wrong. Please try again.';
      setMessages((prev) => {
        const updated = [...prev];
        const last = updated[updated.length - 1];
        if (last.id === assistantPlaceholder.id) {
          updated[updated.length - 1] = {
            ...last,
            content: msg,
          };
        }
        return updated;
      });
    } finally {
      setLoading(false);
    }
  }, [mode, sessionId]);

  const handleFillNeededInfo = useCallback((info: string) => {
    handleSend(info);
  }, [handleSend]);

  const handleViewFile = useCallback((citation: ChatResponse['citations'][0]) => {
    setViewerFile({
      fileId: citation.file_id,
      fileName: citation.source_file,
      pageNumber: citation.page_number,
      highlightText: citation.chunk_text,
    });
  }, []);

  const currentSession = sessions.find((s) => s.id === sessionId);

  // Sync isPrivate from current session
  useEffect(() => {
    if (currentSession) {
      setIsPrivate(currentSession.is_private ?? false);
    }
  }, [currentSession]);

  const clearChat = async () => {
    if (messages.length === 0) return;
    try {
      const session = await chatApi.createSession();
      setSessions((prev) => [session, ...prev]);
      setSearchParams({ session_id: session.id }, { replace: true });
    } catch {
      setMessages([]);
      setNeedsInfo(null);
    }
  };

  const handleSelectSession = (id: string) => {
    setDropdownOpen(false);
    setRenamingId(null);
    setSearchParams({ session_id: id }, { replace: true });
  };

  const handleNewSession = async () => {
    if (messages.length === 0) {
      setDropdownOpen(false);
      return;
    }
    const existing = sessions.find((s) => s.title === 'New Chat' && s.id !== sessionId);
    if (existing) {
      setDropdownOpen(false);
      setSearchParams({ session_id: existing.id }, { replace: true });
      return;
    }
    try {
      const session = await chatApi.createSession();
      setSessions((prev) => [session, ...prev]);
      setDropdownOpen(false);
      setSearchParams({ session_id: session.id }, { replace: true });
    } catch {
      // ignore
    }
  };

  const handleStartRename = (e: React.MouseEvent, session: ChatSession) => {
    e.stopPropagation();
    setRenamingId(session.id);
    setRenameValue(session.title);
  };

  const handleFinishRename = async (id: string) => {
    const title = renameValue.trim();
    if (!title) { setRenamingId(null); return; }
    try {
      const updated = await chatApi.renameSession(id, title);
      setSessions((prev) => prev.map((s) => (s.id === id ? updated : s)));
    } catch { /* ignore */ }
    setRenamingId(null);
  };

  const handleDeleteSession = async (e: React.MouseEvent, id: string) => {
    e.stopPropagation();
    if (!confirm('Delete this session and all its messages?')) return;
    try {
      await chatApi.deleteSession(id);
      const remaining = sessions.filter((s) => s.id !== id);
      setSessions(remaining);
      setDropdownOpen(false);
      if (id === sessionId) {
        if (remaining.length > 0) {
          setSearchParams({ session_id: remaining[0].id }, { replace: true });
        } else {
          const session = await chatApi.createSession();
          setSessions([session]);
          setSearchParams({ session_id: session.id }, { replace: true });
        }
      }
    } catch { /* ignore */ }
  };

  const getGreeting = () => {
    if (aiHealthy === false) {
      return (
        <div className="text-center">
          <div className="mx-auto mb-4 flex h-16 w-16 items-center justify-center rounded-2xl bg-red-900/30 text-red-400">
            <svg className="h-8 w-8" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-2.5L13.732 4c-.77-.833-1.964-.833-2.732 0L4.082 16.5c-.77.833.192 2.5 1.732 2.5z" />
            </svg>
          </div>
          <h2 className="text-xl font-semibold text-[#3a3a3a] dark:text-neutral-200">AI not configured</h2>
          <p className="mt-2 text-sm text-[#6b6b6b] dark:text-neutral-500">Set your OpenAI API key to start chatting.</p>
        </div>
      );
    }

    return (
      <div className="text-center">
          <div className="mx-auto mb-4 flex h-16 w-16 items-center justify-center rounded-2xl bg-accent-100 text-accent-700 dark:bg-accent-800/20 dark:text-accent-300">
          <svg className="h-8 w-8" fill="none" viewBox="0 0 24 24" stroke="currentColor">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
          </svg>
        </div>
        <h2 className="text-xl font-semibold text-[#3a3a3a] dark:text-neutral-200">How can I help you?</h2>
        <p className="mt-2 text-sm text-[#6b6b6b] dark:text-neutral-500">
          Ask a legal question, upload a document, or get AI-powered assistance.
        </p>
      </div>
    );
  };

  if (!sessionReady) {
    return (
      <div className="flex h-full items-center justify-center">
        <Spinner />
      </div>
    );
  }

  return (
    <div className="flex h-full flex-row">
      <div className="flex flex-1 flex-col min-w-0">
      <div className="flex items-center justify-between border-b border-[#e8e6e1] px-6 py-3 shrink-0 dark:border-neutral-800">
        <div className="flex items-center gap-3">
          {/* Session dropdown */}
          <div className="relative" ref={dropdownRef}>
            <button
              onClick={() => { setDropdownOpen(!dropdownOpen); setRenamingId(null); }}
              className="flex items-center gap-2 rounded-lg px-2 py-1.5 text-sm font-semibold text-[#3a3a3a] hover:bg-[#f0efed] transition-colors dark:text-neutral-100 dark:hover:bg-neutral-800"
            >
                  <svg className="h-4 w-4 text-[#9a948c] dark:text-neutral-500" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M8 10h.01M12 10h.01M16 10h.01M9 16H5a2 2 0 01-2-2V6a2 2 0 012-2h14a2 2 0 012 2v8a2 2 0 01-2 2h-5l-5 5v-5z" />
              </svg>
              <span className="max-w-[200px] truncate">
                {currentSession?.title || 'Chat'}
              </span>
              <svg className="h-3.5 w-3.5 text-[#9a948c]" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 9l-7 7-7-7" />
              </svg>
            </button>

            {dropdownOpen && (
              <div className="absolute left-0 top-full z-50 mt-1 w-72 rounded-lg border border-[#e8e6e1] bg-white shadow-xl dark:border-neutral-800 dark:bg-neutral-900">
                <div className="p-1.5">
                  <button
                    onClick={handleNewSession}
                    className="flex w-full items-center gap-2 rounded-md px-3 py-2 text-sm text-[#6b6b6b] hover:bg-[#f0efed] hover:text-[#3a3a3a] dark:text-neutral-400 dark:hover:bg-neutral-800 dark:hover:text-neutral-200 transition-colors"
                  >
                    <svg className="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 4v16m8-8H4" />
                    </svg>
                    New Chat
                  </button>
                </div>

                <div className="border-t border-[#e8e6e1] dark:border-neutral-800" />

                <div className="max-h-64 overflow-y-auto p-1.5">
                  {sessions.length === 0 ? (
                    <div className="px-3 py-2 text-xs text-[#6b6b6b] dark:text-neutral-600">No sessions yet</div>
                  ) : (
                    sessions.map((session) => (
                      <div
                        key={session.id}
                        onClick={() => { if (renamingId !== session.id) handleSelectSession(session.id); }}
                        className={clsx(
                          'group flex items-center rounded-md px-3 py-2 text-sm cursor-pointer transition-colors',
                          session.id === sessionId
                            ? 'bg-[#f0efed] text-[#3a3a3a] dark:bg-neutral-800 dark:text-neutral-200'
                            : 'text-[#6b6b6b] hover:bg-[#f0efed] hover:text-[#3a3a3a] dark:text-neutral-500 dark:hover:bg-neutral-800/60 dark:hover:text-neutral-300',
                        )}
                      >
                        {renamingId === session.id ? (
                          <input
                            autoFocus
                            className="flex-1 bg-transparent text-sm outline-none"
                            value={renameValue}
                            onChange={(e) => setRenameValue(e.target.value)}
                            onBlur={() => handleFinishRename(session.id)}
                            onKeyDown={(e) => {
                              if (e.key === 'Enter') handleFinishRename(session.id);
                              if (e.key === 'Escape') { setRenamingId(null); }
                            }}
                            onClick={(e) => e.stopPropagation()}
                          />
                        ) : (
                          <span className="flex-1 truncate">{session.title}</span>
                        )}
                        <div className="ml-2 hidden gap-0.5 group-hover:flex">
                          <button
                            onClick={(e) => handleStartRename(e, session)}
                            className="rounded p-0.5 text-[#9a948c] hover:text-[#3a3a3a] dark:text-neutral-600 dark:hover:text-neutral-300"
                            title="Rename"
                          >
                            <svg className="h-3.5 w-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M11 5H6a2 2 0 00-2 2v11a2 2 0 002 2h11a2 2 0 002-2v-5m-1.414-9.414a2 2 0 112.828 2.828L11.828 15H9v-2.828l8.586-8.586z" />
                            </svg>
                          </button>
                          <button
                            onClick={(e) => handleDeleteSession(e, session.id)}
                            className="rounded p-0.5 text-[#9a948c] hover:text-red-500 dark:text-neutral-600 dark:hover:text-red-400"
                            title="Delete"
                          >
                            <svg className="h-3.5 w-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16" />
                            </svg>
                          </button>
                        </div>
                      </div>
                    ))
                  )}
                </div>
              </div>
            )}
          </div>

          {aiHealthy === false && (
            <Badge variant="danger">Offline</Badge>
          )}
        </div>
      </div>

      <div className="flex-1 overflow-y-auto">
        <div className="mx-auto max-w-2xl px-4 py-6">
          {!historyLoaded ? (
            <div className="flex justify-center py-20">
              <Spinner />
            </div>
          ) : messages.length === 0 ? (
            <div className="flex items-center justify-center py-20">
              {getGreeting()}
            </div>
          ) : (
            <div className="space-y-4">
              {messages.filter((m) => m.content).map((msg) => (
                <div
                  key={msg.id}
                  className={clsx(
                    msg.role === 'assistant' && !msg.content && 'opacity-50',
                  )}
                >
                  {msg.role === 'assistant' && !msg.content ? (
                      <div className="flex items-center gap-2 text-sm text-[#9a948c]">
                      <Spinner size="sm" />
                      Thinking...
                    </div>
                  ) : (
                    <ChatMessage
                      role={msg.role}
                      content={msg.content}
                      citations={msg.citations}
                      fileContent={msg.fileContent}
                      onViewFile={handleViewFile}
                    />
                  )}
                </div>
              ))}
              <div ref={bottomRef} />
            </div>
          )}
        </div>
      </div>

      <ChatInput
        onSend={handleSend}
        loading={loading}
        mode={mode}
        onModeChange={setMode}
        needsInfo={needsInfo}
        onOpenNeedsDialog={() => setNeedsDialogOpen(true)}
        onViewFile={setPreviewFile}
      >
        <div className="flex items-center gap-1">
          <button
            onClick={async () => {
              if (isPrivate) {
                if (!sessionId) return;
                try {
                  await chatApi.toggleSessionPrivacy(sessionId, false);
                  setSessions((prev) => prev.map((s) =>
                    s.id === sessionId ? { ...s, is_private: false } : s
                  ));
                  setIsPrivate(false);
                } catch { /* ignore */ }
              } else {
                if (!sessionId) return;
                // Fetch session facts to show what will be lost
                pendingPrivateSessionRef.current = sessionId;
                setPrivateDialogLoading(true);
                setPrivateDialogOpen(true);
                try {
                  const facts = await chatApi.getSessionFacts(sessionId);
                  setPrivateDialogFacts(facts);
                } catch {
                  setPrivateDialogFacts([]);
                } finally {
                  setPrivateDialogLoading(false);
                }
              }
            }}
            className={clsx(
              'flex items-center gap-1 rounded px-1.5 py-0.5 text-[10px] transition-colors',
              isPrivate
              ? 'bg-amber-50 text-amber-700 dark:bg-amber-600/20 dark:text-amber-400'
              : 'text-[#6b6b6b] hover:bg-[#f0efed] hover:text-[#3a3a3a] dark:hover:bg-neutral-800 dark:hover:text-neutral-300',
            )}
            title={isPrivate ? 'Private — history auto-clears after 1h of inactivity' : 'Public — click to switch to Private'}
          >
            {isPrivate ? (
              <svg className="h-3 w-3" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
                <path strokeLinecap="round" strokeLinejoin="round" d="M17.94 17.94A10.07 10.07 0 0112 20c-7 0-11-8-11-8a18.45 18.45 0 015.06-5.94M9.9 4.24A9.12 9.12 0 0112 4c7 0 11 8 11 8a18.5 18.5 0 01-2.16 3.19m-6.72-1.07a3 3 0 11-4.24-4.24M1 1l22 22" />
              </svg>
            ) : (
              <svg className="h-3 w-3" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
                <path strokeLinecap="round" strokeLinejoin="round" d="M15 12a3 3 0 11-6 0 3 3 0 016 0z" />
                <path strokeLinecap="round" strokeLinejoin="round" d="M2.458 12C3.732 7.943 7.523 5 12 5c4.478 0 8.268 2.943 9.542 7-1.274 4.057-5.064 7-9.542 7-4.477 0-8.268-2.943-9.542-7z" />
              </svg>
            )}
            <span>{isPrivate ? 'Private' : 'Public'}</span>
          </button>
          <div className="h-3 w-px bg-[#e0ddd6] dark:bg-neutral-800" />
          <button
            onClick={() => setFactsOpen(!factsOpen)}
            className={clsx(
              'flex items-center gap-1 rounded px-1.5 py-0.5 text-[10px] transition-colors',
              factsOpen
              ? 'bg-accent-50 text-accent-700 dark:bg-accent-600/20 dark:text-accent-400'
              : 'text-[#6b6b6b] hover:bg-[#f0efed] hover:text-[#3a3a3a] dark:hover:bg-neutral-800 dark:hover:text-neutral-300',
            )}
            title="Toggle facts panel"
          >
            <svg className="h-3 w-3" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
              <path strokeLinecap="round" strokeLinejoin="round" d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
            </svg>
            <span className="text-[#6b6b6b] dark:text-neutral-500">Facts</span>
            {excludedFactIds.length > 0 && (
              <span className="flex h-3.5 w-3.5 items-center justify-center rounded-full bg-amber-500/20 text-[8px] text-amber-400">
                {excludedFactIds.length}
              </span>
            )}
          </button>
          <div className="h-3 w-px bg-[#e0ddd6] dark:bg-neutral-800" />
          <button
            onClick={clearChat}
            className={clsx(
              'flex items-center gap-1 rounded px-1.5 py-0.5 text-[10px] transition-colors',
              messages.length === 0
                ? 'text-[#b0aaa2]'
                : 'text-[#6b6b6b] hover:bg-[#f0efed] hover:text-[#3a3a3a] dark:hover:bg-neutral-800 dark:hover:text-neutral-300',
            )}
            title="Clear chat messages"
            disabled={messages.length === 0}
          >
            <svg className="h-3 w-3" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
              <path strokeLinecap="round" strokeLinejoin="round" d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16" />
            </svg>
          </button>
        </div>
      </ChatInput>
      </div>

      {factsOpen && (
      <aside className="w-96 shrink-0 border-l border-[#e8e6e1] flex flex-col bg-white dark:border-neutral-800 dark:bg-neutral-950">
        <div className="border-b border-[#e8e6e1] px-4 py-3 shrink-0 dark:border-neutral-800">
          <div className="flex items-center justify-between">
            <p className="text-xs font-medium text-[#3a3a3a] dark:text-neutral-200">User Facts</p>
            <button
              onClick={() => setFactsOpen(false)}
              className="rounded-lg p-1 text-[#9a948c] hover:bg-[#f0efed] hover:text-[#3a3a3a] dark:text-neutral-500 dark:hover:bg-neutral-800 dark:hover:text-neutral-300 transition-colors"
            >
              <svg className="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
              </svg>
            </button>
          </div>
          <p className="mt-1 text-[10px] leading-tight text-[#6b6b6b] dark:text-neutral-500">Info the agent tracks about you to keep context across sessions. Uncheck to exclude from this chat.</p>
        </div>
        <div className="flex-1 overflow-y-auto p-2">
          {facts.length === 0 ? (
            <div className="px-3 py-8 text-center text-xs text-[#6b6b6b] dark:text-neutral-600">
              No facts saved yet. Chat with the AI to build your profile.
            </div>
          ) : (
            <div className="space-y-0.5">
              {facts.map((fact) => (
                <label
                  key={fact.id}
                  className="flex cursor-pointer items-start gap-3 rounded-md px-3 py-2 hover:bg-[#f0efed] dark:hover:bg-neutral-800 transition-colors"
                >
                  <input
                    type="checkbox"
                    checked={!excludedFactIds.includes(fact.id)}
                    onChange={() => toggleFactExclusion(fact.id)}
                    className="mt-0.5 h-4 w-4 rounded border-[#e0ddd6] bg-white text-accent-500 focus:ring-accent-400/30 shrink-0 dark:border-neutral-700 dark:bg-neutral-800"
                  />
                  <div className="min-w-0 flex-1">
                    <span className={clsx(
                      'rounded px-1.5 py-0.5 text-[9px] font-medium uppercase tracking-wider',
                      fact.category === 'profile' && 'bg-brand-100 text-brand-700 dark:bg-brand-600/20 dark:text-brand-400',
                      fact.category === 'language' && 'bg-accent-100 text-accent-700 dark:bg-accent-600/20 dark:text-accent-400',
                      fact.category === 'exchange' && 'bg-[#f0efed] text-[#5a5a5a] dark:bg-neutral-700 dark:text-neutral-400',
                    )}>
                      {fact.label}
                    </span>
                    <p className="mt-0.5 text-xs text-[#5a5a5a] dark:text-neutral-400">{fact.content}</p>
                  </div>
                </label>
              ))}
            </div>
          )}
        </div>
        <div className="border-t border-[#e8e6e1] px-4 py-2 shrink-0 dark:border-neutral-800">
          <a
            href="/saved-info"
            className="text-[10px] text-accent-600 hover:text-accent-500 dark:text-accent-400 dark:hover:text-accent-300 transition-colors"
          >
            Manage all facts →
          </a>
        </div>
      </aside>
      )}

      <NeedsInfoDialog
        open={needsDialogOpen}
        questions={needsInfo || []}
        onSubmit={(answers) => { setNeedsDialogOpen(false); handleFillNeededInfo(answers); }}
        onClose={() => setNeedsDialogOpen(false)}
      />

      {privateDialogOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-sm p-4">
          <div
            className="flex max-h-[85vh] w-full max-w-lg flex-col rounded-2xl bg-neutral-900 border border-neutral-700 shadow-2xl"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-center justify-between border-b border-neutral-700 px-6 py-3 shrink-0">
              <h3 className="text-sm font-semibold text-neutral-200">Switch to Private Mode</h3>
              <button onClick={() => setPrivateDialogOpen(false)} className="rounded-lg p-1.5 text-neutral-500 hover:bg-neutral-800 hover:text-neutral-300 transition-colors">
                <svg className="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
                </svg>
              </button>
            </div>

            <div className="flex-1 overflow-y-auto p-6 space-y-4">
              <p className="text-sm text-neutral-400 leading-relaxed">
                Your chat history will auto-clear after <strong className="text-neutral-200">1 hour of inactivity</strong>.
                You can switch back to Public anytime to keep your data.
              </p>

              {privateDialogLoading ? (
                <div className="flex justify-center py-6">
                  <svg className="h-6 w-6 animate-spin text-neutral-500" viewBox="0 0 24 24" fill="none">
                    <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
                    <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z" />
                  </svg>
                </div>
              ) : privateDialogFacts.length > 0 ? (
                <>
                  <p className="text-xs text-neutral-500">
                    The following facts were extracted during this session and will be deleted if you proceed:
                  </p>
                  <div className="space-y-1 max-h-40 overflow-y-auto rounded-lg border border-neutral-800 bg-neutral-950 p-2">
                    {privateDialogFacts.map((fact) => (
                      <div key={fact.id} className="flex items-start gap-3 rounded-md px-2 py-1.5">
                        <span className={clsx(
                          'shrink-0 rounded px-1.5 py-0.5 text-[10px] font-medium uppercase tracking-wider',
                          fact.category === 'profile' && 'bg-brand-600/20 text-brand-400',
                          fact.category === 'language' && 'bg-accent-600/20 text-accent-400',
                          fact.category === 'exchange' && 'bg-neutral-700 text-neutral-400',
                        )}>
                          {fact.label}
                        </span>
                        <span className="text-xs text-neutral-400 truncate">{fact.content}</span>
                      </div>
                    ))}
                  </div>
                  <label className="flex items-center gap-2 text-xs text-neutral-400 cursor-pointer">
                    <input
                      type="checkbox"
                      checked={shouldDeleteSessionFacts}
                      onChange={(e) => setShouldDeleteSessionFacts(e.target.checked)}
                      className="h-4 w-4 rounded border-neutral-700 bg-neutral-800 text-accent-500 focus:ring-accent-400/30"
                    />
                    Delete these facts along with the chat history
                  </label>
                </>
              ) : (
                <p className="text-xs text-neutral-500">No session-scoped facts to delete.</p>
              )}
            </div>

            <div className="flex items-center justify-end gap-2 border-t border-neutral-700 px-6 py-3 shrink-0">
              <button
                onClick={() => setPrivateDialogOpen(false)}
                className="rounded-lg px-3 py-1.5 text-xs font-medium text-neutral-400 hover:bg-neutral-800 hover:text-neutral-200 transition-colors"
              >
                Cancel
              </button>
              <button
                onClick={async () => {
                  if (!sessionId || !pendingPrivateSessionRef.current) return;
                  try {
                    if (shouldDeleteSessionFacts && privateDialogFacts.length > 0) {
                      await chatApi.deleteSessionFacts(sessionId);
                    }
                    await chatApi.toggleSessionPrivacy(sessionId, true);
                    setSessions((prev) => prev.map((s) =>
                      s.id === sessionId ? { ...s, is_private: true } : s
                    ));
                    setIsPrivate(true);
                    setPrivateDialogOpen(false);
                    setPrivateDialogFacts([]);
                    setShouldDeleteSessionFacts(true);
                  } catch { /* ignore */ }
                }}
                className="rounded-lg bg-amber-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-amber-500 transition-colors"
              >
                Switch to Private
              </button>
            </div>
          </div>
        </div>
      )}

      {viewerFile && (
        <FileViewer
          isOpen
          onClose={() => setViewerFile(null)}
          fileId={viewerFile.fileId}
          fileName={viewerFile.fileName}
          pageNumber={viewerFile.pageNumber}
          highlightText={viewerFile.highlightText}
        />
      )}

      {previewFile && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-sm p-4"
          onClick={() => setPreviewFile(null)}
        >
          <div
            className="flex max-h-[85vh] w-full max-w-4xl flex-col rounded-2xl bg-neutral-900 border border-neutral-700 shadow-2xl"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-center justify-between border-b border-neutral-700 px-6 py-3 shrink-0">
              <h3 className="text-sm font-semibold text-neutral-200">{previewFile.name}</h3>
              <div className="flex items-center gap-3">
                {isPreviewPdf && previewNumPages && (
                  <span className="text-xs text-neutral-500">1 of {previewNumPages}</span>
                )}
                <button
                  onClick={() => setPreviewFile(null)}
                  className="rounded-lg p-1.5 text-neutral-500 hover:bg-neutral-800 hover:text-neutral-300 transition-colors"
                >
                  <svg className="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
                  </svg>
                </button>
              </div>
            </div>

            <div className="flex-1 overflow-y-auto p-6">
              {isPreviewPdf ? (
                <>
                  {previewError && (
                    <div className="py-10 text-center text-sm text-red-400">{previewError}</div>
                  )}
                  {!previewError && (
                    <Document
                      file={previewFile}
                      onLoadSuccess={onPreviewDocumentLoad}
                      onLoadError={(err) => setPreviewError(`Failed to render PDF: ${err?.message || err}`)}
                      loading={<div className="flex justify-center py-20"><Spinner /></div>}
                    >
                      {Array.from({ length: previewNumPages || 0 }, (_, i) => (
                        <div key={i + 1} className="mb-4 last:mb-0 flex justify-center">
                          <Page
                            pageNumber={i + 1}
                            renderTextLayer
                            renderAnnotationLayer
                            width={Math.min(window.innerWidth - 80, 800)}
                          />
                        </div>
                      ))}
                    </Document>
                  )}
                </>
              ) : (
                <pre className="whitespace-pre-wrap text-sm text-neutral-300 leading-relaxed font-sans">
                  {previewText || 'Loading...'}
                </pre>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
