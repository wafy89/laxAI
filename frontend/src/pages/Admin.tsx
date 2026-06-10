import { useEffect, useRef, useState } from 'react';
import { Navigate } from 'react-router-dom';
import { Button } from '../components/ui/Button';
import { UploadedFilesCard } from '../components/admin/UploadedFilesCard';
import { UploadModal } from '../components/admin/UploadModal';
import { CostDashboard } from '../components/admin/CostDashboard';
import { EmbeddingStatus } from '../components/admin/EmbeddingStatus';
import { PromptsCard } from '../components/admin/PromptsCard';
import * as adminApi from '../api/admin';
import type { UploadedFileInfo } from '../types';
import { useAuth } from '../contexts/AuthContext';

type TabKey = 'tracking' | 'upload' | 'embedding' | 'prompts';

const TABS: { key: TabKey; label: string }[] = [
  { key: 'tracking', label: 'Tracking' },
  { key: 'upload', label: 'File Upload' },
  { key: 'embedding', label: 'Embedding Status' },
  { key: 'prompts', label: 'Prompts' },
];

export function Admin() {
  const { user } = useAuth();
  if (user?.role !== 'admin') {
    return <Navigate to="/chat" replace />;
  }
  return <AdminDashboard />;
}

function AdminDashboard() {
  const [activeTab, setActiveTab] = useState<TabKey>('tracking');
  const [files, setFiles] = useState<UploadedFileInfo[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [showUploadModal, setShowUploadModal] = useState(false);

  const mountedRef = useRef(true);
  const refreshTimerRef = useRef<ReturnType<typeof setTimeout>>(undefined);

  useEffect(() => {
    mountedRef.current = true;
    if (activeTab === 'upload') fetchFiles();
    return () => {
      mountedRef.current = false;
      clearTimeout(refreshTimerRef.current);
    };
  }, [activeTab]);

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
        <div className="mb-6">
          <h1 className="text-xl font-semibold text-[#3a3a3a] dark:text-neutral-100">Admin Dashboard</h1>
          <p className="mt-1 text-sm text-neutral-500">Manage documents, tracking, and vector store</p>
        </div>

        <div className="mb-6 border-b border-[#e8e6e1] dark:border-neutral-800">
          <nav className="flex gap-6" role="tablist">
            {TABS.map((tab) => (
              <button
                key={tab.key}
                role="tab"
                aria-selected={activeTab === tab.key}
                onClick={() => setActiveTab(tab.key)}
                className={`pb-3 text-sm font-medium transition-colors border-b-2 -mb-px ${
                  activeTab === tab.key
                    ? 'border-accent-800 text-accent-800 dark:border-accent-400 dark:text-accent-300'
                    : 'border-transparent text-[#6b6b6b] hover:text-[#3a3a3a] hover:border-[#e0ddd6] dark:hover:text-neutral-300 dark:hover:border-neutral-600'
                }`}
              >
                {tab.label}
              </button>
            ))}
          </nav>
        </div>

        {activeTab === 'tracking' && <CostDashboard />}

        {activeTab === 'upload' && (
          <>
            <div className="mb-4 flex justify-end">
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
          </>
        )}

        {activeTab === 'embedding' && <EmbeddingStatus />}

        {activeTab === 'prompts' && <PromptsCard />}
      </div>

      <UploadModal
        open={showUploadModal}
        onClose={() => setShowUploadModal(false)}
        onUploadSuccess={handleUploadSuccess}
      />
    </div>
  );
}
