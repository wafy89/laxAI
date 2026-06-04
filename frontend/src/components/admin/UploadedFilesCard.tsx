import { useState } from 'react';
import { Card, CardContent, CardHeader } from '../ui/Card';
import { Button } from '../ui/Button';
import { Badge } from '../ui/Badge';
import { Spinner } from '../ui/Spinner';
import { AlertBanner } from './AlertBanner';
import { formatBytes } from '../../utils/format';
import * as adminApi from '../../api/admin';
import type { UploadedFileInfo } from '../../types';

interface UploadedFilesCardProps {
  files: UploadedFileInfo[];
  loading: boolean;
  error: string;
  onRefresh: () => void;
}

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

export function UploadedFilesCard({ files, loading, error, onRefresh }: UploadedFilesCardProps) {
  const [actionLoading, setActionLoading] = useState<string | null>(null);
  const [confirmDelete, setConfirmDelete] = useState<string | null>(null);

  const canReembed = (file: UploadedFileInfo) => {
    if (file.embedding_status === 'pending' || file.embedding_status === 'error') return true;
    if (file.embedding_status === 'processing') {
      const elapsed = Date.now() - new Date(file.uploaded_at).getTime();
      return elapsed > 3_600_000;
    }
    return false;
  };

  const handleDelete = async (fileId: string) => {
    setActionLoading(fileId);
    try {
      await adminApi.deleteFile(fileId);
      setConfirmDelete(null);
      onRefresh();
    } catch {
      setConfirmDelete(null);
    } finally {
      setActionLoading(null);
    }
  };

  const handleReembed = async (fileId: string) => {
    setActionLoading(fileId);
    try {
      await adminApi.reembedFile(fileId);
      onRefresh();
    } finally {
      setActionLoading(null);
    }
  };

  return (
    <Card className="mb-6">
      <CardHeader>
        <div className="flex items-center justify-between">
          <h2 className="text-sm font-semibold text-[#3a3a3a] dark:text-neutral-200">Uploaded Files</h2>
          <Button variant="ghost" size="sm" onClick={onRefresh} loading={loading}>
            <svg className="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2}
                    d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15"/>
            </svg>
            Refresh
          </Button>
        </div>
      </CardHeader>
      <CardContent>
        {loading && files.length === 0 ? (
          <div className="flex justify-center py-8">
            <Spinner/>
          </div>
        ) : error ? (
          <AlertBanner variant="error">{error}</AlertBanner>
        ) : files.length === 0 ? (
          <p className="text-sm text-[#6b6b6b] dark:text-neutral-600">No files uploaded yet.</p>
        ) : (
          <div className="space-y-3">
            {files.map((file) => (
              <div
                key={file.id}
                className="rounded-lg border border-[#e8e6e1] bg-[#faf9f7] p-4 dark:border-neutral-800 dark:bg-neutral-900/50"
              >
                <div className="mb-2 flex items-center justify-between">
                  <h3 className="truncate text-sm font-medium text-[#3a3a3a] dark:text-neutral-200">
                    {file.original_filename}
                  </h3>
                  <StatusBadge status={file.embedding_status} />
                </div>
                <div className="flex flex-wrap gap-1.5 text-xs text-[#6b6b6b] dark:text-neutral-500">
                  <span>{formatBytes(file.size_bytes)}</span>
                  <span className="text-neutral-700">·</span>
                  <span>{new Date(file.uploaded_at).toLocaleString()}</span>
                  {file.error_message && (
                    <>
                  <span className="text-[#d4d0c8] dark:text-neutral-700">·</span>
                      <span className="text-red-400">{file.error_message}</span>
                    </>
                  )}
                </div>
                <div className="mt-3 flex gap-2">
                  {confirmDelete === file.id ? (
                    <div className="flex items-center gap-2 text-xs">
                      <span className="text-neutral-400">Delete this file?</span>
                      <button
                        onClick={() => handleDelete(file.id)}
                        disabled={actionLoading === file.id}
                        className="rounded bg-red-700 px-2 py-1 text-white hover:bg-red-600 disabled:opacity-50"
                      >
                        {actionLoading === file.id ? 'Deleting...' : 'Confirm'}
                      </button>
                      <button
                        onClick={() => setConfirmDelete(null)}
                        className="rounded bg-neutral-700 px-2 py-1 text-neutral-300 hover:bg-neutral-600"
                      >
                        Cancel
                      </button>
                    </div>
                  ) : (
                    <>
                      <button
                        onClick={() => setConfirmDelete(file.id)}
                        className="text-xs text-red-400 hover:text-red-300 disabled:opacity-50"
                        disabled={actionLoading === file.id}
                      >
                        Delete
                      </button>
                      {canReembed(file) && (
                        <button
                          onClick={() => handleReembed(file.id)}
                          disabled={actionLoading === file.id}
                          className="text-xs text-amber-400 hover:text-amber-300 disabled:opacity-50"
                        >
                          {actionLoading === file.id ? 'Re-embedding...' : 'Re-embed'}
                        </button>
                      )}
                    </>
                  )}
                </div>
              </div>
            ))}
          </div>
        )}
      </CardContent>
    </Card>
  );
}
