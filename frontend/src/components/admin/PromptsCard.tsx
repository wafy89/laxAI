import { useState, useEffect } from 'react';
import { Card, CardContent, CardHeader } from '../ui/Card';
import { Button } from '../ui/Button';
import { Spinner } from '../ui/Spinner';
import { AlertBanner } from './AlertBanner';
import * as adminApi from '../../api/admin';
import type { PromptConfig, PromptVersion } from '../../types';

const PROMPT_LABELS: Record<string, string> = {
  chat_role: 'Role & Identity',
  chat_objective: 'Objective',
  chat_priority: 'Priority & Focus',
  chat_rules: 'Rules & Guardrails',
  chat_clarification: 'Clarification Protocol',
  chat_final_answer: 'Final Answer Mode',
  chat_tone: 'Tone & Style',
  chat_language: 'Language Rules',
  chat_citation_rules: 'Citation Rules',
  summary_extraction: 'Summary Extraction (Background)',
  fact_extraction: 'Fact Extraction (Background)',
  summary_builder: 'Summary Builder (Background)',
};

const PROMPT_DESCRIPTIONS: Record<string, string> = {
  chat_role: 'Who the AI is and its area of expertise.',
  chat_objective: 'The primary task the AI must accomplish.',
  chat_priority: 'What the AI should prioritize in its responses.',
  chat_rules: 'Hard rules and guardrails the AI must follow.',
  chat_clarification: 'How to ask for missing information using NEEDS_INFO_START/END markers.',
  chat_final_answer: 'Behavior when the user is providing requested details.',
  chat_tone: 'The voice and style of responses.',
  chat_language: 'How the AI handles language detection and matching.',
  chat_citation_rules: 'How to cite legal documents using [USED_RAG_CONTEXT].',
  summary_extraction: 'Prompt for summarizing conversation exchanges in background.',
  fact_extraction: 'Prompt for extracting structured facts from conversations.',
  summary_builder: 'Prompt for building summary text from stored facts.',
};

const MAIN_KEYS = [
  'chat_role', 'chat_objective', 'chat_priority', 'chat_rules',
  'chat_clarification', 'chat_final_answer', 'chat_tone',
  'chat_language', 'chat_citation_rules',
];

const BACKGROUND_KEYS = ['summary_extraction', 'fact_extraction', 'summary_builder'];

