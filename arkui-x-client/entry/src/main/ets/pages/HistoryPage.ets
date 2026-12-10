import { HistoryMessage, SessionSummary, ToolDisplaySummary } from '../model/ApiModels';
import { CampusFlowApi } from '../services/CampusFlowApi';
import { localHistory } from '../services/LocalHistory';
import { CampusFlowRequestError } from '../utils/AgentFeedback';
import { plainMessage } from '../utils/MessageText';
import { MessageContent } from '../components/MessageContent';
import { AppTheme } from '../theme/AppTheme';
import { ThemePalette, themePalette } from '../theme/ThemePalette';
import { AppIcon } from '../components/AppIcon';
import { FeedbackPanel } from '../components/FeedbackPanel';
import { InfoDisclosure } from '../components/InfoDisclosure';
import { AppPageHeader } from '../components/AppPageHeader';
import { ReplyToolDetails } from '../components/ReplyToolDetails';
import { copyHistoryMessage } from '../utils/EvidencePresentation';
import { HistorySections, MAX_HISTORY_QUERY, historyCountLabel, historyDayHeading, historySections, replaceSessionSummary } from '../utils/HistoryFilter';

@Component
export struct HistoryPage {
  @StorageLink('campusflowThemePalette') private palette: ThemePalette = themePalette('paper-green');
  @Prop baseUrl: string;
  @Prop token: string;
  @Prop historyScope: string = '';
  @Prop offlineOnly: boolean = false;
  @Prop chatBusy: boolean = false;
  @Prop remoteDeleteBusy: boolean = false;
  @Prop remoteRenameBusy: boolean = false;
  @Prop accountRevision: number = 0;
  onBack: () => void = () => {};
  onContinueSession: (sessionId: string) => void = () => {};
  @State private verifiedRemoteSessionId: string = '';
  onSessionDeleted: (sessionId: string, revision: number) => void = () => {};
  onSessionRenamed: (sessionId: string, title: string, revision: number) => void = () => {};
  onDeleteBusyChange: (busy: boolean, revision: number) => void = () => {};
  onRenameBusyChange: (busy: boolean, revision: number) => void = () => {};
  @State private sessions: SessionSummary[] = [];
  @State private selected: SessionSummary | null = null;
  @State private messages: HistoryMessage[] = [];
  @State private detailSheetOpen: boolean = false;
  @State private detailMessageIndex: number = -1;
  @State private loading: boolean = false;
  @State private errorText: string = '';
  @State private pendingDeleteId: string = '';
  @State private sourceText: string = '';
  @State private deleting: boolean = false;
  @State private renameId: string = '';
  @State private renameTitle: string = '';
  @State private renameError: string = '';
  @State private savingRename: boolean = false;
  @State private query: string = '';
  @State private starringId: string = '';
  private requestRevision: number = 0;
  private pageActive: boolean = true;
  private listSourceText: string = '';
  private lastAttempt: SessionSummary | null = null;
  private listScroller: Scroller = new Scroller();
  private listOffset: number = 0;
  private restoreList: boolean = false;

  aboutToAppear(): void {
    this.pageActive = true;
    this.reload();
  }

  aboutToDisappear(): void {
    this.closeDetails();
    this.pageActive = false;
    this.requestRevision++;
  }

  private current(revision: number): boolean {
    return this.pageActive && this.requestRevision === revision;
  }

  private async reload(): Promise<void> {
    if (!this.pageActive || this.deleting || this.remoteDeleteBusy || this.renameId.length > 0) { return; }
    this.closeDetails();
    this.lastAttempt = null; this.verifiedRemoteSessionId = '';
    const revision = ++this.requestRevision;
    this.errorText = '';
    this.selected = null;
    this.messages = [];
    this.sessions = localHistory.list(this.historyScope);
    this.sourceText = this.offlineOnly ? '本机副本 · 只读回看，不会发送请求或执行提案。' : '正在同步服务端会话…';
    if (this.offlineOnly) {
      this.listSourceText = this.sourceText;
      this.loading = false;
      return;
    }
    this.loading = true;
    try {
      const sessions = await new CampusFlowApi(this.baseUrl, this.token).sessions();
      if (!this.current(revision)) { return; }
      this.sessions = sessions.filter((item: SessionSummary) => !localHistory.isRemoved(this.historyScope, item.session_id));
      this.sourceText = this.historyScope.length > 0
        ? '服务端会话 · 打开后可保存到本机，最多保留最近 20 个会话。'
        : '服务端会话 · 本机保存暂不可用。';
    } catch {
      if (!this.current(revision)) { return; }
      this.sourceText = '本机副本 · 可能不是最新内容，联网后可刷新。';
      this.errorText = this.sessions.length > 0 ? '暂时无法同步，仍可阅读本机已保存的会话。' : '暂时无法同步，且本机还没有保存的会话。';
    } finally {
      if (this.current(revision)) { this.loading = false; this.listSourceText = this.sourceText; }
    }
  }

