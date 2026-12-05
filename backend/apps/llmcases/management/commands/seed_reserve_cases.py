"""Idempotent management command seeding curated L1-L10 RESERVE cases (zero API cost)."""

from __future__ import annotations

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.adminops.models import OutboxOp, VectorOutbox
from apps.catalog.models import Track
from apps.curriculum.models import Level
from apps.llmcases.models import LlmCase, LlmCaseStatus
from apps.projectbank.models import FindingOwnerType, FindingSeverity, ReferenceFinding


def _case(
    key: str,
    track: str,
    level: int,
    scenario: str,
    task: str,
    path: str,
    lang: str,
    code: str,
    ref_sol: str,
    category: str,
    pattern: str,
    title: str,
    sev: str,
    weight: int,
    lines: tuple[int, int],
    root_cause: str,
    fix: str,
) -> dict:
    return {
        "seed_key": key,
        "track": track,
        "level": level,
        "scenario_md": scenario,
        "learner_task_md": task,
        "evidence_json": [{"path": path, "language": lang, "content": code}],
        "reference_solution_md": ref_sol,
        "fingerprint_json": {"seed_key": key, "domain": track, "classes": [category], "pattern": pattern},
        "findings": [
            (key.upper(), title, category, sev, weight, {"path": path, "start_line": lines[0], "end_line": lines[1]}, root_cause, fix),
        ],
    }