function PromptSection({ config }: { config: PromptConfig }) {
  const key = config.key;
  const label = PROMPT_LABELS[key] || key;
  const description = PROMPT_DESCRIPTIONS[key] || '';
  const [editValue, setEditValue] = useState(config.value);
  const [activeValue, setActiveValue] = useState(config.value);
  const [saving, setSaving] = useState(false);
  const [saveError, setSaveError] = useState('');
  const [saveSuccess, setSaveSuccess] = useState(false);
  const [versions, setVersions] = useState<PromptVersion[] | null>(null);
  const [versionsOpen, setVersionsOpen] = useState(false);
  const [loadingVersions, setLoadingVersions] = useState(false);

  const isModified = editValue !== activeValue;

  useEffect(() => {
    setEditValue(config.value);
    setActiveValue(config.value);
  }, [config.value]);

  async function handleSave() {
    setSaving(true);
    setSaveError('');
    setSaveSuccess(false);
    try {
      const updated = await adminApi.updatePrompt(key, editValue);
      setActiveValue(updated.value);
      setSaveSuccess(true);
      setTimeout(() => setSaveSuccess(false), 2000);
      setVersions(null);
    } catch (err: any) {
      setSaveError(err?.response?.data?.detail || 'Failed to save');
    } finally {
      setSaving(false);
    }
  }

  function handleReset() {
    setEditValue(activeValue);
  }

  async function toggleVersions() {
    if (versionsOpen) {
      setVersionsOpen(false);
      return;
    }
    if (versions === null) {
      setLoadingVersions(true);
      try {
        const data = await adminApi.getPromptVersions(key);
        setVersions(data);
      } catch (err: any) {
        console.error('Versions fetch error:', err?.response?.data || err);
        setVersions([]);
      } finally {
        setLoadingVersions(false);
      }
    }
    setVersionsOpen(true);
  }

  function selectVersion(v: PromptVersion) {
    setEditValue(v.value);
    setVersionsOpen(false);
  }

  return (
    <div className="border border-neutral-200 rounded-lg dark:border-neutral-800">
      <div className="flex items-start justify-between p-4 pb-3">
        <div className="min-w-0 flex-1">
          <div className="flex items-center gap-2">
            <h3 className="text-sm font-semibold text-neutral-800 dark:text-neutral-200">{label}</h3>
            {!config.is_custom && (
              <span className="rounded bg-neutral-100 px-1.5 py-0.5 text-[10px] font-medium text-neutral-500 dark:bg-neutral-800 dark:text-neutral-500">
                Default
              </span>
            )}
          </div>
          {description && (
            <p className="mt-0.5 text-xs text-neutral-500">{description}</p>
          )}
          <code className="mt-1 block text-[10px] text-neutral-400 font-mono">{key}</code>
        </div>
      </div>

      <div className="px-4 pb-1">
        <textarea
          value={editValue}
          onChange={(e) => setEditValue(e.target.value)}
          className="w-full rounded border border-neutral-300 bg-white px-3 py-2 text-sm font-mono text-neutral-800 resize-y min-h-[100px] leading-relaxed focus:outline-none focus:ring-1 focus:ring-accent-500/40 focus:border-accent-500 dark:border-neutral-700 dark:bg-neutral-900 dark:text-neutral-200"
          rows={5}
        />
      </div>

      <div className="flex items-center justify-between px-4 py-2">
        <button
          onClick={toggleVersions}
          disabled={loadingVersions}
          className="flex items-center gap-1 text-xs text-accent-600 hover:text-accent-500 disabled:text-neutral-400 dark:text-accent-400 transition-colors"
        >
          {loadingVersions ? (
            <Spinner size="sm" />
          ) : (
            <svg className={`h-3 w-3 transition-transform ${versionsOpen ? 'rotate-180' : ''}`} fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 9l-7 7-7-7" />
            </svg>
          )}
          <span>Version History</span>
          {versions && versions.length > 0 && (
            <span className="text-[10px] text-neutral-400">({versions.length})</span>
          )}
        </button>

        <div className="flex items-center gap-2">
          {isModified && (
            <button
              onClick={handleReset}
              className="flex items-center gap-1 rounded px-2 py-1 text-xs text-neutral-500 hover:bg-neutral-100 hover:text-neutral-700 dark:hover:bg-neutral-800 dark:hover:text-neutral-300 transition-colors"
            >
              <svg className="h-3 w-3" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
                <path strokeLinecap="round" strokeLinejoin="round" d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15" />
              </svg>
              Reset
            </button>
          )}
          <Button size="sm" onClick={handleSave} loading={saving}>
            Save
          </Button>
        </div>
      </div>

      {versionsOpen && versions !== null && (
        <div className="mx-4 mb-3 rounded-lg border border-neutral-200 bg-neutral-50 dark:border-neutral-700 dark:bg-neutral-900 max-h-48 overflow-y-auto">
          {versions.length === 0 ? (
            <div className="px-4 py-3 text-xs text-neutral-500">No previous versions saved.</div>
          ) : (
            [...versions].reverse().map((v) => {
              const isActive = v.value === activeValue;
              return (
                <button
                  key={v.id}
                  onClick={() => selectVersion(v)}
                  className={`w-full text-left px-4 py-2.5 border-b border-neutral-200 last:border-b-0 dark:border-neutral-700 transition-colors hover:bg-neutral-100 dark:hover:bg-neutral-800 ${
                    isActive ? 'bg-accent-50 dark:bg-accent-800/10' : ''
                  }`}
                >
                  <div className="flex items-center justify-between mb-0.5">
                    <span className="text-xs font-mono font-medium text-neutral-700 dark:text-neutral-300">
                      v{v.version}
                    </span>
                    <span className="text-[10px] text-neutral-400">
                      {new Date(v.created_at).toLocaleDateString()} {new Date(v.created_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
                    </span>
                  </div>
                  {isActive && (
                    <span className="text-[10px] text-accent-600 dark:text-accent-400 font-medium">Active</span>
                  )}
                </button>
              );
            })
          )}
        </div>
      )}

      {saveSuccess && (
        <div className="mx-4 mb-3 rounded bg-green-50 px-3 py-1.5 text-xs text-green-600 dark:bg-green-900/50 dark:text-green-400">
          Saved
        </div>
      )}
      {saveError && (
        <div className="mx-4 mb-3">
          <AlertBanner variant="error">{saveError}</AlertBanner>
        </div>
      )}
    </div>
  );
}

export function PromptsCard() {
  const [prompts, setPrompts] = useState<PromptConfig[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    fetchPrompts();
  }, []);

  async function fetchPrompts() {
    setLoading(true);
    setError('');
    try {
      const data = await adminApi.getPrompts();
      setPrompts(data);
    } catch (err: any) {
      setError(err?.response?.data?.detail || 'Failed to load prompts');
    } finally {
      setLoading(false);
    }
  }

  if (loading) {
    return (
      <Card>
        <CardContent>
          <div className="flex justify-center py-8"><Spinner /></div>
        </CardContent>
      </Card>
    );
  }

  if (error && prompts.length === 0) {
    return (
      <Card>
        <CardContent>
          <AlertBanner variant="error">{error}</AlertBanner>
        </CardContent>
      </Card>
    );
  }

  return (
    <div className="space-y-6">
      {error && <AlertBanner variant="error">{error}</AlertBanner>}

      <Card>
        <CardHeader>
          <h2 className="text-sm font-semibold text-neutral-800 dark:text-neutral-200">
            Main Chat Prompts
          </h2>
          <p className="mt-0.5 text-xs text-neutral-500">
            These sections are composed into the system prompt sent with every chat message.
          </p>
        </CardHeader>
        <CardContent>
          <div className="space-y-3">
            {prompts.filter((p) => MAIN_KEYS.includes(p.key)).map((p) => (
              <PromptSection key={p.key} config={p} />
            ))}
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <h2 className="text-sm font-semibold text-neutral-800 dark:text-neutral-200">
            Background Prompts
          </h2>
          <p className="mt-0.5 text-xs text-neutral-500">
            Used by background tasks for summarization and fact extraction. Not user-facing.
          </p>
        </CardHeader>
        <CardContent>
          <div className="space-y-3">
            {prompts.filter((p) => BACKGROUND_KEYS.includes(p.key)).map((p) => (
              <PromptSection key={p.key} config={p} />
            ))}
          </div>
        </CardContent>
      </Card>
    </div>
  );
}