  private async openSession(session: SessionSummary): Promise<void> {
    if (!this.pageActive || this.deleting || this.renameId.length > 0) { return; }
    this.closeDetails();
    this.lastAttempt = session; this.verifiedRemoteSessionId = '';
    const revision = ++this.requestRevision;
    const accountRevision = this.accountRevision;
    this.errorText = '';
    this.pendingDeleteId = '';
    const cached = localHistory.messages(this.historyScope, session.session_id);
    if (cached !== undefined) {
      this.messages = cached;
      this.selected = session;
      this.sourceText = this.offlineOnly ? '本机副本 · 离线只读，不会执行提案。' : '本机副本 · 正在核对服务端内容。';
    }
    if (this.offlineOnly) {
      this.loading = false;
      if (cached === undefined) { this.errorText = '本机没有此会话的完整内容。'; }
      return;
    }
    this.loading = true;
    try {
      const messages = await new CampusFlowApi(this.baseUrl, this.token).history(session.session_id);
      if (!this.current(revision)) { return; }
      this.closeDetails();
      this.messages = messages.map(copyHistoryMessage);
      this.selected = session;
      this.sourceText = '已读取服务端对话。';
      this.verifiedRemoteSessionId = messages.length > 0 ? session.session_id : '';
      try {
        // The API returns an empty array when a session no longer exists.
        if (messages.length === 0) {
          if (this.historyScope.length > 0) {
            await localHistory.removeSession(this.historyScope, session.session_id);
          }
          if (!this.current(revision)) { return; }
          this.sessions = this.sessions.filter((item: SessionSummary) => item.session_id !== session.session_id);
          this.sourceText = '服务端已无此会话内容，本机副本已移除。';
          this.onSessionDeleted(session.session_id, accountRevision);
        } else {
          const saved = await localHistory.save(this.historyScope, session, this.messages);
          if (!this.current(revision)) { return; }
          this.sourceText = saved ? '服务端内容 · 完整对话已保存到本机，可断网回看。' : '服务端内容 · 已读取对话，但此会话未保存到本机。';
        }
      } catch {
        if (this.current(revision)) { this.errorText = '对话已读取，但本机保存未完成。'; }
      }
    } catch {
      if (!this.current(revision)) { return; }
      this.errorText = cached !== undefined ? '暂时无法同步，显示上次保存的本机副本。' : '此会话尚未保存到本机，请联网后重试。';
    } finally {
      if (this.current(revision)) { this.loading = false; }
    }
  }

  private async deleteSession(session: SessionSummary): Promise<void> {
    if (this.deleting || this.chatBusy || this.remoteDeleteBusy || this.remoteRenameBusy || this.renameId.length > 0) { return; }
    this.closeDetails();
    const revision = ++this.requestRevision;
    const scope = this.historyScope;
    const accountRevision = this.accountRevision;
    const storageEpoch = localHistory.epoch();
    const offline = this.offlineOnly;
    this.deleting = true;
    this.onDeleteBusyChange(true, accountRevision);
    this.loading = false;
    this.errorText = '';
    try {
      if (!offline) {
        try {
          await new CampusFlowApi(this.baseUrl, this.token).deleteSession(session.session_id);
        } catch (error) {
          // This endpoint reports 404 when the authenticated user's session is already gone.
          if (!(error instanceof CampusFlowRequestError) || error.statusCode !== 404) {
            const failure: Error = error instanceof Error ? error : new Error('HISTORY_DELETE_FAILED');
            throw failure;
          }
        }
        // A committed delete must finish even if the user changes tabs. Only an
        // account/storage-generation change may prevent local cleanup.
        if (storageEpoch !== localHistory.epoch()) { return; }
        this.onSessionDeleted(session.session_id, accountRevision);
      }
      try {
        if (scope.length > 0) {
          await localHistory.removeSession(scope, session.session_id, !offline);
        }
      } catch {
        if (!this.current(revision)) { return; }
        this.errorText = this.offlineOnly ? '本机副本移除失败，请重试。' : '服务端已删除，但本机副本移除失败，请重试清理本机记录。';
        return;
      }
      if (!this.current(revision)) { return; }
      this.sessions = this.sessions.filter((item) => item.session_id !== session.session_id);
      if (this.selected?.session_id === session.session_id) {
        this.selected = null;
        this.messages = [];
      }
      this.pendingDeleteId = '';
    } catch {
      if (this.current(revision)) { this.errorText = '删除未完成，请联网核对后重试。'; }
    } finally {
      this.onDeleteBusyChange(false, accountRevision);
      if (this.current(revision)) { this.deleting = false; }
    }
  }

