import { useState } from 'react';
import { clsx } from 'clsx';
import { CitationCard } from './CitationCard';
import type { Citation } from '../../types';

interface ChatMessageProps {
  role: 'user' | 'assistant';
  content: string;
  citations?: Citation[];
  fileContent?: string | null;
  onViewFile?: (citation: Citation) => void;
}

const FILE_ATTACHED_PREFIX = '[File attached] ';

function sanitizeDisplayText(content: string): string {
  // Strip [NEEDS_INFO_START]...[NEEDS_INFO_END] block and everything between
  const startIdx = content.indexOf('[NEEDS_INFO_START]');
  const endIdx = content.indexOf('[NEEDS_INFO_END]');
  if (startIdx !== -1 && endIdx !== -1 && endIdx > startIdx) {
    content = content.substring(0, startIdx) + content.substring(endIdx + '[NEEDS_INFO_END]'.length);
  } else if (startIdx !== -1) {
    // Only start marker found, strip from start to end
    content = content.substring(0, startIdx);
  }
  // Strip [USED_RAG_CONTEXT] token
  content = content.replace(/\[USED_RAG_CONTEXT\]/g, '');
  return content.trim();
}

export function ChatMessage({ role, content, citations, fileContent, onViewFile }: ChatMessageProps) {
  const [showCitations, setShowCitations] = useState(false);
  const [showFileDialog, setShowFileDialog] = useState(false);
  const isUser = role === 'user';
  const hasFile = isUser && content.startsWith(FILE_ATTACHED_PREFIX) && fileContent;

  const displayText = sanitizeDisplayText(hasFile ? content.slice(FILE_ATTACHED_PREFIX.length) : content);

  return (
    <>
      <div className={clsx('chat-message-enter flex gap-3', isUser ? 'justify-end' : 'justify-start')}>
        {!isUser && (
          <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-accent-100 text-accent-700 dark:bg-accent-800/30 dark:text-accent-300">
            <svg className="h-4 w-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={1.5}>
              <path d="M12 2L2 7l10 5 10-5-10-5z" strokeLinecap="round" strokeLinejoin="round" />
              <path d="M2 17l10 5 10-5" strokeLinecap="round" strokeLinejoin="round" />
              <path d="M2 12l10 5 10-5" strokeLinecap="round" strokeLinejoin="round" />
            </svg>
          </div>
        )}

        <div className={clsx('max-w-[80%] space-y-2', isUser && 'items-end flex flex-col')}>
          {hasFile && (
            <button
              onClick={() => setShowFileDialog(true)}
              className="flex items-center gap-1.5 rounded-lg bg-[#f0efed] px-3 py-1.5 text-xs text-accent-700 hover:bg-[#e8e6e1] dark:bg-neutral-700/50 dark:text-accent-300 dark:hover:bg-neutral-700 transition-colors"
            >
              <svg className="h-3.5 w-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
              </svg>
              View file
            </button>
          )}

          <div
            className={clsx(
              'rounded-2xl px-4 py-3 text-sm leading-relaxed',
              isUser
                ? 'bg-accent-800 text-white'
                : 'bg-[#f0efed] text-[#3a3a3a] dark:bg-neutral-800 dark:text-neutral-200',
            )}
          >
            <p className="whitespace-pre-wrap">{displayText}</p>
          </div>

          {citations && citations.length > 0 && (
            <div className="w-full">
              <button
                onClick={() => setShowCitations(!showCitations)}
                className="flex items-center gap-1.5 text-xs text-[#9a948c] hover:text-[#6b6b6b] dark:hover:text-neutral-300 transition-colors"
              >
                <svg className={clsx('h-3 w-3 transition-transform', showCitations && 'rotate-90')} fill="none" viewBox="0 0 24 24" stroke="currentColor">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 5l7 7-7 7" />
                </svg>
                {citations.length} source{citations.length > 1 ? 's' : ''}
              </button>
              {showCitations && (
                <div className="mt-2 space-y-2">
                  {citations.map((c, i) => (
                    <CitationCard key={i} citation={c} onView={onViewFile} />
                  ))}
                </div>
              )}
            </div>
          )}
        </div>

        {isUser && (
          <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-[#e8e6e1] text-[#6b6b6b] dark:bg-neutral-700 dark:text-neutral-300">
            <svg className="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M16 7a4 4 0 11-8 0 4 4 0 018 0zM12 14a7 7 0 00-7 7h14a7 7 0 00-7-7z" />
            </svg>
          </div>
        )}
      </div>

      {showFileDialog && fileContent && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-sm p-4"
          onClick={() => setShowFileDialog(false)}
        >
          <div
            className="relative max-h-[80vh] w-full max-w-2xl overflow-y-auto rounded-2xl bg-neutral-900 border border-neutral-700 p-6 shadow-2xl"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-center justify-between mb-4">
              <h3 className="text-sm font-semibold text-neutral-200">Uploaded File</h3>
              <button
                onClick={() => setShowFileDialog(false)}
                className="rounded-lg p-1.5 text-neutral-500 hover:bg-neutral-800 hover:text-neutral-300 transition-colors"
              >
                <svg className="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
                </svg>
              </button>
            </div>
            <pre className="whitespace-pre-wrap text-sm text-neutral-300 leading-relaxed font-sans">
              {fileContent}
            </pre>
          </div>
        </div>
      )}
    </>
  );
}
