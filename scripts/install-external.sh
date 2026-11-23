#!/usr/bin/env bash
set -euo pipefail

# install-external.sh — install the pinned third-party skills listed in
# external-skills.json with the official `skills` CLI.
#
# Third-party skills are not vendored in this repo. This keeps updates and
# licensing with upstream while giving users a single pinned install command.
#
# Usage:
#   ./scripts/install-external.sh [options]
#
# Options:
#   --dry-run          Print the install commands without running them.
#   --yes, -y          Do not prompt before each install.
#   --check            Check whether the pinned skills are installed.
#   --update           Update installed skills, then remind you to bump pins.
#   --skill <name>     Install only this skill (repeatable).
#   --agent <name>     Agent target(s), comma-separated. Default: claude-code.
#   --copy             Copy files instead of symlinking.
#   --telemetry        Do not set DISABLE_TELEMETRY=1.
#   -h, --help         Show this help.

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
MANIFEST="$REPO_DIR/external-skills.json"
AGENTS_DIR="${HOME}/.agents/skills"

DRY_RUN=0
ASSUME_YES=0
CHECK_ONLY=0
UPDATE=0
COPY_MODE=0
TELEMETRY=0
AGENT="claude-code"
SELECTED_SKILLS=()

die() {
  echo "Error: $*" >&2
  exit 1
}

usage() {
  cat <<'EOF'
Usage:
  ./scripts/install-external.sh [options]

Options:
  --dry-run          Print the install commands without running them.
  --yes, -y          Do not prompt before each install.
  --check            Check whether the pinned skills are installed.
  --update           Update installed skills, then remind you to bump pins.
  --skill <name>     Install only this skill (repeatable).
  --agent <name>     Agent target(s), comma-separated. Default: claude-code.
  --copy             Copy files instead of symlinking.
  --telemetry        Do not set DISABLE_TELEMETRY=1.
  -h, --help         Show this help.
EOF
}

while [ "$#" -gt 0 ]; do
  case "$1" in
    --dry-run) DRY_RUN=1; shift ;;
    --yes|-y) ASSUME_YES=1; shift ;;
    --check) CHECK_ONLY=1; shift ;;
    --update) UPDATE=1; shift ;;
    --copy) COPY_MODE=1; shift ;;
    --telemetry) TELEMETRY=1; shift ;;
    --agent)
      [ "$#" -ge 2 ] || die "--agent needs a value"
      AGENT="$2"
      shift 2
      ;;
    --skill)
      [ "$#" -ge 2 ] || die "--skill needs a value"
      SELECTED_SKILLS+=("$2")
      shift 2
      ;;
    -h|--help) usage; exit 0 ;;
    *) die "unknown argument: $1 (use --help)" ;;
  esac
done

if [ "$ASSUME_YES" -eq 0 ] && [ "$DRY_RUN" -eq 0 ] && [ "$CHECK_ONLY" -eq 0 ] && [ "$UPDATE" -eq 0 ] && [ ! -t 0 ]; then
  die "non-interactive terminal; pass --yes to install without prompts"
fi

[ -f "$MANIFEST" ] || die "manifest not found: $MANIFEST"
command -v python3 >/dev/null 2>&1 || die "python3 is required to read $MANIFEST"

CLI="$(python3 - "$MANIFEST" <<'PY'
import json, sys
with open(sys.argv[1], encoding="utf-8") as fh:
    print(json.load(fh).get("cli") or "skills@1.8.1")
PY
)"

IFS=', ' read -r -a AGENT_LIST <<< "$AGENT"
[ "${#AGENT_LIST[@]}" -gt 0 ] || die "--agent must not be empty"

wanted() {
  local name="$1"
  [ "${#SELECTED_SKILLS[@]}" -eq 0 ] && return 0
  local item
  for item in "${SELECTED_SKILLS[@]}"; do
    [ "$item" = "$name" ] && return 0
  done
  return 1
}

agent_skill_path() {
  local agent="$1" name="$2"
  case "$agent" in
    claude-code) echo "${HOME}/.claude/skills/${name}" ;;
    opencode) echo "${HOME}/.config/opencode/skills/${name}" ;;
    codex) echo "${AGENTS_DIR}/${name}" ;;
    cursor) echo "${HOME}/.cursor/skills/${name}" ;;
    copilot) echo "${HOME}/.copilot/skills/${name}" ;;
    *) echo "" ;;
  esac
}

