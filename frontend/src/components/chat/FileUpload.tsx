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
            ? 'text-accent-400 bg-gradient-to-r from-brand-600/10 to-accent-600/10 border border-accent-600/30'
            : dragOver
              ? 'border-accent-500 bg-gradient-to-r from-brand-600/10 to-accent-600/10 text-accent-400 border border-dashed'
              : 'text-neutral-500 hover:text-neutral-400 border border-transparent hover:border-neutral-700',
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