  private canContinue(): boolean {
    return !this.offlineOnly && this.pageActive && !this.loading && !this.deleting &&
      !this.remoteDeleteBusy && this.pendingDeleteId.length === 0 && this.selected !== null &&
      this.messages.length > 0 && this.verifiedRemoteSessionId === this.selected.session_id;
  }

  private continueSession(): void {
    if (!this.canContinue() || this.selected === null) { return; }
    // The assistant fetches authenticated context again before switching; history is never executable.
    this.onContinueSession(this.selected.session_id);
  }

  private goBack(): void {
    if (this.deleting || this.savingRename) { return; }
    if (this.renameId.length > 0) { this.cancelRename(); return; }
    this.closeDetails();
    this.requestRevision++;
    this.loading = false;
    this.errorText = '';
    this.lastAttempt = null; this.verifiedRemoteSessionId = '';
    this.sourceText = this.listSourceText;
    this.restoreList = true;
    if (this.selected !== null) {
      this.getUIContext().animateTo({ duration: AppTheme.motion(180), curve: Curve.EaseOut }, () => {
        this.selected = null;
        this.messages = [];
      });
    } else {
      this.onBack();
    }
  }

  private requestDelete(sessionId: string): void {
    if (this.deleting || this.chatBusy || this.remoteDeleteBusy || this.remoteRenameBusy || this.renameId.length > 0) { return; }
    this.getUIContext().animateTo({ duration: AppTheme.motion(180), curve: Curve.EaseOut }, () => {
      this.pendingDeleteId = sessionId;
    });
  }

  private async retryRead(): Promise<void> {
    if (!this.pageActive || this.loading || this.deleting || this.remoteDeleteBusy || this.renameId.length > 0) { return; }
    if (this.lastAttempt !== null) { await this.openSession(this.lastAttempt); }
    else { await this.reload(); }
  }
  private restoreListPosition(): void {
    if (!this.restoreList || this.selected !== null) { return; }
    this.restoreList = false;
    this.listScroller.scrollTo({ xOffset: 0, yOffset: this.listOffset, animation: false });
  }

  private detailTools(): ToolDisplaySummary[] {
    return this.messages[this.detailMessageIndex]?.tools ?? [];
  }

  private openDetails(index: number): void {
    const message = this.messages[index];
    if (!this.pageActive || this.selected === null || this.deleting || message?.role !== 'assistant' ||
      (message.tools?.length ?? 0) === 0) { return; }
    this.detailMessageIndex = index;
    this.detailSheetOpen = true;
  }

  private closeDetails(): void {
    this.detailSheetOpen = false;
    this.detailMessageIndex = -1;
  }

  private canRename(): boolean {
    return this.pageActive && !this.offlineOnly && this.token.length > 0 &&
      !this.loading && !this.chatBusy && !this.deleting && !this.remoteDeleteBusy && !this.remoteRenameBusy &&
      this.pendingDeleteId.length === 0 && !this.savingRename;
  }

  private startRename(session: SessionSummary): void {
    if (!this.canRename() || this.renameId.length > 0) { return; }
    this.renameId = session.session_id;
    this.renameTitle = session.title;
    this.renameError = '';
  }

  private cancelRename(): void {
    if (this.savingRename) { return; }
    this.renameId = '';
    this.renameTitle = '';
    this.renameError = '';
  }

