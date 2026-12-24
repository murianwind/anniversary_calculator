"""의존성 버전 테스트.

Feature: manifest.json의 런타임 의존성은 Dependabot이 갱신을 알릴 수 있게 requirements_test.txt에 같은 버전으로 둔다
  Dependabot은 manifest.json을 읽지 못하므로 requirements_test.txt의 같은 버전을 올린다.
  두 곳이 어긋나면 이 테스트가 실패해, 갱신 PR에서 manifest.json도 함께 올리게 한다.
  HA 테스트 도구(pytest-homeassistant)는 상한 없이 늘 최신을 받으므로 Dependabot이 올리지 않는다.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
REQUIREMENTS_TEST = ROOT / "requirements_test.txt"
MANIFEST = ROOT / "custom_components" / "anniversary_calculator" / "manifest.json"
DEPENDABOT = ROOT / ".github" / "dependabot.yml"


def _requirement_lines(path: Path) -> list[str]:
    """주석과 빈 줄을 뺀 요구사항 줄 (줄 끝 주석도 뺀다)."""
    lines = (line.split("#", 1)[0].strip() for line in path.read_text(encoding="utf-8").splitlines())
    return [line for line in lines if line]


def _name(requirement: str) -> str:
    """요구사항의 패키지 이름을 PEP 503 방식으로 정규화한다 (_, -, . 은 같게, 소문자)."""
    name = re.split(r"[=<>!~\[;\s]", requirement, maxsplit=1)[0]
    return re.sub(r"[-_.]+", "-", name).lower()


def _mismatched(manifest_requirements: list[str], test_requirements: list[str]) -> list[str]:
    """manifest의 요구사항 중 requirements_test.txt에 같은 줄로 없는 것."""
    by_name = {_name(line): line for line in test_requirements}
    return [req for req in manifest_requirements if by_name.get(_name(req)) != req]


def test_manifest_requirements_match_test_requirements():
    # Given manifest.json의 런타임 요구사항은
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    # Then requirements_test.txt에 같은 버전으로 적혀 있다
    assert _mismatched(manifest["requirements"], _requirement_lines(REQUIREMENTS_TEST)) == []


def test_version_mismatch_is_detected():
    # Given 같은 패키지의 버전만 다르거나 빠져 있으면 Then 불일치로 잡는다
    assert _mismatched(["korean-lunar-calendar==0.3.1"], ["korean_lunar_calendar==0.3.2"]) == [
        "korean-lunar-calendar==0.3.1"
    ]
    assert _mismatched(["korean-lunar-calendar==0.3.1"], []) == ["korean-lunar-calendar==0.3.1"]


def test_dependabot_does_not_update_ha_test_tool():
    # Given Dependabot 설정의 pip 항목은
    config = yaml.safe_load(DEPENDABOT.read_text(encoding="utf-8"))
    update = next(u for u in config["updates"] if u["package-ecosystem"] == "pip")
    # Then 추가 묶음 표기(pytest-homeassistant[bluetooth])까지 맞는 이름으로 HA 테스트 도구를 뺀다
    assert {"dependency-name": "pytest-homeassistant*"} in update.get("ignore", [])
