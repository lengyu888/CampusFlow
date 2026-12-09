import { SegmentOption } from '../components/AppSegmented';
import { TimetableEntry } from '../model/ApiModels';
import { RecallCard, RecallDeck } from '../model/ToolkitModels';
import { Countdown, GradeBook, GradeCourse, GradeTotals, Habit, HabitBoard, SemesterTotals } from '../model/ToolkitModels';

// Presentation-only helpers for the study toolkit pages. Day counts, streaks and GPA come
// from the server; this module formats them and validates drafts before they are sent.

// Options feed AppSegmented directly, so they share its option type.
export type ToolkitOption = SegmentOption;

export interface HabitCell {
  day: string;
  done: boolean;
  today: boolean;
  future: boolean;
  editable: boolean;
}

export interface TargetEstimate {
  needed: number | null;
  message: string;
}

export const COUNTDOWN_CATEGORIES: ToolkitOption[] = [
  { value: 'exam', label: '考试' }, { value: 'deadline', label: '截止' },
  { value: 'event', label: '活动' }, { value: 'holiday', label: '假期' }
];

export const GRADE_SCALES: ToolkitOption[] = [
  { value: 'five', label: '五分制' }, { value: 'standard4', label: '标准 4.0' }, { value: 'pku4', label: '北大 4.0' }
];

export const GRADE_LEVELS: ToolkitOption[] = [
  { value: '95', label: '优秀' }, { value: '85', label: '良好' }, { value: '75', label: '中等' },
  { value: '65', label: '及格' }, { value: '0', label: '不及格' }
];

export const WEEKLY_TARGETS: ToolkitOption[] = [
  { value: '1', label: '1' }, { value: '2', label: '2' }, { value: '3', label: '3' }, { value: '4', label: '4' },
  { value: '5', label: '5' }, { value: '6', label: '6' }, { value: '7', label: '每天' }
];

export const HABIT_WEEKDAYS: string[] = ['一', '二', '三', '四', '五', '六', '日'];

export function countdownCategoryLabel(category: string): string {
  const match = COUNTDOWN_CATEGORIES.find((item: ToolkitOption) => item.value === category);
  return match !== undefined ? match.label : '活动';
}

export function countdownFigure(daysLeft: number): string {
  return daysLeft === 0 ? '今天' : `${Math.abs(daysLeft)}`;
}

export function countdownCaption(daysLeft: number): string {
  if (daysLeft > 0) { return '还有'; }
  return daysLeft === 0 ? '就是' : '已过';
}

export function countdownPhrase(daysLeft: number): string {
  if (daysLeft > 0) { return `还有 ${daysLeft} 天`; }
  return daysLeft === 0 ? '就是今天' : `已过 ${Math.abs(daysLeft)} 天`;
}

// The server already orders pinned, then upcoming, then past items. The home card shows
// the closest date that has not passed, regardless of pinning.
export function nearestCountdown(items: Countdown[]): Countdown | null {
  let best: Countdown | null = null;
  for (const item of items) {
    if (item.days_left < 0) { continue; }
    if (best === null || item.days_left < best.days_left) { best = item; }
  }
  return best;
}

// The page hero is the first item in server order (pinned wins), falling back to the nearest.
export function heroCountdown(items: Countdown[]): Countdown | null {
  const upcoming = items.find((item: Countdown) => item.days_left >= 0);
  return upcoming !== undefined ? upcoming : (items.length > 0 ? items[0] : null);
}

export function validDay(value: string): boolean {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(value)) { return false; }
  const parsed = new Date(`${value}T00:00:00Z`);
  return !Number.isNaN(parsed.getTime()) && parsed.toISOString().slice(0, 10) === value;
}

export function shiftDay(day: string, offset: number): string {
  const parsed = new Date(`${day}T00:00:00Z`);
  parsed.setUTCDate(parsed.getUTCDate() + offset);
  return parsed.toISOString().slice(0, 10);
}

export function weekdayLabel(day: string): string {
  if (!validDay(day)) { return ''; }
  return `周${['日', '一', '二', '三', '四', '五', '六'][new Date(`${day}T00:00:00Z`).getUTCDay()]}`;
}

export function countdownDraftError(title: string, targetDate: string, note: string): string {
  const cleaned = title.trim();
  if (cleaned.length === 0) { return '请填写名称。'; }
  if (cleaned.length > 60) { return '名称最多 60 个字。'; }
  if (!validDay(targetDate.trim())) { return '请填写有效日期，例如 2027-01-10。'; }
  if (note.trim().length > 200) { return '备注最多 200 个字。'; }
  return '';
}

export function habitDraftError(title: string, weeklyTarget: number): string {
  const cleaned = title.trim();
  if (cleaned.length === 0) { return '请填写习惯名称。'; }
  if (cleaned.length > 40) { return '习惯名称最多 40 个字。'; }
  if (!Number.isInteger(weeklyTarget) || weeklyTarget < 1 || weeklyTarget > 7) { return '每周目标为 1 到 7 次。'; }
  return '';
}

