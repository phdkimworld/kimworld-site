// 앱 안 브라우저 흉내(2026-12-26 운영자 "사파리 니가 테스트 해봐 아이폰 환경 에뮬레이트 해서").
// 진짜 Threads·인스타 앱이 아니다. 실기기 표(github shalanah/inapp-debugger)에 적힌 규칙을 WKWebView 로 따라 한 것:
//  location 으로 부른 모르는 주소는 버림 · MODE=open 이면 window.open 으로 부른 x-safari-https 를 넘김 · MODE=ext 면 <앱>://extbrowser 만 넘김 · MODE=none 이면 모두 버림
// 쿠팡으로는 절대 나가지 않는다(가짜 클릭 금지): 밖으로 여는 주소를 우리 사이트로 바꾸고, 통계 주소(api)는 막는다.
import UIKit
import WebKit

let env = ProcessInfo.processInfo.environment

func log(_ s: String) {
    let p = "/tmp/iosim/result.txt"
    let line = "앱|\(env["CASE"] ?? "?")|\(s)\n"
    if let h = FileHandle(forWritingAtPath: p) {
        h.seekToEndOfFile(); h.write(line.data(using: .utf8)!); h.closeFile()
    }
}

@main
class AppDelegate: UIResponder, UIApplicationDelegate {
    var window: UIWindow?
    func application(_ application: UIApplication, didFinishLaunchingWithOptions launchOptions: [UIApplication.LaunchOptionsKey: Any]?) -> Bool {
        let w = UIWindow(frame: UIScreen.main.bounds)
        w.rootViewController = Web()
        w.makeKeyAndVisible()
        window = w
        return true
    }
}

class Web: UIViewController, WKNavigationDelegate, WKUIDelegate {
    var web: WKWebView!
    let mode = env["MODE"] ?? "none"

    override func viewDidLoad() {
        super.viewDidLoad()
        view.backgroundColor = .white
        web = WKWebView(frame: view.bounds, configuration: WKWebViewConfiguration())
        web.autoresizingMask = [.flexibleWidth, .flexibleHeight]
        web.customUserAgent = env["UA"]
        web.navigationDelegate = self
        web.uiDelegate = self
        view.addSubview(web)
        let rule = "[{\"trigger\":{\"url-filter\":\"api\\\\.drkimworld\\\\.com\"},\"action\":{\"type\":\"block\"}}]"
        WKContentRuleListStore.default().compileContentRuleList(forIdentifier: "noapi", encodedContentRuleList: rule) { list, err in
            guard let list = list else { log("통계 막기 실패라 열지 않음 \(String(describing: err))"); return }
            self.web.configuration.userContentController.add(list)
            self.web.load(URLRequest(url: URL(string: env["PAGE"]!)!))
        }
    }

    func out(_ how: String, _ scheme: String) {
        let u = URL(string: scheme + "://health.drkimworld.com/robots.txt?simtest=1")!
        UIApplication.shared.open(u, options: [:]) { ok in log("\(how) → iOS 가 \(ok ? "받음" : "거절함")") }
    }

    func webView(_ webView: WKWebView, decidePolicyFor action: WKNavigationAction, decisionHandler: @escaping (WKNavigationActionPolicy) -> Void) {
        guard let u = action.request.url else { decisionHandler(.cancel); return }
        let s = (u.scheme ?? "").lowercased()
        if action.targetFrame == nil { decisionHandler(.allow); return }
        if s == "http" || s == "https" {
            if (u.host ?? "").hasSuffix("coupang.com") && action.targetFrame?.isMainFrame == true {
                log("앱 안에서 쿠팡 열기 시도(시험이라 막음)")
                decisionHandler(.cancel); return
            }
            decisionHandler(.allow); return
        }
        if s == "about" || s == "data" || s == "blob" { decisionHandler(.allow); return }
        decisionHandler(.cancel)
        if u.host == "extbrowser" && mode == "ext" {
            let q = URLComponents(url: u, resolvingAgainstBaseURL: false)?.queryItems?.first(where: { $0.name == "url" })?.value ?? ""
            let good = q.hasPrefix("https://link.coupang.com/")
            log("\(s)://extbrowser 받음, 쿠팡 주소 온전함=\(good)")
            if good { out("\(s)://extbrowser", "https") }
        } else {
            log("버림 \(s)://\(u.host ?? "")")
        }
    }

    func webView(_ webView: WKWebView, createWebViewWith configuration: WKWebViewConfiguration, for action: WKNavigationAction, windowFeatures: WKWindowFeatures) -> WKWebView? {
        let u = action.request.url?.absoluteString ?? ""
        if u.hasPrefix("x-safari-https://link.coupang.com/") {
            if mode == "open" { log("새 창 x-safari-https 받음"); out("x-safari-https", "x-safari-https") } else { log("버림 새 창 x-safari-https") }
        } else {
            log("새 창 다른 주소 \(u.prefix(40))")
        }
        return nil
    }
}
