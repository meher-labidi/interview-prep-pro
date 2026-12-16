export type Provider = "gemini";

export interface UserSettings {
  provider: Provider;
  model_name: string;
  has_api_key: boolean;
  default_models: Record<Provider, string>;
}

export interface User {
  id: number;
  username: string;
  is_staff: boolean;
  settings: UserSettings;
  demo_mode: boolean;
}

export interface InterviewSummary {
  id: number;
  job_title: string;
  company: string;
  status: "active" | "finished";
  used_demo: boolean;
  created_at: string;
  answered_count: number;
  total_questions: number;
  average_score: number | null;
}

export interface Turn {
  position: number;
  question: string;
  answer: string;
  feedback: string;
  score: number | null;
}

export interface TrackItem {
  position: number;
  answered: boolean;
  score: number | null;
}

export interface InterviewDetail extends InterviewSummary {
  location: string;
  interviewer: string;
  summary: string;
  company_research: string;
  interviewer_research: string;
  turns: Turn[];
  current: { position: number; question: string } | null;
  track: TrackItem[];
}