check_one() {
  local name="$1"
  local ok=0
  local canonical=0
  local agent_found=0
  if [ -f "${AGENTS_DIR}/${name}/SKILL.md" ]; then
    echo "  ✓ ${name} (canonical: ${AGENTS_DIR}/${name})"
    canonical=1
  fi
  local agent path
  for agent in "${AGENT_LIST[@]}"; do
    path="$(agent_skill_path "$agent" "$name")"
    if [ -z "$path" ]; then
      echo "  ? ${name}: unknown agent '${agent}', checked only the canonical copy"
    elif [ -e "$path" ]; then
      echo "  ✓ ${name} -> ${path}"
      agent_found=1
    else
      echo "  ! ${name} is not linked for ${agent} (${path})"
      ok=1
    fi
  done
  if [ "$canonical" -eq 0 ] && [ "$agent_found" -eq 0 ]; then
    echo "  ! ${name} is not installed"
    ok=1
  fi
  return "$ok"
}

if [ "$CHECK_ONLY" -eq 0 ] && [ "$DRY_RUN" -eq 0 ]; then
  command -v node >/dev/null 2>&1 || die "Node.js 22.20+ is required for npx skills"
  node -e 'const [a,b]=process.versions.node.split(".").map(Number); process.exit(a>22||(a===22&&b>=20)?0:1)' \
    || die "Node.js >=22.20 is required (found $(node -v 2>/dev/null || echo unknown))"
  command -v npx >/dev/null 2>&1 || die "npx is required for npx skills"
fi

if [ "$TELEMETRY" -eq 0 ]; then
  export DISABLE_TELEMETRY=1
fi

# Keep installer logs readable in terminals and CI.
export NO_COLOR=1

echo "External skills manifest: $MANIFEST"
echo "CLI: $CLI"
echo

missing=0
found=0

while IFS=$'\t' read -r name repo ref version license requires why size; do
  [ -n "$name" ] || continue
  wanted "$name" || continue

  echo "=== ${name} ${version} (${license}) ==="
  echo "  repo:     ${repo}@${ref}"
  echo "  size:     ${size} MB"
  echo "  requires: ${requires}"
  echo "  why:      ${why}"

  if [ "$CHECK_ONLY" -eq 1 ]; then
    check_one "$name" || missing=1
    found=$((found + 1))
    echo
    continue
  fi

  if [ "$UPDATE" -eq 1 ]; then
    echo "  Updating ${name}..."
    if [ "$DRY_RUN" -eq 1 ]; then
      echo "  [dry-run] npx -y ${CLI} update ${name} -g -y"
    else
      npx -y "$CLI" update "$name" -g -y
      echo "  Review upstream changes, then bump ref/version in external-skills.json."
    fi
    found=$((found + 1))
    echo
    continue
  fi

  if [ "$ASSUME_YES" -eq 0 ] && [ "$DRY_RUN" -eq 0 ]; then
    read -r -p "  Install ${name}? [y/N] " answer
    case "$answer" in
      y|Y|yes|YES) ;;
      *) echo "  Skipped."; echo; continue ;;
    esac
  fi

  cmd=(npx -y "$CLI" add "${repo}@${ref}" --skill "$name" -g)
  agent_name=""
  for agent_name in "${AGENT_LIST[@]}"; do
    cmd+=(-a "$agent_name")
  done
  cmd+=(-y)
  [ "$COPY_MODE" -eq 1 ] && cmd+=(--copy)

  if [ "$DRY_RUN" -eq 1 ]; then
    echo "  Would run:"
    printf '  [dry-run]'
    printf ' %q' "${cmd[@]}"
    printf '\n'
  else
    echo "  Installing..."
    "${cmd[@]}"
    if [ -f "${AGENTS_DIR}/${name}/SKILL.md" ]; then
      echo "  ✓ installed to ${AGENTS_DIR}/${name}"
    else
      echo "  ! install finished but ${AGENTS_DIR}/${name}/SKILL.md was not found"
    fi
  fi
  found=$((found + 1))
  echo
done < <(python3 - "$MANIFEST" <<'PY'
import json, sys
with open(sys.argv[1], encoding="utf-8") as fh:
    manifest = json.load(fh)
for skill in manifest.get("skills", []):
    fields = [
        skill.get("name", ""),
        skill.get("repo", ""),
        skill.get("ref", ""),
        skill.get("version", ""),
        skill.get("license", ""),
        "; ".join(skill.get("requires", [])),
        skill.get("why", ""),
        str(skill.get("size_mb", "")),
    ]
    print("\t".join(fields))
PY
)

if [ "$CHECK_ONLY" -eq 1 ]; then
  if [ "$found" -eq 0 ]; then
    echo "No matching skills. Check --skill names against external-skills.json." >&2
    exit 1
  fi
  echo "Checked: ${found}"
  if [ "$missing" -ne 0 ]; then
    echo "Some skills are missing. Run ./scripts/install-external.sh to install them." >&2
    exit 1
  fi
  echo "All selected external skills are installed."
elif [ "$found" -eq 0 ]; then
  echo "No matching skills. Check --skill names against external-skills.json." >&2
  exit 1
fi
