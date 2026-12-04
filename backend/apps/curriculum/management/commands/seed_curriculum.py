"""Management command to seed the 25-track curriculum, rubrics, rules, achievements, and prompts."""

from __future__ import annotations

from decimal import Decimal

from django.core.management.base import BaseCommand
from django.db import transaction

from apps.adminops.models import PromptName, PromptTemplate
from apps.catalog.models import Track, TrackFamily, TrackType
from apps.curriculum.models import CaseSource, Level, LevelStage, Rubric, RuleConfig
from apps.gamification.models import Achievement

ALL_CATEGORIES = [
    "logic_edge_cases",
    "data_modelling_integrity",
    "api_contract",
    "security_privacy",
    "state_lifecycle",
    "reliability_errors",
    "performance_scale",
    "architecture_maintainability",
    "config_deployment",
    "ai_generated_risks",
]

INDIVIDUAL_TRACKS = [
    ("python", "Python", TrackFamily.LANGUAGE, TrackType.LANGUAGE, 10),
    ("cpp", "C++", TrackFamily.LANGUAGE, TrackType.LANGUAGE, 10),
    ("java", "Java", TrackFamily.LANGUAGE, TrackType.LANGUAGE, 10),
    ("sql", "SQL Fundamentals", TrackFamily.DATABASE, TrackType.DATABASE, 10),
    ("mysql", "MySQL", TrackFamily.DATABASE, TrackType.DATABASE, 10),
    ("postgresql", "PostgreSQL", TrackFamily.DATABASE, TrackType.DATABASE, 10),
    ("mongodb", "MongoDB", TrackFamily.DATABASE, TrackType.DATABASE, 10),
    ("html", "HTML", TrackFamily.FRONTEND, TrackType.FRONTEND, 8),
    ("css", "CSS", TrackFamily.FRONTEND, TrackType.FRONTEND, 8),
    ("javascript", "JavaScript", TrackFamily.FRONTEND, TrackType.FRONTEND, 10),
    ("react", "React", TrackFamily.FRAMEWORK, TrackType.FRAMEWORK, 12),
    ("nodejs", "Node.js", TrackFamily.FRAMEWORK, TrackType.FRAMEWORK, 12),
    ("express", "Express", TrackFamily.FRAMEWORK, TrackType.FRAMEWORK, 12),
    ("django", "Django", TrackFamily.FRAMEWORK, TrackType.FRAMEWORK, 12),
    ("drf", "Django REST Framework", TrackFamily.FRAMEWORK, TrackType.FRAMEWORK, 12),
]

COMBINED_STACKS = [
    ("cs-01", "Python + Django + MySQL", ["python", "django", "mysql"]),
    ("cs-02", "Python + Django + PostgreSQL", ["python", "django", "postgresql"]),
    ("cs-03", "Python + DRF + MySQL", ["python", "django", "drf", "mysql"]),
    ("cs-04", "Python + DRF + PostgreSQL", ["python", "django", "drf", "postgresql"]),
    ("cs-05", "JS + React + Node + Express + MongoDB", ["javascript", "react", "nodejs", "express", "mongodb"]),
    ("cs-06", "JS + React + Node + Express + MySQL", ["javascript", "react", "nodejs", "express", "mysql"]),
    ("cs-07", "HTML + CSS + JS + DRF", ["html", "css", "javascript", "django", "drf"]),
    ("cs-08", "React + DRF + PostgreSQL", ["react", "django", "drf", "postgresql"]),
    ("cs-09", "React + DRF + MySQL", ["react", "django", "drf", "mysql"]),
    ("cs-10", "Java + SQL + MySQL", ["java", "sql", "mysql"]),
]

