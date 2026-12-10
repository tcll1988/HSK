#!/usr/bin/env python3
"""Find where each listening part and each listening question starts and ends
in the exam MP3 files, and store the times as ``audioCues`` in
exam/data/sets/<SET_ID>.js.

The exam page uses these times for the 「▶ このパート」 and 「▶ この問題」 buttons.

Usage
  python3 tools/build_exam_audio_cues.py                 # every set with audio
  python3 tools/build_exam_audio_cues.py H51001 H61001   # selected sets
  python3 tools/build_exam_audio_cues.py --check         # analyse only, write nothing
  python3 tools/build_exam_audio_cues.py --report out.json

Requires ffmpeg and numpy. No speech recognition is used.

How it works
  1. Decode the MP3 and measure loudness every 10 ms.
  2. Cut the recording into stretches of speech and pauses.
  3. Every question is followed by a long answer pause (5 s or more), so the
     speech between two long pauses is one "block". The official recordings
     always have the same order of blocks for each level: the opening and the
     part instructions with their examples, then one block per question, and
     the closing announcement at the end. PRE_BLOCKS below lists how many
     instruction/example blocks come before the questions of each part.
  4. Inside a question block, the clip starts at the spoken question number
     (a short word followed by a pause of about one second). For HSK 1-3 the
     clip keeps both readings, as in the exam.
  5. HSK 4-6 passages shared by several questions ("第36到37题是根据下面一段话"):
     the first question's block holds the passage and its own question; each
     later question of the group plays the passage first and then its own
     question, skipping the other questions and the answer pauses.
  6. Each part runs from its instructions to the end of the answer pause of
     its last question.

Manual corrections
  tools/exam_audio_cue_overrides.json can replace any part or question range,
  for example {"H60000": {"questions": {"16": [[600.2, 782.0]]}}}. Times are
  seconds from the start of the MP3.
"""

import argparse
import json
import math
import re
import subprocess
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
EXAM_DIR = ROOT / "exam"
SETS_DIR = EXAM_DIR / "data" / "sets"
OVERRIDES_PATH = ROOT / "tools" / "exam_audio_cue_overrides.json"

CUES_VERSION = 1
SR = 16000
HOP = 160            # 10 ms
WIN = 400            # 25 ms
FRAME_S = HOP / SR

ANSWER_PAUSE_S = 4.5     # pauses at least this long separate question blocks
MERGE_GAP_S = 0.25       # shorter pauses are treated as part of the same speech
MIN_SPEECH_S = 0.12
LEAD_S = 0.12            # start a clip slightly before the first word
TAIL_S = 0.35            # and end it slightly after the last word

# Instruction/example blocks before the first question of each listening part.
PRE_BLOCKS = {
    1: [2, 1, 1, 1],
    2: [2, 1, 1, 1],
    3: [1, 2, 1, 1],
    4: [2, 1, 1],
    5: [0, 0],
    6: [0, 0, 0],
}
# First question number of the shared-passage questions in HSK 4-6.
GROUP_ZONE_START = {4: 36, 5: 31, 6: 16}
GROUP_FIRST_MIN_S = 12.0   # a block this long in the group zone holds a passage


# ----------------------------------------------------------------- data I/O
def read_set(path):
    raw = path.read_text(encoding="utf-8")
    return json.loads(raw.split("] =", 1)[1].strip().rstrip(";"))


def write_set(path, data):
    out = (
        "window.HSK_EXAM_SETS = window.HSK_EXAM_SETS || {};\n"
        + f"window.HSK_EXAM_SETS[{json.dumps(data['id'])}] = "
        + json.dumps(data, ensure_ascii=False, separators=(",", ":"))
        + ";\n"
    )
    path.write_text(out, encoding="utf-8")


def with_cues(data, cues):
    """Return a copy of the set data with audioCues placed after audioDuration."""
    out = {}
    for k, v in data.items():
        if k == "audioCues":
            continue
        out[k] = v
        if k == "audioDuration":
            out["audioCues"] = cues
    if "audioCues" not in out:
        out["audioCues"] = cues
    return out


