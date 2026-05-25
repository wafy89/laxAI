import api from './client';
import type { UploadResponse, VectorStoreInfo } from '../types';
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

export async function getVectorStoreInfo(): Promise<VectorStoreInfo> {
  const response = await api.get<VectorStoreInfo>('/admin/admin/vector-store-info');
  return response.data;
}
