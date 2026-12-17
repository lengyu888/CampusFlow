import { KnowledgeSearch, KnowledgeHit, KnowledgeCatalog, KnowledgeCatalogGroup } from '../model/ApiModels';
import { CampusFlowApi } from '../services/CampusFlowApi';
import { validKnowledgeSearch, validKnowledgeHit, validKnowledgeCatalog, knowledgeEvidence } from '../utils/KnowledgePresentation';
import { AppTheme } from '../theme/AppTheme';
import { ThemePalette, themePalette } from '../theme/ThemePalette';
import { FeedbackPanel } from './FeedbackPanel';
import { EvidencePanel } from './EvidencePanel';
import { InfoDisclosure } from './InfoDisclosure';
import { AppActionRow } from './AppActionRow';
import { CampusFlowRequestError } from '../utils/AgentFeedback';

type KnowledgeMode = 'catalog' | 'query';

@Component
export struct CampusKnowledgePanel {
  @StorageLink('campusflowThemePalette') private palette: ThemePalette = themePalette('paper-green');
  @Watch('scopeChanged') @Prop baseUrl: string;
  @Watch('scopeChanged') @Prop token: string;
  @Watch('scopeChanged') @Prop campusScope: string;
  @Watch('activityChanged') @Prop active: boolean = true;
  @State private mode: KnowledgeMode = 'catalog';
  @State private catalog: KnowledgeCatalog | null = null;
  @State private catalogLoading: boolean = false;
  @State private catalogMessage: string = '';
  @State private catalogPresentationRevision: number = 0;
  @State private openCategory: string = '';
  @State private query: string = '';
  @State private pendingExample: string = '';
  @State private result: KnowledgeSearch | null = null;
  @State private source: KnowledgeHit | null = null;
  @State private loading: boolean = false;
  @State private sourceLoading: string = '';
  @State private message: string = '';
  @State private sourceMessage: string = '';
  @State private examplesExpanded: boolean = false;
  private alive: boolean = false;
  private revision: number = 0;
  private sourceRevision: number = 0;
  private catalogRevision: number = 0;

  aboutToAppear(): void { this.alive = true; this.activityChanged(); }
  aboutToDisappear(): void { this.alive = false; this.invalidate(); }
  private invalidate(): void {
    this.revision++;
    this.sourceRevision++;
    this.catalogRevision++;
    this.loading = false;
    this.sourceLoading = '';
    this.catalogLoading = false;
  }
  private activityChanged(): void {
    if (!this.active) { this.invalidate(); return; }
    if (this.mode === 'catalog') { this.loadCatalog(); }
  }
  private scopeChanged(): void {
    this.invalidate();
    this.mode = 'catalog';
    this.catalog = null;
    this.catalogMessage = '';
    this.openCategory = '';
    this.query = '';
    this.pendingExample = '';
    this.result = null;
    this.source = null;
    this.message = '';
    this.sourceMessage = '';
    this.examplesExpanded = false;
    this.activityChanged();
  }
  private current(revision: number, base: string, token: string, scope: string): boolean {
    return this.alive && this.active && revision === this.revision && base === this.baseUrl && token === this.token && scope === this.campusScope;
  }

  private currentCatalog(revision: number, base: string, token: string, scope: string): boolean {
    return this.alive && this.active && revision === this.catalogRevision && base === this.baseUrl && token === this.token &&
      scope === this.campusScope;
  }

  private async loadCatalog(): Promise<void> {
    if (!this.alive || !this.active || this.catalogLoading) { return; }
    const revision = ++this.catalogRevision;
    const base = this.baseUrl;
    const token = this.token;
    const scope = this.campusScope;
    this.catalogLoading = true;
    this.catalogMessage = '';
    try {
      const catalog = await new CampusFlowApi(base, token).knowledgeCatalog();
      if (!this.currentCatalog(revision, base, token, scope)) { return; }
      if (!validKnowledgeCatalog(catalog)) { throw new Error('INVALID_KNOWLEDGE_CATALOG'); }
      if (this.catalog === null) {
        this.openCategory = catalog.groups[0]?.category_id ?? '';
      } else if (!catalog.groups.some((group: KnowledgeCatalogGroup) => group.category_id === this.openCategory)) {
        this.openCategory = '';
      }
      this.catalog = catalog;
      this.catalogPresentationRevision++;
      if (this.mode === 'catalog') { this.closeSource(); }
    } catch (error) {
      if (this.currentCatalog(revision, base, token, scope)) {
        if (this.catalog !== null) {
          this.catalogMessage = '仍显示上次读取的目录，请重试刷新。';
        } else if (error instanceof CampusFlowRequestError && error.statusCode === 404) {
          this.catalogMessage = '当前服务版本尚未提供目录，可继续按问题查询。';
        } else {
          this.catalogMessage = '请检查连接后重试，也可以切换到「按问题查询」。';
        }
      }
    } finally {
      if (this.currentCatalog(revision, base, token, scope)) { this.catalogLoading = false; }
    }
  }