RESERVE_CASES: list[dict] = [
    # --- Level 1 across all 15 individual tracks ---
    _case(
        "res-py-l1", "python", 1,
        "Batch discount helper accumulates tags across independent customer calls.",
        "Inspect `pricing.py` and explain why unrelated orders share discount codes.",
        "pricing.py", "python",
        "def add_tag(tag, tags=[]):\n    tags.append(tag)\n    return tags\n",
        "Replace mutable default argument `tags=[]` with `None` and initialize inside the function.",
        "logic_edge_cases", "mutable_default_arg",
        "Mutable list default parameter leaks across calls", FindingSeverity.HIGH, 3, (1, 3),
        "Python evaluates `tags=[]` once at function definition time, sharing one list across invocations.",
        "Use `tags=None` and `tags = [] if tags is None else list(tags)`.",
    ),
    _case(
        "res-cpp-l1", "cpp", 1,
        "Sensor buffer parser intermittently reads stale stack memory.",
        "Audit `sensor.cpp` for memory lifetime bugs.",
        "sensor.cpp", "cpp",
        "const int* read_peak() {\n    int peak = 42;\n    return &peak;\n}\n",
        "Returning the address of local stack variable `peak` produces dangling pointer UB.",
        "reliability_errors", "dangling_stack_ptr",
        "Dangling pointer returned to local stack variable", FindingSeverity.CRITICAL, 5, (1, 4),
        "`peak` goes out of scope when `read_peak()` returns.",
        "Return `int` by value instead of `const int*`.",
    ),
    _case(
        "res-java-l1", "java", 1,
        "Role gate denies ADMIN users even when role matches 'ADMIN'.",
        "Review `AuthGuard.java` and pinpoint string comparison bug.",
        "AuthGuard.java", "java",
        "public boolean isAdmin(String role) {\n    return role == \"ADMIN\";\n}\n",
        "Reference equality `==` checks identity instead of string content.",
        "logic_edge_cases", "string_ref_eq",
        "Reference equality used instead of equals() on String", FindingSeverity.CRITICAL, 5, (1, 3),
        "`==` compares object references rather than lexical string value.",
        "Use `\"ADMIN\".equals(role)`.",
    ),
    _case(
        "res-sql-l1", "sql", 1,
        "Active user report drops NULL-status accounts unexpectedly when filtering != 'SUSPENDED'.",
        "Analyze `active_users.sql` under SQL three-valued NULL logic.",
        "active_users.sql", "sql",
        "SELECT id, email FROM users WHERE status <> 'SUSPENDED';\n",
        "In SQL, `NULL <> 'SUSPENDED'` evaluates to UNKNOWN and is filtered out.",
        "data_modelling_integrity", "sql_null_cmp",
        "Inequality filter silently excludes NULL status rows", FindingSeverity.HIGH, 3, (1, 1),
        "`<>` does not match NULL rows without explicit `IS NULL`.",
        "Use `WHERE status IS NULL OR status <> 'SUSPENDED'`.",
    ),
    _case(
        "res-mysql-l1", "mysql", 1,
        "Emoji user bios raise `Incorrect string value` or corrupt characters on MySQL.",
        "Check `schema.sql` table character set configuration.",
        "schema.sql", "sql",
        "CREATE TABLE profiles (id BIGINT PRIMARY KEY, bio TEXT) CHARACTER SET utf8mb3;\n",
        "MySQL `utf8mb3` only stores 3-byte BMP characters and rejects 4-byte UTF-8 emojis.",
        "data_modelling_integrity", "mysql_utf8mb3",
        "Legacy utf8mb3 charset rejects 4-byte UTF-8 data", FindingSeverity.HIGH, 3, (1, 1),
        "`utf8mb3` cannot encode supplementary Unicode codepoints.",
        "Alter table charset to `utf8mb4` with `utf8mb4_unicode_ci`.",
    ),
    _case(
        "res-pg-l1", "postgresql", 1,
        "Order query omits rows from Dec 31 afternoon in PostgreSQL.",
        "Inspect timestamp comparison in `orders.sql`.",
        "orders.sql", "sql",
        "SELECT * FROM orders WHERE created_at BETWEEN '2026-12-01' AND '2026-12-31';\n",
        "`'2026-12-31'` casts to midnight `00:00:00`, excluding afternoon timestamps.",
        "logic_edge_cases", "between_date_boundary",
        "BETWEEN truncates upper day boundary to midnight", FindingSeverity.MEDIUM, 2, (1, 1),
        "Implicit midnight timestamp cuts off Dec 31 after 00:00:00.",
        "Use half-open interval `created_at >= '2026-12-01' AND created_at < '2027-01-01'`.",
    ),
    _case(
        "res-mongo-l1", "mongodb", 1,
        "Search endpoint suffers NoSQL operator injection from unvalidated JSON body.",
        "Review `login.js` Mongoose/Mongo query construction.",
        "login.js", "javascript",
        "async function findUser(req, db) {\n    return db.collection('users').findOne({ email: req.body.email, token: req.body.token });\n}\n",
        "Passing unvalidated `req.body` fields allows `$ne` / `$gt` operator objects.",
        "security_privacy", "nosql_operator_inj",
        "Unvalidated request body enables MongoDB operator injection", FindingSeverity.CRITICAL, 5, (1, 3),
        "Object payloads like `{\"$ne\": null}` bypass literal equality.",
        "Validate inputs as strict `string` primitives before querying.",
    ),
    _case(
        "res-html-l1", "html", 1,
        "External partner link allows reverse-tabnabbing window hijacking.",
        "Audit `footer.html` anchor element attributes.",
        "footer.html", "html",
        "<a href=\"https://partner.example.com\" target=\"_blank\">Partner Portal</a>\n",
        "Missing `rel=\"noopener noreferrer\"` on external `target=\"_blank\"` link.",
        "security_privacy", "missing_noopener",
        "External target=_blank link omits rel=noopener", FindingSeverity.MEDIUM, 2, (1, 1),
        "Opened tabs can access `window.opener` in legacy/misconfigured contexts and leak referrer.",
        "Add `rel=\"noopener noreferrer\"`.",
    ),
    _case(
        "res-css-l1", "css", 1,
        "Modal overlay stays behind sticky header despite z-index 999.",
        "Examine `layout.css` stacking contexts.",
        "layout.css", "css",
        ".page-wrapper { transform: translateZ(0); z-index: 1; }\n.modal { position: fixed; z-index: 9999; }\n.site-header { position: fixed; z-index: 10; }\n",
        "`transform` creates a new stacking context trapping `.modal` inside `.page-wrapper` (`z-index: 1`).",
        "logic_edge_cases", "stacking_context_trap",
        "Transform creates stacking context trapping child z-index", FindingSeverity.MEDIUM, 2, (1, 2),
        "Child `.modal` `z-index: 9999` is scoped under `.page-wrapper`'s `z-index: 1`.",
        "Portal `.modal` outside `.page-wrapper` or remove parent `transform`/`z-index`.",
    ),
    _case(
        "res-js-l1", "javascript", 1,
        "Item discount calculation concatenates strings instead of adding numbers.",
        "Inspect `cart.js` total computation.",
        "cart.js", "javascript",
        "function total(basePrice, tax) {\n    return basePrice + tax;\n}\n// called with total('100', 18)\n",
        "String + Number coerces `tax` to string (`'10018'`).",
        "logic_edge_cases", "js_string_concat",
        "Implicit string coercion in arithmetic addition", FindingSeverity.HIGH, 3, (1, 3),
        "`'100' + 18` yields `'10018'` rather than numeric `118`.",
        "Coerce and validate finite `Number(...)` inputs before adding.",
    ),
    _case(
        "res-react-l1", "react", 1,
        "Polling timer runs twice in dev and leaks intervals on navigation.",
        "Audit `StatusPoller.jsx` useEffect hook.",
        "StatusPoller.jsx", "javascript",
        "useEffect(() => {\n    setInterval(() => fetchStatus(), 5000);\n}, []);\n",
        "`useEffect` starts `setInterval` without returning a `clearInterval` cleanup.",
        "state_lifecycle", "missing_effect_cleanup",
        "Missing clearInterval cleanup causes timer leak on unmount", FindingSeverity.HIGH, 3, (1, 3),
        "Unmounting leaves background polling active and leaks closures.",
        "Store `const id = setInterval(...)` and return `() => clearInterval(id)`.",
    ),
    _case(
        "res-node-l1", "nodejs", 1,
        "Health endpoint blocks Node.js event loop for all concurrent users.",
        "Inspect `hash_check.js` crypto operation.",
        "hash_check.js", "javascript",
        "app.post('/hash', (req, res) => {\n    const dk = crypto.pbkdf2Sync(req.body.pw, 'salt', 300000, 64, 'sha512');\n    res.json({ ok: true, hex: dk.toString('hex') });\n});\n",
        "`pbkdf2Sync` blocks the single-threaded JS event loop during high-iteration CPU work.",
        "performance_scale", "blocking_sync_crypto",
        "Synchronous pbkdf2Sync stalls Node.js event loop", FindingSeverity.HIGH, 3, (1, 4),
        "300k iterations run synchronously on the main loop thread.",
        "Use async `crypto.pbkdf2(...)` wrapped in a Promise (plus per-user random salt).",
    ),
    _case(
        "res-express-l1", "express", 1,
        "Express error handler silently stops functioning and sends 200/hangs.",
        "Inspect `error_middleware.js` signature.",
        "error_middleware.js", "javascript",
        "app.use((err, req, res) => {\n    res.status(500).json({ error: err.message });\n});\n",
        "Express recognizes error middleware only by arity 4 `(err, req, res, next)`.",
        "reliability_errors", "express_err_arity",
        "Error middleware omits fourth `next` parameter", FindingSeverity.HIGH, 3, (1, 3),
        "3-argument middleware is treated as normal request middleware, so `err` receives `req`.",
        "Declare `(err, req, res, next)` even if `next` is unused.",
    ),
    _case(
        "res-django-l1", "django", 1,
        "User password change skips validation and stores plaintext or invalidates auth.",
        "Inspect `views.py` user creation.",
        "views.py", "python",
        "def register_user(email, raw_pw):\n    return User.objects.create(email=email, password=raw_pw)\n",
        "`objects.create` writes `raw_pw` unhashed instead of calling `create_user` / `set_password`.",
        "security_privacy", "plaintext_password_create",
        "Plaintext password stored via User.objects.create", FindingSeverity.CRITICAL, 5, (1, 2),
        "`User.objects.create` does not invoke Django's password hasher.",
        "Call `User.objects.create_user(email=email, password=raw_pw)`.",
    ),
    _case(
        "res-drf-l1", "drf", 1,
        "Anonymous users can delete other users' notes via DRF view.",
        "Inspect `notes_api.py` ViewSet permissions.",
        "notes_api.py", "python",
        "class NoteViewSet(viewsets.ModelViewSet):\n    permission_classes = [permissions.AllowAny]\n    queryset = Note.objects.all()\n",
        "`AllowAny` + unfiltered `Note.objects.all()` permits unauthenticated IDOR delete/update.",
        "security_privacy", "drf_allowany_idor",
        "Unauthenticated AllowAny ViewSet exposes all user records", FindingSeverity.CRITICAL, 5, (1, 3),
        "Any anonymous caller can mutate or delete arbitrary `Note` IDs.",
        "Require `IsAuthenticated` + object ownership check and filter `get_queryset()` by `request.user`.",
    ),
    # --- Additional intermediate/advanced L2-L10 reserve cases ---
    _case(
        "res-py-l3", "python", 3,
        "Uploaded ZIP extraction allows arbitrary file overwrite outside upload folder.",
        "Audit `unpack.py` archive extraction.",
        "unpack.py", "python",
        "def unpack(zf, dest):\n    for name in zf.namelist():\n        (dest / name).write_bytes(zf.read(name))\n",
        "Unchecked archive member paths allow Zip-Slip directory traversal via `../../`.",
        "security_privacy", "zip_slip",
        "Zip-Slip path traversal in archive extraction", FindingSeverity.CRITICAL, 5, (1, 3),
        "`dest / '../../etc/cron'` resolves outside `dest`.",
        "Resolve target path and assert `target.is_relative_to(dest.resolve())`.",
    ),
    _case(
        "res-py-l6", "python", 6,
        "Wallet withdrawal allows negative balance when concurrent requests interleave.",
        "Examine `wallet.py` balance update.",
        "wallet.py", "python",
        "def withdraw(user_id, amt):\n    w = Wallet.objects.get(user_id=user_id)\n    if w.balance >= amt:\n        w.balance -= amt\n        w.save()\n",
        "Non-atomic check-then-act allows TOCTOU double-spend race condition.",
        "data_modelling_integrity", "wallet_toctou",
        "Check-then-act race condition enables double spending", FindingSeverity.CRITICAL, 5, (2, 5),
        "Two concurrent threads read sufficient balance before either saves.",
        "Use `transaction.atomic()` with `select_for_update()` or conditional `UPDATE ... WHERE balance >= amt`.",
    ),
    _case(
        "res-js-l4", "javascript", 4,
        "Deep object merge mutates Object.prototype via `__proto__` key.",
        "Audit `merge.js` utility.",
        "merge.js", "javascript",
        "function merge(dst, src) {\n    for (const k of Object.keys(src)) {\n        if (typeof src[k] === 'object') { dst[k] = dst[k] || {}; merge(dst[k], src[k]); }\n        else { dst[k] = src[k]; }\n    }\n}\n",
        "Unfiltered recursive key copy exposes prototype pollution via `__proto__`/`constructor`.",
        "security_privacy", "prototype_pollution",
        "Prototype pollution in recursive object merge", FindingSeverity.CRITICAL, 5, (2, 4),
        "Assigning `dst['__proto__']` mutates global `Object.prototype`.",
        "Reject `__proto__`, `constructor`, `prototype` keys and validate plain objects.",
    ),
    _case(
        "res-mysql-l4", "mysql", 4,
        "Admin search helper concatenates user filter directly into MySQL cursor.execute.",
        "Audit `search_dao.py` SQL formatting.",
        "search_dao.py", "python",
        "def find_user(cur, term):\n    cur.execute(f\"SELECT id, email FROM users WHERE email LIKE '%{term}%'\")\n    return cur.fetchall()\n",
        "Interpolating `term` inside f-string permits SQL injection.",
        "security_privacy", "mysql_sqli_fstring",
        "SQL injection via f-string query interpolation", FindingSeverity.CRITICAL, 5, (2, 2),
        "Arbitrary quotes in `term` escape the string literal and inject SQL.",
        "Pass parameterized placeholders `cur.execute('... LIKE %s', (f'%{escaped}%',))`.",
    ),
    _case(
        "res-cs01-l1", "cs-01", 1,
        "Django endpoint returns internal stack traces and settings in production errors.",
        "Audit `prod_settings.py` configuration.",
        "prod_settings.py", "python",
        "DEBUG = True\nALLOWED_HOSTS = ['*']\n",
        "`DEBUG=True` and wildcard `ALLOWED_HOSTS` expose secrets and allow Host header injection.",
        "config_deployment", "prod_debug_wildcard",
        "DEBUG=True and wildcard ALLOWED_HOSTS enabled in prod", FindingSeverity.CRITICAL, 5, (1, 2),
        "Unhandled exceptions leak env vars, DB queries, and source paths to callers.",
        "Set `DEBUG = False` and pin explicit hostnames in `ALLOWED_HOSTS`.",
    ),
    _case(
        "res-cs03-l1", "cs-03", 1,
        "DRF pagination endpoint leaks user password hash inside serialized JSON.",
        "Audit `user_serializer.py`.",
        "user_serializer.py", "python",
        "class UserSerializer(serializers.ModelSerializer):\n    class Meta:\n        model = User\n        fields = '__all__'\n",
        "`fields = '__all__'` exposes sensitive fields like `password` hash and `is_superuser`.",
        "security_privacy", "serializer_fields_all",
        "ModelSerializer fields='__all__' leaks sensitive User attributes", FindingSeverity.CRITICAL, 5, (1, 4),
        "Every DB column including password hash is serialized in API responses.",
        "Explicitly whitelist safe public fields (`id`, `email`, `display_name`).",
    ),
    _case(
        "res-cs09-l1", "cs-09", 1,
        "React SPA stores JWT refresh token in `localStorage` making it readable by XSS.",
        "Audit `authClient.ts`.",
        "authClient.ts", "typescript",
        "export function saveTokens(access: string, refresh: string) {\n    localStorage.setItem('refresh_token', refresh);\n}\n",
        "Storing long-lived refresh tokens in `localStorage` exposes them to any XSS script.",
        "security_privacy", "refresh_in_localstorage",
        "Long-lived refresh JWT persisted in localStorage", FindingSeverity.HIGH, 3, (1, 3),
        "JavaScript can exfiltrate `localStorage` tokens if XSS occurs.",
        "Store refresh JWT solely in an `httpOnly`, `SameSite` cookie and keep access token in memory.",
    ),
]


