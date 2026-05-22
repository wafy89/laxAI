import api from './client';
import type { UploadResponse, VectorStoreInfo } from '../types';

export async function uploadAdminFile(file: File): Promise<UploadResponse> {
  const formData = new FormData();
  formData.append('file', file);
  const response = await api.post<UploadResponse>('/admin/admin/upload', formData);
  return response.data;
}

export async function getVectorStoreInfo(): Promise<VectorStoreInfo> {
  const response = await api.get<VectorStoreInfo>('/admin/admin/vector-store-info');
  return response.data;
}
