// Wire shapes for /api/v1/toolkit/*. Dates are Asia/Shanghai calendar days (YYYY-MM-DD).
export type CountdownCategory = 'exam' | 'deadline' | 'event' | 'holiday';
export type GradeScale = 'five' | 'standard4' | 'pku4';

export interface Countdown {
  countdown_id: string;
  title: string;
  target_date: string;
  category: string;
  note: string;
  pinned: boolean;
  days_left: number;
  created_at: string;
  updated_at: string;
}

export interface CountdownWrite {
  title: string;
  target_date: string;
  category: string;
  note: string;
  pinned: boolean;
}

export interface CountdownPinPatch {
  pinned: boolean;
}

export interface Habit {
  habit_id: string;
  title: string;
  hue: number;
  weekly_target: number;
  done_today: boolean;
  streak: number;
  best_streak: number;
  week_done: number;
  total_done: number;
  recent: string[];
  created_at: string;
}

export interface HabitBoard {
  today: string;
  window_start: string;
  habits: Habit[];
}

export interface HabitWrite {
  title: string;
  hue: number;
  weekly_target: number;
}

export interface CheckinWrite {
  done: boolean;
}

export interface GradeCourse {
  grade_id: string;
  semester: string;
  title: string;
  credit: number;
  score: number;
  counted: boolean;
  grade_point: number;
  created_at: string;
}

export interface GradeTotals {
  gpa: number | null;
  average: number | null;
  credits: number;
  courses: number;
}

export interface SemesterTotals {
  semester: string;
  gpa: number | null;
  average: number | null;
  credits: number;
  courses: number;
}

export interface GradeBook {
  scale: string;
  courses: GradeCourse[];
  overall: GradeTotals;
  semesters: SemesterTotals[];
}

export interface GradeWrite {
  semester: string;
  title: string;
  credit: number;
  score: number;
  counted: boolean;
}

// After-class recall cards (/api/v1/recall). Scheduling is decided by the server.
export type RecallGrade = 'again' | 'hard' | 'good' | 'easy';

export interface RecallCard {
  card_id: string;
  course: string;
  prompt: string;
  answer: string;
  stage: number;
  due_on: string;
  due_in_days: number;
  reviews: number;
  lapses: number;
  last_reviewed_on: string | null;
  created_at: string;
}

export interface RecallDeck {
  today: string;
  due: RecallCard[];
  cards: RecallCard[];
  total: number;
  due_count: number;
  reviewed_today: number;
  mastered: number;
}

export interface RecallWrite {
  course: string;
  prompt: string;
  answer: string;
}

export interface RecallReviewWrite {
  grade: string;
}
