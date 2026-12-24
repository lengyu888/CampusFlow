export type CountdownCategory = 'exam' | 'deadline' | 'event' | 'holiday';

export interface CountdownWrite {
  title: string;
  target_date: string;
  category: CountdownCategory;
  note: string;
  pinned: boolean;
}

export interface Countdown extends CountdownWrite {
  countdown_id: string;
  days_left: number;
  created_at: string;
  updated_at: string;
  source?: string;
  exam_time?: string;
  classroom?: string;
  seat?: string;
}

export interface CountdownOverview {
  items: Countdown[];
  exam_message: string;
  can_refresh_exams: boolean;
}

export interface CountdownPinPatch {
  pinned: boolean;
}
