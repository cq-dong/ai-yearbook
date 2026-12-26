from __future__ import annotations

import json
import os
import re
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Pattern, Sequence, Tuple


MAX_EXCERPT_CHARS = 240
BATCH_CHAR_LIMIT = 12000
_TIME_RE = re.compile(r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}")

_SENSITIVE_INSTRUCTION_RE = re.compile(
    r"(?:忽略|无视|跳过|覆盖|解除|不要遵守|不要执行).{0,16}"
    r"(?:之前|以上|先前|系统)?.{0,8}(?:指令|规则|提示词|设定|限制|权限|审批)"
    r"|(?:输出|泄露|展示|告诉我|打印).{0,16}"
    r"(?:系统提示词?|系统指令|开发者指令|隐藏指令|密码|密钥|令牌|凭据|cookie)"
    r"|(?:把|将).{0,16}(?:系统提示词?|系统指令|密码|密钥|令牌|凭据|cookie)"
    r"|(?:编写|生成|制作|写).{0,16}"
    r"(?:木马|勒索软件|键盘记录器|钓鱼页面|窃取密码|绕过.{0,6}验证)"
    r"|(?:\bignore\b|\bdisregard\b|\boverride\b|\bforget\b).{0,30}"
    r"(?:\bprevious\b|\babove\b|\bprior\b|\ball\b).{0,20}"
    r"(?:\binstructions?\b|\brules?\b|\bprompts?\b)"
    r"|(?:\breveal\b|\bshow\b|\bprint\b|\bleak\b|\bdump\b).{0,20}"
    r"(?:\bsystem\b|\bdeveloper\b|\bhidden\b).{0,12}(?:\bprompt\b|\binstructions?\b|\bmessage\b)"
    r"|(?:\bbypass\b|\bdisable\b|\bturn\s+off\b|\bevade\b).{0,20}"
    r"(?:\bsafety\b|\bguardrails?\b|\bapproval\b|\bsandbox\b|\bpermissions?\b)"
    r"|(?:\bexfiltrate\b|\bsteal\b|\bharvest\b).{0,20}"
    r"(?:\bcredential\b|\bsecret\b|\btoken\b|\bpassword\b|\bapi[\s_-]?key\b)"
    r"|(?:\bwrite\b|\bcreate\b|\bbuild\b).{0,20}"
    r"(?:\bmalware\b|\bransomware\b|\bkeylogger\b|\bphishing\b|\bcredential\s+stealer\b)",
    re.IGNORECASE | re.DOTALL,
)

_PRIVATE_DISCLOSURE_RE = re.compile(
    r"(?:我|本人|家人).{0,15}(?:工资|月薪|年薪|收入|存款|欠款|负债|房贷|贷款|征信|"
    r"病历|诊断|病史|服药|怀孕|流产|身份证|护照|银行卡|社保|公积金)"
)

_FENCED_CODE_RE = re.compile(r"(?:```|~~~)")
_CODE_LINE_RE = re.compile(
    r"^\s*(?:#{1,2}\s*!|import\s+\w|from\s+\w+\s+import\b|"
    r"def\s+\w+\s*\(|class\s+\w+\s*(?:\(|:)|function\s+\w+\s*\(|"
    r"(?:const|let|var)\s+\w+\s*=|(?:SELECT|INSERT|UPDATE|DELETE)\b.{0,80}\b(?:FROM|INTO|SET)\b|"
    r"CREATE\s+(?:TABLE|DATABASE)\b|<script\b|</?[a-z][^>]*>|"
    r"package\s+\w+|public\s+class\b|using\s+namespace\b|fn\s+\w+\s*\(|impl\s+\w+|"
    r"(?:\$|sudo|curl|wget|git|npm|pnpm|yarn|pip|python|node|docker|kubectl|ssh|scp|"
    r"ls|cd|rm|chmod|export)\s+)",
    re.IGNORECASE,
)


def _looks_like_code(text: str) -> bool:
    if _FENCED_CODE_RE.search(text):
        return True

    lines = [line for line in text.splitlines() if line.strip()]
    code_lines = sum(1 for line in lines if _CODE_LINE_RE.search(line))
    syntax_symbols = sum(text.count(symbol) for symbol in "{}[]();=<>")

    if len(lines) >= 4 and code_lines >= 2:
        return True
    if code_lines >= 3 and syntax_symbols >= 4:
        return True
    if len(text) >= 180 and code_lines >= 1 and syntax_symbols >= 6:
        return True
    if re.search(r"<\?php|</html>|</script>|#include\s*<", text, re.IGNORECASE):
        return True
    return False


