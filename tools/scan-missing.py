#!/usr/bin/env python3
"""扫描 VMware 二进制里的字符串 key，和字典做覆盖比对。

用途：VMware 升级后，新版本会引入新字符串。跑一次就知道还差多少条没翻译。

用法：
  ./tools/scan-missing.py                 只出报告
  ./tools/scan-missing.py --write-todo    把未翻译的 key + 英文原文写到 data/todo.tsv
  ./tools/scan-missing.py --check-placeholders   顺便核对 %s 占位符数量是否与英文一致
"""
import argparse
import glob
import os
import re
import sys

VMWARE_ROOT = "/usr/lib/vmware"
# VMware 把字符串对以 @&!*@*@(key)English 的形式编进二进制
PAT = re.compile(rb"@&!\*@\*@\(([^)\x00]{1,200})\)([^\x00]{0,4000})")
TOK = re.compile(r"%(\d+\$)?[-+ 0#]*\d*(?:\.\d+)?(?:l|ll|h|hh|z|j)?[diouxXeEfFgGaAcspn]")


def candidate_files(root):
    pats = [
        f"{root}/bin/*",
        f"{root}/lib/*/*.so*",
        f"{root}/lib/*/*.so*/*.so*",
    ]
    seen = set()
    for p in pats:
        for f in glob.glob(p):
            if os.path.isfile(f) and not os.path.islink(f) and f not in seen:
                seen.add(f)
                yield f


def scan_binaries(root):
    keys = {}
    for f in candidate_files(root):
        try:
            data = open(f, "rb").read()
        except OSError:
            continue
        for k, v in PAT.findall(data):
            try:
                ks = k.decode("utf-8")
            except UnicodeDecodeError:
                continue
            if ks not in keys:
                keys[ks] = v.decode("utf-8", "replace")
    return keys


ESC = {"|0A": "\n", "|0D": "\r", "|09": "\t", "|22": '"', "|23": "#", "|25": "%", "|26": "&", "|7C": "|"}


def unescape(s):
    """vmsg 里 |23 表示 #、|22 表示引号…… 比对占位符前先还原。"""
    for k, v in ESC.items():
        s = s.replace(k, v)
    return s


def load_dict(path):
    out = {}
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            if "=" not in line:
                continue
            k, v = line.split("=", 1)
            v = v.strip()
            if v.startswith('"') and v.endswith('"'):
                v = v[1:-1]
            out[k.strip()] = v
    return out


def esc(s, limit=None):
    """把二进制里的真实换行/引号换成 vmsg 的转义形式，便于单行展示与写文件。"""
    s = s.replace("\r\n", "\n").replace('"', "|22").replace("\n", "|0A")
    return s[:limit] if limit else s


ESC = {"|0A": "\n", "|0D": "\r", "|09": "\t", "|22": '"', "|23": "#", "|25": "%", "|26": "&", "|7C": "|"}


def unescape(s):
    for k, v in ESC.items():
        s = s.replace(k, v)
    return s


def argmap(s):
    """{参数位置: 规格符}；%1$s 与 %s 视为同一位置，只比类型。"""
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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dict", default=os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                                   "..", "data", "zh_CN.vmsg"))
    ap.add_argument("--root", default=VMWARE_ROOT)
    ap.add_argument("--write-todo", action="store_true")
    ap.add_argument("--check-placeholders", action="store_true")
    args = ap.parse_args()

    if not os.path.isdir(args.root):
        sys.exit(f"没找到 VMware 目录：{args.root}")
    dict_path = os.path.abspath(args.dict)
    if not os.path.isfile(dict_path):
        sys.exit(f"没找到字典：{dict_path}")

    bin_keys = scan_binaries(args.root)
    zh = load_dict(dict_path)
    print(f"扫描文件：{len(list(candidate_files(args.root)))} 个")
    print(f"二进制字符串 key：{len(bin_keys)}")
    print(f"字典条目：{len(zh)}")

    missing = sorted(k for k in bin_keys if k not in zh)
    covered = len(bin_keys) - len(missing)
    pct = covered / len(bin_keys) * 100 if bin_keys else 100
    print(f"已覆盖：{covered}/{len(bin_keys)}（{pct:.1f}%），未翻译 {len(missing)} 条")

    if missing:
        print("\n未翻译示例（前 20 条）：")
        for k in missing[:20]:
            print(f"  {k} = {esc(bin_keys[k], 70)}")

    if args.check_placeholders:
        bad = []
        for k, en in bin_keys.items():
            if k not in zh or not en:
                continue
            want, got = argmap(en), argmap(zh[k])
            if want != got:
                bad.append((k, want, got))
        print(f"\n占位符不一致（按参数位置比类型）：{len(bad)} 条")
        for k, want, got in bad[:10]:
            print(f"  {k}: 英文 {want} / 中文 {got}")

    if args.write_todo and missing:
        todo = os.path.join(os.path.dirname(dict_path), "todo.tsv")
        with open(todo, "w", encoding="utf-8") as fh:
            fh.write("# key\t英文原文(|0A 表示换行)\t中文译文\n")
            for k in missing:
                fh.write(f"{k}\t{esc(bin_keys[k])}\t\n")
        print(f"\n已写出 {todo}（{len(missing)} 条待译），填完译文后运行 tools/apply-todo.py 合并")


if __name__ == "__main__":
    main()
