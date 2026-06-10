export interface User {
  id: string;
  email: string;
  full_name: string | null;
  is_active: boolean;
  role: 'user' | 'admin';
}

export interface LoginRequest {
  email: string;
  password: string;
}

export interface LoginResponse {
  message: string;
  user_id: string;
  role: 'user' | 'admin';
  email: string;
}

export interface RegisterRequest {
  email: string;
  password: string;
  full_name?: string;
}

export interface Citation {
  source_file: string;
  file_id: string;
  download_url: string | null;
  legal_unit: string | null;
  chunk_text: string;
  page_number: number | null;
}

export interface ChatResponse {
  answer: string;
  citations: Citation[];
  needs_more_info: boolean;
  needed_info: string[];
}

export interface ChatHistoryMessage {
  id: string;
  role: string;
  content: string;
  user_id: string;
  created_at: string;
  file_content: string | null;
  citations: Citation[];
}

export interface ChatHistory {
  messages: ChatHistoryMessage[];
}

export interface ChatSession {
  id: string;
  title: string;
  created_at: string;
  updated_at: string;
  is_private?: boolean;
}

export interface UploadedFileInfo {
  id: string;
  filename: string;
  original_filename: string;
  size_bytes: number;
  content_type: string | null;
  uploaded_by: string;
  uploaded_at: string;
  embedding_status: string;
  error_message: string | null;
}

export interface UploadResponse {
  message: string;
  file_id: string;
  filename: string;
  original_filename: string;
  size_bytes: number;
  path: string;
  uploaded_by: string;
  uploaded_at: string;
  embedding_status: string;
}

export interface Fact {
  id: string;
  category: string;
  label: string;
  content: string;
}

export interface FactUpdateRequest {
  category: string;
  label: string;
  content: string;
}

export interface SessionExclusionsRequest {
  fact_ids: string[];
}

export interface CostModelBreakdown {
  model: string;
  cost: number;
  tokens: number;
  calls: number;
}

export interface CostCallTypeBreakdown {
  call_type: string;
  cost: number;
  tokens: number;
  calls: number;
}

export interface CostUserBreakdown {
  user_id: string;
  email: string;
  cost: number;
  tokens: number;
  calls: number;
}

export interface MonthlyCostDay {
  date: string;
  cost: number;
  tokens: number;
}

export interface MonthlyCost {
  total_cost: number;
  total_tokens: number;
  days: MonthlyCostDay[];
}

export interface CostSummary {
  total_cost: number;
  total_tokens: number;
  total_calls: number;
  by_model: CostModelBreakdown[];
  by_call_type: CostCallTypeBreakdown[];
  by_user: CostUserBreakdown[];
  this_month: MonthlyCost;
}

export interface ActiveModels {
  chat_model: string;
  extractor_model: string;
}

export interface PromptConfig {
  key: string;
  value: string;
  default_value: string;
  is_custom: boolean;
}

export interface PromptVersion {
  id: string;
  prompt_key: string;
  value: string;
  version: number;
  created_at: string;
}


