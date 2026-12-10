import { QuickCaptureCandidate, parseQuickCapture } from './QuickCaptureParser';

// 输入待办时的实时识别提示，与 iOS「记一件事」的识别条保持同一套文案与规则：
// 识别到日期时给出可点按的摘要；没有日期时只说明缺什么，不替用户猜时间。
export interface QuickCaptureHint {
  kind: string; // 'candidate' | 'issue' | 'none'
  summary: string;
  detail: string;
}

const HINT_ISSUE_CODES: string[] = ['DATE_REQUIRED', 'TIME_REQUIRED', 'DATE_AMBIGUOUS', 'TIME_AMBIGUOUS'];
const WEEKDAY_NAMES: string[] = ['周日', '周一', '周二', '周三', '周四', '周五', '周六'];
const HINT_DAY_MS: number = 86400000;

function dayNumber(value: string): number | null {
  const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(value);
  if (match === null) { return null; }
  const time = Date.UTC(Number(match[1]), Number(match[2]) - 1, Number(match[3]));
  return Number.isNaN(time) ? null : Math.round(time / HINT_DAY_MS);
}

// 今天 / 明天 / 后天，其余为“12月14日 周一”。
export function relativeDayLabel(date: string, today: string): string {
  const target = dayNumber(date);
  const base = dayNumber(today);
  if (target === null) { return date; }
  if (base !== null) {
    const diff = target - base;
    if (diff === 0) { return '今天'; }
    if (diff === 1) { return '明天'; }
    if (diff === 2) { return '后天'; }
  }
  const value = new Date(target * HINT_DAY_MS);
  return `${value.getUTCMonth() + 1}月${value.getUTCDate()}日 ${WEEKDAY_NAMES[value.getUTCDay()]}`;
}

export function quickCaptureSummary(candidate: QuickCaptureCandidate, today: string): string {
  const day = relativeDayLabel(candidate.date, today);
  if (candidate.time.length === 0) { return `${day} · 全天`; }
  let text = `${day} ${candidate.time}`;
  const minutes = candidate.durationMinutes;
  if (minutes !== null) {
    text += minutes % 60 === 0 ? ` · ${minutes / 60} 小时` : ` · ${minutes} 分钟`;
  }
  return text;
}

export function quickCaptureHint(text: string, anchorDate: string, today: string): QuickCaptureHint {
  if (text.trim().length === 0) { return { kind: 'none', summary: '', detail: '' }; }
  const candidate = parseQuickCapture(text, anchorDate);
  if (candidate.date.length > 0) {
    return {
      kind: 'candidate',
      summary: `识别到 ${quickCaptureSummary(candidate, today)}`,
      detail: candidate.title.length === 0 ? '补上要做什么后即可保存' : `事项：${candidate.title}`
    };
  }
  for (const issue of candidate.issues) {
    if (HINT_ISSUE_CODES.indexOf(issue.code) >= 0 || issue.code.startsWith('UNSUPPORTED_')) {
      return { kind: 'issue', summary: issue.message, detail: '' };
    }
  }
  return { kind: 'none', summary: '', detail: '' };
}
