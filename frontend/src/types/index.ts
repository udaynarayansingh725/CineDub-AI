export interface User {
  id: string;
  email: string;
  full_name: string;
  role: 'user' | 'admin';
  is_active: boolean;
  created_at: string;
}

export interface VoiceProfile {
  id: string;
  provider: string;
  provider_voice_id: string;
  name: string;
  gender: string;
  style: string;
  preview_url?: string | null;
  is_cloned: boolean;
  consent_verified: boolean;
}

export interface Language {
  id: string;
  code: string;
  name: string;
  native_name: string;
  is_enabled: boolean;
  supports_tts: boolean;
  supports_stt: boolean;
  default_edge_voice_male?: string | null;
  default_edge_voice_female?: string | null;
  voice_profiles: VoiceProfile[];
}

export interface VideoFile {
  id: string;
  kind: 'source' | 'output';
  original_filename: string;
  mime_type?: string | null;
  file_size_bytes: number;
  container_format?: string | null;
  video_codec?: string | null;
  audio_codec?: string | null;
  pixel_format?: string | null;
  color_space?: string | null;
  width?: number | null;
  height?: number | null;
  fps?: number | null;
  fps_rational?: string | null;
  aspect_ratio?: string | null;
  video_bitrate?: number | null;
  audio_bitrate?: number | null;
  audio_sample_rate?: number | null;
  audio_channels?: number | null;
  duration_seconds?: number | null;
  stream_copied: boolean;
  created_at: string;
}

export interface ProcessingJob {
  id: string;
  project_id: string;
  status: 'queued' | 'running' | 'completed' | 'failed' | 'cancelled';
  current_stage: string;
  progress_percent: number;
  source_language?: string | null;
  target_language: string;
  quality_mode: 'original' | 'high' | 'balanced';
  preserve_background_audio: boolean;
  use_demucs: boolean;
  speech_speed: number;
  total_chunks: number;
  completed_chunks: number;
  provider_report?: Record<string, unknown> | null;
  validation_report?: Record<string, unknown> | null;
  error_message?: string | null;
  started_at?: string | null;
  completed_at?: string | null;
  created_at: string;
  updated_at: string;
}

export interface Project {
  id: string;
  user_id: string;
  title: string;
  description?: string | null;
  source_language_code?: string | null;
  target_language_code?: string | null;
  quality_mode: 'original' | 'high' | 'balanced';
  status: string;
  rights_confirmed: boolean;
  created_at: string;
  updated_at: string;
  video_files: VideoFile[];
  latest_job?: ProcessingJob | null;
}

export interface DownloadLink {
  project_id: string;
  filename: string;
  download_url: string;
  expires_in_seconds: number;
  file_size_bytes: number;
  resolution?: string | null;
  fps?: number | null;
  video_codec?: string | null;
  stream_copied: boolean;
  duration_seconds?: number | null;
  comparison?: {
    source: Record<string, unknown>;
    output: Record<string, unknown>;
  } | null;
}

export interface SubtitleDownload {
  project_id: string;
  language_code: string;
  format: 'srt' | 'vtt';
  download_url: string;
  expires_in_seconds: number;
  content_preview?: string | null;
}

export interface AdminOverview {
  total_users: number;
  total_projects: number;
  total_jobs: number;
  completed_jobs: number;
  failed_jobs: number;
  active_jobs: number;
  total_minutes_processed: number;
  ffmpeg_available: boolean;
  ffprobe_available: boolean;
  storage_backend: string;
  configured_providers: Record<string, unknown>;
}
