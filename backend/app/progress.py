"""Durable, cross-session student progress and versioned BKT replay.

All write helpers expect the caller's open transaction.  The advisory lock key
matches ``tutor_service`` so a skill update is serialized across sessions.
"""
from __future__ import annotations

import hashlib
import math
from collections import defaultdict
from collections.abc import Mapping

from psycopg.types.json import Jsonb

from app import knowledge
from app.agent.decision import Hypothesis, SkillState


def _lock(connection, student_id: str, skill_id: str) -> None:
    key = int.from_bytes(hashlib.sha256(
        f"knowledge:{student_id}:{skill_id}".encode("utf-8")
    ).digest()[:8], "big", signed=True)
    connection.execute("SELECT pg_advisory_xact_lock(%s)", (key,))


def _filter(skill_ids):
    if skill_ids is None:
        return None
    return list(dict.fromkeys(skill_ids))


def load_student_skills(connection, student_id, skill_ids=None) -> list[SkillState]:
    """Load current progress, falling back to the legacy knowledge_states table."""
    selected = _filter(skill_ids)
    progress_rows = connection.execute(
        """SELECT * FROM student_skill_progress
           WHERE student_id=%s AND (%s::text[] IS NULL OR skill_id=ANY(%s))
           ORDER BY skill_id""",
        (student_id, selected, selected),
    ).fetchall()
    legacy_rows = connection.execute(
        """SELECT k.* FROM knowledge_states k
           LEFT JOIN student_skill_progress p
             ON p.student_id=k.student_id AND p.skill_id=k.skill_id
           WHERE k.student_id=%s AND p.student_id IS NULL
             AND (%s::text[] IS NULL OR k.skill_id=ANY(%s))
           ORDER BY k.skill_id""",
        (student_id, selected, selected),
    ).fetchall()

    rows = {row["skill_id"]: row for row in progress_rows}
    legacy = {row["skill_id"]: row for row in legacy_rows}
    all_ids = list(rows) + [skill for skill in legacy if skill not in rows]
    history: dict[str, list[bool]] = defaultdict(list)
    if all_ids:
        observations = connection.execute(
            """SELECT skill_id,correct FROM observations
               WHERE student_id=%s AND skill_id=ANY(%s)
               ORDER BY created_at,observation_id""",
            (student_id, all_ids),
        ).fetchall()
        for item in observations:
            history[item["skill_id"]].append(bool(item["correct"]))

    result = []
    for skill_id in all_ids:
        row = rows.get(skill_id)
        old = legacy.get(skill_id)
        # Prefer the observation ledger when present. Keep compatibility with
        # older callers/data that update the materialized progress row without
        # creating an observation row.
        recent = history[skill_id][-5:] if history[skill_id] else (
            list(row["recent_independent"] or [])[-5:] if row else []
        )
        mastery = row["mastery"] if row else old["mastery"]
        count = (len(history[skill_id]) or row["independent_observations"]) if row else old["evidence_count"]
        result.append(SkillState(
            skill_id=skill_id,
            p_mastery=mastery,
            independent_observations=count,
            recent_independent=recent[-5:],
            assisted_correct=row["assisted_correct"] if row else 0,
            parameter_version=row["parameter_version"] if row else old["parameter_version"],
        ))
    return result


def load_student_hypotheses(connection, student_id, skill_ids=None) -> list[Hypothesis]:
    selected = _filter(skill_ids)
    rows = connection.execute(
        """SELECT hypothesis_id,skill_id,misconception_id,status,evidence_ids
           FROM student_hypotheses WHERE student_id=%s
             AND (%s::text[] IS NULL OR skill_id=ANY(%s))
           ORDER BY updated_at,hypothesis_id""",
        (student_id, selected, selected),
    ).fetchall()
    result = []
    for row in rows:
        evidence_ids = row["evidence_ids"] or []
        if isinstance(evidence_ids, Mapping):
            evidence_ids = evidence_ids.get("evidence_ids", [])
        if not evidence_ids:
            continue  # Hypothesis contract requires at least one evidence reference.
        result.append(Hypothesis(
            hypothesis_id=row["hypothesis_id"], skill_id=row["skill_id"],
            misconception_id=row["misconception_id"], status=row["status"],
            evidence_ids=[str(value) for value in evidence_ids],
        ))
    return result


