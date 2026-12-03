#!/usr/bin/env bash
# VMware Workstation for Linux - 简体中文界面一键安装脚本
# 项目主页：~/vmware-zh-cn/README.md
set -euo pipefail

VERSION="1.0"
SCRIPT_DIR="$(cd "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")" && pwd)"
SRC="$SCRIPT_DIR/data/zh_CN.vmsg"

# 可用 VMSGS_DIR 覆盖（测试时指向沙箱目录）
MSG_DIR="${VMSGS_DIR:-/usr/lib/vmware/messages}"
ZH_DIR="$MSG_DIR/zh_CN"
TARGET="$ZH_DIR/vmware.vmsg"

C_OK=$'\033[32m'; C_WARN=$'\033[33m'; C_ERR=$'\033[31m'; C_DIM=$'\033[2m'; C_END=$'\033[0m'
info()  { printf '%s\n' "$*"; }
ok()    { printf '%s✔%s %s\n' "$C_OK" "$C_END" "$*"; }
warn()  { printf '%s!%s %s\n' "$C_WARN" "$C_END" "$*"; }
die()   { printf '%s✘%s %s\n' "$C_ERR" "$C_END" "$*" >&2; exit 1; }

usage() {
  cat <<EOF
VMware Workstation Linux 简体中文界面 —— 一键安装器 v$VERSION

用法：
  sudo ./install.sh              安装/更新中文界面（自动备份原文件）
  sudo ./install.sh --restore    回滚到最近一次备份（还原英文）
  ./install.sh --status          查看当前状态（无需 root）
  ./install.sh --verify [文件]   校验字典格式（默认项目内的 data/zh_CN.vmsg）

选项：
  -n, --dry-run                  只看会做什么，不落盘
  -h, --help                     显示本帮助

环境变量：
  VMSGS_DIR   覆盖字典目录，默认 /usr/lib/vmware/messages（测试用）
EOF
}

need_root() {
  if [ "$(id -u)" -eq 0 ]; then return 0; fi
  # 目录可写（沙箱/测试场景）就不必提权
  if [ -w "$MSG_DIR" ] || [ -w "$(dirname "$MSG_DIR")" ]; then return 0; fi
  warn "需要 root 权限，尝试用 sudo 重新执行…"
  exec sudo -- bash "${BASH_SOURCE[0]}" "$@"
}

validate_file() { # $1 = 待校验的 vmsg
  python3 - "$1" <<'PY'
import re, sys
path = sys.argv[1]
raw = open(path, 'rb').read()
if raw.startswith(b'\xef\xbb\xbf'):
    sys.exit('含 UTF-8 BOM，VMware 会整份加载失败')
try:
    text = raw.decode('utf-8')
except UnicodeDecodeError as e:
    sys.exit(f'不是合法 UTF-8：{e}')
if not text.endswith('\n'):
    sys.exit('文件末尾缺少换行')
lines = text.split('\n')[:-1]
if lines and lines[-1].endswith('\r'):
    lines = [l[:-1] if l.endswith('\r') else l for l in lines]   # VMware 原版用 CRLF，允许
    print('note: CRLF 换行', file=sys.stderr)
if any('\r' in l for l in lines):
    sys.exit('存在孤立 CR 字符，VMware 会整份加载失败')
pat = re.compile(r'^[A-Za-z0-9_.\-\[\]]+\s*=\s*".*"$')
bad = [(i + 1, l) for i, l in enumerate(lines) if not pat.match(l)]
if bad:
    for n, l in bad[:5]:
        print(f'  第 {n} 行不合规：{l[:80]}', file=sys.stderr)
    sys.exit(f'{len(bad)} 行格式错误')
keys = [l.split('=', 1)[0].strip() for l in lines]
if len(set(keys)) != len(keys):
    sys.exit('存在重复 key')
print(len(lines))
PY
}

