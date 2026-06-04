import { useEffect, useRef, useState } from 'react';
import axios from 'axios';
import { Button } from '../ui/Button';
import { Spinner } from '../ui/Spinner';
import { Badge } from '../ui/Badge';
import { Modal } from '../ui/Modal';
import { AlertBanner } from './AlertBanner';
import { formatBytes } from '../../utils/format';
import * as adminApi from '../../api/admin';
import type { UploadResponse } from '../../types';

type UploadPhase = 'form' | 'uploading' | 'done';

interface UploadState {
  file: File | null;
  phase: UploadPhase;
  result: UploadResponse | null;
  error: string;
}

interface UploadModalProps {
  open: boolean;
  onClose: () => void;
  onUploadSuccess: () => void;
}

const initialUploadState: UploadState = {
  file: null,
  phase: 'form',
  result: null,
  error: '',
};

function StatusBadge({ status }: { status: string }) {
  switch (status) {
    case 'pending':
      return <Badge variant="brand">Pending</Badge>;
    case 'processing':
      return <Badge variant="brand">Processing</Badge>;
    case 'done':
      return <Badge variant="success">Done</Badge>;
    case 'error':
      return <Badge variant="danger">Failed</Badge>;
    default:
      return <Badge>{status}</Badge>;
  }
}

export function UploadModal({ open, onClose, onUploadSuccess }: UploadModalProps) {
  const [state, setState] = useState<UploadState>(initialUploadState);
  const { file, phase, result, error } = state;

  const fileInputRef = useRef<HTMLInputElement>(null);
  const refreshTimerRef = useRef<ReturnType<typeof setTimeout>>(undefined);
  const cancelSourceRef = useRef<ReturnType<typeof axios.CancelToken.source>>(undefined);
  const mountedRef = useRef(true);

  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
      clearTimeout(refreshTimerRef.current);
      cancelSourceRef.current?.cancel('Component unmounted');
    };
  }, []);

  const handleUpload = async () => {
    if (!file) return;
    setState((prev) => ({ ...prev, phase: 'uploading', result: null, error: '' }));

    const source = axios.CancelToken.source();
    cancelSourceRef.current = source;

    try {
      const uploadResult = await adminApi.uploadAdminFile(file, source.token);
      if (!mountedRef.current) return;
      setState({ file: null, phase: 'done', result: uploadResult, error: '' });
      refreshTimerRef.current = setTimeout(onUploadSuccess, 3000);
    } catch (err: any) {
      if (!mountedRef.current || axios.isCancel(err)) return;
      const msg = err?.response?.data?.detail || err?.message || 'Upload failed';
      setState((prev) => ({ ...prev, phase: 'done', result: null, error: msg }));
    }
  };

  const handleClose = () => {
    clearTimeout(refreshTimerRef.current);
    cancelSourceRef.current?.cancel('Modal closed');
    setState(initialUploadState);
    onClose();
  };

  return (
    <Modal open={open} onClose={handleClose} title="Upload Document">
      {phase === 'done' && result ? (
        <UploadSuccess result={result} onClose={handleClose} />
      ) : phase === 'done' && error ? (
        <UploadError error={error} onClose={handleClose} />
      ) : phase === 'uploading' ? (
        <UploadProgress />
      ) : (
        <UploadForm
          file={file}
          uploading={false}
          onFileChange={(f) => setState((prev) => ({ ...prev, file: f }))}
          onCancel={handleClose}
          onUpload={handleUpload}
          inputRef={fileInputRef}
        />
      )}
    </Modal>
  );
}

function UploadSuccess({ result, onClose }: { result: UploadResponse; onClose: () => void }) {
  return (
    <div className="space-y-4">
      <AlertBanner variant="success">{result.message}</AlertBanner>
      <div className="space-y-2 text-xs text-neutral-400">
        <div className="flex justify-between">
          <span>File:</span>
          <span className="text-neutral-300">{result.filename}</span>
        </div>
        <div className="flex justify-between">
          <span>Size:</span>
          <span className="text-neutral-300">{formatBytes(result.size_bytes)}</span>
        </div>
        <div className="flex items-center justify-between">
          <span>Status:</span>
          <StatusBadge status={result.embedding_status} />
        </div>
      </div>
      {result.embedding_status === 'pending' && (
        <p className="text-center text-xs text-neutral-500">
          Embedding runs in background. Refresh vector store to see results.
        </p>
      )}
      <Button onClick={onClose} className="w-full">Done</Button>
    </div>
  );
}

function UploadError({ error, onClose }: { error: string; onClose: () => void }) {
  return (
    <div className="space-y-4">
      <AlertBanner variant="error">{error}</AlertBanner>
      <Button onClick={onClose} variant="secondary" className="w-full">Close</Button>
    </div>
  );
}

function UploadProgress() {
  return (
    <div className="flex flex-col items-center justify-center py-8">
      <Spinner />
      <p className="mt-4 text-sm text-neutral-400">Uploading...</p>
    </div>
  );
}

interface UploadFormProps {
  file: File | null;
  uploading: boolean;
  onFileChange: (file: File | null) => void;
  onCancel: () => void;
  onUpload: () => void;
  inputRef: React.RefObject<HTMLInputElement | null>;
}

function UploadForm({ file, uploading, onFileChange, onCancel, onUpload, inputRef }: UploadFormProps) {
  return (
    <div className="space-y-4">
      <div
        className="flex cursor-pointer flex-col items-center justify-center rounded-xl border-2 border-dashed border-[#e0ddd6] p-8 transition-colors hover:border-accent-500 hover:bg-accent-50 dark:border-neutral-700 dark:hover:bg-accent-800/10"
        onClick={() => inputRef.current?.click()}
      >
        <svg className="mb-3 h-10 w-10 text-[#9a948c]" fill="none" viewBox="0 0 24 24"
             stroke="currentColor">
          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5}
                d="M7 16a4 4 0 01-.88-7.903A5 5 0 1115.9 6L16 6a5 5 0 011 9.9M15 13l-3-3m0 0l-3 3m3-3v12"/>
        </svg>
        <p className="text-sm text-[#6b6b6b]">
          {file ? file.name : 'Click to select a PDF or text file'}
        </p>
        <p className="mt-1 text-xs text-[#9a948c]">Max 100MB</p>
        <input
          ref={inputRef}
          type="file"
          accept=".pdf,.txt"
          className="hidden"
          onChange={(e) => onFileChange(e.target.files?.[0] || null)}
        />
      </div>

      {file && (
        <div className="rounded-lg bg-[#f5f4f1] px-4 py-3 text-sm dark:bg-neutral-800/50">
          <div className="flex items-center justify-between">
            <span className="truncate text-[#3a3a3a] dark:text-neutral-300">{file.name}</span>
            <span className="ml-2 shrink-0 text-[#6b6b6b] dark:text-neutral-500">{formatBytes(file.size)}</span>
          </div>
        </div>
      )}

      <div className="flex gap-3">
        <Button variant="secondary" onClick={onCancel} className="flex-1">
          Cancel
        </Button>
        <Button onClick={onUpload} disabled={!file || uploading}
                loading={uploading} className="flex-1">
          Upload & Embed
        </Button>
      </div>
    </div>
  );
}
