from datetime import date
import re

SECTIONS = ("基本身份", "婚姻家庭", "职业经历", "兴趣偏好", "近期关注")
ITEM = re.compile(r"(- .+)（最近确认：(\d{4}-\d{2}-\d{2}|待确认)）")
DELTA = """
先独立扫描当天新增的工作和生活事项、长段听闻，再核对旧条目当天的变化。只要找到符合规则的新事项就必须返回 add。即使全部旧条目原样保留，也要处理当天新增内容。上述画像内容与归属规则仍适用。只返回 JSON 对象 {"changes": []}。
旧条目的编号仅供本次请求使用。无证据就不提交操作，程序保留原文并计算到期。
每项变更带 evidence_id，填写支持该变更的一条当天逐字稿编号（如 "L12"）。程序会从逐字稿读取原话。提交前确认编号存在且对应原话直接支持变更。
add: op, section, text, evidence_id。text 包含适用的标签，不含行首符号和日期。
confirm: op, id, evidence_id。仅在整条都得到确认时使用。
edit: op, id, old, new, evidence_id。替换原文中唯一出现的最小片段，保留其他独立事实。
旧条目混有多个独立事项、今天只确认其中之一时，保留旧条，另增当天独立进展，避免给其他事实续期。
remove: op, id, evidence_id, reason。reason 仅可为结束、取消、暂停、取代、明确移除；
只有引文明确针对整条事项时才可移除。不要为了压缩、去重或自行判断过期而移除。
"""

def parse(markdown):
    rows = {}
    headings = []
    for line in markdown.splitlines():
        if not line.strip():
            continue
        if line.startswith("# "):
            headings.append(line[2:])
            continue
        match = ITEM.fullmatch(line)
        if not match or not headings:
            raise ValueError(f"无法解析旧画像行：{line}")
        rows[str(len(rows) + 1)] = (headings[-1], match[1][2:], match[2])
    if tuple(headings) != SECTIONS:
        raise ValueError("旧画像章节异常")
    return rows

def apply(rows, changes, day, transcript):
    result = dict(rows)
    seen = set()
    if not isinstance(changes, list):
        raise ValueError("changes 必须为数组")
    for change in changes:
        op = change["op"]
        evidence = change["evidence"]
        if not isinstance(evidence, str) or not evidence.strip() or evidence not in transcript:
            raise ValueError("变更引文未匹配当天逐字稿")
        if op == "add":
            section, body = change["section"], change["text"]
            key = f"add-{len(seen)}"
        else:
            key = str(change["id"])
            if key in seen or key not in rows:
                raise ValueError("重复或无效的旧条目编号")
            section, body, _ = rows[key]
            if op == "remove":
                if change["reason"] not in ("结束","取消","暂停","取代","明确移除"):
                    raise ValueError("无效的移出原因")
                del result[key]
                seen.add(key)
                continue
            if op == "edit":
                old, new = change["old"], change["new"]
                if not old or not new.strip() or body.count(old) != 1:
                    raise ValueError("修改片段无法唯一定位")
                body = body.replace(old, new)
            elif op != "confirm":
                raise ValueError("未知操作")
        if section not in SECTIONS or not body.strip() or len(body.splitlines()) != 1 or '（最近确认：' in body:
            raise ValueError("无效的画像正文")
        if section in SECTIONS[-2:] and not body.startswith(("【工作】","【生活】")):
            raise ValueError("缺少条目标签")
        result[key] = section, body, day.isoformat()
        seen.add(key)
    parts = []
    for section in SECTIONS:
        lines = ["# " + section]
        for group, body, stamp in result.values():
            if group != section:
                continue
            if stamp != "待确认":
                age = (day - date.fromisoformat(stamp)).days
                if age < 0:
                    raise ValueError("画像日期早于已确认条目")
                if section == "近期关注" and age >= 15:
                    continue
            lines.append(f"- {body}（最近确认：{stamp}）")
        parts.append("\n".join(lines))
    return "\n\n".join(parts) + "\n"
