#!/usr/bin/env bash
set -euo pipefail

# aixiao-cut（爱小智剪 · AI 剪辑工作台）统一安装脚本
# 默认 --dry-run 预览，仅在显式传入 --apply 时创建软链接。

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SKILLS_SRC="${SCRIPT_DIR}/skills"
MODE="dry-run"
TARGETS=()

usage() {
  cat <<'EOF'
用法:
  bash install.sh [--dry-run | --apply] [--target <dir>]...

参数:
  --dry-run       默认模式，只预览将要注册的 Skill 与目标路径，不改动磁盘
  --apply         实际写入软链接，将总控与所有关卡子 Skill 注册到宿主目录
  --target <dir>  显式指定安装目标目录（可重复传入）；省略时自动探测本机
                  ~/.agents/skills、~/.codex/skills、~/.claude/skills、~/.workbuddy/skills
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --dry-run)
      MODE="dry-run"
      shift
      ;;
    --apply)
      MODE="apply"
      shift
      ;;
    --target)
      [[ $# -ge 2 ]] || { echo "错误: --target 需要目录参数" >&2; exit 2; }
      TARGETS+=("$2")
      shift 2
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      echo "错误: 未知参数 $1" >&2
      usage >&2
      exit 2
      ;;
  esac
done

if [[ ! -d "${SKILLS_SRC}" ]]; then
  echo "错误: 未找到 skills 目录: ${SKILLS_SRC}" >&2
  exit 1
fi

if [[ ${#TARGETS[@]} -eq 0 ]]; then
  for candidate in \
    "${HOME}/.agents/skills" \
    "${HOME}/.codex/skills" \
    "${HOME}/.claude/skills" \
    "${HOME}/.workbuddy/skills"; do
    parent_dir="$(dirname "${candidate}")"
    if [[ -d "${parent_dir}" ]]; then
      TARGETS+=("${candidate}")
    fi
  done
fi

if [[ ${#TARGETS[@]} -eq 0 ]]; then
  TARGETS=("${HOME}/.agents/skills")
fi

SKILL_DIRS=()
for d in "${SKILLS_SRC}"/*; do
  if [[ -d "${d}" && -f "${d}/SKILL.md" ]]; then
    SKILL_DIRS+=("${d}")
  fi
done

if [[ ${#SKILL_DIRS[@]} -eq 0 ]]; then
  echo "提示: 当前 skills/ 下尚未发现包含 SKILL.md 的目录。"
  exit 0
fi

echo "=== aixiao-cut（爱小智剪）安装计划（模式: ${MODE}）==="
echo "套件源目录: ${SCRIPT_DIR}"
echo "待注册 Skill (${#SKILL_DIRS[@]} 个):"
for d in "${SKILL_DIRS[@]}"; do
  echo "  - $(basename "${d}")"
done

for target_root in "${TARGETS[@]}"; do
  echo "目标目录: ${target_root}"
  if [[ "${MODE}" == "apply" ]]; then
    mkdir -p "${target_root}"
  fi
  for src_dir in "${SKILL_DIRS[@]}"; do
    skill_name="$(basename "${src_dir}")"
    dest_path="${target_root}/${skill_name}"
    if [[ -L "${dest_path}" ]]; then
      existing="$(readlink "${dest_path}")"
      if [[ "${existing}" == "${src_dir}" ]]; then
        echo "  [已就绪] ${skill_name} -> ${src_dir}"
        continue
      fi
      echo "  [跳过冲突] ${dest_path} 已指向其他位置: ${existing}" >&2
      continue
    elif [[ -e "${dest_path}" ]]; then
      echo "  [跳过冲突] ${dest_path} 已存在非软链接文件/目录，请手动检查" >&2
      continue
    fi

    if [[ "${MODE}" == "dry-run" ]]; then
      echo "  [预览新建] ${dest_path} -> ${src_dir}"
    else
      ln -s "${src_dir}" "${dest_path}"
      echo "  [已安装] ${dest_path} -> ${src_dir}"
    fi
  done
done

if [[ "${MODE}" == "dry-run" ]]; then
  echo "提示: 当前为预览模式，未改动任何文件。确认无误后执行 bash install.sh --apply"
else
  echo "完成: 工作台总控与全部关卡子 Skill 已一次性注册完成。"
fi
