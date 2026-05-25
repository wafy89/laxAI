import api from './client';
import type { UploadResponse, UploadedFileInfo } from '../types';
import type { CancelToken } from 'axios';

export async function uploadAdminFile(file: File, cancelToken?: CancelToken): Promise<UploadResponse> {
  const formData = new FormData();
  formData.append('file', file);
  const response = await api.post<UploadResponse>('/admin/admin/upload', formData, {
    timeout: 120000,
    cancelToken,
  });
  return response.data;
}

export async function getUploadedFiles(): Promise<UploadedFileInfo[]> {
  const response = await api.get<UploadedFileInfo[]>('/admin/admin/files');
  return response.data;
}

export async function deleteFile(fileId: string): Promise<void> {
  await api.delete(`/admin/admin/files/${fileId}`);
}

export async function reembedFile(fileId: string): Promise<void> {
  await api.post(`/admin/admin/files/${fileId}/reembed`);
}