  private async saveRename(): Promise<void> {
    if (!this.canRename() || this.renameId.length === 0) { return; }
    const session = this.sessions.find((item: SessionSummary) => item.session_id === this.renameId);
    if (session === undefined) { return; }
    const title = this.renameTitle.trim();
    if (title.length === 0 || Array.from(title).length > 80) {
      this.renameError = title.length === 0 ? '请输入会话名称。' : '会话名称最多 80 个字符。';
      return;
    }
    if (session.title === title) { this.cancelRename(); return; }

    const revision = ++this.requestRevision;
    const accountRevision = this.accountRevision;
    const scope = this.historyScope;
    const baseUrl = this.baseUrl;
    const token = this.token;
    const storageEpoch = localHistory.epoch();
    this.savingRename = true;
    this.onRenameBusyChange(true, accountRevision);
    this.renameError = '';
    try {
      const saved = await new CampusFlowApi(baseUrl, token).renameSession(session.session_id, title);
      if (accountRevision !== this.accountRevision || scope !== this.historyScope ||
        baseUrl !== this.baseUrl || token !== this.token) { return; }
      if (!saved || saved.session_id !== session.session_id ||
        typeof saved.title !== 'string' || saved.title.trim().length === 0) {
        if (this.current(revision)) { this.renameError = '未能核对改名结果，输入已保留。'; }
        return;
      }
      // Server-confirmed titles still reach the retained assistant if History was closed.
      this.onSessionRenamed(saved.session_id, saved.title, accountRevision);
      let cacheUpdated = true;
      if (storageEpoch === localHistory.epoch() && scope.length > 0) {
        try { cacheUpdated = await localHistory.renameSession(scope, saved.session_id, saved.title); }
        catch { cacheUpdated = false; }
      }
      if (!this.current(revision) || accountRevision !== this.accountRevision ||
        scope !== this.historyScope || baseUrl !== this.baseUrl || token !== this.token) { return; }
      this.sessions = this.sessions.map((item: SessionSummary) => item.session_id === saved.session_id ? saved : item);
      if (this.selected?.session_id === saved.session_id) { this.selected = saved; }
      this.renameId = '';
      this.renameTitle = '';
      if (!cacheUpdated) { this.errorText = '服务端已保存新名称。本机副本暂未更新，联网打开该会话可重新同步。'; }
    } catch (error) {
      if (this.current(revision) && accountRevision === this.accountRevision &&
        scope === this.historyScope && baseUrl === this.baseUrl && token === this.token) {
        this.renameError = error instanceof CampusFlowRequestError && error.statusCode === 404 ?
          '会话已不存在。可取消后刷新列表。' : '未能保存名称，输入已保留，请重试。';
      }
    } finally {
      this.savingRename = false;
      this.onRenameBusyChange(false, accountRevision);
    }
  }

  private canStar(): boolean {
    return this.pageActive && !this.offlineOnly && this.token.length > 0 && !this.deleting &&
      !this.remoteDeleteBusy && this.renameId.length === 0 && this.starringId.length === 0;
  }

  // Favourites live on the account; the list changes only after the server confirms the new state.
  private async toggleStar(session: SessionSummary): Promise<void> {
    if (!this.canStar()) { return; }
    const starred = session.starred !== true;
    const accountRevision = this.accountRevision;
    const baseUrl = this.baseUrl;
    const token = this.token;
    const same = (): boolean => this.pageActive && accountRevision === this.accountRevision &&
      baseUrl === this.baseUrl && token === this.token;
    this.starringId = session.session_id;
    this.errorText = '';
    try {
      const saved = await new CampusFlowApi(baseUrl, token).starSession(session.session_id, starred);
      if (!same()) { return; }
      if (!saved || saved.session_id !== session.session_id || saved.starred !== starred) {
        this.errorText = '收藏状态未能核对，请刷新列表。';
        return;
      }
      this.getUIContext().animateTo({ duration: AppTheme.motion(220), curve: Curve.FastOutSlowIn }, () => {
        this.sessions = replaceSessionSummary(this.sessions, saved);
      });
      if (this.selected?.session_id === saved.session_id) { this.selected = saved; }
    } catch (error) {
      if (same()) {
        this.errorText = error instanceof CampusFlowRequestError && error.statusCode === 404 ?
          '会话已不存在，请刷新列表。' : '收藏未保存，请检查连接后重试。';
      }
    } finally {
      this.starringId = '';
    }
  }

  private changeQuery(value: string): void {
    this.query = value;
    this.pendingDeleteId = '';
  }

  private sections(): HistorySections {
    return historySections(this.sessions, this.query);
  }

  private shownCount(): number {
    const sections = this.sections();
    return sections.starred.length + sections.others.length;
  }

