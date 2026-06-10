import { useState, useEffect } from 'react';
import { clsx } from 'clsx';
import { Card, CardContent, CardHeader } from '../ui/Card';
import { Button } from '../ui/Button';
import { Spinner } from '../ui/Spinner';
import { AlertBanner } from './AlertBanner';
import * as adminApi from '../../api/admin';
import type { CostSummary } from '../../types';

function formatCost(cost: number): string {
  return `$${cost.toFixed(6)}`;
}

function formatTokens(tokens: number): string {
  if (tokens >= 1_000_000) return `${(tokens / 1_000_000).toFixed(1)}M`;
  if (tokens >= 1_000) return `${(tokens / 1_000).toFixed(1)}K`;
  return tokens.toLocaleString();
}

const OPERATION_LABELS: Record<string, string> = {
  chat_main: 'Chat Answers',
  chat_agentic: 'Chat Answers',
  summary_extract: 'Knowledge Building',
  fact_extract: 'Knowledge Building',
  fact_summary: 'Knowledge Building',
  fact_backfill: 'Knowledge Building',
  intake_gate: 'Input Validation',
  refine: 'Input Validation',
  normalize: 'Input Validation',
};

function mergeCallTypes(breakdowns: { call_type: string; cost: number; tokens: number; calls: number }[]) {
  const merged: Record<string, { call_type: string; cost: number; tokens: number; calls: number }> = {};
  for (const b of breakdowns) {
    const label = OPERATION_LABELS[b.call_type] || b.call_type;
    if (!merged[label]) {
      merged[label] = { call_type: label, cost: 0, tokens: 0, calls: 0 };
    }
    merged[label].cost += b.cost;
    merged[label].tokens += b.tokens;
    merged[label].calls += b.calls;
  }
  return Object.values(merged).sort((a, b) => b.cost - a.cost);
}

