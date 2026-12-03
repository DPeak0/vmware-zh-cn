#!/usr/bin/env python3
"""核对/修复字典里占位符与英文不一致的条目。

比对方式是“按参数位置比类型”：%1$s 与 %s 视为同一位置，但 %1$s 与 %1$ld 不同，
%2$s 与 %1$s 的位置不同。只有类型或个数真不一致才算问题——单纯换了语序不算。

用法：
  ./tools/fix-placeholders.py          只报告
  ./tools/fix-placeholders.py --write  按英文的占位符类型改写中文并写回字典
                                       （中文缺参数/多参数的情况只列出，等人工改）
"""
import glob
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
DICT = os.path.join(HERE, "..", "data", "zh_CN.vmsg")

# 带捕获组的占位符：group(1) 是 %N$ 里的位置编号
TOKEN = re.compile(r"%(\d+\$)?[-+ 0#]*\d*(?:\.\d+)?(?:l|ll|h|hh|z|j)?[diouxXeEfFgGaAcspn]")
ESC = {"|0A": "\n", "|0D": "\r", "|09": "\t", "|22": '"', "|23": "#",
       "|25": "%", "|26": "&", "|7C": "|"}


def unescape(s):
    for k, v in ESC.items():
        s = s.replace(k, v)
    return s


def scan_binaries(root="/usr/lib/vmware"):
    pat = re.compile(rb"@&!\*@\*@\(([^)\x00]{1,200})\)([^\x00]{0,4000})")
    keys = {}
    for sub in ("bin/*", "lib/*/*.so*", "lib/*/*.so*/*.so*"):
        for f in glob.glob(os.path.join(root, sub)):
            if not os.path.isfile(f) or os.path.islink(f):
                continue
            try:
                data = open(f, "rb").read()
            except OSError:
                continue
            for k, v in pat.findall(data):
                try:
                    ks = k.decode("utf-8")
                except UnicodeDecodeError:
                    continue
                keys.setdefault(ks, v.decode("utf-8", "replace"))
    return keys


def load(path):
    out, order = {}, []
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            m = re.match(r'^([^=\s]+)\s*=\s*"(.*)"$', line.rstrip("\n"))
            if m:
                out[m.group(1)] = m.group(2)
                order.append(m.group(1))
    return out, order


def argmap(s):
    """{参数位置: 规格符}；位置从 1 开始，规格符去掉位置前缀（%1$s → %s）。"""
    s = unescape(s).replace("%%", "\x00")
    out, nxt = {}, 1
    for m in TOKEN.finditer(s):
        idx = m.group(1)
        if idx:
            pos = int(idx[:-1])
        else:
            pos = nxt
            nxt += 1
        out[pos] = re.sub(r"^%\d+\$", "%", m.group(0))
    return out


def main():
    write = "--write" in sys.argv
    zh, order = load(DICT)
    en = scan_binaries()
    fixed, manual = 0, []

    for key in order:
        if key not in en:
            continue
        want, got = argmap(en[key]), argmap(zh[key])
        if want == got:
            continue
        if not want:
            manual.append((key, want, got, "英文没有占位符，中文多了"))
            continue
        if set(want) != set(got):
            manual.append((key, want, got, "参数个数/位置不同"))
            continue

        # 位置齐全，只是类型不同：按位置改写中文里的规格符，保持中文语序
        # 直接在原始文本上替换，避免 unescape 后把 |0A 变成真实换行写回文件
        if "|23" in zh[key] or "|25" in zh[key]:
            manual.append((key, want, got, "规格符里含 |23/|25 转义，需人工确认"))
            continue
        nxt = 1

        def repl(m):
            nonlocal nxt
            idx = m.group(1)
            pos = int(idx[:-1]) if idx else nxt
            if not idx:
                nxt += 1
            prefix = f"%{pos}$" if idx else "%"
            return prefix + want[pos][1:]

        zh[key] = TOKEN.sub(repl, zh[key])
        fixed += 1

    print(f"可修复（类型不符、位置齐全）：{fixed} 条")
    print(f"需人工处理：{len(manual)} 条")
    for key, want, got, why in manual:
        print(f"  {key} —— {why}\n    英文 {want}\n    中文 {got}")

    if write and fixed:
        with open(DICT, "w", encoding="utf-8") as fh:
            for key in sorted(zh):
                fh.write(f'{key} = "{zh[key]}"\n')
        print(f"已写回 {DICT}（{len(zh)} 条）")
    elif fixed:
        print("加 --write 才会写回文件")


if __name__ == "__main__":
    main()
