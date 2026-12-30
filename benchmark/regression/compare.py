#!/usr/bin/env python3
"""Runs the benchmark volcanoes through two versions of the app and compares
every value. Started by run.sh, inside the container; standard library only.

Both versions run here, now, with the same libraries: a difference can only
come from the code. Volcanoes with a reference rim are measured twice, with the
automatic rim and with the reference one.

Two more checks concern the new version alone. "re-import": the automatic rim,
exported and read back as a rim of the user, must give the values of the run.
"position": what changes if a reference rim given in true coordinates is
measured where it is, and not half a cell to the south-east as up to v0.5.3
(information, not a test).
"""
import argparse
import csv
import hashlib
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path

IGNORED = re.compile(r"timestamp")  # the only value that must change
CAVITY = "volume_model.inputs_used.caldera_depth."
DEPTH = CAVITY + "depth_ref_m"
MAIN = {"area": "morphometrics.A_caldera_m2", "depth": DEPTH, "maximum depth": CAVITY + "depth_max_min_m",
        "volume": "volumes.V_caldera_m3"}


class App:
    def __init__(self, name, backend, port, work, python):
        self.name, self.url = name, f"http://127.0.0.1:{port}"
        self.out, up = work / name / "outputs", work / name / "uploads"
        self.out.mkdir(parents=True, exist_ok=True)
        up.mkdir(parents=True, exist_ok=True)
        env = dict(os.environ, PORT=str(port), PYTHON_BIN=python, OUTPUTS_DIR=str(self.out), UPLOADS_DIR=str(up),
                   HEADLESS="1", MPLBACKEND="Agg", QT_QPA_PLATFORM="offscreen")
        self.log = open(work / name / "server.log", "w")
        self.process = subprocess.Popen(["node", "server.js"], cwd=backend, env=env, stdout=self.log, stderr=subprocess.STDOUT)
        for _ in range(60):
            if self.process.poll() is not None:
                break
            try:
                self.get("/health")
                return
            except OSError:
                time.sleep(0.5)
        raise SystemExit(f"The server of {name} did not start: see {work / name / 'server.log'}")

    def stop(self):
        self.process.terminate()
        self.process.wait(10)
        self.log.close()

    def send(self, path, data=None, kind=None):
        request = urllib.request.Request(self.url + path, data=data, headers={"Content-Type": kind} if kind else {})
        try:
            with urllib.request.urlopen(request, timeout=1800) as answer:
                return json.loads(answer.read())
        except urllib.error.HTTPError as e:
            raise RuntimeError(f"{self.name}: {path} answered {e.code}: {e.read().decode(errors='replace')[:300]}") from None

    def get(self, path):
        return self.send(path)

    def form(self, path, fields, file=None):
        mark = uuid.uuid4().hex
        body = b"".join(f'--{mark}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode() for k, v in fields.items())
        if file:
            body += (f'--{mark}\r\nContent-Disposition: form-data; name="demFile"; filename="{file.name}"\r\n'
                     "Content-Type: image/tiff\r\n\r\n").encode() + file.read_bytes() + b"\r\n"
        return self.send(path, body + f"--{mark}--\r\n".encode(), f"multipart/form-data; boundary={mark}")

    def prepare(self, dem, vnum):
        run = self.form("/process", {"originalFileName": dem.name, "vnum": vnum}, dem)["processId"]
        last_file, end = self.out / run / "analysis_images.json", time.time() + 1800
        while time.time() < end:
            state = self.get(f"/processStatus/{run}")
            if state["status"] == "completed":
                return run
            if state["status"] != "processing":
                raise RuntimeError(f"{self.name}: step 1 failed. {state.get('error', '')}")
            # up to v0.5.3 step 1 announces its end on port 5000 only, where this
            # server is not: its last file tells the same
            if last_file.exists() and time.time() - last_file.stat().st_mtime > 4:
                self.send(f"/processComplete/{run}", b"", "application/json")
            time.sleep(0.5)
        raise RuntimeError(f"{self.name}: step 1 did not end in 30 minutes")

    def measure(self, run, rim=None):
        """rim: GeoJSON text, or None for the automatic rim."""
        if rim:
            self.send(f"/api/rim/{run}", rim.encode(), "application/json")
        self.form("/calculateVolume", {"processId": run})
        folder = self.out / run
        found = list(folder.glob("metrics_*.json"))
        if len(found) != 1:
            raise RuntimeError(f"{self.name}: {len(found)} metrics files in {folder}")
        text = found[0].read_text().replace(run, "RUN").replace(str(self.out), "OUT")
        values = dict(flat(json.loads(text)))
        for name in ("dem_working.tif", "caldera_rim_auto.geojson"):
            path = folder / name
            data = path.read_bytes().replace(run.encode(), b"RUN") if path.exists() else b""
            values[f"file {name}"] = hashlib.sha256(data).hexdigest()[:16] if data else "absent"
        return values


def flat(node, path=""):
    if isinstance(node, dict):
        for k, v in node.items():
            yield from flat(v, f"{path}.{k}" if path else k)
    elif isinstance(node, list):
        for i, v in enumerate(node):
            yield from flat(v, f"{path}[{i}]")
    else:
        yield path, repr(node)  # repr: every digit counts, and NaN equals NaN


def line(name, kind, values, compared, outcome):
    return [name, kind, number(values, MAIN["area"], 1e6, 4), number(values, DEPTH, 1, 4),
            number(values, MAIN["volume"], 1e9, 4), compared, outcome]


def show(table, row):
    table.append(row)
    print(f"{row[0]:<22} {row[1]:<10} {row[2]:>8} km2 {row[3]:>7} m {row[4]:>9} km3   {row[6]}", flush=True)


def number(values, key, scale, digits):
    try:
        return f"{float(values[key]) / scale:.{digits}g}"
    except (KeyError, ValueError):
        return "-"


def changes(before, after):
    """Largest relative change of the main values, and all of them as text."""
    worst, text = 0.0, []
    for name, key in MAIN.items():
        a, b = float(before[key]), float(after[key])
        change = abs(b - a) / abs(a) if a else abs(b - a)
        worst = max(worst, change)
        text.append(f"{name} {100 * (b - a) / a if a else 0:+.2f}%")
    return worst, ", ".join(text)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--old", type=Path, required=True, help="backend folder of the reference version")
    p.add_argument("--new", type=Path, required=True, help="backend folder of the version to test")
    p.add_argument("--dems", type=Path, required=True)
    p.add_argument("--rims", type=Path, required=True)
    p.add_argument("--cases", type=Path, required=True)
    p.add_argument("--work", type=Path, required=True)
    a = p.parse_args()

    cases = list(csv.DictReader(open(a.cases, encoding="utf-8")))
    absent = [c["dem"] for c in cases if not (a.dems / c["dem"]).is_file()]
    if absent:
        raise SystemExit(f"DEMs not found in {a.dems}: {', '.join(absent)}")

    for name, folder in (("old", a.old), ("new", a.new)):
        version = json.loads((folder / "package.json").read_text())["version"]
        engine = hashlib.sha256((folder / "scripts" / "volume_unified.py").read_bytes()).hexdigest()[:12]
        print(f"{name}: version {version}, engine file {engine}")
    print(f"{len(cases)} volcanoes, {sum(bool(c['rim']) for c in cases)} also with their reference rim\n", flush=True)

    table = [["case", "rim", "area_km2", "depth_m", "volume_km3", "values_compared", "outcome"]]
    differences, start = [], time.time()
    old = new = None
    try:
        old = App("old", a.old.resolve(), 5101, a.work, sys.executable)
        new = App("new", a.new.resolve(), 5102, a.work, sys.executable)
        for c in cases:
            dem = a.dems / c["dem"]
            runs, kinds = {}, [("automatic", None)]
            if c["rim"]:
                kinds.append(("reference", (a.rims / c["rim"]).read_text(encoding="utf-8")))
            for kind, rim in kinds:
                try:
                    results = []
                    for app in (old, new):
                        runs.setdefault(app.name, None)
                        runs[app.name] = runs[app.name] or app.prepare(dem, c["vnum"])
                        results.append(app.measure(runs[app.name], rim))
                    x, y = results
                    keys = [k for k in sorted(x.keys() | y.keys()) if not IGNORED.search(k)]
                    wrong = [k for k in keys if x.get(k) != y.get(k)]
                    outcome = "identical" if not wrong else f"DIFFERENT ({len(wrong)})"
                    differences += [f"{c['name']} ({kind}) {k}: {x.get(k)} -> {y.get(k)}" for k in wrong]
                    row = line(c["name"], kind, y, len(keys), outcome)
                except (RuntimeError, OSError, ValueError) as e:
                    differences.append(f"{c['name']} ({kind}) {e}")
                    row = [c["name"], kind, "-", "-", "-", 0, "ERROR"]
                    y = None
                show(table, row)
                if y is None:
                    continue
                try:
                    if kind == "automatic" and y.get(CAVITY + "fallback_used") == "False":
                        rim = (new.out / runs["new"] / "caldera_rim_auto.geojson").read_text(encoding="utf-8")
                        z = new.measure(runs["new"], rim)
                        gap, text = changes(y, z)
                        if gap > 1e-6:
                            differences.append(f"{c['name']} (re-import) {text}")
                        show(table, line(c["name"], "re-import", z, len(MAIN), "same as the run" if gap <= 1e-6 else f"DIFFERENT: {text}"))
                    if kind == "reference" and c.get("true_position"):
                        feature = json.loads(rim)
                        feature["properties"].pop("pixel_convention", None)
                        z = new.measure(runs["new"], json.dumps(feature))
                        show(table, line(c["name"], "position", z, len(MAIN), changes(y, z)[1]))
                except (RuntimeError, OSError, ValueError, KeyError) as e:
                    differences.append(f"{c['name']} (after {kind}) {e}")
    finally:
        for app in (old, new):
            if app:
                app.stop()

    done = [r for r in table[1:] if r[1] in ("automatic", "reference")]
    again = [r for r in table[1:] if r[1] == "re-import"]
    same = {c["name"] for c in cases} - {r[0] for r in done if r[6] != "identical"}
    with open(a.work / "result.csv", "w", newline="", encoding="utf-8") as f:
        csv.writer(f).writerows(table)
    if differences:
        (a.work / "differences.txt").write_text("\n".join(differences) + "\n", encoding="utf-8")
    print(f"\nRESULT: {len(same)} of {len(cases)} volcanoes identical, {len(done)} measurements, {(time.time() - start) / 60:.0f} minutes")
    print(f"RE-IMPORT: {sum(r[6] == 'same as the run' for r in again)} of {len(again)} automatic rims give the values of their run")
    for d in differences[:40]:
        print("  ", d)
    return 1 if differences else 0


if __name__ == "__main__":
    raise SystemExit(main())