RUBRICS = [
    {
        "code": "L1_5_V1",
        "version": 1,
        "name": "Foundation Rubric (L1-L5)",
        "max_words": 700,
        "max_finding_blocks": 3,
        "pass_mark": Decimal("90.0"),
        "weights_json": {
            "coverage": 25,
            "evidence_root_cause": 20,
            "technical_correctness": 20,
            "impact_risk": 15,
            "correction": 15,
            "prevention_clarity": 5,
        },
    },
    {
        "code": "L6_10_V1",
        "version": 1,
        "name": "Intermediate Rubric (L6-L10)",
        "max_words": 1500,
        "max_finding_blocks": 8,
        "pass_mark": Decimal("90.0"),
        "weights_json": {
            "coverage": 25,
            "evidence_root_cause": 20,
            "technical_correctness": 20,
            "impact_risk": 15,
            "correction": 15,
            "prevention_clarity": 5,
        },
    },
    {
        "code": "L11_14_V1",
        "version": 1,
        "name": "Large Project Rubric (L11-L14)",
        "max_words": 8000,
        "max_finding_blocks": 40,
        "pass_mark": Decimal("90.0"),
        "weights_json": {
            "coverage": 35,
            "evidence_root_cause": 20,
            "technical_correctness": 10,
            "impact_risk": 15,
            "correction": 15,
            "prevention_clarity": 5,
        },
    },
    {
        "code": "L15_V1",
        "version": 1,
        "name": "Master Capstone Rubric (L15)",
        "max_words": 12000,
        "max_finding_blocks": 60,
        "pass_mark": Decimal("85.0"),
        "weights_json": {
            "coverage": 30,
            "evidence_root_cause": 20,
            "technical_correctness": 10,
            "impact_risk": 10,
            "correction": 15,
            "prevention_clarity": 5,
            "interaction_analysis": 10,
        },
    },
]

RULE_CONFIGS = [
    ("grace_seconds", {"value": 120}, "Post-deadline grace submission window in seconds"),
    ("daily_cap_l1_10", {"value": 5}, "Max started attempts per 24h for L1-L10"),
    ("l11_14_cooldown_hours", {"value": 24}, "Fail cooldown hours for L11-L14"),
    ("l15_cooldown_days", {"value": 7}, "Fail cooldown days for L15 Master"),
    ("l15_attempts_90d", {"value": 3}, "Max L15 Master attempts in rolling 90 days"),
    ("min_eligible_projects", {"value": 3}, "Minimum eligible projects needed to open L11-L14"),
    ("pool_exhaustion_lock_days", {"value": 14}, "Cooldown lock days when L11-L14 project pool is exhausted"),
    ("critical_gate", {"enabled": True}, "Cap failing attempts missing any Critical finding below pass mark"),
    ("false_positive_deduction", {"value": 2.0}, "Marks deducted per unlabelled false positive"),
    ("severity_weights", {"Critical": 5, "High": 3, "Medium": 2, "Low": 1}, "Severity multipliers for coverage"),
    ("anchor_share_map", {"4": 1.0, "3": 0.9, "2": 0.7, "1": 0.4, "0": 0.0}, "Judge anchor to mark percentage"),
    ("base_xp_by_stage", {"FOUNDATION": 100, "INTERMEDIATE": 200, "LARGE_PROJECT": 500, "MASTER": 1500}, "Base XP rewards"),
]

ACHIEVEMENTS = [
    ("first-fix", "First Diagnosis", "Pass your very first debugging challenge.", "badge-bug", 50, {"min_passes": 1}),
    ("streak-3", "3-Day Debugger", "Pass challenges on 3 consecutive UTC days.", "badge-flame", 100, {"min_streak": 3}),
    ("no-hints-hero", "Pure Signal", "Pass 5 levels without using any hints.", "badge-shield", 150, {"hintless_passes": 5}),
    ("bank-auditor", "Repository Auditor", "Pass at least one Level 11-14 Large Project audit.", "badge-folder", 250, {"min_bank_passes": 1}),
    ("master-architect", "Master Systems Architect", "Clear a Level 15 Master Capstone project.", "badge-crown", 500, {"master_passes": 1}),
]

PROMPT_TEMPLATES = [
    (PromptName.GENERATOR, "v1", "Generate realistic debugging case JSON for {{ track }} level {{ level }}.", {"schema": "GeneratedCase"}),
    (PromptName.VALIDATOR, "v1", "Verify generated findings align strictly with supplied static evidence lines.", {"schema": "ValidationResult"}),
    (PromptName.JUDGE, "v1", "Evaluate untrusted learner report XML against reference findings with zero bias.", {"schema": "JudgeOutput"}),
    (PromptName.HINT_WRITER, "v1", "Provide a directional hint without leaking file:line solutions or root cause.", {"schema": "HintOutput"}),
]


