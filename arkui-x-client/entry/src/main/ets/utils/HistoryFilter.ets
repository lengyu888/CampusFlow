import { SessionSummary } from '../model/ApiModels';

// History search runs on the list already on the device: instant, and it also works on the
// offline copies. It looks at the same fields as the server search (title and latest message).
export const MAX_HISTORY_QUERY: number = 40;

export interface HistorySections {
  starred: SessionSummary[];
  others: SessionSummary[];
}

export function normalizedHistoryQuery(query: string): string {
  return query.trim().toLowerCase().slice(0, MAX_HISTORY_QUERY);
}

// Several words narrow the search: every word must appear in the title or the latest message.
export function sessionMatches(session: SessionSummary, query: string): boolean {
  const needle = normalizedHistoryQuery(query);
  if (needle.length === 0) { return true; }
  const haystack = `${session.title}\n${session.last_message}`.toLowerCase();
  return needle.split(/\s+/).every((word: string) => haystack.includes(word));
}

// Favourites lead; each part keeps the server's most-recent-first order.
export function historySections(sessions: SessionSummary[], query: string): HistorySections {
  const matches = sessions.filter((session: SessionSummary) => sessionMatches(session, query));
  return {
    starred: matches.filter((session: SessionSummary) => session.starred === true),
    others: matches.filter((session: SessionSummary) => session.starred !== true)
  };
}

export function historyCountLabel(total: number, shown: number, query: string): string {
  if (normalizedHistoryQuery(query).length === 0) { return `${total} 段对话`; }
  return shown > 0 ? `找到 ${shown} 段对话` : '';
}

// A date heading appears above the first conversation of each day within one list.
export function historyDayHeading(list: SessionSummary[], index: number): string {
  if (index < 0 || index >= list.length) { return ''; }
  const day = list[index].updated_at.substring(0, 10);
  return index === 0 || list[index - 1].updated_at.substring(0, 10) !== day ? day : '';
}

export function replaceSessionSummary(sessions: SessionSummary[], updated: SessionSummary): SessionSummary[] {
  return sessions.map((session: SessionSummary) => session.session_id === updated.session_id ? updated : session);
}
