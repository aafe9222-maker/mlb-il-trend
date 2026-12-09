"""Classifier B: extract MLB injured/disabled-list (IL/DL) events from raw
MLB Stats API transaction dumps.

Method (description-text driven; typeCode is only reported, never trusted):
  1. Load every data/raw/transactions_YYYY_MM.json, dedupe by transaction id.
  2. A record is an IL candidate only if its description contains an explicit
     list phrase "<N>[- ]day (injured|disabled) list" (case-insensitive).
     Bare tokens such as "IL"/"DL" (e.g. the player "DL Hall") or rehab /
     minor-league assignment wording are never enough on their own.
  3. The event is decided by the verb + preposition attached to the list
     phrase(s):  "from the A-day ... list to the B-day ... list" -> TRANSFER,
     "(placed|Placed) ... on the B-day ... list" -> PLACE,
     "(activated|reinstated|returned) ... from the A-day ... list" -> ACTIVATE.
  4. The acting club (toTeam.id) must be one of the 30 MLB clubs; All-Star
     team bookkeeping rows and any minor-league club rows are excluded.
  5. position_group comes from the position abbreviation written immediately
     before the player's name in the description.

Run from the project root or from src/:  python src/classify_b.py
Output: data/interim/il_events_b.csv
"""
from __future__ import annotations

import collections
import glob
import json
import os
import re
import sys

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
RAW_GLOB = os.path.join(ROOT, "data", "raw", "transactions_*.json")
OUT_PATH = os.path.join(ROOT, "data", "interim", "il_events_b.csv")

# The 30 MLB club ids in the Stats API (stable across renames/relocations,
# e.g. Indians->Guardians 114, Oakland Athletics->Athletics 133).
MLB_TEAM_IDS = {
    108, 109, 110, 111, 112, 113, 114, 115, 116, 117, 118, 119, 120, 121,
    133, 134, 135, 136, 137, 138, 139, 140, 141, 142, 143, 144, 145, 146,
    147, 158,
}

POSITION_GROUP = {
    "RHP": "P", "LHP": "P", "P": "P", "SHP": "P",  # SHP = switch-pitcher (Venditte)
    "C": "C",
    "1B": "IF", "2B": "IF", "3B": "IF", "SS": "IF", "IF": "IF",
    "LF": "OF", "CF": "OF", "RF": "OF", "OF": "OF",
    "DH": "DH",
    "TWP": "TWP",
}

# "<N>-day injured list", "<N> day disabled list", case-insensitive.
LIST = r"(\d{1,2})\s*[- ]?\s*day\s+(?:injured|disabled)\s+list"
RE_LIST = re.compile(LIST, re.I)
RE_TRANSFER = re.compile(r"\bfrom\s+the\s+" + LIST + r"\s+to\s+the\s+" + LIST, re.I)
RE_TRANSFER_TO_ONLY = re.compile(r"\btransferred\b.*?\bto\s+the\s+" + LIST, re.I)
# ".*?" (not "[^.]*?") because names contain periods: "J.D. Martinez", "Souza Jr."
RE_PLACE = re.compile(r"\bplaced\b.*?\bon\s+the\s+" + LIST, re.I)
RE_ACTIVATE = re.compile(
    r"\b(?:activated|reinstated|returned)\b.*?\bfrom\s+the\s+" + LIST, re.I)

# Loose detector used only to report near-misses (case-sensitive IL/DL tokens
# so that e.g. "Hyun-il" does not trigger).
RE_LOOSE = re.compile(r"(?i:injur|disabled|day[- ]list)|\b(?:IL|DL)\b")

# Position token right before the player's name, after the main verb.
RE_POS_AFTER_VERB = re.compile(
    r"\b(?:placed|activated|reinstated|returned|transferred|recalled|selected)\s+"
    r"([A-Z0-9]{1,3})\s+\S", re.I)


def load_records() -> dict[int, dict]:
    files = sorted(glob.glob(RAW_GLOB))
    if not files:
        sys.exit(f"no input files match {RAW_GLOB}")
    recs: dict[int, dict] = {}
    for f in files:
        with open(f, encoding="utf-8") as fh:
            for r in json.load(fh):
                tid = r.get("id")
                if tid is None:
                    continue
                # Keep the first copy; duplicates across monthly files are identical
                # for our purposes, and first-seen keeps the run deterministic.
                recs.setdefault(int(tid), r)
    return recs


def position_of(desc: str, person: dict | None) -> str:
    """Return the abbreviation written immediately before the player's name."""
    name = (person or {}).get("fullName")
    if name:
        i = desc.find(" " + name)
        if i > 0:
            tok = desc[:i].rsplit(" ", 1)[-1]
            if tok.upper() in POSITION_GROUP or re.fullmatch(r"[A-Z0-9]{1,3}", tok):
                return tok
    m = RE_POS_AFTER_VERB.search(desc)
    return m.group(1) if m else ""


def group_of(pos: str) -> str:
    if not pos:
        return "UNKNOWN"
    return POSITION_GROUP.get(pos.upper(), "OTHER")


def classify(desc: str):
    """Return (event, from_list, to_list) or None if no IL event is described."""
    if not RE_LIST.search(desc):
        return None
    m = RE_TRANSFER.search(desc)
    if m:
        return "TRANSFER", int(m.group(1)), int(m.group(2))
    m = RE_TRANSFER_TO_ONLY.search(desc)
    if m:
        return "TRANSFER", None, int(m.group(1))
    m = RE_PLACE.search(desc)
    if m:
        return "PLACE", None, int(m.group(1))
    m = RE_ACTIVATE.search(desc)
    if m:
        return "ACTIVATE", int(m.group(1)), None
    return "UNCLASSIFIED", None, None


