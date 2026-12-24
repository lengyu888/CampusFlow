import { Countdown, CountdownCategory, CountdownWrite } from '../model/CountdownModels';
import { validDate } from './DailyAgenda';

export interface CountdownCategoryOption {
  value: CountdownCategory;
  label: string;
}

export const COUNTDOWN_CATEGORIES: CountdownCategoryOption[] = [
  { value: 'exam', label: '考试' },
  { value: 'deadline', label: '截止' },
  { value: 'event', label: '活动' },
  { value: 'holiday', label: '假期' }
];

export function countdownCategoryLabel(category: CountdownCategory): string {
  return COUNTDOWN_CATEGORIES.find((option: CountdownCategoryOption) => option.value === category)?.label ?? '活动';
}

export function countdownDayLabel(daysLeft: number): string {
  if (daysLeft > 0) { return `还有 ${daysLeft} 天`; }
  return daysLeft === 0 ? '就是今天' : `已过 ${Math.abs(daysLeft)} 天`;
}

export function normalizeCountdownDraft(draft: CountdownWrite): CountdownWrite {
  return { title: draft.title.replace(/[\s\u001c-\u001f\u0085]+/g, ' ').trim(), target_date: draft.target_date.trim(),
    category: draft.category, note: draft.note.replace(/^[\s\u001c-\u001f\u0085]+|[\s\u001c-\u001f\u0085]+$/g, ''), pinned: draft.pinned };
}

export function countdownDraftError(draft: CountdownWrite): string {
  if (draft.title.length === 0) { return '请填写名称。'; }
  if (Array.from(draft.title).length > 60) { return '名称最多 60 个字。'; }
  if (!validDate(draft.target_date)) { return '请输入有效日期，例如 2027-01-10。'; }
  if (Array.from(draft.note).length > 200) { return '备注最多 200 个字。'; }
  return '';
}

export function validCountdown(value: Countdown): boolean {
  return value !== null && value !== undefined &&
    typeof value.countdown_id === 'string' && value.countdown_id.length > 0 &&
    typeof value.title === 'string' && typeof value.target_date === 'string' && validDate(value.target_date) &&
    COUNTDOWN_CATEGORIES.some((option: CountdownCategoryOption) => option.value === value.category) &&
    Number.isSafeInteger(value.days_left) && typeof value.note === 'string' && typeof value.pinned === 'boolean' &&
    (value.source === undefined || (value.source === 'hduhelp' && value.category === 'exam' &&
      typeof value.exam_time === 'string' && typeof value.classroom === 'string' && typeof value.seat === 'string')) &&
    typeof value.created_at === 'string' && typeof value.updated_at === 'string';
}
