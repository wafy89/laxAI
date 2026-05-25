import { useState, useEffect, useCallback } from 'react';
import { Card, CardContent, CardHeader } from '../components/ui/Card';
import { Button } from '../components/ui/Button';
import { Badge } from '../components/ui/Badge';
import { Spinner } from '../components/ui/Spinner';
import { Modal } from '../components/ui/Modal';
import * as adminApi from '../api/admin';
import type { VectorStoreInfo, UploadResponse } from '../types';
import { useAuth } from '../contexts/AuthContext';
import { Navigate } from 'react-router-dom';

export function Admin() {
  const { user } = useAuth();

  if (user?.role !== 'admin') {
    return <Navigate to="/chat" replace />;
  }

  return <AdminDashboard />;
}

function AdminDashboard() {
  const [vectorInfo, setVectorInfo] = useState<VectorStoreInfo | null>(null);
  const [loadingInfo, setLoadingInfo] = useState(false);
  const [infoError, setInfoError] = useState('');
  const [uploading, setUploading] = useState(false);
  const [uploadFile, setUploadFile] = useState<File | null>(null);
  const [uploadResult, setUploadResult] = useState<UploadResponse | null>(null);
  const [uploadError, setUploadError] = useState('');
  const [showUploadModal, setShowUploadModal] = useState(false);

  const fetchVectorInfo = useCallback(async () => {
    setLoadingInfo(true);
    setInfoError('');
    try {
      const info = await adminApi.getVectorStoreInfo();
      setVectorInfo(info);
    } catch (err: any) {
      setInfoError(err?.response?.data?.detail || 'Failed to load vector store info');
    } finally {
      setLoadingInfo(false);
    }
  }, []);

  useEffect(() => {
    fetchVectorInfo();
  }, [fetchVectorInfo]);

  const handleUpload = async () => {
    if (!uploadFile) return;
    setUploading(true);
    setUploadResult(null);
    setUploadError('');
    try {
      const result = await adminApi.uploadAdminFile(uploadFile);
      setUploadResult(result);
      setUploadFile(null);
      fetchVectorInfo();
    } catch (err: any) {
      setUploadResult(null);
      const msg = err?.response?.data?.detail || err?.message || 'Upload failed';
      setUploadError(msg);
    } finally {
      setUploading(false);
    }
  };

  const formatBytes = (bytes: number) => {
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
  };

  return (
    <div className="flex-1 overflow-y-auto">
      <div className="mx-auto max-w-4xl px-6 py-6">
        <div className="mb-6 flex items-center justify-between">
          <div>
            <h1 className="text-xl font-semibold text-neutral-100">Admin Dashboard</h1>
            <p className="mt-1 text-sm text-neutral-500">Manage documents and vector store</p>
          </div>
          <Button onClick={() => setShowUploadModal(true)}>
            <svg className="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 4v16m8-8H4" />
            </svg>
            Upload Document
          </Button>
        </div>

        <Card className="mb-6">
          <CardHeader>
            <div className="flex items-center justify-between">
              <h2 className="text-sm font-semibold text-neutral-200">Vector Store</h2>
              <Button variant="ghost" size="sm" onClick={fetchVectorInfo} loading={loadingInfo}>
                <svg className="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15" />
                </svg>
                Refresh
              </Button>
            </div>
          </CardHeader>
          <CardContent>
            {loadingInfo && !vectorInfo ? (
              <div className="flex justify-center py-8">
                <Spinner />
              </div>
            ) : infoError ? (
              <div className="rounded-lg border border-red-800/50 bg-red-900/20 px-4 py-3 text-sm text-red-400">
                {infoError}
              </div>
            ) : vectorInfo ? (
              <div className="space-y-4">
                <div className="flex items-center gap-2">
                  <span className="text-sm text-neutral-400">Total chunks:</span>
                  <Badge variant="brand">{vectorInfo.total_chunks}</Badge>
                </div>

                {Object.entries(vectorInfo.sources).length === 0 ? (
                  <p className="text-sm text-neutral-600">No documents in the vector store.</p>
                ) : (
                  <div className="space-y-3">
                    {Object.entries(vectorInfo.sources).map(([source, info]) => (
                      <div
                        key={source}
                        className="rounded-lg border border-neutral-800 bg-neutral-900/50 p-4"
                      >
                        <div className="mb-2 flex items-center justify-between">
                          <h3 className="text-sm font-medium text-neutral-200 truncate">{source}</h3>
                          <Badge>{info.chunks} chunks</Badge>
                        </div>
                        <div className="flex flex-wrap gap-1.5 text-xs text-neutral-500">
                          <span>{formatBytes(info.total_chars)}</span>
                          {info.legal_units.length > 0 && (
                            <>
                              <span className="text-neutral-700">·</span>
                              <span>{info.legal_units.join(', ')}</span>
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
      </div>

      <Modal
        open={showUploadModal}
        onClose={() => { setShowUploadModal(false); setUploadResult(null); setUploadError(''); setUploadFile(null); }}
        title="Upload Document"
      >
        {uploadResult ? (
          <div className="space-y-4">
            <div className="rounded-lg border border-emerald-800/50 bg-emerald-900/20 px-4 py-3 text-sm text-emerald-400">
              {uploadResult.message}
            </div>
            <div className="space-y-2 text-xs text-neutral-400">
              <div className="flex justify-between"><span>File:</span><span className="text-neutral-300">{uploadResult.filename}</span></div>
              <div className="flex justify-between"><span>Size:</span><span className="text-neutral-300">{formatBytes(uploadResult.size_bytes)}</span></div>
              <div className="flex justify-between"><span>Embedded:</span>
                <Badge variant={uploadResult.embedding.embedded ? 'success' : 'danger'}>
                  {uploadResult.embedding.embedded ? `${uploadResult.embedding.chunks} chunks` : 'Failed'}
                </Badge>
              </div>
            </div>
            <Button onClick={() => { setShowUploadModal(false); setUploadResult(null); }} className="w-full">
              Done
            </Button>
          </div>
        ) : uploadError ? (
          <div className="space-y-4">
            <div className="rounded-lg border border-red-800/50 bg-red-900/20 px-4 py-3 text-sm text-red-400">
              {uploadError}
            </div>
            <Button onClick={() => { setUploadError(''); setUploadFile(null); }} variant="secondary" className="w-full">
              Try Again
            </Button>
          </div>
        ) : (
          <div className="space-y-4">
            <div
              className="flex cursor-pointer flex-col items-center justify-center rounded-xl border-2 border-dashed border-neutral-700 p-8 transition-colors hover:border-accent-500 hover:bg-gradient-to-br hover:from-accent-600/5 hover:to-brand-600/5"
              onClick={() => document.getElementById('admin-file-input')?.click()}
            >
              <svg className="mb-3 h-10 w-10 text-neutral-600" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M7 16a4 4 0 01-.88-7.903A5 5 0 1115.9 6L16 6a5 5 0 011 9.9M15 13l-3-3m0 0l-3 3m3-3v12" />
              </svg>
              <p className="text-sm text-neutral-400">
                {uploadFile ? uploadFile.name : 'Click to select a PDF or text file'}
              </p>
              <p className="mt-1 text-xs text-neutral-600">Max 100MB</p>
              <input
                id="admin-file-input"
                type="file"
                accept=".pdf,.txt"
                className="hidden"
                onChange={(e) => setUploadFile(e.target.files?.[0] || null)}
              />
            </div>

            {uploadFile && (
              <div className="rounded-lg bg-neutral-800/50 px-4 py-3 text-sm">
                <div className="flex items-center justify-between">
                  <span className="text-neutral-300 truncate">{uploadFile.name}</span>
                  <span className="text-neutral-500 shrink-0 ml-2">{formatBytes(uploadFile.size)}</span>
                </div>
              </div>
            )}

            <div className="flex gap-3">
              <Button variant="secondary" onClick={() => setShowUploadModal(false)} className="flex-1">
                Cancel
              </Button>
              <Button onClick={handleUpload} disabled={!uploadFile} loading={uploading} className="flex-1">
                Upload & Embed
              </Button>
            </div>
          </div>
        )}
      </Modal>
    </div>
  );
}
