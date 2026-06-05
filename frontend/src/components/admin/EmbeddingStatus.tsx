import { useState, useEffect } from 'react';
import { Card, CardContent, CardHeader } from '../ui/Card';
import { Spinner } from '../ui/Spinner';
import { AlertBanner } from './AlertBanner';
import * as adminApi from '../../api/admin';

interface VectorStoreInfo {
  total_chunks: number;
  sources: Record<string, {
    chunks: number;
    legal_units: string[];
    total_chars: number;
  }>;
}

export function EmbeddingStatus() {
  const [info, setInfo] = useState<VectorStoreInfo | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    fetchInfo();
  }, []);

  async function fetchInfo() {
    setLoading(true);
    setError('');
    try {
      const response = await adminApi.getVectorStoreInfo();
      setInfo(response);
    } catch (err: any) {
      setError(err?.response?.data?.detail || 'Failed to load vector store info');
    } finally {
      setLoading(false);
    }
  }

  if (loading) {
    return (
      <div className="flex justify-center py-8">
        <Spinner />
      </div>
    );
  }

  if (error) {
    return <AlertBanner variant="error">{error}</AlertBanner>;
  }

  if (!info) {
    return null;
  }

  const sourceKeys = Object.keys(info.sources);

  return (
    <div className="space-y-6">
      <Card>
        <CardHeader>
          <h2 className="text-sm font-semibold text-[#3a3a3a] dark:text-neutral-200">Vector Store Summary</h2>
        </CardHeader>
        <CardContent>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
            <div className="rounded-lg border border-[#e8e6e1] bg-[#faf9f7] p-4 dark:border-neutral-800 dark:bg-neutral-900/50">
              <p className="text-xs text-neutral-500">Total Chunks</p>
              <p className="mt-1 text-2xl font-semibold text-[#3a3a3a] dark:text-neutral-100">{info.total_chunks.toLocaleString()}</p>
            </div>
            <div className="rounded-lg border border-[#e8e6e1] bg-[#faf9f7] p-4 dark:border-neutral-800 dark:bg-neutral-900/50">
              <p className="text-xs text-neutral-500">Documents</p>
              <p className="mt-1 text-2xl font-semibold text-[#3a3a3a] dark:text-neutral-100">{sourceKeys.length}</p>
            </div>
          </div>
        </CardContent>
      </Card>

      {sourceKeys.length > 0 && (
        <Card>
          <CardHeader>
            <h2 className="text-sm font-semibold text-[#3a3a3a] dark:text-neutral-200">Per Document Breakdown</h2>
          </CardHeader>
          <CardContent>
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-[#e8e6e1] text-left text-xs text-neutral-500 dark:border-neutral-800">
                  <th className="pb-2 font-medium">Document</th>
                  <th className="pb-2 font-medium text-right">Chunks</th>
                  <th className="pb-2 font-medium text-right">Characters</th>
                  <th className="pb-2 font-medium">Legal Units</th>
                </tr>
              </thead>
              <tbody>
                {sourceKeys.map((source) => {
                  const s = info.sources[source];
                  return (
                    <tr key={source} className="border-b border-[#e8e6e1]/50 dark:border-neutral-800/50">
                      <td className="py-2 text-[#3a3a3a] font-mono text-xs max-w-[200px] truncate dark:text-neutral-200" title={source}>{source}</td>
                      <td className="py-2 text-right text-[#5a5a5a] dark:text-neutral-300">{s.chunks.toLocaleString()}</td>
                      <td className="py-2 text-right text-[#5a5a5a] dark:text-neutral-300">{s.total_chars.toLocaleString()}</td>
                      <td className="py-2 text-[#5a5a5a] dark:text-neutral-300">
                        <div className="flex flex-wrap gap-1">
                          {(s.legal_units ?? []).length > 0 ? (
                            (s.legal_units ?? []).slice(0, 5).map((unit: string) => (
                              <span key={unit} className="inline-block rounded bg-[#f0efed] px-1.5 py-0.5 text-[10px] text-[#5a5a5a] dark:bg-neutral-800 dark:text-neutral-400">
                                {unit}
                              </span>
                            ))
                          ) : (
                            <span className="text-neutral-600">—</span>
                          )}
                            {(s.legal_units ?? []).length > 5 && (
                              <span className="text-[10px] text-neutral-600">+{(s.legal_units ?? []).length - 5} more</span>
                          )}
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </CardContent>
        </Card>
      )}

      {sourceKeys.length === 0 && (
        <p className="text-center text-sm text-[#6b6b6b] dark:text-neutral-600">No documents in the vector store.</p>
      )}
    </div>
  );
}
