import { Card, CardContent, CardHeader } from '../ui/Card';
import { Button } from '../ui/Button';
import { Badge } from '../ui/Badge';
import { Spinner } from '../ui/Spinner';
import { AlertBanner } from './AlertBanner';
import { formatBytes } from '../../utils/format';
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
  return (
    <Card className="mb-6">
      <CardHeader>
        <div className="flex items-center justify-between">
          <h2 className="text-sm font-semibold text-neutral-200">Uploaded Files</h2>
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
          <p className="text-sm text-neutral-600">No files uploaded yet.</p>
        ) : (
          <div className="space-y-3">
            {files.map((file) => (
              <div
                key={file.id}
                className="rounded-lg border border-neutral-800 bg-neutral-900/50 p-4"
              >
                <div className="mb-2 flex items-center justify-between">
                  <h3 className="truncate text-sm font-medium text-neutral-200">
                    {file.original_filename}
                  </h3>
                  <StatusBadge status={file.embedding_status} />
                </div>
                <div className="flex flex-wrap gap-1.5 text-xs text-neutral-500">
                  <span>{formatBytes(file.size_bytes)}</span>
                  <span className="text-neutral-700">·</span>
                  <span>{new Date(file.uploaded_at).toLocaleString()}</span>
                  {file.error_message && (
                    <>
                      <span className="text-neutral-700">·</span>
                      <span className="text-red-400">{file.error_message}</span>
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