def main() -> None:
    recs = load_records()
    rows, excluded = [], []
    reasons = collections.Counter()
    type_codes = collections.Counter()
    no_list_activations = 0
    for tid in sorted(recs):
        r = recs[tid]
        desc = " ".join((r.get("description") or "").split())  # normalise spaces
        res = classify(desc)
        if res is None:
            if RE_LOOSE.search(desc):
                reasons["IL-like token but no '<N>-day injured/disabled list' phrase"] += 1
                excluded.append((tid, "no list phrase", desc))
            if re.search(r"\bactivated\b", desc) and " list" not in desc:
                no_list_activations += 1
            continue
        event, frm, to = res
        team = r.get("toTeam") or {}
        if event == "UNCLASSIFIED":
            reasons["list phrase present, verb/preposition not understood"] += 1
            excluded.append((tid, "unclassified", desc))
            continue
        if team.get("id") not in MLB_TEAM_IDS:
            reasons[f"non-MLB acting team ({team.get('name')})"] += 1
            excluded.append((tid, f"non-MLB team: {team.get('name')}", desc))
            continue
        pos = position_of(desc, r.get("person"))
        type_codes[r.get("typeCode")] += 1
        rows.append({
            "tx_id": tid,
            "event": event,
            "from_list": frm,
            "to_list": to,
            "position_group": group_of(pos),
            "_pos": pos,
            "_date": r.get("date") or "",
            "_person": (r.get("person") or {}).get("id"),
            "_team": team.get("id"),
            "_desc": desc,
        })

    df = pd.DataFrame(rows).sort_values("tx_id").reset_index(drop=True)
    for c in ("from_list", "to_list"):
        df[c] = df[c].astype("Int64")
    os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)
    df[["tx_id", "event", "from_list", "to_list", "position_group"]].to_csv(
        OUT_PATH, index=False, encoding="utf-8")

    # ------------------------------------------------------------------ summary
    df["year"] = df["_date"].str[:4]
    print(f"unique transactions loaded: {len(recs)}")
    print(f"IL events written: {len(df)} -> {OUT_PATH}\n")
    print("events by type:")
    print(df["event"].value_counts().to_string(), "\n")
    print("events by year x type:")
    print(pd.crosstab(df["year"], df["event"], margins=True).to_string(), "\n")
    print("events by position_group:")
    print(df["position_group"].value_counts().to_string(), "\n")
    print("raw position tokens:", dict(collections.Counter(df["_pos"]).most_common()), "\n")
    print("list lengths  PLACE to:", {int(k): int(v) for k, v in df.loc[df.event == "PLACE", "to_list"].value_counts().sort_index().items()})
    print("list lengths  ACTIVATE from:", {int(k): int(v) for k, v in df.loc[df.event == "ACTIVATE", "from_list"].value_counts().sort_index().items()})
    tr = df[df.event == "TRANSFER"]
    print("TRANSFER from->to:", {f"{a}->{b}": n for (a, b), n in collections.Counter(zip(tr.from_list.astype(str), tr.to_list.astype(str))).most_common()}, "\n")
    print("typeCode of accepted events:", dict(type_codes.most_common()))
    print(f"accepted events with no person object: {int(df['_person'].isna().sum())}")
    key = ["_person", "_team", "_date", "event", "from_list", "to_list"]
    dup = df[df["_person"].notna()].duplicated(key, keep="first")
    print(f"accepted rows that repeat another row's person/team/date/event/lists "
          f"(distinct tx ids, kept): {int(dup.sum())}")
    # Diagnostic only (CSV keeps the literal wording): a PLACE onto a longer
    # list while the same player/club still has an un-activated IL placement
    # is a transfer in substance (2021 has no "transferred" wording at all).
    implied = collections.Counter()
    open_list: dict = {}
    chron = df[df["_person"].notna()].sort_values(["_date", "tx_id"])
    for person, team, event, to, year in zip(chron["_person"], chron["_team"],
                                             chron["event"], chron["to_list"], chron["year"]):
        k = (person, team)
        if event == "ACTIVATE":
            open_list.pop(k, None)
        else:
            prev = open_list.get(k)
            if event == "PLACE" and prev is not None and to > prev:
                implied[year] += 1
            open_list[k] = to
    print(f"PLACE rows onto a longer list while already on an IL (implied transfers, "
          f"left as PLACE): {sum(implied.values())} by year {dict(sorted(implied.items()))}")
    print(f"'activated <player>' rows with no list named (not IL-attributable, skipped): "
          f"{no_list_activations}\n")
    print("excluded / unclassified by reason:")
    for k, v in reasons.most_common():
        print(f"  {v:6d}  {k}")
    print("\nexamples (max 20):")
    # Show a spread across reasons rather than 20 copies of the same case.
    shown, seen_desc = 0, set()
    by_reason = collections.defaultdict(list)
    for tid, why, desc in excluded:
        by_reason[why.split(":")[0]].append((tid, why, desc))
    while shown < 20 and any(by_reason.values()):
        for k in sorted(by_reason):
            if by_reason[k] and shown < 20:
                tid, why, desc = by_reason[k].pop(0)
                if desc in seen_desc:
                    continue
                seen_desc.add(desc)
                print(f"  [{why}] {tid}: {desc[:150]}")
                shown += 1


if __name__ == "__main__":
    main()
