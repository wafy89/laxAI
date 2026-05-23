import { useState, useRef, useEffect } from 'react';
import { clsx } from 'clsx';
import { Button } from '../ui/Button';
import { FileUpload } from './FileUpload';
import { NeedsInfoDialog } from './NeedsInfoDialog';

interface ChatInputProps {
  onSend: (prompt: string, file?: File) => void;
  loading: boolean;
  mode: 'legacy' | 'agentic';
  onModeChange: (mode: 'legacy' | 'agentic') => void;
  needsInfo: string[] | null;
  onFillNeededInfo: (info: string) => void;
}

export function ChatInput({ onSend, loading, mode, onModeChange, needsInfo, onFillNeededInfo }: ChatInputProps) {
  const [prompt, setPrompt] = useState('');
  const [file, setFile] = useState<File | null>(null);
  const [needsDialogOpen, setNeedsDialogOpen] = useState(false);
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
    <div className="border-t border-neutral-800 bg-neutral-950/80 backdrop-blur-sm">
      {needsInfo && needsInfo.length > 0 && (
        <div className="mx-auto max-w-3xl px-4 pt-3">
          <button
            onClick={() => setNeedsDialogOpen(true)}
            className="flex w-full items-center gap-2 rounded-lg border border-accent-600/30 bg-gradient-to-r from-accent-600/10 to-brand-600/10 px-4 py-3 text-sm text-accent-400 transition-colors hover:from-accent-600/15 hover:to-brand-600/15"
          >
            <svg className="h-4 w-4 shrink-0" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M13 16h-1v-4h-1m1-4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
            </svg>
            <span>{needsInfo.length} question{needsInfo.length > 1 ? 's' : ''} need answer — click to provide details</span>
          </button>
        </div>
      )}

      <NeedsInfoDialog
        open={needsDialogOpen}
        questions={needsInfo || []}
        onSubmit={(answers) => { setNeedsDialogOpen(false); onFillNeededInfo(answers); }}
        onClose={() => setNeedsDialogOpen(false)}
      />

      <div className="mx-auto max-w-3xl px-4 py-3">
        {file && (
          <div className="mb-2 flex items-center gap-2 rounded-lg border border-accent-600/30 bg-gradient-to-r from-brand-600/10 to-accent-600/10 px-3 py-2">
            <svg className="h-4 w-4 shrink-0 text-accent-400" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
            </svg>
            <span className="truncate text-xs text-neutral-300" title={file.name}>
              {file.name}
            </span>
            <button
              onClick={() => setFile(null)}
              className="ml-auto shrink-0 rounded p-0.5 text-neutral-500 hover:bg-neutral-800 hover:text-neutral-300 transition-colors"
            >
              <svg className="h-3.5 w-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
              </svg>
            </button>
          </div>
        )}

        <div className="flex items-end gap-2 rounded-xl border border-neutral-800 bg-neutral-900 p-2 focus-within:border-accent-600/50 focus-within:ring-1 focus-within:ring-accent-500/20 transition-all">
          <div className="flex shrink-0 items-center gap-1.5 pl-1">
            <FileUpload onFileSelect={setFile} selectedFile={file} />
            <div className="h-6 w-px bg-neutral-800" />
            <button
              onClick={() => onModeChange(mode === 'legacy' ? 'agentic' : 'legacy')}
              className={clsx(
                'rounded-lg px-2 py-1 text-xs font-medium transition-colors',
                mode === 'agentic'
                  ? 'bg-gradient-to-r from-cyan-900/40 to-brand-900/40 text-accent-400 border border-accent-700/50'
                  : 'bg-neutral-800 text-neutral-400 border border-neutral-700 hover:text-neutral-300',
              )}
              title="Toggle chat mode"
            >
              {mode === 'agentic' ? 'Agent' : 'Basic'}
            </button>
          </div>

          <textarea
            ref={textareaRef}
            value={prompt}
            onChange={(e) => setPrompt(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder="Type your message..."
            rows={1}
            className="min-h-[40px] flex-1 resize-none bg-transparent px-2 py-2 text-sm text-neutral-100 placeholder:text-neutral-500 focus:outline-none"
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

        <p className="mt-2 text-center text-[10px] text-neutral-600">
          LexAI may make mistakes. Verify critical legal information.
        </p>
      </div>
    </div>
  );
}