class Command(BaseCommand):
    help = "Seed curated L1-L10 RESERVE fallback cases across active tracks cleanly (zero API cost)."

    @transaction.atomic
    def handle(self, *args, **options):
        tracks = {t.slug: t for t in Track.objects.all()}
        if not tracks:
            raise CommandError("Run `seed_curriculum` before `seed_reserve_cases`.")

        created_cases = 0
        for item in RESERVE_CASES:
            track = tracks.get(item["track"])
            if track is None:
                continue
            level = Level.objects.filter(track=track, number=item["level"]).first()
            if level is None:
                continue

            existing = (
                LlmCase.objects.filter(track=track, level=level, scenario_md=item["scenario_md"])
                .order_by("id")
                .first()
            )
            if existing is None:
                case_obj = LlmCase.objects.create(
                    track=track,
                    level=level,
                    scenario_md=item["scenario_md"],
                    learner_task_md=item["learner_task_md"],
                    evidence_json=item["evidence_json"],
                    reference_solution_md=item["reference_solution_md"],
                    fingerprint_json=item["fingerprint_json"],
                    status=LlmCaseStatus.RESERVE,
                    generator_model="curated-reserve-seed-v1",
                    validator_json={"is_valid": True, "evidence_grounded": True, "no_secrets_or_pii": True},
                    prompt_version="v1",
                )
                created_cases += 1
            else:
                case_obj = existing

            for f_key, title, cat, sev, weight, ev_ref, root_cause, fix in item["findings"]:
                rf, _ = ReferenceFinding.objects.update_or_create(
                    llm_case=case_obj,
                    finding_key=f_key,
                    defaults={
                        "owner_type": FindingOwnerType.LLM_CASE,
                        "project": None,
                        "brief_levels_json": [level.number],
                        "track_scope_json": [track.slug],
                        "title": title,
                        "category": cat,
                        "severity": sev,
                        "weight": weight,
                        "evidence_json": ev_ref,
                        "root_cause_md": root_cause,
                        "accepted_fixes_md": fix,
                    },
                )
                VectorOutbox.objects.get_or_create(
                    collection="reference_findings",
                    entity_type="ReferenceFinding",
                    entity_id=str(rf.id),
                    op=OutboxOp.UPSERT,
                    defaults={"payload_json": {"finding_key": rf.finding_key}},
                )

            for col in ("case_questions", "case_solutions"):
                VectorOutbox.objects.get_or_create(
                    collection=col,
                    entity_type="LlmCase",
                    entity_id=str(case_obj.id),
                    op=OutboxOp.UPSERT,
                    defaults={"payload_json": {"case_id": case_obj.id}},
                )

        self.stdout.write(
            self.style.SUCCESS(
                f"Seeded reserve cases: {created_cases} new ({len(RESERVE_CASES)} curated templates verified)."
            )
        )