  build() {
    Column() {
      AppPageHeader({ title: this.selected === null ? '历史会话' : '会话详情',
        backLabel: this.selected === null ? (this.offlineOnly ? '返回登录' : '返回助手') : '返回历史会话',
        actionLabel: this.renameId.length > 0 ? '' : '刷新', busy: this.loading || this.deleting || this.savingRename,
        onBack: () => this.goBack(), onAction: () => { if (this.selected === null) { this.reload(); } else { this.retryRead(); } } })

      if (this.errorText.length > 0) {
        FeedbackPanel({ kind: 'error', title: '历史记录未更新', message: this.errorText,
          actionLabel: this.pendingDeleteId.length > 0 ? '' : '重试读取', busy: this.loading || this.deleting, onAction: () => this.retryRead() })
      }
      if (this.sourceText.length > 0 && (this.offlineOnly || this.sourceText.startsWith('本机'))) {
        Column() {
          InfoDisclosure({ title: this.offlineOnly ? '离线只读' :
            (this.sourceText.startsWith('本机') ? '本机副本 · 待同步' : '记录来源'), message: this.sourceText })
        }.width('100%').padding({ left: 20, right: 20, top: 4, bottom: 4 })
      }
      if (this.loading && (this.sessions.length > 0 || this.selected !== null)) {
        Text('正在同步…').fontSize(this.palette.metaSize).fontColor(this.palette.secondary)
          .width('100%').padding({ left: 20, right: 20, bottom: 6 })
      }
      if (this.chatBusy) {
        Text('请先核对助手中的待处理操作。').fontSize(this.palette.metaSize).fontColor(this.palette.secondary)
          .width('100%').padding({ left: 20, right: 20, bottom: 6 })
      }
      if (this.remoteDeleteBusy) {
        Text('正在完成会话删除…').fontSize(this.palette.metaSize).fontColor(this.palette.secondary).width('100%')
          .padding({ left: 20, right: 20, bottom: 6 })
      }

      if (this.loading && this.sessions.length === 0 && this.selected === null) {
        Column({ space: 12 }) {
          LoadingProgress().width(28).height(28).color(this.palette.accent)
          Text('正在读取会话…').fontSize(this.palette.bodySize).fontColor(this.palette.secondary)
        }.layoutWeight(1).width('100%').justifyContent(FlexAlign.Center)
      } else if (this.selected === null) {
        Scroll(this.listScroller) {
          Column({ space: 16 }) {
            if (this.sessions.length > 0) { this.SearchField() }
            if (historyCountLabel(this.sessions.length, this.shownCount(), this.query).length > 0) {
              Text(historyCountLabel(this.sessions.length, this.shownCount(), this.query))
                .fontSize(this.palette.metaSize).fontColor(this.palette.quiet).width('100%')
            }
            if (this.sessions.length === 0 && this.errorText.length === 0) {
              FeedbackPanel({ kind: 'info', title: this.offlineOnly ? '本机暂无完整会话' : '还没有会话',
                message: this.offlineOnly ? '联网打开会话后，可在此离线回看。' : '和助手聊聊，记录会保存在这里。',
                actionLabel: this.offlineOnly ? '返回登录' : '前往助手', onAction: () => this.onBack() })
            }
            if (this.sessions.length > 0 && this.shownCount() === 0) {
              FeedbackPanel({ kind: 'info', title: `没有找到“${this.query.trim()}”`,
                message: '搜索范围是会话标题和最后一条消息，可以换个关键词或少输几个字。',
                actionLabel: '清除搜索', onAction: () => this.changeQuery('') })
            }
            if (this.sections().starred.length > 0) {
              Column({ space: 10 }) {
                Row({ space: 6 }) {
                  AppIcon({ name: 'star-filled', iconSize: 14, color: this.palette.warning })
                  Text('已收藏').fontSize(this.palette.metaSize).fontWeight(FontWeight.Medium).fontColor(this.palette.quiet)
                }.width('100%').margin({ bottom: 2 })
                ForEach(this.sections().starred, (session: SessionSummary) => {
                  this.SessionCard(session)
                }, (session: SessionSummary) => JSON.stringify([session.session_id, session.title, true]))
              }.width('100%')
            }
            Column({ space: 10 }) {
              ForEach(this.sections().others, (session: SessionSummary, index: number) => {
                if (historyDayHeading(this.sections().others, index).length > 0) {
                  Text(historyDayHeading(this.sections().others, index)).fontSize(this.palette.metaSize)
                    .fontWeight(FontWeight.Medium).fontColor(this.palette.quiet).width('100%')
                    .margin({ top: index === 0 ? 0 : 14, bottom: 2 })
                }
                this.SessionCard(session)
              }, (session: SessionSummary, index: number) => JSON.stringify([session.session_id, session.title, false,
                index === 0, historyDayHeading(this.sections().others, index)]))
            }.width('100%')
          }.width('100%').padding({ left: this.palette.pageInset, right: this.palette.pageInset, top: 8, bottom: 24 })
            .onAreaChange(() => this.restoreListPosition())
        }.layoutWeight(1).width('100%').scrollBar(BarState.Off).align(Alignment.TopStart)
          .onScroll(() => { if (!this.restoreList) { this.listOffset = this.listScroller.currentOffset().yOffset; } })
      } else {
        Scroll() {
          Column({ space: 16 }) {
            Column({ space: 8 }) {
              Text((this.selected as SessionSummary).title).fontSize(this.palette.sectionTitle).fontWeight(FontWeight.Bold)
                .fontColor(this.palette.ink).width('100%').wordBreak(WordBreak.BREAK_WORD)
              Row({ space: 8 }) {
                Text((this.selected as SessionSummary).updated_at.substring(0, 10)).fontSize(this.palette.metaSize)
                  .fontColor(this.palette.secondary).layoutWeight(1)
                if (!this.offlineOnly) {
                  Button('继续此会话').constraintSize({ minHeight: 44 }).fontSize(this.palette.metaSize)
                    .fontColor(this.palette.accent).backgroundColor(this.palette.accentSoft).borderRadius(10)
                    .enabled(this.canContinue()).onClick(() => this.continueSession())
                }
              }.width('100%')
            }.width('100%').alignItems(HorizontalAlign.Start).padding(this.palette.cardInset)
              .backgroundColor(this.palette.surface).borderRadius(this.palette.cardRadius)
            if (this.messages.length === 0 && !this.loading && this.errorText.length === 0) {
              FeedbackPanel({ kind: 'info', title: '没有可读取的文字', message: '此会话可能已从服务端移除。',
                actionLabel: '返回会话列表', onAction: () => this.goBack() })
            }
            ForEach(this.messages, (message: HistoryMessage, index: number) => {
              Row() {
                if (message.role === 'user') {
                  Blank()
                }
                Column({ space: 4 }) {
                  MessageContent({ content: message.content, isUser: message.role === 'user' })
                  if (message.role === 'assistant' && (message.tools?.length ?? 0) > 0) {
                    Button(`工具与来源 ${message.tools?.length ?? 0}`, { type: ButtonType.Normal })
                      .constraintSize({ minHeight: 44 }).fontSize(this.palette.metaSize)
                      .padding({ left: 8, right: 8 }).fontColor(this.palette.accent).backgroundColor(Color.Transparent)
                      .accessibilityText(`查看这条回答的工具与数据来源，${message.tools?.length ?? 0} 项`)
                      .onClick(() => this.openDetails(index))
                  }
                }.alignItems(HorizontalAlign.Start).padding({ left: 16, right: 16, top: 13, bottom: 13 })
                  .width(message.role === 'user' ? '90%' : '100%')
                  .backgroundColor(message.role === 'user' ? this.palette.accent : this.palette.surface)
                  .border({ width: message.role === 'user' ? 0 : 1, color: this.palette.line })
                  .borderRadius(message.role === 'user' ? { topLeft: 20, topRight: 20, bottomLeft: 20, bottomRight: 6 }
                    : { topLeft: 20, topRight: 20, bottomLeft: 6, bottomRight: 20 })
                if (message.role !== 'user') {
                  Blank()
                }
              }.width('100%')
            }, (message: HistoryMessage, index: number) => `${index}-${message.created_at}-${JSON.stringify(message.tools ?? [])}`)
          }.width('100%').padding({ left: 18, right: 18, top: 12, bottom: 24 })
        }.layoutWeight(1).width('100%').scrollBar(BarState.Off).align(Alignment.TopStart)
      }
    }.width('100%').height('100%').alignItems(HorizontalAlign.Start)
      .justifyContent(FlexAlign.Start).backgroundColor(this.palette.bg)
      .bindSheet($$this.detailSheetOpen, this.DetailSheet(), {
        height: '78%', preferType: SheetType.BOTTOM, showClose: false, backgroundColor: this.palette.canvas,
        onDisappear: () => { if (!this.detailSheetOpen) { this.closeDetails(); } }
      })
  }