  private switchMode(mode: KnowledgeMode): void {
    if (mode === this.mode) { return; }
    this.mode = mode;
    this.closeSource();
    if (mode === 'catalog') {
      this.revision++;
      this.loading = false;
      if (this.catalog === null) { this.loadCatalog(); }
    }
  }

  private toggleCategory(categoryId: string): void {
    this.openCategory = this.openCategory === categoryId ? '' : categoryId;
    this.closeSource();
  }

  private chooseCatalogSource(hit: KnowledgeHit): void {
    const alreadyOpen = this.source?.source_id === hit.source_id;
    this.closeSource();
    if (!alreadyOpen) { this.source = hit; }
  }

  private catalogSize(): number {
    let count = 0;
    for (const group of this.catalog?.groups ?? []) { count += group.sources.length; }
    return count;
  }
  private chooseExample(value: string): void {
    if (!this.alive || !this.active || this.loading) { return; }
    if (this.query.trim().length > 0 && this.query !== value) { this.pendingExample = value; return; }
    this.query = value; this.pendingExample = '';
  }
  private applyExample(): void {
    if (!this.alive || !this.active || this.loading || this.pendingExample.length === 0) { return; }
    this.query = this.pendingExample; this.pendingExample = '';
  }
  private async search(): Promise<void> {
    if (!this.alive || !this.active || this.loading) { return; }
    const query = this.query.trim();
    if (Array.from(query).length === 0 || Array.from(query).length > 200) { this.message = '请输入 1–200 字的具体问题，原输入仍保留。'; return; }
    const revision = ++this.revision; const base = this.baseUrl; const token = this.token; const scope = this.campusScope;
    this.sourceRevision++; this.source = null; this.sourceLoading = ''; this.sourceMessage = '';
    this.loading = true; this.message = ''; this.result = null;
    try {
      const result = await new CampusFlowApi(base, token).searchKnowledge(query);
      if (!this.current(revision, base, token, scope)) { return; }
      if (!validKnowledgeSearch(result, query)) { throw new Error('INVALID_KNOWLEDGE'); }
      this.result = result;
    } catch {
      if (this.current(revision, base, token, scope)) { this.message = '资料查询未完成，请检查连接后重试。此状态不能当作没有相关资料。'; }
    } finally { if (this.current(revision, base, token, scope)) { this.loading = false; } }
  }
  private async openSource(id: string): Promise<void> {
    if (!this.alive || !this.active || this.loading || this.result === null || !this.result.hits.some((hit: KnowledgeHit) => hit.source_id === id)) { return; }
    const revision = this.revision; const detail = ++this.sourceRevision;
    const base = this.baseUrl; const token = this.token; const scope = this.campusScope;
    this.sourceLoading = id; this.sourceMessage = ''; this.source = null;
    try {
      const hit = await new CampusFlowApi(base, token).knowledgeSource(id);
      if (!this.current(revision, base, token, scope) || detail !== this.sourceRevision) { return; }
      if (!validKnowledgeHit(hit) || hit.source_id !== id) { throw new Error('INVALID_SOURCE'); }
      this.source = hit;
    } catch {
      if (this.current(revision, base, token, scope) && detail === this.sourceRevision) {
        this.sourceMessage = '已收录的出处暂未读取，请重新查询或查看原文；不据此补写答案。';
      }
    } finally { if (this.current(revision, base, token, scope) && detail === this.sourceRevision) { this.sourceLoading = ''; } }
  }
  private closeSource(): void { this.sourceRevision++; this.source = null; this.sourceLoading = ''; this.sourceMessage = ''; }
  @Builder
  private SourceDetail(hit: KnowledgeHit) {
    Column({ space: 8 }) {
      Text(hit.summary).fontSize(this.palette.bodySize).fontColor(this.palette.ink).width('100%').wordBreak(WordBreak.BREAK_WORD)
      Text('原文摘录').fontSize(this.palette.metaSize).fontWeight(FontWeight.Medium).fontColor(this.palette.secondary).width('100%')
      Text(hit.excerpt).fontSize(this.palette.bodySize).fontColor(this.palette.ink).width('100%').copyOption(CopyOptions.LocalDevice)
      Text(`整理核对日期 ${hit.reviewed_at}`).fontSize(this.palette.metaSize).fontColor(this.palette.secondary).width('100%')
      InfoDisclosure({ title: '资料适用范围', message: `${hit.school} · ${hit.campus}\n原文发布日期：资料未提供。内容不代表实时状态。` })
      EvidencePanel({ evidence: knowledgeEvidence(hit), active: this.active })
      Button('收起出处').constraintSize({ minHeight: 44 }).fontSize(this.palette.metaSize)
        .fontColor(this.palette.accent).backgroundColor(Color.Transparent).onClick(() => this.closeSource())
    }.width('100%').alignItems(HorizontalAlign.Start).padding(12).backgroundColor(this.palette.field).borderRadius(12)
  }