def load_attempted_problem_ids(connection, student_id) -> list[str]:
    rows = connection.execute(
        """SELECT problem_id,min(created_at) AS first_seen,min(ordinal) AS first_ordinal
           FROM opportunities WHERE student_id=%s
           GROUP BY problem_id ORDER BY first_seen,first_ordinal,problem_id""",
        (student_id,),
    ).fetchall()
    return [row["problem_id"] for row in rows]


def load_agent_initial_progress(connection, student_id) -> dict:
    return {
        "skills": load_student_skills(connection, student_id),
        "hypotheses": load_student_hypotheses(connection, student_id),
        "attempted_problem_ids": load_attempted_problem_ids(connection, student_id),
    }


def parameters_for(connection, skill_id, parameter_version=None):
    """Read a registered skill row, preferring it to the registered default row."""
    version = parameter_version or knowledge.VERSION
    rows = connection.execute(
        """SELECT parameter_version,prior,learn,guess,slip,forget,source_type,
                  source_description,limitations,metadata
           FROM bkt_parameter_versions
           WHERE parameter_version=%s AND skill_id IN (%s,'__default__')
           ORDER BY CASE WHEN skill_id=%s THEN 0 ELSE 1 END LIMIT 1""",
        (version, skill_id, skill_id),
    ).fetchone()
    if rows is None:
        if version == knowledge.VERSION:
            return knowledge.parameters_for(skill_id)
        raise ValueError(f"No BKT parameters registered for {skill_id} at {version}")
    return knowledge._validated_parameter_row(rows, version=rows["parameter_version"])


def _progress_row(connection, student_id, skill_id):
    return connection.execute(
        """SELECT * FROM student_skill_progress
           WHERE student_id=%s AND skill_id=%s FOR UPDATE""",
        (student_id, skill_id),
    ).fetchone()


def _recent_observations(connection, student_id, skill_id):
    rows = connection.execute(
        """SELECT correct FROM observations
           WHERE student_id=%s AND skill_id=%s
           ORDER BY created_at DESC,observation_id DESC LIMIT 5""",
        (student_id, skill_id),
    ).fetchall()
    return [bool(row["correct"]) for row in reversed(rows)]


