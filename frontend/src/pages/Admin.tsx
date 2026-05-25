import { useEffect, useRef, useState } from 'react';
import { Navigate } from 'react-router-dom';
import { Button } from '../components/ui/Button';
import { UploadedFilesCard } from '../components/admin/UploadedFilesCard';
import { UploadModal } from '../components/admin/UploadModal';
import * as adminApi from '../api/admin';
import type { UploadedFileInfo } from '../types';
import { useAuth } from '../contexts/AuthContext';

export function Admin() {
  const { user } = useAuth();
  if (user?.role !== 'admin') {
    return <Navigate to="/chat" replace />;
  }
  return <AdminDashboard />;
}

function AdminDashboard() {
  const [files, setFiles] = useState<UploadedFileInfo[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [showUploadModal, setShowUploadModal] = useState(false);

  const mountedRef = useRef(true);
  const refreshTimerRef = useRef<ReturnType<typeof setTimeout>>(undefined);

  useEffect(() => {
    mountedRef.current = true;
    fetchFiles();
    return () => {
      mountedRef.current = false;
      clearTimeout(refreshTimerRef.current);
    };
  }, []);

  async function fetchFiles() {
    if (!mountedRef.current) return;
    setLoading(true);
    setError('');
    try {
      const data = await adminApi.getUploadedFiles();
      if (mountedRef.current) setFiles(data);
    } catch (err: any) {
      if (mountedRef.current)
        setError(err?.response?.data?.detail || 'Failed to load uploaded files');
    } finally {
      if (mountedRef.current) setLoading(false);
    }
  }

  const handleUploadSuccess = () => {
    clearTimeout(refreshTimerRef.current);
    refreshTimerRef.current = setTimeout(() => fetchFiles(), 3000);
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
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 4v16m8-8H4"/>
            </svg>
            Upload Document
          </Button>
        </div>

        <UploadedFilesCard
          files={files}
          loading={loading}
          error={error}
          onRefresh={fetchFiles}
        />
      </div>

      <UploadModal
        open={showUploadModal}
        onClose={() => setShowUploadModal(false)}
        onUploadSuccess={handleUploadSuccess}
      />
    </div>
  );
}
