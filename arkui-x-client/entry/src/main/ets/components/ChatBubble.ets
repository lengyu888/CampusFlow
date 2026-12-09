import { MarkdownMessage } from './MarkdownMessage';
import { ThemePalette, themePalette } from '../theme/ThemePalette';

@Component
export struct ChatBubble {
  @StorageLink('campusflowThemePalette') private palette: ThemePalette = themePalette('paper-green');
  @Prop role: string = 'assistant';
  @Prop content: string = '';
  @Prop uniformCorners: boolean = false;

  build() {
    Row() {
      if (this.role === 'user') {
        Blank()
        Text(this.content).fontSize(this.palette.bodySize).fontColor(this.palette.onAccent).lineHeight(25).copyOption(CopyOptions.InApp)
          .padding({ left: 16, right: 16, top: 12, bottom: 12 }).constraintSize({ maxWidth: '84%' }).backgroundColor(this.palette.rootPrimary)
          .borderRadius(this.uniformCorners ? { topLeft: 20, topRight: 20, bottomLeft: 20, bottomRight: 20 }
            : { topLeft: 20, topRight: 6, bottomLeft: 20, bottomRight: 20 })
          .shadow({ radius: 12, color: this.palette.shadowRaised, offsetX: 0, offsetY: 3 })
      } else {
        Column() {
          MarkdownMessage({ content: this.content })
        }.width('88%').padding({ left: 16, right: 16, top: 14, bottom: 14 }).backgroundColor(this.palette.surface)
          .border({ width: 0.5, color: this.palette.line })
          .borderRadius(this.uniformCorners ? { topLeft: 20, topRight: 20, bottomLeft: 20, bottomRight: 20 }
            : { topLeft: 6, topRight: 20, bottomLeft: 20, bottomRight: 20 })
          .shadow({ radius: 10, color: this.palette.shadowSoft, offsetX: 0, offsetY: 2 })
        Blank()
      }
    }.width('100%').alignItems(VerticalAlign.Top)
  }
}