def sync_knowledge_progress(
    connection, student_id, skill_id, *, correct=None, assisted=False,
    params=None, observation_id=None, mastery_before=None, mastery_after=None,
    parameter_version=None,
):
    """Synchronize the BKT compatibility table and durable progress in one transaction.

    An assisted correct answer increments only ``assisted_correct``.  An
    independent observation advances both mastery stores and the five-result
    moving window. ``observation_id`` makes a repeated sync call idempotent.
    """
    if correct is None and not assisted:
        raise ValueError("supply an independent result or assisted=True")
    if correct is not None and not isinstance(correct, bool):
        raise ValueError("correct must be boolean or None")
    _lock(connection, student_id, skill_id)
    params = params or parameters_for(connection, skill_id, parameter_version)
    version = parameter_version or params["parameter_version"]
    if params["parameter_version"] != version:
        raise ValueError("Parameter version mismatch")

    state = connection.execute(
        "SELECT * FROM knowledge_states WHERE student_id=%s AND skill_id=%s FOR UPDATE",
        (student_id, skill_id),
    ).fetchone()
    saved = _progress_row(connection, student_id, skill_id)

    if assisted:
        if correct is not True:
            raise ValueError("assisted progress is recorded only for a correct answer")
        if saved and saved["last_observation_id"] == observation_id and observation_id is not None:
            return _as_progress_result(saved)
        initial_mastery = state["mastery"] if state else None
        independent_count = state["evidence_count"] if state else 0
        recent = list(saved["recent_independent"] or []) if saved else []
        if not recent and independent_count:
            recent = _recent_observations(connection, student_id, skill_id)
        assisted_count = (saved["assisted_correct"] if saved else 0) + 1
        connection.execute(
            """INSERT INTO student_skill_progress
               (student_id,skill_id,mastery,independent_observations,recent_independent,
                assisted_correct,parameter_version,last_observation_id,updated_at)
               VALUES (%s,%s,%s,%s,%s,%s,%s,%s,now())
               ON CONFLICT (student_id,skill_id) DO UPDATE SET
                 mastery=EXCLUDED.mastery,
                 independent_observations=EXCLUDED.independent_observations,
                 recent_independent=EXCLUDED.recent_independent,
                 assisted_correct=EXCLUDED.assisted_correct,
                 parameter_version=COALESCE(student_skill_progress.parameter_version,EXCLUDED.parameter_version),
                 updated_at=now()""",
            (student_id, skill_id, initial_mastery, independent_count, recent,
             assisted_count, state["parameter_version"] if state else version,
             saved["last_observation_id"] if saved else None),
        )
        return _as_progress_result(_progress_row(connection, student_id, skill_id))

    if state is None:
        connection.execute(
            """INSERT INTO knowledge_states(student_id,skill_id,mastery,evidence_count,parameter_version)
               VALUES (%s,%s,%s,0,%s) ON CONFLICT DO NOTHING""",
            (student_id, skill_id, params["prior"], version),
        )
        state = connection.execute(
            "SELECT * FROM knowledge_states WHERE student_id=%s AND skill_id=%s FOR UPDATE",
            (student_id, skill_id),
        ).fetchone()
    if state["parameter_version"] != version:
        raise ValueError("Parameter version migration required")
    if observation_id is not None and saved and saved["last_observation_id"] == observation_id:
        return _as_progress_result(saved)

    computed = knowledge.update(state["mastery"], correct, params)
    if mastery_before is not None and not math.isclose(
        float(mastery_before), computed["mastery_before"], rel_tol=0, abs_tol=1e-12
    ):
        raise ValueError("Provided mastery_before differs from the locked BKT state")
    if mastery_after is not None and not math.isclose(
        float(mastery_after), computed["mastery_after"], rel_tol=0, abs_tol=1e-12
    ):
        raise ValueError("Provided mastery_after differs from the BKT update")
    count = state["evidence_count"] + 1
    connection.execute(
        """UPDATE knowledge_states SET mastery=%s,evidence_count=%s,parameter_version=%s
           WHERE student_id=%s AND skill_id=%s""",
        (computed["mastery_after"], count, version, student_id, skill_id),
    )
    if observation_id is not None:
        recent = _recent_observations(connection, student_id, skill_id)
    else:
        previous = list(saved["recent_independent"] or []) if saved else []
        recent = (previous + [correct])[-5:]
    assisted_count = saved["assisted_correct"] if saved else 0
    connection.execute(
        """INSERT INTO student_skill_progress
           (student_id,skill_id,mastery,independent_observations,recent_independent,
            assisted_correct,parameter_version,last_observation_id,updated_at)
           VALUES (%s,%s,%s,%s,%s,%s,%s,%s,now())
           ON CONFLICT (student_id,skill_id) DO UPDATE SET
             mastery=EXCLUDED.mastery,
             independent_observations=EXCLUDED.independent_observations,
             recent_independent=EXCLUDED.recent_independent,
             assisted_correct=EXCLUDED.assisted_correct,
             parameter_version=EXCLUDED.parameter_version,
             last_observation_id=COALESCE(EXCLUDED.last_observation_id,student_skill_progress.last_observation_id),
             updated_at=now()""",
        (student_id, skill_id, computed["mastery_after"], count, recent,
         assisted_count, version, observation_id),
    )
    return {
        **computed, "evidence_count": count, "parameter_version": version,
        "recent_independent": recent, "assisted_correct": assisted_count,
    }


def _as_progress_result(row):
    if row is None:
        return None
    return {
        "mastery_after": row["mastery"],
        "evidence_count": row["independent_observations"],
        "recent_independent": list(row["recent_independent"] or []),
        "assisted_correct": row["assisted_correct"],
        "parameter_version": row["parameter_version"],
    }


