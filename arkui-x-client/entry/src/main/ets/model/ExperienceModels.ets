export interface ExperienceItem {
  experience_id: string;
  scope_id: string;
  scope_label: string;
  target_minutes: number;
  sample_count: number;
  suitable_count: number;
  too_long_count: number;
  too_short_count: number;
  unknown_count: number;
  day_count: number;
  status: string;
  summary: string;
  updated_at: string;
  expires_at: string;
}

export interface ExperienceSource {
  record_id: string;
  task_id: string;
  task_title: string;
  record_revision: number;
  task_version: number;
  target_minutes: number;
  ended_at: string;
}

export interface ExperienceObservation {
  observation_id: string;
  experience_id: string;
  record_id: string;
  task_id: string;
  task_title: string;
  target_minutes: number;
  feedback: string;
  observed_at: string;
}

export interface ExperienceSnapshot {
  enabled: boolean;
  memory_enabled: boolean;
  revision: number;
  items: ExperienceItem[];
  observations: ExperienceObservation[];
  sources: ExperienceSource[];
}

export interface ExperienceOperation {
  operation_id: string;
  base_revision: number;
  action: string;
  enabled?: boolean;
  record_id?: string;
  expected_record_revision?: number;
  expected_task_version?: number;
  feedback?: string;
  session_id?: string;
  observation_id?: string;
  experience_id?: string;
}

export interface ExperienceGateway {
  experiences(): Promise<ExperienceSnapshot>;
  operateExperience(payload: ExperienceOperation): Promise<ExperienceSnapshot>;
}