  @Builder
  private SearchField() {
    Row({ space: 8 }) {
      AppIcon({ name: 'search', iconSize: 18, color: this.palette.muted })
      TextInput({ text: this.query, placeholder: '搜索标题或最后一条消息' })
        .layoutWeight(1).height(44).maxLength(MAX_HISTORY_QUERY).enterKeyType(EnterKeyType.Search)
        .fontSize(this.palette.bodySize).fontColor(this.palette.ink).placeholderColor(this.palette.muted)
        .backgroundColor(Color.Transparent).padding({ left: 0, right: 0 })
        .accessibilityText('搜索历史会话').enabled(this.renameId.length === 0)
        .onChange((value: string) => this.changeQuery(value))
      if (this.query.length > 0) {
        Button('清除').constraintSize({ minHeight: 44 }).fontSize(this.palette.metaSize).fontColor(this.palette.accent)
          .padding({ left: 10, right: 10 }).backgroundColor(Color.Transparent)
          .accessibilityText('清除搜索').onClick(() => this.changeQuery(''))
      }
    }.width('100%').constraintSize({ minHeight: 48 }).padding({ left: 14, right: 4 })
      .backgroundColor(this.palette.surface).borderRadius(24).border({ width: 0.5, color: this.palette.line })
  }

  @Builder
  private SessionCard(session: SessionSummary) {
    Column({ space: 0 }) {
      Row({ space: 10 }) {
        Column({ space: 6 }) {
          Text(session.title).fontSize(this.palette.bodySize).fontWeight(FontWeight.Medium).fontColor(this.palette.ink)
            .maxLines(1).textOverflow({ overflow: TextOverflow.Ellipsis }).width('100%')
          Text(plainMessage(session.last_message)).fontSize(this.palette.metaSize)
            .fontColor(this.palette.secondary).maxLines(2)
            .textOverflow({ overflow: TextOverflow.Ellipsis }).width('100%')
        }.alignItems(HorizontalAlign.Start).layoutWeight(1)
        AppIcon({ name: 'chevron', iconSize: 16, color: this.palette.muted })
      }.width('100%').padding({ top: 16, bottom: 4 }).constraintSize({ minHeight: 76 })
        .accessibilityText(`打开会话：${session.title}`)
        .onClick(() => this.openSession(session))
      Row({ space: 6 }) {
        Text(`${session.message_count} 条消息`)
          .fontSize(this.palette.metaSize).fontColor(this.palette.muted).layoutWeight(1)
        Text(session.model_name === 'deepseek-flash' ? 'Flash' : session.model_name === 'deepseek-v4-pro' ? 'V4 Pro' : session.model_name)
          .fontSize(this.palette.metaSize).fontColor(this.palette.muted)
        if (!this.offlineOnly) {
          Button({ type: ButtonType.Normal }) {
            if (this.starringId === session.session_id) {
              LoadingProgress().width(18).height(18).color(this.palette.warning)
            } else {
              AppIcon({ name: session.starred === true ? 'star-filled' : 'star', iconSize: 19,
                color: session.starred === true ? this.palette.warning : this.palette.muted })
            }
          }.width(44).height(44).padding(0).backgroundColor(Color.Transparent).borderRadius(22)
            .accessibilityText(session.starred === true ? `取消收藏「${session.title}」` : `收藏「${session.title}」`)
            .enabled(this.canStar())
            .onClick(() => this.toggleStar(session))
        }
        if (!this.offlineOnly) {
          Button('改名').constraintSize({ minHeight: 48 }).fontSize(this.palette.metaSize)
            .padding({ left: 8, right: 8 }).fontColor(this.palette.accent).backgroundColor(Color.Transparent)
            .accessibilityText(`为会话「${session.title}」改名`)
            .enabled(this.renameId.length === 0 && this.canRename())
            .onClick(() => this.startRename(session))
        }
        Button(this.offlineOnly ? '移除本机副本' : '删除').constraintSize({ minHeight: 48 }).fontSize(this.palette.metaSize).fontColor(this.palette.danger)
          .padding({ left: 6, right: 6 }).backgroundColor(Color.Transparent).borderRadius(15)
          .enabled(!this.chatBusy && !this.deleting && !this.remoteDeleteBusy && !this.remoteRenameBusy && this.renameId.length === 0)
          .onClick(() => this.requestDelete(session.session_id))
      }.width('100%')
      if (this.renameId === session.session_id) {
        this.RenameEditor()
      }
      if (this.pendingDeleteId === session.session_id) {
        Column({ space: 10 }) {
          Text(this.offlineOnly ? '仅移除此设备上的副本，服务端记录不受影响。' : '删除服务端会话及本机副本？此操作无法恢复。').fontSize(this.palette.metaSize).fontColor(this.palette.secondary)
            .width('100%')
          Row({ space: 10 }) {
            Button('保留').constraintSize({ minHeight: 48 }).fontSize(this.palette.bodySize).fontColor(this.palette.accent)
              .backgroundColor(this.palette.surface).borderRadius(13).layoutWeight(1)
              .enabled(!this.deleting)
              .onClick(() => this.requestDelete(''))
            Button(this.deleting ? '处理中…' : '确认删除').constraintSize({ minHeight: 48 }).fontSize(this.palette.bodySize).fontColor(this.palette.onAccent)
              .backgroundColor(this.palette.danger).borderRadius(13).layoutWeight(1)
              .enabled(!this.chatBusy && !this.deleting && !this.remoteDeleteBusy)
              .onClick(() => this.deleteSession(session))
          }.width('100%')
        }.width('100%').padding(12).margin({ bottom: 12 })
          .backgroundColor(this.palette.field).borderRadius(15)
          .transition(TransitionEffect.OPACITY.animation({ duration: AppTheme.motion(180) }))
      }
    }.width('100%').padding({ left: 16, right: 12 })
      .backgroundColor(this.palette.surface).borderRadius(this.palette.cardRadius)
  }