def sync_hypotheses(connection, student_id, hypotheses):
    """Upsert Agent hypotheses. Missing hypotheses are retained as history."""
    values = hypotheses or []
    for hypothesis in values:
        if isinstance(hypothesis, Mapping):
            item = hypothesis
        else:
            item = hypothesis.model_dump(mode="json")
        evidence_ids = item.get("evidence_ids", [])
        if not evidence_ids:
            continue
        connection.execute(
            """INSERT INTO student_hypotheses
               (student_id,hypothesis_id,skill_id,misconception_id,status,evidence_ids,updated_at)
               VALUES (%s,%s,%s,%s,%s,%s,now())
               ON CONFLICT (student_id,skill_id,misconception_id) DO UPDATE SET
                 hypothesis_id=EXCLUDED.hypothesis_id,status=EXCLUDED.status,
                 evidence_ids=EXCLUDED.evidence_ids,updated_at=now()""",
            (student_id, item["hypothesis_id"], item["skill_id"],
             item["misconception_id"], item["status"], Jsonb(list(evidence_ids))),
        )
    return len(values)


def replay_skill_mastery(connection, student_id, skill_id, target_parameter_version):
    """Replay the immutable correct/incorrect evidence under one registered version."""
    _lock(connection, student_id, skill_id)
    params = parameters_for(connection, skill_id, target_parameter_version)
    observations = connection.execute(
        """SELECT e.observation_id,e.correct FROM observations e
           WHERE e.student_id=%s AND e.skill_id=%s
           ORDER BY e.created_at,e.observation_id FOR UPDATE""",
        (student_id, skill_id),
    ).fetchall()
    mastery = params["prior"]
    before_rows = []
    for count, observation in enumerate(observations, start=1):
        values = knowledge.update(mastery, bool(observation["correct"]), params)
        before_rows.append((observation, values, count))
        mastery = values["mastery_after"]

    for observation, values, count in before_rows:
        connection.execute(
            """UPDATE observations SET prediction_before=%s,mastery_before=%s,
                 mastery_after=%s,parameter_version=%s WHERE observation_id=%s""",
            (values["prediction_before"], values["mastery_before"],
             values["mastery_after"], target_parameter_version, observation["observation_id"]),
        )
        connection.execute(
            """UPDATE mastery_history SET state_before=%s,state_after=%s
               WHERE observation_id=%s""",
            (Jsonb({"mastery": values["mastery_before"], "evidence_count": count - 1,
                    "parameter_version": target_parameter_version}),
             Jsonb({"mastery": values["mastery_after"], "evidence_count": count,
                    "parameter_version": target_parameter_version}),
             observation["observation_id"]),
        )

    saved = _progress_row(connection, student_id, skill_id)
    assisted_count = saved["assisted_correct"] if saved else 0
    recent = [bool(row["correct"]) for row, _, _ in before_rows[-5:]]
    if before_rows:
        connection.execute(
            """INSERT INTO knowledge_states(student_id,skill_id,mastery,evidence_count,parameter_version)
               VALUES (%s,%s,%s,%s,%s)
               ON CONFLICT (student_id,skill_id) DO UPDATE SET
                 mastery=EXCLUDED.mastery,evidence_count=EXCLUDED.evidence_count,
                 parameter_version=EXCLUDED.parameter_version""",
            (student_id, skill_id, mastery, len(before_rows), target_parameter_version),
        )
        last_observation_id = before_rows[-1][0]["observation_id"]
        connection.execute(
            """INSERT INTO student_skill_progress
               (student_id,skill_id,mastery,independent_observations,recent_independent,
                assisted_correct,parameter_version,last_observation_id,updated_at)
               VALUES (%s,%s,%s,%s,%s,%s,%s,%s,now())
               ON CONFLICT (student_id,skill_id) DO UPDATE SET
                 mastery=EXCLUDED.mastery,independent_observations=EXCLUDED.independent_observations,
                 recent_independent=EXCLUDED.recent_independent,parameter_version=EXCLUDED.parameter_version,
                 last_observation_id=EXCLUDED.last_observation_id,updated_at=now()""",
            (student_id, skill_id, mastery, len(before_rows), recent, assisted_count,
             target_parameter_version, last_observation_id),
        )
    else:
        connection.execute(
            """INSERT INTO knowledge_states(student_id,skill_id,mastery,evidence_count,parameter_version)
               VALUES (%s,%s,%s,0,%s)
               ON CONFLICT (student_id,skill_id) DO UPDATE SET
                 mastery=EXCLUDED.mastery,evidence_count=0,parameter_version=EXCLUDED.parameter_version""",
            (student_id, skill_id, params["prior"], target_parameter_version),
        )
    if not before_rows and saved:
        connection.execute(
            """UPDATE student_skill_progress SET mastery=%s,independent_observations=0,
                 recent_independent='{}'::boolean[],parameter_version=%s,last_observation_id=NULL,updated_at=now()
               WHERE student_id=%s AND skill_id=%s""",
            (params["prior"], target_parameter_version, student_id, skill_id),
        )
    return {
        "student_id": student_id, "skill_id": skill_id,
        "mastery": mastery, "independent_observations": len(before_rows),
        "parameter_version": target_parameter_version,
        "replayed_observations": len(before_rows), "recent_independent": recent,
    }


