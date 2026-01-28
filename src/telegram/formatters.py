"""Message formatters for Telegram output"""

from datetime import datetime
from typing import Any


def escape_markdown(text: str) -> str:
    """Escape special Markdown characters"""
    special_chars = ['_', '*', '[', ']', '(', ')', '~', '`', '>', '#', '+', '-', '=', '|', '{', '}', '.', '!']
    for char in special_chars:
        text = text.replace(char, f'\\{char}')
    return text


def format_milestone_plan(milestones: list[dict]) -> str:
    """Format milestone plan for display"""
    if not milestones:
        return "📋 *里程碑计划*\n\n_无里程碑_"

    lines = ["📋 *里程碑计划*\n"]

    for i, m in enumerate(milestones):
        status = "✅" if m.get('completed') else f"⏳ {i+1}."
        lines.append(f"{status} *{m.get('id', f'M{i+1}')}: {m.get('title', 'Untitled')}*")
        lines.append(f"   {m.get('description', '')[:200]}")

        reqs = m.get('test_requirements', [])
        if reqs:
            lines.append("   _测试要求:_")
            for req in reqs[:3]:  # Limit to 3 for readability
                lines.append(f"   • {req[:100]}")
            if len(reqs) > 3:
                lines.append(f"   • _...还有 {len(reqs) - 3} 项_")

        lines.append("")

    return "\n".join(lines)


def format_status_report(
    milestones: list[dict],
    current_milestone_index: int,
    retry_count: int,
    max_retries: int,
    total_cost: float,
    budget_limit: float,
    test_results: list[dict],
    last_standup: str | None = None,
) -> str:
    """Format comprehensive status report"""
    # Progress
    completed = sum(1 for m in milestones if m.get('completed', False))
    total = len(milestones)
    progress_bar = _create_progress_bar(completed, total)

    # Current milestone
    current = milestones[current_milestone_index] if current_milestone_index < len(milestones) else None
    current_text = f"{current['id']}: {current['title']}" if current else "无"

    # Test status
    if test_results:
        latest = test_results[-1]
        test_status = "✅ 通过" if latest.get('passed') else "❌ 失败"
        test_output = latest.get('output', '')[:200] if not latest.get('passed') else ""
    else:
        test_status = "⏳ 待运行"
        test_output = ""

    # Budget
    budget_pct = (total_cost / budget_limit * 100) if budget_limit > 0 else 0
    budget_emoji = "🟢" if budget_pct < 50 else "🟡" if budget_pct < 80 else "🔴"

    # Retry status
    retry_emoji = "🟢" if retry_count < 5 else "🟡" if retry_count < 10 else "🔴"

    report = f"""
📊 *AI² 状态报告*

*进度:* {completed}/{total} 里程碑
{progress_bar}

*当前里程碑:* {current_text}
*测试状态:* {test_status}
{f'```{test_output}```' if test_output else ''}

{retry_emoji} *重试次数:* {retry_count}/{max_retries}
{budget_emoji} *预算消耗:* ${total_cost:.4f} / ${budget_limit:.2f} ({budget_pct:.1f}%)
"""

    if last_standup:
        try:
            last_time = datetime.fromisoformat(last_standup)
            elapsed = (datetime.now() - last_time).total_seconds() / 60
            report += f"\n⏰ *上次例会:* {elapsed:.0f} 分钟前"
        except:
            pass

    return report.strip()


def format_test_results(test_output: str, passed: bool) -> str:
    """Format test results for display"""
    emoji = "✅" if passed else "❌"
    status = "所有测试通过" if passed else "测试失败"

    # Truncate long output
    if len(test_output) > 2000:
        test_output = test_output[:1900] + "\n... (truncated)"

    return f"""
{emoji} *测试结果: {status}*

```
{test_output}
```
""".strip()


def format_error_message(error: str, context: str = "") -> str:
    """Format error message for display"""
    return f"""
❌ *错误发生*

{f'*上下文:* {context}' if context else ''}

```
{error[:1500]}
```

_如需帮助，请使用 /status 查看详情_
""".strip()


def format_standup_report(
    current_milestone: dict | None,
    progress: tuple[int, int],
    blockers: list[str],
    retry_count: int,
    budget_status: str,
) -> str:
    """Format standup meeting report"""
    completed, total = progress

    milestone_text = ""
    if current_milestone:
        milestone_text = f"""
*当前里程碑:* {current_milestone.get('id')}: {current_milestone.get('title')}
_{current_milestone.get('description', '')[:150]}_
"""

    blockers_text = ""
    if blockers:
        blockers_text = "\n*阻碍:*\n" + "\n".join(f"• {b}" for b in blockers)

    return f"""
⏰ *强制例会*

*进度:* {completed}/{total} 里程碑完成
{milestone_text}

*重试次数:* {retry_count}
{blockers_text}

{budget_status}

_请确认是否继续？_
""".strip()


def format_milestone_complete(
    milestone: dict,
    test_summary: str,
    next_milestone: dict | None,
) -> str:
    """Format milestone completion message"""
    next_text = ""
    if next_milestone:
        next_text = f"""

*下一里程碑:* {next_milestone.get('id')}: {next_milestone.get('title')}
_{next_milestone.get('description', '')[:150]}_
"""

    return f"""
✅ *里程碑完成!*

*{milestone.get('id')}: {milestone.get('title')}*
{milestone.get('description', '')[:200]}

*测试结果:*
{test_summary}
{next_text}
_点击下方按钮继续_
""".strip()


def format_project_complete(
    project_name: str,
    milestones: list[dict],
    total_cost: float,
    total_time: float | None = None,
) -> str:
    """Format project completion message"""
    milestone_list = "\n".join(
        f"  ✅ {m.get('id')}: {m.get('title')}"
        for m in milestones
    )

    time_text = ""
    if total_time:
        hours = int(total_time // 3600)
        minutes = int((total_time % 3600) // 60)
        if hours > 0:
            time_text = f"\n*总耗时:* {hours}小时 {minutes}分钟"
        else:
            time_text = f"\n*总耗时:* {minutes}分钟"

    return f"""
🎉 *项目完成!*

*{project_name}*

*已完成里程碑:*
{milestone_list}

*总成本:* ${total_cost:.4f}
{time_text}

感谢使用 AI² - The Silent Manager!
_您的代码包将在下方发送_
""".strip()


def format_circuit_breaker(
    retry_count: int,
    max_retries: int,
    last_error: str,
    suggestions: list[str] | None = None,
) -> str:
    """Format circuit breaker message"""
    suggestions_text = ""
    if suggestions:
        suggestions_text = "\n*建议:*\n" + "\n".join(f"• {s}" for s in suggestions)

    return f"""
🔴 *熔断触发*

重试次数已达上限 ({retry_count}/{max_retries})

*最后错误:*
```
{last_error[:500]}
```
{suggestions_text}

_需要人工介入。请检查需求是否清晰，或调整方向。_
""".strip()


def _create_progress_bar(completed: int, total: int, width: int = 10) -> str:
    """Create a text-based progress bar"""
    if total == 0:
        return "▱" * width

    filled = int((completed / total) * width)
    empty = width - filled

    return "▰" * filled + "▱" * empty


def truncate_code(code: str, max_lines: int = 30) -> str:
    """Truncate code for preview"""
    lines = code.split('\n')
    if len(lines) <= max_lines:
        return code

    return '\n'.join(lines[:max_lines]) + f"\n... ({len(lines) - max_lines} more lines)"