show_status() {
  info "字典目录：$MSG_DIR"
  if [ -f "$TARGET" ]; then
    local n sha
    n=$(wc -l < "$TARGET")
    sha=$(sha256sum "$TARGET" | cut -c1-16)
    info "当前字典：$TARGET"
    info "            行数 $n  sha256 $sha…  $(stat -c%s "$TARGET" | numfmt --to=iec 2>/dev/null || stat -c%s "$TARGET")"
  else
    warn "当前字典不存在（界面为英文）"
  fi
  local backups
  backups=$(ls -1 "$ZH_DIR"/vmware.vmsg.bak.* 2>/dev/null | wc -l)
  info "可用备份：$backups 份"
  ls -1 "$ZH_DIR"/vmware.vmsg.bak.* 2>/dev/null | sed 's/^/            /' | tail -5
}

do_restore() {
  need_root --restore
  local want known latest n
  want=$(sha256sum "$SRC" 2>/dev/null | cut -d' ' -f1 || true)
  latest=""
  # 从新到旧找第一份“不是中文版”的备份，避免把中文版来回装
  for f in $(ls -1t "$ZH_DIR"/vmware.vmsg.bak.* 2>/dev/null); do
    known=$(sha256sum "$f" | cut -d' ' -f1)
    if [ -z "$want" ] || [ "$known" != "$want" ]; then latest="$f"; break; fi
  done
  [ -n "$latest" ] || die "没找到可用的原始备份（$ZH_DIR/vmware.vmsg.bak.*），无法回滚"
  n=$(validate_file "$latest") || die "备份文件本身校验不通过，已中止"
  cp -p "$TARGET" "$TARGET.before-restore.$(date +%Y%m%d-%H%M%S)" 2>/dev/null || true
  install -m 644 "$latest" "$TARGET"
  ok "已回滚到 $(basename "$latest")（$n 行）"
  info "重启 VMware 后界面恢复英文。"
}

do_install() {
  local dry=$1
  [ -d /usr/lib/vmware ] || die "没检测到 VMware Workstation（/usr/lib/vmware 不存在）"
  [ -f "$SRC" ] || die "缺少字典文件：$SRC"
  local n
  n=$(validate_file "$SRC") || die "字典文件校验失败，已中止"
  ok "字典校验通过：$n 条"

  [ -f "$TARGET" ] && info "现有字典：$(wc -l < "$TARGET") 行" || warn "现有字典缺失，将新建"

  if [ "$dry" = 1 ]; then
    info "${C_DIM}--dry-run：将备份现有字典，然后安装 $SRC → $TARGET${C_END}"
    return 0
  fi

  need_root --install
  mkdir -p "$ZH_DIR"
  if [ -f "$TARGET" ]; then
    if [ "$(sha256sum "$TARGET" | cut -d' ' -f1)" = "$(sha256sum "$SRC" | cut -d' ' -f1)" ]; then
      info "现有字典与待装版本一致，跳过备份（重复安装不会覆盖英文备份）"
    else
      local bak="$TARGET.bak.$(date +%Y%m%d-%H%M%S)"
      cp -p "$TARGET" "$bak"
      info "已备份到 ${bak##*/}"
    fi
  fi
  install -m 644 "$SRC" "$TARGET"

  local got
  got=$(sha256sum "$TARGET" | cut -d' ' -f1)
  local want
  want=$(sha256sum "$SRC" | cut -d' ' -f1)
  [ "$got" = "$want" ] || die "安装后校验失败（sha256 不一致）"
  ok "安装完成：$TARGET（$(wc -l < "$TARGET") 行）"
  if pgrep -x vmware >/dev/null 2>&1; then
    warn "检测到 VMware 正在运行，需要完全退出后重新打开才生效"
  else
    info "重新打开 VMware 即可看到中文界面。"
  fi
  info "${C_DIM}回滚：sudo $SCRIPT_DIR/install.sh --restore${C_END}"
}

case "${1:-}" in
  -h|--help)    usage ;;
  --status)     show_status ;;
  --restore)    do_restore ;;
  --verify)     if n=$(validate_file "${2:-$SRC}"); then ok "格式校验通过：$n 条"; fi ;;
  -n|--dry-run) do_install 1 ;;
  "")           do_install 0 ;;
  *)            die "未知参数：$1（--help 查看用法）" ;;
esac