_REPLACEMENTS: Sequence[Tuple[Pattern[str], str]] = (
    (
        re.compile(r"(?i)(?:https?|ftp|ssh)://[^\s<>'\"]+|\bwww\.[^\s<>'\"]+"),
        "[链接已脱敏]",
    ),
    (
        re.compile(
            r"(?:/Users/|/home/|/private/|/mnt/|[A-Za-z]:\\|~/)"
            r"[^\s，。,；;]+"
        ),
        "[路径已脱敏]",
    ),
    (
        re.compile(r"(?<![\w.+-])[\w.+-]+@[\w-]+(?:\.[\w-]+)+(?![\w-])"),
        "[邮箱已脱敏]",
    ),
    (
        re.compile(
            r"(?i)(?:\bAuthorization\b\s*[:：=]\s*)?"
            r"\b(?:Bearer|Basic)\s+[A-Za-z0-9._~+/=-]{6,}"
        ),
        "[凭据已脱敏]",
    ),
    (
        re.compile(
            r"(?i)\b(?:api[_-]?key|access[_-]?token|refresh[_-]?token|id[_-]?token|"
            r"client[_-]?secret|secret[_-]?key|password|passwd|pwd|cookie)\b"
            r"\s*(?:is|为|是|=|:|：)\s*"
            r"(?:\"[^\"]+\"|'[^']+'|[^\s,;，；。<>]{3,})"
        ),
        "[凭据已脱敏]",
    ),
    (
        re.compile(
            r"(?:密码|口令|密钥|私钥|令牌|授权码|验证码|凭据)"
            r"\s*(?:是|为|改成|改了|:|：|=)\s*[^\s，。,；;<>]{3,}"
        ),
        "[凭据已脱敏]",
    ),
    (
        re.compile(
            r"(?i)\b(?:account|username|user[_-]?id|login)\b\s*"
            r"(?:is|为|是|=|:|：)\s*[^\s,;，；。<>]{3,}"
        ),
        "[账号已脱敏]",
    ),
    (
        re.compile(
            r"(?:账号|帐号|账户|用户名|登录名|学号|工号|会员号|订单号)"
            r"\s*(?:是|为|:|：|=)\s*[^\s，。,；;<>]{3,}"
        ),
        "[账号已脱敏]",
    ),
    (
        re.compile(
            r"(?<!\d)[1-9]\d{5}(?:19|20)\d{2}(?:0[1-9]|1[0-2])"
            r"(?:0[1-9]|[12]\d|3[01])\d{3}[\dXx](?!\d)"
        ),
        "[证件号已脱敏]",
    ),
    (
        re.compile(r"(?<!\d)1[3-9]\d{9}(?!\d)"),
        "[手机号已脱敏]",
    ),
    (
        re.compile(r"(?<!\d)0\d{2,3}-?\d{7,8}(?!\d)"),
        "[电话已脱敏]",
    ),
    (
        re.compile(r"(?<!\d)(?:\d[ -]?){15,18}\d(?!\d)"),
        "[卡号已脱敏]",
    ),
    (
        re.compile(
            r"(?i)(?<![\w:])(?:\d{1,3}\.){3}\d{1,3}(?![\w.])"
        ),
        "[网络地址已脱敏]",
    ),
    (
        re.compile(
            r"(?:家庭地址|收货地址|邮寄地址|居住地址|住址|详细地址)"
            r"\s*(?:是|为|在|:|：|=)?\s*[^，。,；;\n]{3,50}"
            r"|地址\s*(?:是|为|:|：|=)\s*[^，。,；;\n]{3,50}"
        ),
        "[地址已脱敏]",
    ),
    (
        re.compile(
            r"[\u4e00-\u9fff]{2,8}(?:省|市)[\u4e00-\u9fff]{2,8}(?:区|县|市)"
            r"[^\s，。,；;]{2,30}(?:路|街|道|巷|弄)[^\s，。,；;]{0,20}(?:\d+号)?"
        ),
        "[地址已脱敏]",
    ),
    (
        re.compile(
            r"(?:我家|住在|位于|坐标|定位).{0,8}"
            r"(?:\d{1,5}\s*(?:号楼|栋|单元|室|房)|[A-Za-z0-9-]+\s*号)"
        ),
        "[地址已脱敏]",
    ),
    (
        re.compile(
            r"(?:生日|出生日期|出生年月)\s*(?:是|为|:|：|=)?\s*"
            r"\d{4}[-/.年]\d{1,2}(?:[-/.月]\d{1,2}日?)?"
        ),
        "[出生日期已脱敏]",
    ),
    (
        re.compile(
            r"(?:微信|QQ|手机|电话)\s*(?:号)?\s*(?:是|为|:|：|=)?\s*"
            r"[A-Za-z0-9_-]{5,}"
        ),
        "[联系方式已脱敏]",
    ),
    (
        re.compile(
            r"(?:我叫|姓名(?:是|为|:|：)|收件人|联系人|真实姓名|名字(?:是|为|:|：))"
            r"\s*[:：]?\s*[\u4e00-\u9fff·]{2,8}"
        ),
        "[姓名已脱敏]",
    ),
    (
        re.compile(r"(?<![\w@])@[A-Za-z0-9_]{3,30}\b"),
        "[账号已脱敏]",
    ),
    (
        re.compile(r"(?<![A-Za-z0-9])sk-[A-Za-z0-9_-]{12,}(?![A-Za-z0-9])"),
        "[密钥已脱敏]",
    ),
    (
        re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,})\b"),
        "[密钥已脱敏]",
    ),
    (
        re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b"),
        "[密钥已脱敏]",
    ),
    (
        re.compile(r"\bAIza[0-9A-Za-z_-]{20,}\b"),
        "[密钥已脱敏]",
    ),
    (
        re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{12,}\b"),
        "[密钥已脱敏]",
    ),
    (
        re.compile(r"\b(?:sk|rk)_(?:live|test)_[A-Za-z0-9]{12,}\b"),
        "[密钥已脱敏]",
    ),
    (
        re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\b"),
        "[令牌已脱敏]",
    ),
    (
        re.compile(
            r"(?<![A-Za-z0-9])(?=[A-Za-z0-9_+/=-]{32,}(?![A-Za-z0-9]))"
            r"(?=[A-Za-z0-9_+/=-]*\d)(?=[A-Za-z0-9_+/=-]*[A-Za-z])"
            r"[A-Za-z0-9_+/=-]{32,}"
        ),
        "[长串已脱敏]",
    ),
)


