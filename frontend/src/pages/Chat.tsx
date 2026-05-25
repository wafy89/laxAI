import { useState, useEffect, useRef, useCallback } from 'react';
import { clsx } from 'clsx';
import { ChatMessage } from '../components/chat/ChatMessage';
import { ChatInput } from '../components/chat/ChatInput';
import { NeedsInfoDialog } from '../components/chat/NeedsInfoDialog';
import { FileViewer } from '../components/chat/FileViewer';
import { Spinner } from '../components/ui/Spinner';
import { Badge } from '../components/ui/Badge';
import * as chatApi from '../api/chat';
import type { ChatResponse, ChatHistoryMessage } from '../types';

type Message = {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  citations?: ChatResponse['citations'];
  fileContent?: string | null;
};

export function Chat() {
  const [messages, setMessages] = useState<Message[]>([]);
  const [loading, setLoading] = useState(false);
  const [mode, setMode] = useState<'legacy' | 'agentic'>('agentic');
  const [needsInfo, setNeedsInfo] = useState<string[] | null>(null);
  const [needsDialogOpen, setNeedsDialogOpen] = useState(false);
  const [historyLoaded, setHistoryLoaded] = useState(false);
  const bottomRef = useRef<HTMLDivElement>(null);
  const [aiHealthy, setAiHealthy] = useState<boolean | null>(null);
  const [viewerFile, setViewerFile] = useState<{
    fileId: string;
    fileName: string;
    pageNumber: number | null;
    highlightText: string;
  } | null>(null);

  useEffect(() => {
    chatApi.checkAiHealth().then(setAiHealthy);
  }, []);

  useEffect(() => {
    chatApi.getChatHistory()
      .then((data) => {
        const mapped: Message[] = data.messages.map((m: ChatHistoryMessage) => ({
          id: m.id,
          role: m.role as 'user' | 'assistant',
          content: m.content,
          fileContent: m.file_content,
        }));
        setMessages(mapped);
        setHistoryLoaded(true);
      })
      .catch(() => {
        setHistoryLoaded(true);
      });
  }, []);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages]);

  const handleSend = useCallback(async (prompt: string, file?: File) => {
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
        result = await chatApi.sendAgenticChatMessage(prompt, file);
      } else {
        result = await chatApi.sendChatMessage(prompt, file);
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
  }, [mode]);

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

  const clearChat = () => {
    if (messages.length === 0) return;
    setMessages([]);
    setNeedsInfo(null);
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
          <h2 className="text-xl font-semibold text-neutral-200">AI not configured</h2>
          <p className="mt-2 text-sm text-neutral-500">Set your OpenAI API key to start chatting.</p>
        </div>
      );
    }

    return (
      <div className="text-center">
        <div className="mx-auto mb-4 flex h-16 w-16 items-center justify-center rounded-2xl bg-gradient-to-br from-brand-600/20 to-accent-600/20 text-accent-400">
          <svg className="h-8 w-8" fill="none" viewBox="0 0 24 24" stroke="currentColor">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
          </svg>
        </div>
        <h2 className="text-xl font-semibold text-neutral-200">How can I help you?</h2>
        <p className="mt-2 text-sm text-neutral-500">
          Ask a legal question, upload a document, or get AI-powered assistance.
        </p>
      </div>
    );
  };

  return (
    <div className="flex h-full flex-col">
      <div className="flex items-center justify-between border-b border-neutral-800 px-6 py-3">
        <div className="flex items-center gap-3">
          <h1 className="text-sm font-semibold text-neutral-100">Chat</h1>
          <Badge variant={mode === 'agentic' ? 'success' : 'default'}>
            {mode === 'agentic' ? 'Agentic' : 'Legacy'}
          </Badge>
          {aiHealthy === false && (
            <Badge variant="danger">Offline</Badge>
          )}
        </div>
        {messages.length > 0 && (
          <button
            onClick={clearChat}
            className="flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs text-neutral-500 hover:bg-neutral-800 hover:text-neutral-300 transition-colors"
          >
            <svg className="h-3.5 w-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16" />
            </svg>
            Clear
          </button>
        )}
      </div>

      <div className="flex-1 overflow-y-auto">
        <div className="mx-auto max-w-3xl px-4 py-6">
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
                    <div className="flex items-center gap-2 text-sm text-neutral-500">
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
      />

      <NeedsInfoDialog
        open={needsDialogOpen}
        questions={needsInfo || []}
        onSubmit={(answers) => { setNeedsDialogOpen(false); handleFillNeededInfo(answers); }}
        onClose={() => setNeedsDialogOpen(false)}
      />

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
    </div>
  );
}
