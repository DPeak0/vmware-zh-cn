#!/usr/bin/env python3
"""把 data/todo.tsv 里填好的译文合并进 data/zh_CN.vmsg。

用法：
  ./tools/scan-missing.py --write-todo     # 1. 生成待译清单
  $EDITOR data/todo.tsv                    # 2. 填第三列
  ./tools/apply-todo.py                    # 3. 合并 + 校验
  sudo ./install.sh                        # 4. 装进系统

规则（违反的条目会被跳过并列出来）：
  - 换行写 |0A，引号写 |22，竖线写 |7C —— 不能出现真实换行或引号
  - %s / %d / %1$s 这类占位符数量必须与英文一致
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "..", "data")
DICT = os.path.join(DATA, "zh_CN.vmsg")
TODO = os.path.join(DATA, "todo.tsv")

TOK = re.compile(r"%(\d+\$)?[-+ 0#]*\d*(?:\.\d+)?(?:l|ll|h|hh|z|j)?[diouxXeEfFgGaAcspn]")
ESC = {"|0A": "\n", "|0D": "\r", "|09": "\t", "|22": '"', "|23": "#", "|25": "%", "|26": "&", "|7C": "|"}


def unescape(s):
    for k, v in ESC.items():
        s = s.replace(k, v)
    return s


def argmap(s):
    """{参数位置: 规格符}；按位置比类型，容忍语序调整和 %1$s 写法。"""
    s = unescape(s).replace("%%", "\x00")
    out, nxt = {}, 1
    for m in TOK.finditer(s):
        idx = m.group(1)
        if idx:
            pos = int(idx[:-1])
        else:
            pos, nxt = nxt, nxt + 1
        out[pos] = re.sub(r"^%\d+\$", "%", m.group(0))
    return out
LINE = re.compile(r'^([^=\s]+)\s*=\s*"(.*)"$')


def load_dict(path):
    entries = {}
    for line in open(path, encoding="utf-8"):
        m = LINE.match(line.rstrip("\n"))
        if m:
            entries[m.group(1)] = m.group(2)
    return entries


def main():
    if not os.path.isfile(TODO):
        sys.exit(f"没找到 {TODO}，先跑 ./tools/scan-missing.py --write-todo")
    entries = load_dict(DICT)
    added, skipped, empty = 0, [], 0

    for line in open(TODO, encoding="utf-8"):
        line = line.rstrip("\n")
        if not line or line.startswith("#"):
            continue
        parts = line.split("\t")
        if len(parts) < 3:
            continue
        key, en, zh = parts[0].strip(), parts[1], parts[2].strip()
        if not zh:
            empty += 1
            continue
        if any(c in zh for c in ('"',)) or "\n" in zh or "\r" in zh:
            skipped.append((key, "含真实引号/换行，请改用 |22、|0A"))
            continue
        want, got = argmap(en), argmap(zh)
        if want != got:
            skipped.append((key, f"占位符不一致：英文 {want} / 中文 {got}"))
            continue
        entries[key] = zh
        added += 1

    if not added:
        print(f"没有可合并的条目（空译文 {empty} 条，跳过 {len(skipped)} 条）")
        sys.exit(0 if not skipped else 1)

    with open(DICT, "w", encoding="utf-8") as fh:
        for key in sorted(entries):
            fh.write(f'{key} = "{entries[key]}"\n')

    print(f"合并 {added} 条，字典现有 {len(entries)} 条")
    if empty:
        print(f"仍空白未填：{empty} 条")
    for key, why in skipped:
        print(f"  跳过 {key}：{why}", file=sys.stderr)
    print(f"下一步：./install.sh --verify 然后 sudo ./install.sh")


if __name__ == "__main__":
    main()
