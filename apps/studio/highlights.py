"""Offline local DEM analysis and clips. Never invoke a player or accept a remote video URL."""

import argparse
import json
import math
import secrets
import subprocess
from collections import defaultdict
from itertools import pairwise
from pathlib import Path


def identity(e, key):
    steam = str(e.get(key + "_steamid") or "")
    return steam if steam.isdigit() and steam != "0" else None


def analyze(deaths, results, plants, defuses, rate=64, bomb_time=40):
    clips = []

    def add(tick, label, priority, who="", before=9, after=5):
        clips.append(
            {
                "tick": int(tick),
                "at": round(tick / rate, 3),
                "label": label,
                "player": who or "",
                "rank": priority,
                "before": before,
                "after": after,
            }
        )

    kills = defaultdict(list)
    players = defaultdict(lambda: defaultdict(dict))
    lost = defaultdict(set)
    for e in sorted(deaths, key=lambda r: r["tick"]):
        tick = e["tick"]
        rnd = int(e.get("total_rounds_played") or 0) + 1
        attacker = identity(e, "attacker")
        victim = identity(e, "user")
        team = e.get("attacker_team_name")
        other = e.get("user_team_name")
        if victim:
            lost[rnd].add(victim)
            if other:
                players[rnd][other][victim] = e.get("user_name")
        if attacker and team:
            players[rnd][team][attacker] = e.get("attacker_name")
        if attacker and (attacker == victim or (team and team == other)):
            continue
        gun = str(e.get("weapon") or "CS2")
        nick = e.get("attacker_name") or ""
        if attacker:
            kills[rnd, attacker].append(e)
        if "knife" in gun or gun == "bayonet":
            add(tick, "Нож", 4, nick)
        elif e.get("thrusmoke"):
            add(tick, "Через дым", 3, nick)
        elif e.get("noscope"):
            add(tick, "Без прицела", 3, nick)
        elif e.get("penetrated"):
            add(tick, "Через стену", 3, nick)
        elif e.get("headshot"):
            add(tick, "В голову · " + gun, 2, nick)
        else:
            add(tick, "Фраг · " + gun, 1, nick)
    for rows in kills.values():
        total = len(rows)
        if total >= 3:
            add(
                rows[-1]["tick"],
                "Эйс" if total == 5 else f"Серия · {total}",
                6 if total == 5 else 4,
                rows[-1].get("attacker_name"),
                before=round((rows[-1]["tick"] - rows[0]["tick"]) / rate + 7, 2),
            )
        grenades = [r for r in rows if r.get("weapon") == "hegrenade"]
        for a, b in pairwise(grenades):
            if b["tick"] - a["tick"] <= 1:
                add(b["tick"], "Двойное убийство гранатой", 5, b.get("attacker_name"))
    for e in results:
        rnd = e.get("round")
        winner = e.get("winner")
        add(e["tick"], "Конец раунда " + str(rnd or ""), 1)
        sides = players.get(rnd, {})
        if (
            len(sides) != 2
            or winner not in sides
            or any(len(members) != 5 for members in sides.values())
        ):
            continue
        # Only claim a 1vN with ten identified participants, one survivor and a verified round winner.
        team = set(sides[winner])
        enemy = set().union(
            *(set(ids) for side, ids in sides.items() if side != winner)
        )
        alive = team - lost[rnd]
        if len(alive) != 1:
            continue
        down = [d for d in deaths if int(d.get("total_rounds_played") or 0) + 1 == rnd]
        start = max(d["tick"] for d in down if identity(d, "user") in team)
        enemies = enemy - {identity(d, "user") for d in down if d["tick"] <= start}
        if len(enemies) >= 2:
            add(
                e["tick"],
                f"Клатч 1×{len(enemies)}",
                6,
                sides[winner][next(iter(alive))],
                before=round((e["tick"] - start) / rate + 3, 2),
            )
    for e in defuses:
        times = [r["tick"] for r in plants if r["tick"] <= e["tick"]]
        if times and 0 <= bomb_time - (e["tick"] - max(times)) / rate <= 2:
            add(e["tick"], "Обезвреживание в последние секунды", 5, e.get("user_name"))
    return clips


def parse(path, rate, bomb_time):
    from demoparser2 import DemoParser

    parser = DemoParser(str(path))

    def rows(name, **kwargs):
        df = parser.parse_event(name, **kwargs)
        return (
            []
            if isinstance(df, list) and not df
            else json.loads(df.to_json(orient="records"))
        )

    announce = rows("round_announce_match_start")
    start = announce[0]["tick"] if announce else 0
    deaths = rows("player_death", player=["team_name"], other=["total_rounds_played"])
    return analyze(
        [r for r in deaths if r["tick"] >= start],
        rows("round_end"),
        rows("bomb_planted"),
        rows("bomb_defused"),
        rate,
        bomb_time,
    )


