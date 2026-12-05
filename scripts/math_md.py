"""수식 표기 변환: 초안은 Obsidian 문법, 게시 글은 kramdown 문법

Obsidian은 $x$를 인라인, $$x$$를 블록 수식으로 그린다. kramdown(이 블로그의 Jekyll)은 $를
수식으로 읽지 않고 $$x$$만 수식으로 읽는다. 문단 안에 있으면 인라인, 앞뒤가 빈 줄인 문단
하나면 블록이다. 그래서 초안은 Obsidian 문법으로 쓰고 게시할 때 kramdown 문법으로 바꾼다.
"""
import re

# 코드(펜스, 인라인)와 $$...$$는 통째로 한 토큰. 그다음 \$(글자 그대로의 $), 그다음 $...$ 인라인 수식.
# 인라인 규칙은 Obsidian(Pandoc)과 같다. 여는 $ 뒤와 닫는 $ 앞에 공백이 없고, 닫는 $ 뒤에 숫자가
# 오지 않는다. 그래서 "$5 and $10" 같은 금액은 수식이 아니다.
_TOKEN = re.compile(
    r"```.*?```|~~~.*?~~~|`[^`\n]+`"
    r"|\$\$(?P<block>.+?)\$\$"
    r"|\\\$"
    r"|\$(?P<inline>[^\s$](?:[^$\n]*?[^\s$\\])?)\$(?!\d)",
    re.DOTALL,
)


def _standalone(text, start, end):
    """text[start:end]가 그 줄에 혼자 있는지(앞뒤로 공백만 있는지)"""
    line_start = text.rfind("\n", 0, start) + 1
    line_end = text.find("\n", end)
    line_end = len(text) if line_end < 0 else line_end
    return not text[line_start:start].strip() and not text[end:line_end].strip()


def to_obsidian(text):
    r"""\(..\), \[..\], 문장 안의 $$x$$를 Obsidian 문법($x$, 줄 단독 $$x$$)으로 바꾼다"""
    text = re.sub(r"\\\[(.+?)\\\]", lambda m: "$$" + m.group(1) + "$$", text, flags=re.DOTALL)
    text = re.sub(r"\\\((.+?)\\\)", lambda m: "$" + m.group(1).strip() + "$", text, flags=re.DOTALL)

    def repl(m):
        block = m.group("block")
        if block is None or "\n" in block or _standalone(m.string, m.start(), m.end()):
            return m.group(0)
        return "$" + block.strip() + "$"

    return _TOKEN.sub(repl, text)


def to_kramdown(text):
    """Obsidian 문법을 kramdown 문법으로: $x$ → $$x$$, 줄 단독 $$..$$ 블록은 앞뒤를 빈 줄로 띄운다"""

    def repl(m):
        s, whole = m.string, m.group(0)
        if m.group("inline") is not None:
            return "$$" + m.group("inline") + "$$"
        line_start = s.rfind("\n", 0, m.start()) + 1
        # 들여쓴 블록(리스트 안 등)은 빈 줄을 끼우면 들여쓰기가 깨지므로 줄 맨 앞에서 시작할 때만
        if m.group("block") is not None and line_start == m.start() and _standalone(s, m.start(), m.end()):
            line_end = s.find("\n", m.end())
            before = "" if line_start == 0 or s[:line_start].endswith("\n\n") else "\n"
            after = "" if line_end < 0 or s[line_end:].startswith("\n\n") or line_end + 1 >= len(s) else "\n"
            return before + whole + after
        return whole

    return _TOKEN.sub(repl, text)