export function parseNumber(text: string): number {
  const trimmed = text.trim();
  return /^\d+(\.\d+)?$/.test(trimmed) ? Number(trimmed) : Number.NaN;
}

export function gradeDraftError(semester: string, title: string, credit: string, score: string): string {
  if (semester.trim().length === 0) { return '请填写学期，例如 大一上。'; }
  if (semester.trim().length > 40) { return '学期名称最多 40 个字。'; }
  if (title.trim().length === 0) { return '请填写课程名称。'; }
  if (title.trim().length > 60) { return '课程名称最多 60 个字。'; }
  const creditValue = parseNumber(credit);
  if (!(creditValue > 0 && creditValue <= 30)) { return '学分需大于 0 且不超过 30。'; }
  const scoreValue = parseNumber(score);
  if (!(scoreValue >= 0 && scoreValue <= 100)) { return '分数需在 0 到 100 之间；等级制可点选换算。'; }
  return '';
}

// Five Monday-first weeks ending with the week that contains today. Cells outside the
// server's backfill window or after today are shown but cannot be toggled.
export function habitWeeks(board: HabitBoard, habit: Habit): HabitCell[][] {
  if (!validDay(board.today)) { return []; }
  const weekday = (new Date(`${board.today}T00:00:00Z`).getUTCDay() + 6) % 7;
  const start = shiftDay(board.today, -weekday - 28);
  const weeks: HabitCell[][] = [];
  for (let week = 0; week < 5; week++) {
    const row: HabitCell[] = [];
    for (let index = 0; index < 7; index++) {
      const day = shiftDay(start, week * 7 + index);
      const future = day > board.today;
      row.push({ day: day, done: habit.recent.includes(day), today: day === board.today, future: future,
        editable: !future && (!validDay(board.window_start) || day >= board.window_start) });
    }
    weeks.push(row);
  }
  return weeks;
}

export function weekProgress(habit: Habit): number {
  if (habit.weekly_target <= 0) { return 0; }
  return Math.min(1, Math.max(0, habit.week_done / habit.weekly_target));
}

export function habitsTodayLabel(habits: Habit[]): string {
  return `${habits.filter((habit: Habit) => habit.done_today).length}/${habits.length}`;
}

export function habitStreakLabel(habit: Habit): string {
  if (habit.streak > 0) { return `连续 ${habit.streak} 天`; }
  return habit.best_streak > 0 ? `最长 ${habit.best_streak} 天` : '今天开始';
}

// Replace one habit with the server's returned copy, keeping list order.
export function replaceHabit(board: HabitBoard, updated: Habit): HabitBoard {
  return { today: board.today, window_start: board.window_start,
    habits: board.habits.map((habit: Habit) => habit.habit_id === updated.habit_id ? updated : habit) };
}

export function gpaText(value: number | null): string {
  return value === null || !Number.isFinite(value) ? '—' : value.toFixed(2);
}

export function averageText(value: number | null): string {
  return value === null || !Number.isFinite(value) ? '—' : value.toFixed(1);
}

export function creditText(value: number): string {
  return Number.isInteger(value) ? `${value}` : `${Math.round(value * 10) / 10}`;
}

export function scaleMax(scale: string): number {
  return scale === 'five' ? 5 : 4;
}

export function scaleLabel(scale: string): string {
  const match = GRADE_SCALES.find((item: ToolkitOption) => item.value === scale);
  return match !== undefined ? match.label : '五分制';
}

export function gradeSemesters(book: GradeBook): string[] {
  return book.semesters.map((item: SemesterTotals) => item.semester);
}

export function gradeTotalsFor(book: GradeBook, semester: string): GradeTotals {
  if (semester.length === 0) { return book.overall; }
  const match = book.semesters.find((item: SemesterTotals) => item.semester === semester);
  if (match === undefined) { return { gpa: null, average: null, credits: 0, courses: 0 }; }
  return { gpa: match.gpa, average: match.average, credits: match.credits, courses: match.courses };
}

export function gradeCoursesFor(book: GradeBook, semester: string): GradeCourse[] {
  return semester.length === 0 ? book.courses : book.courses.filter((course: GradeCourse) => course.semester === semester);
}

// Average grade point needed over the next `futureCredits` to reach `target` overall.
export function targetEstimate(current: GradeTotals, scale: string, targetText: string, creditsText: string): TargetEstimate {
  const target = parseNumber(targetText);
  const future = parseNumber(creditsText);
  const max = scaleMax(scale);
  if (current.gpa === null || current.credits <= 0) { return { needed: null, message: '先录入计入绩点的课程。' }; }
  if (!(target > 0 && target <= max)) { return { needed: null, message: `目标绩点需在 0 到 ${max} 之间。` }; }
  if (!(future > 0 && future <= 300)) { return { needed: null, message: '填写后续还要修的学分。' }; }
  const needed = (target * (current.credits + future) - current.gpa * current.credits) / future;
  if (needed > max) { return { needed: needed, message: `后续需平均 ${needed.toFixed(2)}，超过满绩 ${max}，这些学分内难以达到。` }; }
  if (needed <= 0) { return { needed: needed, message: '保持现有成绩即可达到目标。' }; }
  return { needed: needed, message: `后续 ${creditText(future)} 学分需平均绩点 ${needed.toFixed(2)}。` };
}

