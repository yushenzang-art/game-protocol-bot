#!/usr/bin/env bash
# 把 game-protocol-bot skill 安装到各 agent 的 skills 目录。
#
# 用法:
#   ./install.sh                      装到 ~/.dsh/skills、~/.claude/skills、~/.codex/skills
#   ./install.sh --dry-run            只打印目标路径
#   ./install.sh --dest DIR --dest D2 装到指定目录

set -euo pipefail

skill_name="game-protocol-bot"
source_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
dry_run=0
targets=()

while [ $# -gt 0 ]; do
    case "$1" in
        --dry-run) dry_run=1; shift ;;
        --dest)
            [ $# -ge 2 ] || { echo "missing value for --dest" >&2; exit 1; }
            targets+=("$2"); shift 2 ;;
        -h|--help)
            sed -n '2,9p' "${BASH_SOURCE[0]}"; exit 0 ;;
        *)
            echo "unknown argument: $1" >&2; exit 1 ;;
    esac
done

if [ ${#targets[@]} -eq 0 ]; then
    targets=("$HOME/.dsh/skills" "$HOME/.claude/skills" "$HOME/.codex/skills")
fi

for dir in "${targets[@]}"; do
    target="$dir/$skill_name"
    if [ "$dry_run" -eq 1 ]; then
        echo "would install: $target"
        continue
    fi
    mkdir -p "$target"
    for item in SKILL.md references assets scripts; do
        if [ -e "$source_dir/$item" ]; then
            cp -R "$source_dir/$item" "$target/"
        fi
    done
    echo "installed: $target"
done

if [ "$dry_run" -eq 0 ]; then
    echo
    echo "完成。重开 agent 会话后生效。"
fi