  @Builder
  private ModeButton(label: string, mode: KnowledgeMode) {
    Button(label).layoutWeight(1).constraintSize({ minHeight: 44 }).fontSize(this.palette.metaSize)
      .borderRadius(this.palette.controlRadius)
      .fontColor(this.mode === mode ? this.palette.accent : this.palette.secondary)
      .backgroundColor(this.mode === mode ? this.palette.surface : Color.Transparent)
      .accessibilityText(`${label}，${this.mode === mode ? '已选' : '未选'}`)
      .onClick(() => this.switchMode(mode))
  }

  @Builder
  private CatalogPanel() {
    Column({ space: 8 }) {
      if (this.catalogLoading && this.catalog === null) {
        FeedbackPanel({ kind: 'loading', title: '正在读取资料目录' })
      }
      if (this.catalogMessage.length > 0) {
        FeedbackPanel({ kind: 'warning', title: '资料目录暂不可用', message: this.catalogMessage,
          actionLabel: '重试', busy: this.catalogLoading, onAction: () => this.loadCatalog() })
      }
      if (this.catalog !== null) {
        if (this.catalog.status === 'unsupported') {
          FeedbackPanel({ kind: 'empty', title: '当前校区尚未收录', message: '目录按个人资料中的学校和校区展示。' })
        } else if (this.catalog.groups.length === 0) {
          FeedbackPanel({ kind: 'empty', title: '暂无已收录资料' })
        } else {
          Row() {
            Text(`${this.catalogSize()} 份资料 · ${this.catalog.groups.length} 个分类`)
              .fontSize(this.palette.metaSize).fontColor(this.palette.secondary).layoutWeight(1)
            Button(this.catalogLoading ? '刷新中…' : '刷新').constraintSize({ minHeight: 44 })
              .fontSize(this.palette.metaSize).fontColor(this.palette.accent).backgroundColor(Color.Transparent)
              .enabled(!this.catalogLoading).onClick(() => this.loadCatalog())
          }.width('100%')
          Column() {
            ForEach(this.catalog.groups, (group: KnowledgeCatalogGroup) => {
              AppActionRow({ title: group.title, detail: `${group.sources.length} 份 · ${this.openCategory === group.category_id ? '收起' : '展开'}`,
                chevron: false, divider: true, onAction: () => this.toggleCategory(group.category_id) })
              if (this.openCategory === group.category_id) {
                ForEach(group.sources, (hit: KnowledgeHit) => {
                  AppActionRow({ title: hit.title, detail: this.source?.source_id === hit.source_id ? '已展开' : '',
                    divider: true, onAction: () => this.chooseCatalogSource(hit) })
                  if (this.source?.source_id === hit.source_id) { this.SourceDetail(hit) }
                }, (hit: KnowledgeHit) => JSON.stringify(hit))
              }
            }, (group: KnowledgeCatalogGroup) => `${group.category_id}-${this.catalogPresentationRevision}`)
          }.width('100%').backgroundColor(this.palette.field).borderRadius(this.palette.controlRadius)
        }
      }
    }.width('100%').alignItems(HorizontalAlign.Start)
  }