// ------------------------------------------------------------ recall cards

// Mirrors the server schedule so each grade button can say when the card comes back.
export const RECALL_INTERVALS: number[] = [1, 2, 4, 7, 15, 30, 60];
export const RECALL_MASTERED_STAGE: number = 4;

export const RECALL_GRADES: ToolkitOption[] = [
  { value: 'again', label: '忘了' }, { value: 'hard', label: '模糊' },
  { value: 'good', label: '记得' }, { value: 'easy', label: '很熟' }
];

export function recallNextDays(stage: number, grade: string): number {
  const last = RECALL_INTERVALS.length - 1;
  if (grade === 'again') { return 1; }
  let next = Math.max(0, Math.min(stage, last));
  if (grade === 'good') { next = Math.min(stage + 1, last); }
  if (grade === 'easy') { next = Math.min(stage + 2, last); }
  return RECALL_INTERVALS[next];
}

export function dayCountLabel(days: number): string {
  if (days <= 0) { return '今天'; }
  return days === 1 ? '明天' : `${days} 天后`;
}

export function recallStageLabel(card: RecallCard): string {
  if (card.stage >= RECALL_MASTERED_STAGE) { return '已掌握'; }
  return card.reviews === 0 ? '新卡' : `第 ${card.stage + 1} 轮`;
}

export function recallDraftError(prompt: string, answer: string, course: string): string {
  const cleaned = prompt.trim();
  if (cleaned.length === 0) { return '先写下一个问题，例如“红黑树插入最多旋转几次？”'; }
  if (cleaned.length > 200) { return '问题最多 200 个字。'; }
  if (answer.trim().length > 500) { return '答案最多 500 个字。'; }
  if (course.trim().length > 40) { return '课程名称最多 40 个字。'; }
  return '';
}

// Today's classes that have already started come first (most recent first), so the class that
// just ended is one tap away; later classes and recently used course names follow.
export function recallCourseChoices(entries: TimetableEntry[], today: string, nowTime: string, used: string[]): string[] {
  const todays = entries.filter((entry: TimetableEntry) => entry.date === today && entry.title.trim().length > 0);
  const started = todays.filter((entry: TimetableEntry) => entry.start_time <= nowTime)
    .sort((a: TimetableEntry, b: TimetableEntry) => b.start_time.localeCompare(a.start_time));
  const later = todays.filter((entry: TimetableEntry) => entry.start_time > nowTime)
    .sort((a: TimetableEntry, b: TimetableEntry) => a.start_time.localeCompare(b.start_time));
  const names: string[] = [];
  for (const name of started.map((entry: TimetableEntry) => entry.title.trim())
    .concat(later.map((entry: TimetableEntry) => entry.title.trim())).concat(used)) {
    const cleaned = name.trim();
    if (cleaned.length > 0 && cleaned.length <= 40 && !names.includes(cleaned)) { names.push(cleaned); }
    if (names.length >= 6) { break; }
  }
  return names;
}

export function recentRecallCourses(cards: RecallCard[]): string[] {
  const sorted = cards.slice().sort((a: RecallCard, b: RecallCard) => b.created_at.localeCompare(a.created_at));
  return sorted.map((card: RecallCard) => card.course).filter((course: string) => course.length > 0);
}

// Apply a reviewed card returned by the server: it leaves today's queue and its schedule updates.
export function applyRecallReview(deck: RecallDeck, updated: RecallCard): RecallDeck {
  const wasDue = deck.due.some((card: RecallCard) => card.card_id === updated.card_id);
  const cards = deck.cards.map((card: RecallCard) => card.card_id === updated.card_id ? updated : card)
    .sort((a: RecallCard, b: RecallCard) => a.due_on === b.due_on ? a.created_at.localeCompare(b.created_at) : a.due_on.localeCompare(b.due_on));
  const due = deck.due.filter((card: RecallCard) => card.card_id !== updated.card_id);
  return { today: deck.today, due: due, cards: cards, total: deck.total, due_count: due.length,
    reviewed_today: deck.reviewed_today + (wasDue ? 1 : 0),
    mastered: cards.filter((card: RecallCard) => card.stage >= RECALL_MASTERED_STAGE).length };
}

export function recallSessionProgress(deck: RecallDeck): number {
  const total = deck.due_count + deck.reviewed_today;
  return total === 0 ? 0 : deck.reviewed_today / total;
}

// Share of the countdown already elapsed since it was created (0–1), for the hero's progress line.
export function countdownElapsed(createdAt: string, targetDate: string, daysLeft: number): number {
  const created = createdAt.slice(0, 10);
  if (!validDay(created) || !validDay(targetDate)) { return 0; }
  const span = Math.round((Date.parse(`${targetDate}T00:00:00Z`) - Date.parse(`${created}T00:00:00Z`)) / 86400000);
  if (span <= 0) { return daysLeft <= 0 ? 1 : 0; }
  return Math.min(1, Math.max(0, (span - daysLeft) / span));
}
