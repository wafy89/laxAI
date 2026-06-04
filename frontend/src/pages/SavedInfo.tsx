import { useEffect, useState, useCallback } from 'react';
import * as chatApi from '../api/chat';
import type { Fact } from '../types';
import { Button } from '../components/ui/Button';
import { Card, CardContent } from '../components/ui/Card';
import { Input } from '../components/ui/Input';
import { Spinner } from '../components/ui/Spinner';
import { clsx } from 'clsx';

export function SavedInfo() {
  const [facts, setFacts] = useState<Fact[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const loadFacts = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const data = await chatApi.listFacts();
      setFacts(data);
    } catch (e: any) {
      setError(e?.response?.data?.detail || 'Failed to load facts');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { loadFacts(); }, [loadFacts]);

  const [editingId, setEditingId] = useState<string | null>(null);
  const [editLabel, setEditLabel] = useState('');
  const [editContent, setEditContent] = useState('');
  const [editCategory, setEditCategory] = useState('');
  const [saving, setSaving] = useState(false);
  const [newFactOpen, setNewFactOpen] = useState(false);
  const [newLabel, setNewLabel] = useState('');
  const [newContent, setNewContent] = useState('');
  const [newCategory, setNewCategory] = useState('profile');

  const handleSaveEdit = async (factId: string) => {
    setSaving(true);
    try {
      await chatApi.editFact(factId, { category: editCategory, label: editLabel, content: editContent });
      setEditingId(null);
      await loadFacts();
    } catch (e: any) {
      setError(e?.response?.data?.detail || 'Failed to update fact');
    } finally {
      setSaving(false);
    }
  };

  const handleDelete = async (factId: string) => {
    if (!confirm('Delete this fact permanently? This cannot be undone.')) return;
    try {
      await chatApi.deleteFact(factId);
      await loadFacts();
    } catch (e: any) {
      setError(e?.response?.data?.detail || 'Failed to delete fact');
    }
  };

  const handleCreate = async () => {
    if (!newLabel.trim() || !newContent.trim()) return;
    setSaving(true);
    try {
      await chatApi.createOrUpdateFact({ category: newCategory, label: newLabel, content: newContent });
      setNewFactOpen(false);
      setNewLabel('');
      setNewContent('');
      setNewCategory('profile');
      await loadFacts();
    } catch (e: any) {
      setError(e?.response?.data?.detail || 'Failed to create fact');
    } finally {
      setSaving(false);
    }
  };

  const startEdit = (fact: Fact) => {
    setEditingId(fact.id);
    setEditLabel(fact.label);
    setEditContent(fact.content);
    setEditCategory(fact.category);
  };

  return (
    <div className="flex-1 overflow-y-auto">
      <div className="mx-auto max-w-3xl px-6 py-6">
        <div className="mb-6 flex items-center justify-between">
          <div>
            <h1 className="text-xl font-semibold text-[#3a3a3a] dark:text-neutral-100">Saved Info</h1>
            <p className="mt-1 text-sm text-neutral-500">
              Facts the AI knows about you. Edit, delete, or add new facts.
            </p>
          </div>
          <Button onClick={() => setNewFactOpen(!newFactOpen)} size="sm">
            <svg className="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 4v16m8-8H4" />
            </svg>
            Add Fact
          </Button>
        </div>

        {error && (
          <div className="mb-4 rounded-lg border border-red-300 bg-red-50 px-4 py-3 text-sm text-red-600 dark:border-red-800 dark:bg-red-900/20 dark:text-red-400">
            {error}
          </div>
        )}

        {newFactOpen && (
          <Card className="mb-6 border-brand-600/40">
            <CardContent>
              <div className="space-y-3">
                <div className="grid grid-cols-3 gap-3">
                  <div>
                    <label className="mb-1 block text-xs text-[#6b6b6b] dark:text-neutral-500">Category</label>
                    <select
                      value={newCategory}
                      onChange={(e) => setNewCategory(e.target.value)}
                      className="w-full rounded-lg border border-[#e8e6e1] bg-white px-3 py-2 text-sm text-[#3a3a3a] outline-none focus:border-accent-400/50 dark:border-neutral-700 dark:bg-neutral-800 dark:text-neutral-200"
                    >
                      <option value="profile">Profile</option>
                      <option value="language">Language</option>
                      <option value="exchange">Exchange</option>
                    </select>
                  </div>
                  <div>
                    <label className="mb-1 block text-xs text-neutral-500">Label</label>
                    <Input
                      placeholder="e.g. nationality"
                      value={newLabel}
                      onChange={(e) => setNewLabel(e.target.value)}
                    />
                  </div>
                  <div className="flex items-end gap-2">
                    <Button
                      onClick={handleCreate}
                      disabled={!newLabel.trim() || !newContent.trim()}
                      loading={saving}
                      size="sm"
                      className="flex-1"
                    >
                      Save
                    </Button>
                    <Button variant="ghost" size="sm" onClick={() => setNewFactOpen(false)}>
                      Cancel
                    </Button>
                  </div>
                </div>
                <textarea
                  placeholder="Fact content..."
                  value={newContent}
                  onChange={(e) => setNewContent(e.target.value)}
                  rows={2}
                  className="w-full resize-none rounded-lg border border-[#e8e6e1] bg-white px-3 py-2 text-sm text-[#3a3a3a] outline-none focus:border-accent-400/50 placeholder:text-[#a09a92] dark:border-neutral-700 dark:bg-neutral-800 dark:text-neutral-200 dark:placeholder:text-neutral-600"
                />
              </div>
            </CardContent>
          </Card>
        )}

        {loading ? (
          <div className="flex justify-center py-20">
            <Spinner />
          </div>
        ) : facts.length === 0 ? (
          <div className="py-20 text-center">
            <div className="mx-auto mb-4 flex h-14 w-14 items-center justify-center rounded-2xl bg-[#f0efed] dark:bg-neutral-800">
              <svg className="h-7 w-7 text-[#9a948c] dark:text-neutral-500" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
              </svg>
            </div>
            <p className="text-sm text-[#6b6b6b] dark:text-neutral-500">No facts saved yet. Chat with the AI to build your profile.</p>
          </div>
        ) : (
          <div className="space-y-3">
            {facts.map((fact) => (
              <Card key={fact.id}>
                <CardContent>
                  {editingId === fact.id ? (
                    <div className="space-y-3">
                      <div className="grid grid-cols-3 gap-3">
                        <div>
                          <label className="mb-1 block text-xs text-[#6b6b6b] dark:text-neutral-500">Category</label>
                          <select
                            value={editCategory}
                            onChange={(e) => setEditCategory(e.target.value)}
                            className="w-full rounded-lg border border-[#e8e6e1] bg-white px-3 py-2 text-sm text-[#3a3a3a] outline-none focus:border-accent-400/50 dark:border-neutral-700 dark:bg-neutral-800 dark:text-neutral-200"
                          >
                            <option value="profile">Profile</option>
                            <option value="language">Language</option>
                            <option value="exchange">Exchange</option>
                          </select>
                        </div>
                        <div>
                          <label className="mb-1 block text-xs text-neutral-500">Label</label>
                          <Input value={editLabel} onChange={(e) => setEditLabel(e.target.value)} />
                        </div>
                        <div className="flex items-end gap-2">
                          <Button
                            size="sm"
                            onClick={() => handleSaveEdit(fact.id)}
                            loading={saving}
                            disabled={!editLabel.trim() || !editContent.trim()}
                            className="flex-1"
                          >
                            Save
                          </Button>
                          <Button variant="ghost" size="sm" onClick={() => setEditingId(null)}>
                            Cancel
                          </Button>
                        </div>
                      </div>
                      <textarea
                        value={editContent}
                        onChange={(e) => setEditContent(e.target.value)}
                        rows={2}
                        className="w-full resize-none rounded-lg border border-[#e8e6e1] bg-white px-3 py-2 text-sm text-[#3a3a3a] outline-none focus:border-accent-400/50 placeholder:text-[#a09a92] dark:border-neutral-700 dark:bg-neutral-800 dark:text-neutral-200 dark:placeholder:text-neutral-600"
                      />
                    </div>
                  ) : (
                    <div className="flex items-start gap-4">
                      <div className="min-w-0 flex-1">
                        <div className="flex items-center gap-2">
                          <span className={clsx(
                            'rounded-md px-2 py-0.5 text-[10px] font-medium uppercase tracking-wider',
                            fact.category === 'profile' && 'bg-brand-600/20 text-brand-400',
                            fact.category === 'language' && 'bg-accent-600/20 text-accent-400',
                            fact.category === 'exchange' && 'bg-neutral-700 text-neutral-400',
                          )}>
                            {fact.category}
                          </span>
                          <span className="text-sm font-medium text-[#3a3a3a] dark:text-neutral-200">{fact.label}</span>
                        </div>
                        <p className="mt-1 text-sm text-[#5a5a5a] dark:text-neutral-400">{fact.content}</p>
                      </div>
                      <div className="flex shrink-0 gap-1">
                        <button
                          onClick={() => startEdit(fact)}
                          className="rounded-lg p-1.5 text-[#9a948c] hover:bg-[#f0efed] hover:text-[#3a3a3a] dark:hover:bg-neutral-800 dark:hover:text-neutral-300 transition-colors"
                            title="Edit"
                        >
                          <svg className="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M11 5H6a2 2 0 00-2 2v11a2 2 0 002 2h11a2 2 0 002-2v-5m-1.414-9.414a2 2 0 112.828 2.828L11.828 15H9v-2.828l8.586-8.586z" />
                          </svg>
                        </button>
                        <button
                          onClick={() => handleDelete(fact.id)}
                          className="rounded-lg p-1.5 text-[#9a948c] hover:bg-red-50 hover:text-red-500 dark:hover:bg-red-900/30 dark:hover:text-red-400 transition-colors"
                          title="Delete permanently"
                        >
                          <svg className="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16" />
                          </svg>
                        </button>
                      </div>
                    </div>
                  )}
                </CardContent>
              </Card>
            ))}
          </div>
        )}

        <div className="mt-6 rounded-lg border border-[#e8e6e1] bg-[#f5f4f1] px-4 py-3 dark:border-neutral-800 dark:bg-neutral-900/30">
          <p className="text-xs text-[#6b6b6b] dark:text-neutral-500">
            Facts are automatically extracted from your conversations. You can edit or delete any fact above.
            To exclude a fact from a specific chat session, use the toggle in the chat view.
          </p>
        </div>
      </div>
    </div>
  );
}
