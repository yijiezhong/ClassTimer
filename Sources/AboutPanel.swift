import AppKit
import SwiftUI

/// 嵌在主浮窗里的「关于」面板（点快捷键或菜单展开，与设置面板同一套机制）。
struct AboutPanel: View {

    @ObservedObject var model: TimerModel

    private var palette: Palette { Palette(isLight: model.isLightMode) }

    private var versionText: String {
        let info = Bundle.main.infoDictionary
        let version = info?["CFBundleShortVersionString"] as? String ?? "0.0.0"
        let build = info?["CFBundleVersion"] as? String ?? "0"
        return "版本 \(version) (\(build))"
    }

    var body: some View {
        VStack(spacing: 0) {
            BlinkingAppIcon(size: 88)
                .padding(.top, 4)

            Text("Class Timer")
                .font(.system(size: 24, weight: .bold))
                .foregroundStyle(palette.primaryText)
                .padding(.top, 10)

            Text(versionText)
                .font(.system(size: 12))
                .foregroundStyle(palette.primaryText)
                .monospacedDigit()
                .padding(.top, 6)

            Text("累了就休息一下吧")
                .font(.system(size: 13))
                .foregroundStyle(palette.primaryText.opacity(0.9))
                .padding(.top, 10)

            Text("© 钟义杰")
                .font(.system(size: 11))
                .foregroundStyle(palette.primaryText)
                .padding(.top, 12)
                .padding(.bottom, 8)
        }
        .frame(maxWidth: .infinity)
    }
}


/// 关于面板里的图标：底图 + 右侧竖线。竖线每 0.5 秒亮灭一次，
/// 像命令行（终端）里等待输入时的光标。
/// 底图由 `scripts/make_icon.py` 生成（AppIconNoBar.png，不含竖线），
/// `build.sh` 把它拷进 app 包；缺失时退回静态应用图标。
private struct BlinkingAppIcon: View {

    var size: CGFloat = 88

    private static let baseImage: NSImage? = {
        guard let url = Bundle.main.url(forResource: "AppIconNoBar", withExtension: "png"),
              let image = NSImage(contentsOf: url) else { return nil }
        return image
    }()

    // 与 make_icon.py 的 1024 画布坐标一致：
    // 竖线宽度 = 字母 C 的笔画粗细（76px），位于字母右侧，字母 + 竖线整体居中
    private static let canvas: CGFloat = 1024
    private static let lineX: CGFloat = 626.5
    private static let lineTop: CGFloat = 257
    private static let lineWidth: CGFloat = 76
    private static let lineBottom: CGFloat = 767

    private static let blinkStart = Date(timeIntervalSinceReferenceDate: 0)

    var body: some View {
        if let base = Self.baseImage {
            let scale = size / Self.canvas
            TimelineView(.periodic(from: Self.blinkStart, by: 0.5)) { context in
                // 硬切换（不是淡入淡出）：命令行光标就是亮/灭两态
                let on = Int(context.date.timeIntervalSinceReferenceDate * 2) % 2 == 0
                ZStack(alignment: .topLeading) {
                    Image(nsImage: base)
                        .resizable()
                        .interpolation(.high)
                        .frame(width: size, height: size)
                    if on {
                        RoundedRectangle(cornerRadius: Self.lineWidth * scale / 2, style: .continuous)
                            .fill(Color.white.opacity(0.50))
                            .frame(
                                width: Self.lineWidth * scale,
                                height: (Self.lineBottom - Self.lineTop) * scale
                            )
                            .offset(x: Self.lineX * scale, y: Self.lineTop * scale)
                    }
                }
                .frame(width: size, height: size)
            }
            .frame(width: size, height: size)
        } else {
            // 没有底图资源（只跑二进制）时退回静态图标
            Image(nsImage: NSApp.applicationIconImage)
                .resizable()
                .interpolation(.high)
                .frame(width: size, height: size)
        }
    }
}