def manual(path):
    d = json.loads(path.read_text(encoding="utf-8-sig"))
    clips = []
    for mark in d["marks"]:
        at = mark.get("obs_seconds")
        if at is None:
            base = d.get("record") or d.get("started")
            if not base:
                raise ValueError("У метки нет времени начала.")
            at = mark["at"] - base
        clips.append(
            {
                "at": round(at, 2),
                "label": "Метка оператора",
                "rank": 7,
                "before": 20,
                "after": 5,
                "player": "",
                "obs": mark.get("obs_seconds") is not None,
            }
        )
    return clips


def select(clips, offset=0, limit=20):
    choices = []
    for c in sorted(clips, key=lambda x: -x["rank"]):
        at = c["at"] + (0 if c.get("obs") else offset)
        if not math.isfinite(at) or at < 0:
            continue
        start = max(0, at - c["before"])
        end = at + c["after"]
        if any(start >= x["start"] - 3 and end <= x["end"] + 3 for x in choices):
            continue
        choices.append({**c, "start": round(start, 3), "end": round(end, 3)})
        if len(choices) >= limit:
            break
    return sorted(choices, key=lambda x: x["start"])


def export(clips, video, folder):
    folder.mkdir(exist_ok=True, parents=True)
    prefix = "stk-" + secrets.token_hex(4)
    if video:
        video = video.resolve(strict=True)
        if not video.is_file() or video.suffix.lower() not in {
            ".mp4",
            ".mkv",
            ".mov",
            ".ts",
        }:
            raise ValueError("Выберите локальную запись OBS.")
        duration = float(
            subprocess.check_output(
                [
                    "ffprobe",
                    "-v",
                    "error",
                    "-protocol_whitelist",
                    "file",
                    "-show_entries",
                    "format=duration",
                    "-of",
                    "csv=p=0",
                    str(video),
                ]
            )
        )
        if not math.isfinite(duration) or duration <= 0:
            raise ValueError("Проверьте длительность записи.")
    for i, c in enumerate(clips, 1):
        if not video:
            continue
        if c["start"] >= duration:
            c["skipped"] = "За пределами записи"
            continue
        out = folder / f"{prefix}-{i:02}.mp4"
        tmp = out.with_suffix(".partial")
        subprocess.run(
            [
                "ffmpeg",
                "-v",
                "error",
                "-nostdin",
                "-n",
                "-ss",
                str(c["start"]),
                "-protocol_whitelist",
                "file",
                "-i",
                str(video),
                "-t",
                str(round(c["end"] - c["start"], 3)),
                "-map",
                "0:v:0",
                "-map",
                "0:a?",
                "-c:v",
                "libx264",
                "-crf",
                "18",
                "-preset",
                "veryfast",
                "-c:a",
                "aac",
                "-b:a",
                "192k",
                "-movflags",
                "+faststart",
                "-f",
                "mp4",
                str(tmp),
            ],
            check=True,
        )
        tmp.rename(out)
        c["file"] = out.name
    dest = folder / (prefix + ".json")
    dest.write_text(json.dumps(clips, ensure_ascii=False, indent=2), encoding="utf8")
    print("Список моментов", dest)
    if video:
        print("Готовых роликов", sum("file" in c for c in clips))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--demo", type=Path)
    parser.add_argument("--marks", type=Path)
    parser.add_argument("--video", type=Path)
    parser.add_argument("--offset", type=float, default=0)
    parser.add_argument("--rate", type=float, default=64)
    parser.add_argument("--bomb-time", type=int, default=40)
    parser.add_argument("--limit", type=int, default=20)
    parser.add_argument("--out", type=Path, default=Path("artifacts/studio/highlights"))
    a = parser.parse_args()
    if not (a.demo or a.marks):

        def ask(label):
            s = input(label + " > ").strip().strip('"')
            return Path(s) if s else None

        a.demo = ask("Демо .dem или Enter")
        a.marks = ask("Метки .json или Enter")
        a.video = ask("Видеозапись OBS или Enter для списка без нарезки")
        if a.video:
            a.offset = float(
                input("На какой секунде видео начинается демо [0] > ")
                .strip()
                .replace(",", ".")
                or 0
            )
        a.out = (
            ask("Папка импорта BestMomentsMaker или Enter для отдельной папки") or a.out
        )
    if (
        not (a.demo or a.marks)
        or not 1 <= a.limit <= 100
        or not 1 <= a.rate <= 256
        or not math.isfinite(a.offset)
    ):
        parser.error("Нужны демо или метки и корректные параметры времени.")
    clips = parse(a.demo, a.rate, a.bomb_time) if a.demo else []
    if a.marks:
        clips += manual(a.marks)
    selected = select(clips, a.offset, a.limit)
    for c in selected:
        print(c["start"], "—", c["end"], c["label"], c["player"])
    if not selected:
        raise SystemExit("В указанном интервале нет подходящих событий.")
    export(selected, a.video, a.out)


if __name__ == "__main__":
    main()
