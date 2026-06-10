import api from './client';
import type { UploadResponse, UploadedFileInfo, CostSummary, ActiveModels, PromptConfig, PromptVersion } from '../types';
import type { CancelToken } from 'axios';

export async function uploadAdminFile(file: File, cancelToken?: CancelToken): Promise<UploadResponse> {
  const formData = new FormData();
  formData.append('file', file);
  const response = await api.post<UploadResponse>('/admin/upload', formData, {
    timeout: 120000,
    cancelToken,
  });
  return response.data;
}

export async function getUploadedFiles(): Promise<UploadedFileInfo[]> {
  const response = await api.get<UploadedFileInfo[]>('/admin/files');
  return response.data;
}

export async function deleteFile(fileId: string): Promise<void> {
  await api.delete(`/admin/files/${fileId}`);
}

export async function reembedFile(fileId: string): Promise<void> {
  await api.post(`/admin/files/${fileId}/reembed`);
}

export async function getCostSummary(year?: number, month?: number): Promise<CostSummary> {
  const params: Record<string, number> = {};
  if (year) params.year = year;
  if (month) params.month = month;
  const response = await api.get<CostSummary>('/admin/cost-summary', { params });
  return response.data;
}

export async function getActiveModels(): Promise<ActiveModels> {
  const response = await api.get<ActiveModels>('/admin/models');
  return response.data;
}

export async function setActiveModels(models: Partial<ActiveModels>): Promise<ActiveModels> {
  const response = await api.put<ActiveModels>('/admin/models', models);
  return response.data;
}

export async function getVectorStoreInfo(): Promise<any> {
  const response = await api.get('/admin/vector-store-info');
  return response.data;
}

// ── Prompt Configuration API ──────────────────────────────────────────────

export async function getPrompts(): Promise<PromptConfig[]> {
  const response = await api.get<PromptConfig[]>('/admin/prompts');
  return response.data;
}

export async function updatePrompt(key: string, value: string): Promise<PromptConfig> {
  const response = await api.put<PromptConfig>('/admin/prompts', { key, value });
  return response.data;
}

export async function getPromptVersions(key: string): Promise<PromptVersion[]> {
  const response = await api.get<PromptVersion[]>(`/admin/prompts/${key}/versions`);
  return response.data;
}

export async function restorePromptVersion(key: string, versionId: string): Promise<PromptConfig> {
  const response = await api.post<PromptConfig>(`/admin/prompts/${key}/restore/${versionId}`);
  return response.data;
}

export async function resetPrompt(key: string): Promise<PromptConfig> {
  const response = await api.delete<PromptConfig>(`/admin/prompts/${key}`);
  return response.data;
}
