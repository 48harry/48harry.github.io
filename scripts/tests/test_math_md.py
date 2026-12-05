from math_md import to_kramdown, to_obsidian


def test_to_obsidian_converts_latex_and_inline_double_dollars():
    assert to_obsidian(r"| + learnable \(W_0\) | (\( b=16 \)) |") == "| + learnable $W_0$ | ($b=16$) |"
    assert to_obsidian("a\n\\[\nx = y\n+ z\n\\]\nb") == "a\n$$\nx = y\n+ z\n$$\nb"
    assert to_obsidian("상태 $$ s_t $$ 자체를 $$W_t$$로") == "상태 $s_t$ 자체를 $W_t$로"
    assert to_obsidian("앞\n\n$$ W_t = W_{t-1} $$\n\n뒤") == "앞\n\n$$ W_t = W_{t-1} $$\n\n뒤"
    assert to_obsidian("코드 `$$x$$` 그대로") == "코드 `$$x$$` 그대로"


def test_to_kramdown_wraps_inline_math():
    assert to_kramdown("상태 $s_t$ 자체를 $W_t$로") == "상태 $$s_t$$ 자체를 $$W_t$$로"
    assert to_kramdown("- $W_t$: 가중치") == "- $$W_t$$: 가중치"
    assert to_kramdown(r"| $x$ | $\lvert a \rvert$ |") == r"| $$x$$ | $$\lvert a \rvert$$ |"


def test_to_kramdown_leaves_money_code_and_escapes():
    for s in ["$5 and $10", "costs $5.", "$5-$10", "`$x$` 코드", "```\n$x$\n```", r"\$x\$", "$ x $"]:
        assert to_kramdown(s) == s


def test_to_kramdown_spaces_display_blocks():
    assert to_kramdown("앞 문장\n$$ W = 1 $$\n뒤 문장") == "앞 문장\n\n$$ W = 1 $$\n\n뒤 문장"
    assert to_kramdown("앞\n\n$$\nx\n$$\n\n뒤") == "앞\n\n$$\nx\n$$\n\n뒤"
    assert to_kramdown("$$x$$") == "$$x$$"


def test_round_trip_from_old_drafts():
    old = "가중치 $$W_t$$를 갱신한다.\n\n$$ W_t = W_{t-1} - \\eta \\nabla \\ell $$\n\n- $$\\eta$$: 학습률"
    assert to_kramdown(to_obsidian(old)) == old