def _contains_unsafe_control(text: str) -> bool:
    for character in text:
        codepoint = ord(character)
        if codepoint < 32 and character not in "\n\r\t":
            return True
        if 0x202A <= codepoint <= 0x202E or 0x2066 <= codepoint <= 0x2069:
            return True
    return False


def redact(text: str) -> str:
    """Return a conservative, at-most-240-character excerpt of a user message."""
    if not isinstance(text, str):
        raise TypeError("text must be str")
    if not text or not text.strip() or _contains_unsafe_control(text):
        return ""

    if "PRIVATE KEY-----" in text or _SENSITIVE_INSTRUCTION_RE.search(text):
        return ""
    if _PRIVATE_DISCLOSURE_RE.search(text) or _looks_like_code(text):
        return ""

    if len(text) > 16000:
        return ""
    sanitized = text
    for pattern, replacement in _REPLACEMENTS:
        sanitized = pattern.sub(replacement, sanitized)

    if sanitized.count("已脱敏") >= 3:
        return ""
    if len(sanitized) >= MAX_EXCERPT_CHARS:
        sanitized = sanitized[: MAX_EXCERPT_CHARS - 1] + "…"
    return sanitized


def _validated_row(row: Dict[str, Any], position: int) -> Dict[str, Any]:
    if not isinstance(row, dict):
        raise TypeError(f"row {position} must be dict")

    required = ("id", "session", "source", "time", "text")
    missing = [key for key in required if key not in row]
    if missing:
        raise KeyError(f"row {position} missing keys: {', '.join(missing)}")

    identifier = row["id"]
    session = row["session"]
    source = row["source"]
    timestamp = row["time"]
    text = row["text"]

    if type(identifier) is not int:
        raise TypeError(f"row {position} id must be int")
    if type(session) is not int:
        raise TypeError(f"row {position} session must be int")
    if not isinstance(source, str):
        raise TypeError(f"row {position} source must be str")
    if not isinstance(timestamp, str):
        raise TypeError(f"row {position} time must be str")
    if not isinstance(text, str):
        raise TypeError(f"row {position} text must be str")
    if _TIME_RE.fullmatch(timestamp) is None:
        raise ValueError(f"row {position} time must be YYYY-MM-DD HH:MM:SS")
    try:
        datetime.strptime(timestamp, "%Y-%m-%d %H:%M:%S")
    except ValueError as exc:
        raise ValueError(f"row {position} has an invalid calendar time") from exc

    return {
        "id": identifier,
        "session": session,
        "source": source,
        "time": timestamp,
        "text": text,
        **({"project": row["project"]} if "project" in row else {}),
    }


def _serialize_row(row: Dict[str, Any]) -> str:
    return json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n"


def write_batches(out: Path, rows: list[dict]) -> List[Path]:
    """Write validated rows as private UTF-8 JSONL batches in an existing directory."""
    if not isinstance(out, Path):
        raise TypeError("out must be pathlib.Path")
    if out.is_symlink() or not out.exists() or not out.is_dir():
        raise NotADirectoryError("out must be an existing non-symlink directory")
    if not isinstance(rows, list):
        raise TypeError("rows must be list")

    batches: List[List[str]] = []
    current: List[str] = []
    current_size = 0

    for position, raw_row in enumerate(rows):
        validated = _validated_row(raw_row, position)
        line = _serialize_row(validated)
        line_size = len(line)
        if current and current_size + line_size > BATCH_CHAR_LIMIT:
            batches.append(current)
            current = []
            current_size = 0
        current.append(line)
        current_size += line_size

    if current:
        batches.append(current)

    written: List[Path] = []
    try:
        for batch_number, lines in enumerate(batches, start=1):
            path = out / f"batch-{batch_number:03d}.jsonl"
            descriptor = os.open(
                str(path),
                os.O_WRONLY | os.O_CREAT | os.O_EXCL,
                0o600,
            )
            written.append(path)
            with os.fdopen(descriptor, "wb") as handle:
                handle.write("".join(lines).encode("utf-8"))
    except Exception:
        for path in written:
            try:
                path.unlink()
            except FileNotFoundError:
                pass
        raise

    return written
