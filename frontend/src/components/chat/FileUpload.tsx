import { useRef, useState } from 'react';
import { clsx } from 'clsx';

interface FileUploadProps {
  onFileSelect: (file: File | null) => void;
  selectedFile: File | null;
}

export function FileUpload({ onFileSelect, selectedFile }: FileUploadProps) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [dragOver, setDragOver] = useState(false);

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault();
    setDragOver(false);
    const file = e.dataTransfer.files[0];
    if (file && (file.type === 'application/pdf' || file.type === 'text/plain')) {
      onFileSelect(file);
    }
  };

  const handleChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0] || null;
    onFileSelect(file);
  };

  return (
    <>
      <input
        ref={inputRef}
        type="file"
        accept=".pdf,.txt"
        onChange={handleChange}
        className="hidden"
      />

      <button
        type="button"
        onClick={() => inputRef.current?.click()}
        onDragOver={(e) => { e.preventDefault(); setDragOver(true); }}
        onDragLeave={() => setDragOver(false)}
        onDrop={handleDrop}
        className={clsx(
          'flex items-center gap-1.5 rounded-lg px-2 py-1.5 text-xs transition-all duration-150',
          selectedFile
            ? 'text-accent-700 bg-accent-50 border border-accent-300 dark:text-accent-300 dark:bg-accent-800/10 dark:border-accent-700/50'
            : dragOver
              ? 'border-accent-500 bg-accent-50 text-accent-700 border border-dashed dark:border-accent-400 dark:bg-accent-800/10 dark:text-accent-300'
              : 'text-[#6b6b6b] hover:text-[#3a3a3a] border border-transparent hover:border-[#e0ddd6] dark:hover:border-neutral-700',
        )}
        title={selectedFile ? selectedFile.name : 'Attach PDF/TXT'}
      >
        <svg className="h-4 w-4 shrink-0" fill="none" viewBox="0 0 24 24" stroke="currentColor">
          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M15.172 7l-6.586 6.586a2 2 0 102.828 2.828l6.414-6.586a4 4 0 00-5.656-5.656l-6.415 6.585a6 6 0 108.486 8.486L20.5 13" />
        </svg>
        {!selectedFile && <span>Attach</span>}
      </button>
    </>
  );
}
