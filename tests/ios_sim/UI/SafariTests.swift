import XCTest

final class SafariTests: XCTestCase {
    let safari = XCUIApplication(bundleIdentifier: "com.apple.mobilesafari")
    let page = "https://health.drkimworld.com/p/bp-high-vitc-500mg-8wk-story/"
    let base = "Mozilla/5.0 (iPhone; CPU iPhone OS 18_5 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Mobile/15E148 "
    var name_ = ""

    func note(_ s: String) {
        if let h = FileHandle(forWritingAtPath: "/tmp/iosim/result.txt") {
            h.seekToEndOfFile(); h.write("시험|\(name_)|\(s)\n".data(using: .utf8)!); h.closeFile()
        }
    }
    func check(_ ok: Bool, _ s: String) { note((ok ? "✔ " : "✗ ") + s); if !ok { XCTFail(s) } }
    func shot(_ n: String) {
        try? XCUIScreen.main.screenshot().pngRepresentation.write(to: URL(fileURLWithPath: "/tmp/iosim/\(name_)-\(n).png"))
    }
    func any(_ app: XCUIApplication, _ text: String) -> XCUIElement {
        return app.webViews.descendants(matching: .any).matching(NSPredicate(format: "label CONTAINS %@", text)).firstMatch
    }

    // 페이지를 열고 첫 쿠팡 버튼을 손가락으로 누른다
    func start(_ n: String, _ mode: String, _ ua: String) -> XCUIApplication {
        name_ = n
        continueAfterFailure = true
        safari.launch()   // 처음 켤 때 오래 걸려 미리 켜 둔다
        _ = safari.wait(for: .runningForeground, timeout: 60)
        sleep(3)
        let app = XCUIApplication()
        app.launchEnvironment = ["CASE": n, "MODE": mode, "UA": base + ua, "PAGE": page]
        app.launch()
        let b = app.webViews.links.matching(NSPredicate(format: "label CONTAINS %@", "쿠팡 가격")).firstMatch
        let found = b.waitForExistence(timeout: 240)
        check(found, "페이지에서 쿠팡 버튼 찾음")
        if !found { shot("0-nobutton"); note(String(app.debugDescription.suffix(1500)).replacingOccurrences(of: "\n", with: " ")); return app }
        for _ in 0..<5 where !b.isHittable { app.swipeUp() }
        sleep(1)
        shot("1-page")
        b.tap()
        return app
    }
    // 사파리가 앞으로 나왔는지, 주소가 넘어갔는지
    func inSafari(_ sec: Double) -> Bool {
        let sb = XCUIApplication(bundleIdentifier: "com.apple.springboard")
        let end = Date().addingTimeInterval(sec)
        while Date() < end {
            if safari.state == .runningForeground { return true }
            let ask = sb.alerts.buttons.matching(NSPredicate(format: "label IN %@", ["Open", "열기"])).firstMatch
            if ask.exists { note("iOS 가 열지 물어봄"); ask.tap() }
            usleep(300_000)
        }
        return safari.state == .runningForeground
    }
    func confirmSafari(_ sec: Double) {
        let ok = inSafari(sec)
        check(ok, "사파리가 앞으로 나옴")
        note("앞에 있는 것: 사파리=\(safari.state.rawValue)")
        var seen = false
        let until = Date().addingTimeInterval(60)   // 처음엔 검은 화면이 오래 간다
        while ok && !seen && Date() < until { seen = safari.debugDescription.contains("drkimworld"); if !seen { sleep(2) } }
        sleep(2)
        shot("3-safari")
        if ok { check(seen, "사파리 주소창에 넘긴 주소가 보임") }
    }
    func sheetTap(_ app: XCUIApplication) {
        let s = any(app, "사파리로 열기")
        let ok = s.waitForExistence(timeout: 8)
        check(ok, "안내창이 뜸")
        shot("2-sheet")
        if ok { s.tap() }
    }

    // 1) Threads, 새 창 방식이 통하는 경우
    func test1ThreadsOpen() {
        let app = start("threads-open", "open", "Barcelona 390.0.0.38.109")
        confirmSafari(40)
        app.activate()
        sleep(2)
        shot("4-back")
        note(any(app, "사파리로 열기").exists ? "돌아오니 안내창이 떠 있음" : "돌아와도 안내창 없음")
    }
    // 2) Threads, 새 창 방식이 막히고 barcelona://extbrowser 만 통하는 경우
    func test2ThreadsExt() {
        let app = start("threads-ext", "ext", "Barcelona 390.0.0.38.109")
        sheetTap(app)
        confirmSafari(40)
    }
    // 3) 둘 다 막힌 경우: 안내창 글이 바뀌고 링크 복사가 남는다
    func test3ThreadsNone() {
        let app = start("threads-none", "none", "Barcelona 390.0.0.38.109")
        sheetTap(app)
        check(any(app, "주소창에 붙여").waitForExistence(timeout: 6), "다음 방법 안내로 글이 바뀜")
        shot("3-message")
        let c = any(app, "제품 링크 복사")
        check(c.exists, "링크 복사 버튼 있음")
        if c.exists { c.tap(); sleep(1); shot("4-copy"); note("복사 누른 뒤 글: " + (any(app, "복사").label)) }
    }
    // 4) 인스타: instagram://extbrowser
    func test4Instagram() {
        _ = start("instagram", "ext", "Instagram 401.0.0.21.76 (iPhone16,2; iOS 18_5; ko_KR; ko; scale=3.00; 1290x2796; 1)")
        confirmSafari(40)
    }
}