def student_progress_summary(connection, student_id) -> dict:
    """Return a database-backed, cross-session progress summary for one profile."""
    counts = connection.execute(
        """SELECT (SELECT count(*)::int FROM sessions WHERE student_id=%s) AS session_count,
                  (SELECT count(DISTINCT o.problem_id)::int FROM opportunities o
                   WHERE o.student_id=%s AND EXISTS (
                       SELECT 1 FROM turns t WHERE t.opportunity_id=o.opportunity_id AND t.action='submit'
                   )) AS problems_attempted,
                  (SELECT count(*)::int FROM observations WHERE student_id=%s) AS independent_observations,
                  (SELECT count(*)::int FROM observations WHERE student_id=%s AND correct) AS independent_correct_observations,
                  (SELECT count(*)::int FROM opportunities WHERE student_id=%s AND outcome='independent_correct') AS independent_correct,
                  (SELECT count(*)::int FROM opportunities WHERE student_id=%s AND outcome='assisted_correct') AS assisted_correct""",
        (student_id,) * 6,
    ).fetchone()
    skills = []
    for state in load_student_skills(connection, student_id):
        source = None
        if state.parameter_version:
            row = connection.execute(
                """SELECT source_description FROM bkt_parameter_versions
                   WHERE parameter_version=%s AND skill_id IN (%s,'__default__')
                   ORDER BY CASE WHEN skill_id=%s THEN 0 ELSE 1 END LIMIT 1""",
                (state.parameter_version, state.skill_id, state.skill_id),
            ).fetchone()
            source = row["source_description"] if row else None
        count = state.independent_observations
        skills.append({
            "skill_id": state.skill_id,
            "mastery": state.p_mastery,
            "independent_observations": count,
            "recent_independent": list(state.recent_independent),
            "assisted_correct": state.assisted_correct,
            "parameter_version": state.parameter_version,
            "source_description": source,
            "status": "estimated" if count >= 3 and state.p_mastery is not None else "insufficient_data",
        })
    hypotheses = connection.execute(
        """SELECT hypothesis_id,skill_id,misconception_id,status,evidence_ids,updated_at
           FROM student_hypotheses WHERE student_id=%s ORDER BY updated_at,hypothesis_id""",
        (student_id,),
    ).fetchall()
    return {
        "student_id": student_id,
        "session_count": counts["session_count"],
        "problems_attempted": counts["problems_attempted"],
        "independent_observations": counts["independent_observations"],
        "independent_correct_observations": counts["independent_correct_observations"],
        "independent_correct": counts["independent_correct"],
        "assisted_correct": counts["assisted_correct"],
        "skills": skills,
        "hypotheses": [dict(row) for row in hypotheses],
    }