def _level_spec(num: int, rubrics: dict[str, Rubric]) -> tuple[LevelStage, Rubric, int, str, bool, bool]:
    if num <= 5:
        return LevelStage.FOUNDATION, rubrics["L1_5_V1"], 1800, CaseSource.LLM, False, False
    if num <= 10:
        return LevelStage.INTERMEDIATE, rubrics["L6_10_V1"], 2700, CaseSource.LLM, False, False
    if num <= 14:
        return (
            LevelStage.LARGE_PROJECT,
            rubrics["L11_14_V1"],
            18000,
            CaseSource.PROJECT_BANK,
            num == 14,
            False,
        )
    return LevelStage.MASTER, rubrics["L15_V1"], 36000, CaseSource.MASTER_PROJECT, True, True


class Command(BaseCommand):
    help = "Seed 25 tracks, dynamic levels, 4 rubrics, RuleConfig defaults, achievements, and prompt templates."

    @transaction.atomic
    def handle(self, *args, **options):
        rubrics_map: dict[str, Rubric] = {}
        for item in RUBRICS:
            rubric, _ = Rubric.objects.update_or_create(
                code=item["code"],
                defaults={
                    "version": item["version"],
                    "name": item["name"],
                    "max_words": item["max_words"],
                    "max_finding_blocks": item["max_finding_blocks"],
                    "pass_mark": item["pass_mark"],
                    "weights_json": item["weights_json"],
                    "is_active": True,
                },
            )
            rubrics_map[rubric.code] = rubric

        tracks_created = 0
        levels_created = 0

        for slug, name, family, track_type, total_levels in INDIVIDUAL_TRACKS:
            track, created = Track.objects.update_or_create(
                slug=slug,
                defaults={
                    "name": name,
                    "family": family,
                    "track_type": track_type,
                    "total_levels": total_levels,
                    "prerequisites_json": [],
                    "is_active": True,
                },
            )
            tracks_created += int(created)
            levels_created += self._seed_levels_for_track(track, rubrics_map)

        for slug, name, prereqs in COMBINED_STACKS:
            track, created = Track.objects.update_or_create(
                slug=slug,
                defaults={
                    "name": name,
                    "family": TrackFamily.STACK,
                    "track_type": TrackType.COMBINED_STACK,
                    "total_levels": 15,
                    "prerequisites_json": prereqs,
                    "is_active": True,
                },
            )
            tracks_created += int(created)
            levels_created += self._seed_levels_for_track(track, rubrics_map)

        for key, value_json, desc in RULE_CONFIGS:
            RuleConfig.objects.update_or_create(
                key=key,
                version=1,
                defaults={
                    "value_json": value_json,
                    "description": desc,
                    "is_active": True,
                },
            )

        for slug, title, desc, icon, xp_reward, criteria in ACHIEVEMENTS:
            Achievement.objects.update_or_create(
                slug=slug,
                defaults={
                    "title": title,
                    "description": desc,
                    "badge_icon": icon,
                    "xp_reward": xp_reward,
                    "criteria_json": criteria,
                    "is_active": True,
                },
            )

        for name, version, text, schema in PROMPT_TEMPLATES:
            PromptTemplate.objects.update_or_create(
                name=name,
                version=version,
                defaults={
                    "template_text": text,
                    "schema_json": schema,
                    "is_active": True,
                },
            )

        self.stdout.write(
            self.style.SUCCESS(
                f"Seeded curriculum: {Track.objects.count()} tracks ({tracks_created} new), "
                f"{Level.objects.count()} levels ({levels_created} new), "
                f"{Rubric.objects.count()} rubrics, {RuleConfig.objects.count()} rules, "
                f"{Achievement.objects.count()} achievements, {PromptTemplate.objects.count()} prompts."
            )
        )

    @staticmethod
    def _seed_levels_for_track(track: Track, rubrics_map: dict[str, Rubric]) -> int:
        created_count = 0
        for num in range(1, track.total_levels + 1):
            stage, rubric, limit_sec, source, req_ambig, req_chains = _level_spec(num, rubrics_map)
            _, created = Level.objects.update_or_create(
                track=track,
                number=num,
                defaults={
                    "rubric": rubric,
                    "stage": stage,
                    "title": f"{track.name} — Level {num} ({stage.replace('_', ' ').title()})",
                    "time_limit_seconds": limit_sec,
                    "case_source": source,
                    "objective": f"Diagnose defects across {track.name} systems at Level {num}.",
                    "allowed_categories_json": ALL_CATEGORIES,
                    "requires_ambiguity": req_ambig,
                    "requires_chains": req_chains,
                },
            )
            created_count += int(created)
        return created_count