# ------------------------------------------------------------------- audio
def loudness_envelope(mp3_path, cache_dir=None):
    if cache_dir:
        cached = Path(cache_dir) / (mp3_path.stem + ".npy")
        if cached.exists():
            return np.load(cached)
    raw = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", str(mp3_path), "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"],
        capture_output=True, check=True,
    ).stdout
    x = np.frombuffer(raw, dtype=np.float32).astype(np.float64)
    n = 1 + max(0, (len(x) - WIN) // HOP)
    c = np.concatenate([[0.0], np.cumsum(x * x)])
    idx = np.arange(n) * HOP
    db = (10 * np.log10((c[idx + WIN] - c[idx]) / WIN + 1e-12)).astype(np.float32)
    if cache_dir:
        Path(cache_dir).mkdir(parents=True, exist_ok=True)
        np.save(Path(cache_dir) / (mp3_path.stem + ".npy"), db)
    return db


def speech_segments(db):
    voiced = db[db > -75]
    ref = float(np.percentile(voiced, 75)) if len(voiced) else -30.0
    thr = max(-62.0, ref - 24.0)
    act = db > thr
    d = np.diff(np.concatenate([[0], act.astype(np.int8), [0]]))
    starts = np.where(d == 1)[0]
    ends = np.where(d == -1)[0]
    segs = []
    for s, e in zip(starts, ends):
        st, en = s * FRAME_S, e * FRAME_S + 0.015
        if segs and st - segs[-1][1] < MERGE_GAP_S:
            segs[-1][1] = en
        else:
            segs.append([st, en])
    return [s for s in segs if s[1] - s[0] >= MIN_SPEECH_S]


def blocks_from(segs):
    blocks = []
    for s in segs:
        if blocks and s[0] - blocks[-1]["end"] < ANSWER_PAUSE_S:
            blocks[-1]["end"] = s[1]
            blocks[-1]["segs"].append(s)
        else:
            blocks.append({"start": s[0], "end": s[1], "segs": [s]})
    return blocks


# ----------------------------------------------------------------- helpers
def dur(seg):
    return seg[1] - seg[0]


def gap_after(segs, k):
    return segs[k + 1][0] - segs[k][1] if k + 1 < len(segs) else math.inf


def gap_before(segs, k):
    return segs[k][0] - segs[k - 1][1] if k > 0 else math.inf


def number_syllables(n):
    if n <= 10:
        return 1
    if n < 20 or n % 10 == 0:
        return 2
    return 3


NUMBER_RANGE = {1: (0.2, 0.95), 2: (0.3, 1.35), 3: (0.45, 1.6)}
NUMBER_MAX_S = 1.6          # a spoken question number is never longer than this
ANNOUNCEMENT_PAUSE_S = 2.4  # pause after "现在开始第…题" / part instructions


def looks_like_number(segs, k, med_gap, tol=0.45):
    """A spoken question number: a short word followed by the usual pause."""
    if k + 1 >= len(segs):
        return False
    if not 0.2 <= dur(segs[k]) <= 1.5:
        return False
    return abs(gap_after(segs, k) - med_gap) <= tol


def han_count(text):
    return len(re.findall(r"[㐀-鿿]", text or ""))


def question_text(transcript):
    """The spoken question of a shared-passage item ("问（36）：…" or the whole text)."""
    t = transcript or ""
    m = re.search(r"问（\s*\d+\s*）[:：]?\s*(.+)$", t, re.S)
    if m:
        return m.group(1).strip()
    m = re.search(r"(?:^|\n)问[:：]\s*(.+)$", t, re.S)
    if m:
        return m.group(1).strip()
    return t.strip()


def r2(x):
    return round(float(x), 2)


# ----------------------------------------------------------------- analysis
class CueError(Exception):
    pass


def analyse_set(data, db):
    level = data["level"]
    listening = next(s for s in data["sections"] if s["key"] == "listening")
    parts = listening["parts"]
    questions = {q["n"]: q for q in data["questions"] if q["section"] == "listening"}
    pre = PRE_BLOCKS[level]
    duration = len(db) * FRAME_S

    segs = speech_segments(db)
    blocks = blocks_from(segs)
    expected = sum(pre) + len(questions) + 1
    if len(blocks) != expected:
        raise CueError(f"{data['id']}: found {len(blocks)} blocks, expected {expected}")

    # --- map blocks to parts and questions
    idx = 0
    part_pre, part_qblocks = {}, {}
    qblock = {}
    for p_i, pt in enumerate(parts):
        part_pre[pt["part"]] = blocks[idx: idx + pre[p_i]]
        idx += pre[p_i]
        a, b = pt["range"]
        part_qblocks[pt["part"]] = []
        for n in range(a, b + 1):
            qblock[n] = blocks[idx]
            part_qblocks[pt["part"]].append(blocks[idx])
            idx += 1
    outro = blocks[idx]
    first_of_part = {pt["range"][0] for pt in parts}
    next_block = {id(blocks[i]): blocks[i + 1] for i in range(len(blocks) - 1)}

    # --- usual pause after a spoken number in this recording
    gaps = []
    for n, bl in qblock.items():
        sg = bl["segs"]
        if n in first_of_part or len(sg) < 2 or dur(sg[0]) > 1.5:
            continue
        gaps.append(gap_after(sg, 0))
    med_gap = float(np.median(gaps)) if gaps else 1.0

    warnings = []
    info = {}

    # --- shared-passage groups (HSK 4-6)
    groups = []          # list of lists of question numbers
    if level in GROUP_ZONE_START:
        zone = sorted(n for n in questions if n >= GROUP_ZONE_START[level])
        cur = None
        for n in zone:
            bl = qblock[n]
            if bl["end"] - bl["start"] >= GROUP_FIRST_MIN_S:
                cur = [n]
                groups.append(cur)
            elif cur is None:
                raise CueError(f"{data['id']}: question {n} has no passage before it")
            else:
                cur.append(n)
    group_of = {n: g for g in groups for n in g}

    # --- calibrate the speaking rate from transcripts (characters per second)
    rates = []
    for n, bl in qblock.items():
        if n in first_of_part or n in group_of:
            continue
        sg = bl["segs"]
        if len(sg) < 2 or dur(sg[0]) > 1.5:
            continue
        chars = han_count(questions[n].get("transcript"))
        if chars < 4:
            continue
        reps = 2 if level <= 3 else 1
        content = bl["end"] - sg[1][0]
        rates.append(content / (chars * reps))
    sec_per_char = float(np.median(rates)) if rates else None

    def predicted_content(n):
        chars = han_count(questions[n].get("transcript"))
        if chars and sec_per_char:
            return chars * sec_per_char * (2 if level <= 3 else 1)
        return None

    def find_question_start(n, bl):
        sg = bl["segs"]
        holds_instructions = (n in first_of_part and level >= 5) or bl is blocks[0]
        if not holds_instructions:
            # The block starts right after an answer pause, so it starts with the
            # question number, unless a short announcement such as "现在开始第1题"
            # or "第16到20题" (followed by a pause of about 3 s) comes first.
            if dur(sg[0]) <= 1.0 or len(sg) < 2:
                return 0, "number"   # announcements are never this short
            for k in range(1, len(sg)):
                if sg[k - 1][1] - sg[0][0] > 6.0:
                    break
                if gap_before(sg, k) >= ANNOUNCEMENT_PAUSE_S and dur(sg[k]) <= NUMBER_MAX_S:
                    return k, "after-announcement"
            if dur(sg[0]) <= NUMBER_MAX_S:
                return 0, "number"
            return 0, "block-start"
        # The part instructions are inside this block (HSK 5-6): the number
        # follows the first long pause after the instructions.
        start_k = 2 if bl is blocks[0] else 0
        pred = predicted_content(n)
        cands = []
        for k in range(start_k + 1, len(sg) - 1):
            if gap_before(sg, k) >= 2.0 and dur(sg[k]) <= NUMBER_MAX_S:
                cands.append(k)
        if cands:
            k = cands[0]
            content = bl["end"] - sg[k + 1][0]
            if pred is None or 0.6 <= content / pred <= 1.6:
                return k, "after-instructions"
        # Fall back on the transcript length.
        loose = [k for k in range(start_k + 1, len(sg) - 1)
                 if 0.2 <= dur(sg[k]) <= NUMBER_MAX_S and gap_before(sg, k) >= 0.8
                 and 0.3 <= gap_after(sg, k) <= 2.4]
        if loose and pred:
            k = min(loose, key=lambda k: abs(math.log((bl["end"] - sg[k + 1][0]) / pred)))
            return k, "transcript-length"
        if cands:
            return cands[0], "guess"
        return start_k, "block-start"

    def group_start_index(bl, is_first_of_part):
        sg = bl["segs"]
        if not is_first_of_part:
            return 0, "block-start"
        start_k = 2 if bl is blocks[0] else 0
        limit = bl["start"] + 40.0
        best = None
        for k in range(start_k + 1, len(sg)):
            if sg[k][0] > limit:
                break
            if gap_before(sg, k) >= 2.2 and dur(sg[k]) >= 1.5:
                best = k
        if best is None:
            return start_k, "no-instruction-pause"
        return best, "after-instructions"

    def find_group_question(n, bl, ref_dur):
        """Index of the spoken number of the group's first question, near the end of the block.

        The passage ends, a pause of about a second follows, then the number
        (a short word), a shorter pause, and the question itself.
        """
        sg = bl["segs"]
        cands = []
        for k in range(len(sg) - 2, 0, -1):
            content = bl["end"] - sg[k + 1][0]
            if content > 9.0:
                break
            if content < 0.8:
                continue
            if (0.35 <= dur(sg[k]) <= 1.35 and gap_before(sg, k) >= 0.7
                    and 0.3 <= gap_after(sg, k) <= 1.6):
                cands.append(k)
        if not cands:
            return None, "not-found"
        ref = ref_dur or med_cont

        def cost(k):
            c = abs(math.log((bl["end"] - sg[k + 1][0]) / ref))
            c += abs(gap_after(sg, k) - med_gap)   # the pause after a number is regular
            if gap_before(sg, k) < 1.0:
                c += 0.2
            return c + 0.05 * cands.index(k)
        k = min(cands, key=cost)
        return k, "matched-length" if len(cands) > 1 else "number"

    # typical length of a spoken question (continuation blocks)
    cont_content = []
    for g in groups:
        for n in g[1:]:
            sg = qblock[n]["segs"]
            if len(sg) >= 2:
                cont_content.append(qblock[n]["end"] - sg[1][0])
    med_cont = float(np.median(cont_content)) if cont_content else 2.8
    q_rates = []
    for g in groups:
        for n in g[1:]:
            sg = qblock[n]["segs"]
            chars = han_count(question_text(questions[n].get("transcript")))
            if len(sg) >= 2 and chars >= 4:
                q_rates.append((qblock[n]["end"] - sg[1][0]) / chars)
    q_sec_per_char = float(np.median(q_rates)) if q_rates else None

    def clip_end(bl):
        nb = next_block.get(id(bl))
        limit = nb["start"] - 0.2 if nb else duration
        return min(bl["end"] + TAIL_S, limit)

    def clip_start(sg, k):
        prev_end = sg[k - 1][1] if k > 0 else -math.inf
        return max(sg[k][0] - LEAD_S, (prev_end + sg[k][0]) / 2 if k > 0 else 0.0, 0.0)

    q_ranges = {}
    q_own_start = {}
    group_passage = {}
    for n in sorted(questions):
        bl = qblock[n]
        sg = bl["segs"]
        g = group_of.get(n)
        if g and n == g[0]:
            gk, gmethod = group_start_index(bl, n in first_of_part)
            ref = None
            chars = han_count(question_text(questions[n].get("transcript")))
            if chars and q_sec_per_char:
                ref = chars * q_sec_per_char
            elif cont_content:
                ref = med_cont
            nk, nmethod = find_group_question(n, bl, ref)
            if nk is None or nk <= gk:
                warnings.append(f"Q{n}: could not find where the passage ends")
                passage_end = None
                own_start = clip_start(sg, gk)
            else:
                passage_end = sg[nk - 1][1]
                own_start = clip_start(sg, nk)
                info[n] = {"numberDur": r2(dur(sg[nk])), "method": nmethod,
                           "questionDur": r2(bl["end"] - sg[nk + 1][0]),
                           "groupStartMethod": gmethod}
            gstart = clip_start(sg, gk)
            group_passage[tuple(g)] = (gstart, passage_end)
            q_ranges[n] = [[r2(gstart), r2(clip_end(bl))]]
            q_own_start[n] = own_start
        elif g:
            k, method = find_question_start(n, bl)
            info[n] = {"numberDur": r2(dur(sg[k])), "method": method,
                       "questionDur": r2(bl["end"] - sg[min(k + 1, len(sg) - 1)][0])}
            gstart, pend = group_passage[tuple(g)]
            own = clip_start(sg, k)
            if pend is None:
                q_ranges[n] = [[r2(own), r2(clip_end(bl))]]
            else:
                q_ranges[n] = [[r2(gstart), r2(pend + 0.3)], [r2(own), r2(clip_end(bl))]]
            q_own_start[n] = own
        else:
            k, method = find_question_start(n, bl)
            own = clip_start(sg, k)
            q_ranges[n] = [[r2(own), r2(clip_end(bl))]]
            q_own_start[n] = own
            entry = {"numberDur": r2(dur(sg[k])), "method": method}
            if k + 1 < len(sg):
                entry["contentDur"] = r2(bl["end"] - sg[k + 1][0])
            info[n] = entry
        # plausibility of the spoken number
        lo, hi = NUMBER_RANGE[number_syllables(n)]
        nd = info.get(n, {}).get("numberDur")
        if nd is not None and not lo <= nd <= hi:
            warnings.append(f"Q{n}: number word lasts {nd}s (expected {lo}-{hi}s)")
        if info.get(n, {}).get("method") in ("guess", "block-start", "transcript-length"):
            warnings.append(f"Q{n}: start found by {info[n]['method']}")

    # --- parts
    part_ranges = {}
    for p_i, pt in enumerate(parts):
        p = pt["part"]
        if p_i == 0:
            sg = blocks[0]["segs"]
            k = 0
            while k < 2 and k < len(sg) - 1 and dur(sg[k]) >= 6.0:
                k += 1
            start = sg[k][0] - LEAD_S
        elif part_pre[p]:
            start = part_pre[p][0]["start"] - LEAD_S
        else:
            start = part_qblocks[p][0]["start"] - LEAD_S
        last = part_qblocks[p][-1]
        nb = next_block[id(last)]
        end = min(nb["start"] - 0.3, last["end"] + 18.0)
        part_ranges[p] = [r2(max(0.0, start)), r2(end)]

    # --- timeline used to highlight the question being played
    timeline = []
    for p_i, pt in enumerate(parts):
        a, b = pt["range"]
        for n in range(a, b + 1):
            g = group_of.get(n)
            if n < b:
                nxt = n + 1
                seg_end = q_own_start[nxt] if not (group_of.get(nxt) and group_of[nxt][0] == nxt) else q_ranges[nxt][0][0]
            else:
                seg_end = part_ranges[pt["part"]][1]
            if g and n == g[0]:
                gstart, pend = group_passage[tuple(g)]
                if pend is not None:
                    timeline.append([r2(gstart), r2(q_own_start[n]), list(g)])
                timeline.append([r2(q_own_start[n]), r2(seg_end), [n]])
            else:
                timeline.append([r2(q_own_start[n]), r2(seg_end), [n]])

    cues = {
        "v": CUES_VERSION,
        "parts": {str(p): r for p, r in part_ranges.items()},
        "questions": {str(n): q_ranges[n] for n in sorted(q_ranges)},
        "groups": groups,
        "timeline": timeline,
    }
    report = {
        "id": data["id"], "level": level, "blocks": len(blocks), "numberPause": r2(med_gap),
        "groups": groups, "questions": {str(n): info.get(n, {}) for n in sorted(questions)},
        "warnings": warnings, "outroStart": r2(outro["start"]),
    }
    return cues, report


def apply_overrides(set_id, cues, overrides):
    o = overrides.get(set_id)
    if not o:
        return cues
    for p, r in (o.get("parts") or {}).items():
        cues["parts"][str(p)] = [r2(r[0]), r2(r[1])]
    for n, rs in (o.get("questions") or {}).items():
        cues["questions"][str(n)] = [[r2(a), r2(b)] for a, b in rs]
    return cues


def validate_cues(data, cues, duration):
    errors = []
    listening = next(s for s in data["sections"] if s["key"] == "listening")
    prev_end = 0.0
    for pt in listening["parts"]:
        r = cues["parts"].get(str(pt["part"]))
        if not r or not 0 <= r[0] < r[1] <= duration + 0.05:
            errors.append(f"part {pt['part']} range invalid: {r}")
            continue
        if r[0] < prev_end - 0.05:
            errors.append(f"part {pt['part']} overlaps the previous part")
        prev_end = r[1]
        for n in range(pt["range"][0], pt["range"][1] + 1):
            rs = cues["questions"].get(str(n))
            if not rs:
                errors.append(f"Q{n} has no range")
                continue
            for a, b in rs:
                if not (r[0] - 0.05 <= a < b <= r[1] + 0.05):
                    errors.append(f"Q{n} range {a}-{b} is outside part {pt['part']} ({r[0]}-{r[1]})")
    return errors


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("sets", nargs="*", help="set ids (default: every set with audio)")
    ap.add_argument("--check", action="store_true", help="analyse only; do not write set files")
    ap.add_argument("--report", help="write a JSON report with measurements and warnings")
    ap.add_argument("--cache", help="folder for cached loudness envelopes (.npy)")
    args = ap.parse_args()

    overrides = {}
    if OVERRIDES_PATH.exists():
        overrides = {k: v for k, v in json.loads(OVERRIDES_PATH.read_text(encoding="utf-8")).items()
                     if not k.startswith("_")}

    paths = sorted(SETS_DIR.glob("*.js"))
    if args.sets:
        wanted = set(args.sets)
        paths = [p for p in paths if p.stem in wanted]
    reports, failed = [], []
    for path in paths:
        data = read_set(path)
        if not data.get("hasAudio") or not data.get("audio"):
            continue
        mp3 = EXAM_DIR / data["audio"]
        db = loudness_envelope(mp3, args.cache)
        duration = len(db) * FRAME_S
        try:
            cues, report = analyse_set(data, db)
        except CueError as e:
            failed.append(str(e))
            print("FAILED", e, file=sys.stderr)
            continue
        cues = apply_overrides(data["id"], cues, overrides)
        errors = validate_cues(data, cues, duration)
        report["errors"] = errors
        reports.append(report)
        flag = "OK " if not errors else "ERR"
        print(f"{flag} {data['id']}  groups={len(report['groups'])}  warnings={len(report['warnings'])}  errors={len(errors)}")
        for w in report["warnings"]:
            print("     warn:", w)
        for e in errors:
            print("     error:", e)
        if errors:
            failed.append(data["id"])
            continue
        if not args.check:
            write_set(path, with_cues(data, cues))
    if args.report:
        Path(args.report).write_text(json.dumps(reports, ensure_ascii=False, indent=1), encoding="utf-8")
    if failed:
        print(f"{len(failed)} set(s) failed", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
