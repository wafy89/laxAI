import { Card, CardContent, CardHeader } from '../ui/Card';
import { Button } from '../ui/Button';
import { Badge } from '../ui/Badge';
import { Spinner } from '../ui/Spinner';
import { AlertBanner } from './AlertBanner';
import { formatBytes } from '../../utils/format';
import type { VectorStoreInfo } from '../../types';

interface VectorStoreCardProps {
  info: VectorStoreInfo | null;
  loading: boolean;
  error: string;
  onRefresh: () => void;
}

export function VectorStoreCard({ info, loading, error, onRefresh }: VectorStoreCardProps) {
  return (
    <Card className="mb-6">
      <CardHeader>
        <div className="flex items-center justify-between">
          <h2 className="text-sm font-semibold text-neutral-200">Vector Store</h2>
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
        {loading && !info ? (
          <div className="flex justify-center py-8">
            <Spinner/>
          </div>
        ) : error ? (
          <AlertBanner variant="error">{error}</AlertBanner>
        ) : info ? (
          <div className="space-y-4">
            <div className="flex items-center gap-2">
              <span className="text-sm text-neutral-400">Total chunks:</span>
              <Badge variant="brand">{info.total_chunks}</Badge>
            </div>
            {Object.entries(info.sources).length === 0 ? (
              <p className="text-sm text-neutral-600">No documents in the vector store.</p>
            ) : (
              <div className="space-y-3">
                {Object.entries(info.sources).map(([source, sourceInfo]) => (
                  <div
                    key={source}
                    className="rounded-lg border border-neutral-800 bg-neutral-900/50 p-4"
                  >
                    <div className="mb-2 flex items-center justify-between">
                      <h3 className="truncate text-sm font-medium text-neutral-200">{source}</h3>
                      <Badge>{sourceInfo.chunks} chunks</Badge>
                    </div>
                    <div className="flex flex-wrap gap-1.5 text-xs text-neutral-500">
                      <span>{formatBytes(sourceInfo.total_chars)}</span>
                      {sourceInfo.legal_units.length > 0 && (
                        <>
                          <span className="text-neutral-700">·</span>
                          <span>{sourceInfo.legal_units.join(', ')}</span>
                        </>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        ) : null}
      </CardContent>
    </Card>
  );
}
