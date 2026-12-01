"""말투 검사 — 12-01 운영자 "인스타 카드 존대로 정중하고 친절하게… 블로거도 마찬가지. 반말 꺼드럭은 모든 채널에서 금지".
문장 끝이 '~다.'(습니다·입니다 등 제외), '~야', '~해', '~지?', '~거든', '~잖아', '~걸러', '~했지' 같은 반말·평서 단정이면 잡는다.
명사로 끝나는 짧은 제목('뒷면 세 칸', '1,000mg')은 통과. 사용: from tone_ko import bad_tone(사이트 게시 직전 검사, 원본 운영 저장소 tools/hw_tone.py); bad_tone(text) → 걸린 문장 목록."""
import re, sys
OK_END = r"(습니다|입니다|합니다|됩니다|봅니다|겠습니다|았습니다|었습니다|였습니다|십시오|세요|까요|나요|가요|ㅂ니다|니다|요)"
BAD = [r"(?<!니)(?<!요)다[.!]?$", r"(?<![가-힣]요)[야냐]\s*[.!?]?$", r"해[.!]?$", r"지\?$", r"거든[.!]?$", r"잖아[.!?]?$", r"[가-힣]+자[.!]$", r"마[.!]$", r"걸러", r"했지", r"봐[.!]?$"]


def sentences(text):
    text = re.sub(r"<[^>]+>", "\n", text)
    text = re.sub(r"https?://\S+|#\S+|\[\[|\]\]|\{\{|\}\}", "", text)
    for line in text.splitlines():
        for s in re.split(r"(?<=[.!?])\s+", line.strip()):
            if s[:1] in "\"“'‘「":  # 따옴표로 시작하는 인용(흔한 말 소개)은 말투 검사에서 뺀다
                continue
            s = s.strip(" \"'“”‘’)(")
            if s:
                yield s


def bad_tone(text):
    out = []
    for s in sentences(text):
        if re.search(OK_END + r"[.!?…]*$", s):
            continue
        if any(re.search(p, s) for p in BAD):
            out.append(s[-60:])
    return out


if __name__ == "__main__":
    for f in sys.argv[1:]:
        b = bad_tone(open(f).read())
        print(("✗ " if b else "✔ ") + f, *b[:12], sep="\n   ")