  @Builder
  private QueryPanel() {
    Column({ space: 12 }) {
      TextInput({ text: this.query, placeholder: '输入想了解的办事或使用问题' }).constraintSize({ minHeight: 48 }).fontSize(this.palette.bodySize)
        .fontColor(this.palette.ink).backgroundColor(this.palette.field).borderRadius(this.palette.controlRadius)
        .onChange((text: string) => this.query = text).accessibilityText('输入校园资料问题，最多200字')
      Button(this.loading ? '查询中…' : '查询官方资料').width('100%').constraintSize({ minHeight: 48 })
        .fontSize(this.palette.bodySize).fontColor(this.palette.onAccent).backgroundColor(this.palette.accent)
        .borderRadius(this.palette.controlRadius).enabled(!this.loading && this.active).onClick(() => this.search())
      Button(this.examplesExpanded ? '收起示例' : '查看示例').constraintSize({ minHeight: 44 })
        .fontSize(this.palette.metaSize).fontColor(this.palette.accent).backgroundColor(Color.Transparent)
        .accessibilityText(`示例问题，${this.examplesExpanded ? '已展开' : '已收起'}`)
        .onClick(() => animateTo({ duration: AppTheme.motion(160) }, () => this.examplesExpanded = !this.examplesExpanded))
      if (this.examplesExpanded) {
        ForEach(['校外怎么访问图书馆数据库', '校园网络资源使用说明', '如何申请信息公开', '杭电文库如何征集'], (example: string) => {
          Button(example).width('100%').constraintSize({ minHeight: 44 }).fontSize(this.palette.metaSize).fontColor(this.palette.accent)
            .backgroundColor(this.palette.accentSoft).borderRadius(10)
            .enabled(!this.loading && this.active).onClick(() => this.chooseExample(example))
        }, (example: string) => example)
      }
      if (this.pendingExample.length > 0) {
        Text('输入框已有问题，是否改用所选示例？').fontSize(this.palette.metaSize).fontColor(this.palette.secondary).width('100%')
        Button('保留原问题').constraintSize({ minHeight: 44 }).fontSize(this.palette.bodySize)
          .fontColor(this.palette.accent).backgroundColor(Color.Transparent).onClick(() => this.pendingExample = '')
        Button('使用所选示例').constraintSize({ minHeight: 48 }).fontSize(this.palette.bodySize)
          .fontColor(this.palette.onAccent).backgroundColor(this.palette.accent).borderRadius(this.palette.controlRadius)
          .onClick(() => this.applyExample())
      }
      if (this.message.length > 0) { FeedbackPanel({ kind: 'warning', title: '本次资料查询', message: this.message }) }
      if (this.result !== null) {
        if (this.result.status !== 'found') {
          FeedbackPanel({ kind: 'empty', title: this.result.status === 'unsupported' ? '当前校区尚未收录' : '没有可靠命中', message: this.result.message })
        } else {
          Text(`找到 ${this.result.hits.length} 份参考资料`).fontSize(this.palette.bodySize).fontColor(this.palette.secondary).width('100%')
          ForEach(this.result.hits, (hit: KnowledgeHit) => {
            Column({ space: 8 }) {
              Text(hit.title).fontSize(this.palette.bodySize).fontWeight(FontWeight.Medium).fontColor(this.palette.ink).width('100%').wordBreak(WordBreak.BREAK_WORD)
              Text(hit.section).fontSize(this.palette.metaSize).fontColor(this.palette.secondary).width('100%')
              if (this.source !== null && this.source.source_id === hit.source_id) {
                this.SourceDetail(this.source)
              } else {
                Text(hit.summary).fontSize(this.palette.bodySize).fontColor(this.palette.ink).width('100%').wordBreak(WordBreak.BREAK_WORD)
                Button(this.sourceLoading === hit.source_id ? '读取中…' : '查看摘录与出处').constraintSize({ minHeight: 48 })
                  .fontColor(this.palette.accent).backgroundColor(this.palette.accentSoft).enabled(this.sourceLoading !== hit.source_id)
                  .onClick(() => this.openSource(hit.source_id))
              }
            }.width('100%').alignItems(HorizontalAlign.Start).padding(12).backgroundColor(this.palette.field).borderRadius(12)
          }, (hit: KnowledgeHit) => JSON.stringify(hit))
          EvidencePanel({ evidence: this.result.evidence, active: this.active })
        }
      }
      if (this.sourceMessage.length > 0) { FeedbackPanel({ kind: 'warning', title: '出处暂未读取', message: this.sourceMessage }) }
    }.width('100%').alignItems(HorizontalAlign.Start)
  }

  build() {
    Column({ space: 10 }) {
      Row({ space: 4 }) {
        this.ModeButton('浏览资料', 'catalog')
        this.ModeButton('按问题查询', 'query')
      }.width('100%').padding(3).backgroundColor(this.palette.field).borderRadius(this.palette.controlRadius)
      if (this.mode === 'catalog') { this.CatalogPanel() } else { this.QueryPanel() }
      InfoDisclosure({ title: '收录与维护',
        message: '项目维护者核对学校公开资料后更新目录，每条资料标注整理核对日期。查询无需模型密钥。实时开放、座位、考试与个人数据请使用对应服务。' })
    }.width('100%').alignItems(HorizontalAlign.Start).padding(this.palette.cardInset).backgroundColor(this.palette.surface).borderRadius(this.palette.cardRadius)
  }
}
