import { useState, useRef, useEffect, type ReactNode } from 'react';
// import { clsx } from 'clsx'; — clsx unused while agentic mode is disabled
import { Button } from '../ui/Button';
import { FileUpload } from './FileUpload';

interface ChatInputProps {
  onSend: (prompt: string, file?: File) => void;
  loading: boolean;
  mode: 'legacy' | 'agentic';
  onModeChange: (mode: 'legacy' | 'agentic') => void;
  needsInfo: string[] | null;
  onOpenNeedsDialog?: () => void;
  onViewFile?: (file: File) => void;
  children?: ReactNode;
}

export function ChatInput({ onSend, loading, mode: _mode, onModeChange: _onModeChange, needsInfo, onOpenNeedsDialog, onViewFile, children }: ChatInputProps) {
  const [prompt, setPrompt] = useState('');
  const [file, setFile] = useState<File | null>(null);
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  useEffect(() => {
    if (textareaRef.current) {
      textareaRef.current.style.height = 'auto';
      textareaRef.current.style.height = Math.min(textareaRef.current.scrollHeight, 200) + 'px';
    }
  }, [prompt]);

  const handleSubmit = () => {
    if (!prompt.trim() || loading) return;
    onSend(prompt.trim(), file || undefined);
    setPrompt('');
    setFile(null);
  };

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSubmit();
    }
  };

  return (
    <div className="border-t border-[#e8e6e1] bg-white/80 backdrop-blur-sm dark:border-neutral-800 dark:bg-neutral-950/80">
      <div className="mx-auto max-w-3xl px-4 pt-1.5">
        {children}
        {needsInfo && needsInfo.length > 0 && (
          <button
            onClick={onOpenNeedsDialog}
            className="mt-1 flex w-full items-center gap-1.5 rounded-md border border-accent-300 bg-accent-50 px-3 py-1.5 text-[10px] text-accent-700 dark:border-accent-700/50 dark:bg-accent-800/10 dark:text-accent-300 transition-colors hover:bg-accent-100 dark:hover:bg-accent-800/20"
          >
            <svg className="h-3 w-3 shrink-0" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
              <path strokeLinecap="round" strokeLinejoin="round" d="M13 16h-1v-4h-1m1-4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
            </svg>
            <span>{needsInfo.length} question{needsInfo.length > 1 ? 's' : ''} need answer — click to provide details</span>
          </button>
        )}
      </div>

      <div className="mx-auto max-w-3xl px-4 py-3">
        {file && (
          <div className="mb-2 flex items-center gap-2 rounded-lg border border-accent-300 bg-accent-50 px-3 py-2 dark:border-accent-700/50 dark:bg-accent-800/10">
            <svg className="h-4 w-4 shrink-0 text-accent-600 dark:text-accent-400" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
            </svg>
            <span className="truncate text-xs text-[#5a5a5a] dark:text-neutral-300" title={file.name}>
              {file.name}
            </span>
            <button
              onClick={() => file && onViewFile?.(file)}
              className="shrink-0 rounded px-1.5 py-0.5 text-[10px] font-medium text-accent-600 hover:bg-accent-100 dark:text-accent-400 dark:hover:bg-accent-800/20 transition-colors"
            >
              View
            </button>
            <button
              onClick={() => setFile(null)}
              className="shrink-0 rounded px-1.5 py-0.5 text-[10px] font-medium text-red-400 hover:bg-red-600/20 transition-colors"
            >
              Delete
            </button>
          </div>
        )}

        <div className="flex items-center gap-2 rounded-xl border border-[#e8e6e1] bg-white p-2 focus-within:border-accent-500/50 focus-within:ring-1 focus-within:ring-accent-500/20 transition-all dark:border-neutral-800 dark:bg-neutral-900">
          <div className="flex shrink-0 items-center gap-1.5 pl-1">
            <FileUpload onFileSelect={setFile} selectedFile={file} />
            {/* Agentic mode disabled — see PERFORMANCE-REFACTOR.md
            <div className="h-6 w-px bg-[#e0ddd6] dark:bg-neutral-800" />
            <button
              onClick={() => onModeChange(mode === 'legacy' ? 'agentic' : 'legacy')}
              className={clsx(
                'rounded-lg px-2 py-1 text-xs font-medium transition-colors',
                mode === 'agentic'
                  ? 'bg-accent-800 text-white border border-accent-700'
                  : 'bg-[#e8e6e1] text-[#6b6b6b] border border-[#ddd9d2] hover:text-[#3a3a3a] dark:bg-neutral-800 dark:text-neutral-400 dark:border-neutral-700 dark:hover:text-neutral-300',
              )}
              title="Toggle chat mode"
            >
              {mode === 'agentic' ? 'Agent' : 'Basic'}
            </button>
            */}
          </div>

          <textarea
            ref={textareaRef}
            value={prompt}
            onChange={(e) => setPrompt(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder="Type your message..."
            rows={1}
            className="min-h-[40px] flex-1 resize-none bg-transparent px-2 py-2 text-sm text-[#3a3a3a] placeholder:text-[#a09a92] focus:outline-none dark:text-neutral-100 dark:placeholder:text-neutral-500"
          />

          <Button
            onClick={handleSubmit}
            disabled={!prompt.trim()}
            loading={loading}
            size="sm"
            className="shrink-0"
          >
            <svg className="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 19V5m0 0l-7 7m7-7l7 7" />
            </svg>
            <span className="hidden sm:inline">Send</span>
          </Button>
        </div>

        <p className="mt-2 text-center text-[10px] text-[#9a948c] dark:text-neutral-600">
          LexAI may make mistakes. Verify critical legal information.
        </p>
      </div>
    </div>
  );
}