export function CostDashboard() {
  const [costData, setCostData] = useState<CostSummary | null>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');
  const [saveError, setSaveError] = useState('');
  const [saveSuccess, setSaveSuccess] = useState(false);
  const [chatModel, setChatModel] = useState('');
  const [extractorModel, setExtractorModel] = useState('');

  useEffect(() => {
    fetchData();
  }, []);

  async function fetchData() {
    setLoading(true);
    setError('');
    try {
      const [cost, activeModels] = await Promise.all([
        adminApi.getCostSummary(),
        adminApi.getActiveModels(),
      ]);
      setCostData(cost);
      setChatModel(activeModels.chat_model);
      setExtractorModel(activeModels.extractor_model);
    } catch (err: any) {
      setError(err?.response?.data?.detail || 'Failed to load tracking data');
    } finally {
      setLoading(false);
    }
  }

  async function handleSaveModels() {
    setSaving(true);
    setSaveError('');
    setSaveSuccess(false);
    try {
      await adminApi.setActiveModels({
        chat_model: chatModel,
        extractor_model: extractorModel,
      });
      setSaveSuccess(true);
      setTimeout(() => setSaveSuccess(false), 3000);
    } catch (err: any) {
      setSaveError(err?.response?.data?.detail || 'Failed to update models');
    } finally {
      setSaving(false);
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

  const maxDayCost = costData?.this_month?.days?.length
    ? Math.max(...costData.this_month.days.map(d => d.cost))
    : 0;

  return (
    <div className="space-y-6">
      <Card>
        <CardHeader>
          <h2 className="text-sm font-semibold text-neutral-800 dark:text-neutral-200">Cost Overview</h2>
        </CardHeader>
        <CardContent>
          <div className="grid grid-cols-3 gap-4">
            <div className="rounded-lg border border-neutral-200 bg-neutral-50 p-4 dark:border-neutral-800 dark:bg-neutral-900/50">
              <p className="text-xs text-neutral-500">Total Cost (all time)</p>
              <p className="mt-1 text-2xl font-semibold text-neutral-800 dark:text-neutral-100">
                {costData ? formatCost(costData.total_cost) : '—'}
              </p>
            </div>
            <div className="rounded-lg border border-neutral-200 bg-neutral-50 p-4 dark:border-neutral-800 dark:bg-neutral-900/50">
              <p className="text-xs text-neutral-500">Total Tokens</p>
              <p className="mt-1 text-2xl font-semibold text-neutral-800 dark:text-neutral-100">
                {costData ? formatTokens(costData.total_tokens) : '—'}
              </p>
            </div>
            <div className="rounded-lg border border-neutral-200 bg-neutral-50 p-4 dark:border-neutral-800 dark:bg-neutral-900/50">
              <p className="text-xs text-neutral-500">Total LLM Calls</p>
              <p className="mt-1 text-2xl font-semibold text-neutral-800 dark:text-neutral-100">
                {costData ? costData.total_calls.toLocaleString() : '—'}
              </p>
            </div>
          </div>
        </CardContent>
      </Card>

      {costData?.this_month?.days && costData.this_month.days.length > 0 && (
        <Card>
          <CardHeader>
            <h2 className="text-sm font-semibold text-neutral-800 dark:text-neutral-200">
              This Month — {formatCost(costData.this_month.total_cost)} total
            </h2>
          </CardHeader>
          <CardContent>
            <div className="flex items-end gap-[2px] overflow-hidden" style={{ height: '160px' }}>
              {costData.this_month.days.map((day) => {
                const barH = maxDayCost > 0 ? Math.max(Math.round((day.cost / maxDayCost) * 130), 4) : 4;
                const isMax = day.cost === maxDayCost;
                return (
                  <div
                    key={day.date}
                    className="group relative flex flex-1 flex-col items-center justify-end mr-1"
                  >
                    <div
                      className={clsx('w-full min-w-[4px] rounded-sm transition-colors', isMax ? 'bg-accent-600' : 'bg-accent-500')}
                      style={{ height: barH + 'px' }}
                    />
                    <span className="mt-1 text-[10px] text-[#6b6b6b]"
                      style={{ writingMode: 'vertical-lr', textOrientation: 'mixed', fontSize: '8px' }}>
                      {day.date.slice(5)}
                    </span>
                  </div>
                );
              })}
            </div>
          </CardContent>
        </Card>
      )}

      {costData && costData.by_model.length > 0 && (
        <Card>
          <CardHeader>
            <h2 className="text-sm font-semibold text-neutral-800 dark:text-neutral-200">By Model</h2>
          </CardHeader>
          <CardContent>
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-neutral-200 text-left text-xs text-neutral-500 dark:border-neutral-800">
                  <th className="pb-2 font-medium">Model</th>
                  <th className="pb-2 font-medium text-right">Cost</th>
                  <th className="pb-2 font-medium text-right">Tokens</th>
                  <th className="pb-2 font-medium text-right">Calls</th>
                </tr>
              </thead>
              <tbody>
                {costData.by_model.map((m) => (
                  <tr key={m.model} className="border-b border-neutral-200/50 dark:border-neutral-800/50">
                    <td className="py-2 text-neutral-800 font-mono text-xs dark:text-neutral-200">{m.model}</td>
                    <td className="py-2 text-right text-neutral-600 dark:text-neutral-300">{formatCost(m.cost)}</td>
                    <td className="py-2 text-right text-neutral-600 dark:text-neutral-300">{formatTokens(m.tokens)}</td>
                    <td className="py-2 text-right text-neutral-600 dark:text-neutral-300">{m.calls.toLocaleString()}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </CardContent>
        </Card>
      )}

      {costData && costData.by_call_type.length > 0 && (
        <Card>
          <CardHeader>
            <h2 className="text-sm font-semibold text-neutral-800 dark:text-neutral-200">By Operation</h2>
          </CardHeader>
          <CardContent>
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-neutral-200 text-left text-xs text-neutral-500 dark:border-neutral-800">
                  <th className="pb-2 font-medium">Operation</th>
                  <th className="pb-2 font-medium text-right">Cost</th>
                  <th className="pb-2 font-medium text-right">Tokens</th>
                  <th className="pb-2 font-medium text-right">Calls</th>
                </tr>
              </thead>
              <tbody>
                {mergeCallTypes(costData.by_call_type).map((ct) => (
                  <tr key={ct.call_type} className="border-b border-neutral-200/50 dark:border-neutral-800/50">
                    <td className="py-2 text-neutral-800 text-xs dark:text-neutral-200">{ct.call_type}</td>
                    <td className="py-2 text-right text-neutral-600 dark:text-neutral-300">{formatCost(ct.cost)}</td>
                    <td className="py-2 text-right text-neutral-600 dark:text-neutral-300">{formatTokens(ct.tokens)}</td>
                    <td className="py-2 text-right text-neutral-600 dark:text-neutral-300">{ct.calls.toLocaleString()}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </CardContent>
        </Card>
      )}

      {costData && costData.by_user && costData.by_user.length > 0 && (
        <Card>
          <CardHeader>
            <h2 className="text-sm font-semibold text-neutral-800 dark:text-neutral-200">By User</h2>
          </CardHeader>
          <CardContent>
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-neutral-200 text-left text-xs text-neutral-500 dark:border-neutral-800">
                  <th className="pb-2 font-medium">User</th>
                  <th className="pb-2 font-medium text-right">Cost</th>
                  <th className="pb-2 font-medium text-right">Tokens</th>
                  <th className="pb-2 font-medium text-right">Calls</th>
                </tr>
              </thead>
              <tbody>
                {costData.by_user.map((u) => (
                  <tr key={u.user_id} className="border-b border-neutral-200/50 dark:border-neutral-800/50">
                    <td className="py-2 text-neutral-800 text-xs dark:text-neutral-200">{u.email}</td>
                    <td className="py-2 text-right text-neutral-600 dark:text-neutral-300">{formatCost(u.cost)}</td>
                    <td className="py-2 text-right text-neutral-600 dark:text-neutral-300">{formatTokens(u.tokens)}</td>
                    <td className="py-2 text-right text-neutral-600 dark:text-neutral-300">{u.calls.toLocaleString()}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </CardContent>
        </Card>
      )}

      <Card>
        <CardHeader>
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold text-neutral-800 dark:text-neutral-200">Model Configuration</h2>
            <Button size="sm" onClick={handleSaveModels} loading={saving}>
              Save
            </Button>
          </div>
        </CardHeader>
        <CardContent>
          {saveSuccess && (
            <div className="mb-3 rounded bg-green-50 px-3 py-2 text-xs text-green-600 dark:bg-green-900/50 dark:text-green-400">
              Models updated successfully
            </div>
          )}
          {saveError && <AlertBanner variant="error">{saveError}</AlertBanner>}
          <div className="space-y-4">
            <div>
              <label className="mb-1 block text-xs font-medium text-neutral-500 dark:text-neutral-400">Chat Model</label>
              <input
                type="text"
                value={chatModel}
                disabled
                className="w-full rounded border border-neutral-300 bg-neutral-100 px-3 py-2 text-sm text-neutral-500 cursor-not-allowed dark:border-neutral-700 dark:bg-neutral-800 dark:text-neutral-500"
                placeholder="llama-3.3-70b-versatile"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-neutral-500 dark:text-neutral-400">Extractor Model</label>
              <input
                type="text"
                value={extractorModel}
                disabled
                className="w-full rounded border border-neutral-300 bg-neutral-100 px-3 py-2 text-sm text-neutral-500 cursor-not-allowed dark:border-neutral-700 dark:bg-neutral-800 dark:text-neutral-500"
                placeholder="llama-3.1-8b-instant"
              />
            </div>
          </div>
        </CardContent>
      </Card>

      {costData && costData.total_calls === 0 && (
        <p className="text-center text-sm text-[#6b6b6b] dark:text-neutral-600">No LLM usage recorded yet. Start a chat to see tracking data.</p>
      )}
    </div>
  );
}