  @Builder
  private RenameEditor() {
    Column({ space: 10 }) {
      TextInput({ text: this.renameTitle, placeholder: '会话名称' })
        .width('100%').constraintSize({ minHeight: 48 }).accessibilityText('会话名称')
        .fontSize(this.palette.bodySize).fontColor(this.palette.ink)
        .backgroundColor(this.palette.surface).borderRadius(12).enabled(!this.savingRename)
        .onChange((title: string) => { this.renameTitle = title; this.renameError = ''; })
        .onSubmit(() => this.saveRename())
      if (this.renameError.length > 0) {
        Text(this.renameError).width('100%').fontSize(this.palette.metaSize)
          .fontColor(this.palette.danger).wordBreak(WordBreak.BREAK_WORD)
      }
      Row({ space: 10 }) {
        Button('取消改名').layoutWeight(1).constraintSize({ minHeight: 48 }).fontSize(this.palette.bodySize)
          .backgroundColor(this.palette.surface).fontColor(this.palette.secondary).borderRadius(13)
          .enabled(!this.savingRename).onClick(() => this.cancelRename())
        Button(this.savingRename ? '保存中…' : '保存名称').layoutWeight(1).constraintSize({ minHeight: 48 })
          .fontSize(this.palette.bodySize).backgroundColor(this.palette.rootPrimary)
          .fontColor(this.palette.onAccent).borderRadius(13).enabled(this.canRename())
          .onClick(() => this.saveRename())
      }.width('100%')
    }.width('100%').padding(12).margin({ bottom: 12 }).backgroundColor(this.palette.field).borderRadius(15)
  }

  @Builder
  private DetailSheet() {
    Column() {
      Row({ space: 10 }) {
        Text('工具与数据来源').fontSize(this.palette.sectionTitle).fontWeight(FontWeight.Bold).fontColor(this.palette.ink).layoutWeight(1)
        Button('完成', { type: ButtonType.Normal }).constraintSize({ minWidth: 44, minHeight: 44 })
          .fontSize(this.palette.bodySize).fontColor(this.palette.accent).backgroundColor(Color.Transparent).onClick(() => this.closeDetails())
      }.width('100%').padding({ left: this.palette.pageInset, right: 12, bottom: 4 })
      Scroll() {
        Column({ space: 8 }) {
          Text('回复时的工具记录').fontSize(this.palette.metaSize).fontColor(this.palette.secondary).width('100%')
          ReplyToolDetails({ tools: this.detailTools() })
        }.width('100%')
      }.layoutWeight(1).width('100%').align(Alignment.TopStart)
        .padding({ left: this.palette.pageInset, right: this.palette.pageInset, top: 6, bottom: 24 })
    }.width('100%').height('100%').backgroundColor(this.palette.canvas)
  }
}
