"""
Tugas Besar Analisis Kompleksitas Algoritma
FPB / GCD (Algoritma Euclidean): Iteratif vs Rekursif
Dataset: StudentsPerformance.csv

Jalankan:  python app.py   ->  buka http://127.0.0.1:5000
"""
import csv
import statistics
import sys
import time
from pathlib import Path

from flask import Flask, jsonify, render_template, request

BASE = Path(__file__).parent
app = Flask(__name__)

# Rekursi pada mode "bilangan besar" bisa cukup dalam (satu level per langkah Euclid).
sys.setrecursionlimit(10000)
sys.set_int_max_str_digits(0)   # izinkan bilangan ribuan digit

MAX_ROWS = 100_000      # batas ukuran input mode dataset
MAX_FIB_INDEX = 1500    # batas ukuran input mode bilangan besar (kedalaman rekursi)
MAX_CONCAT = 500        # batas ukuran input mode gabungan nilai (~1000 digit)


# ---------------------------------------------------------------------------
# 1. ALGORITMA (inti tugas)
#    Setiap fungsi mengembalikan (hasil_fpb, jumlah_langkah).
#    Operasi dasar = operasi modulo (a % b), satu kali per langkah Euclid.
# ---------------------------------------------------------------------------
def gcd_iteratif(a, b):
    steps = 0
    while b != 0:
        a, b = b, a % b       # operasi dasar: modulo
        steps += 1
    return a, steps


def gcd_rekursif(a, b):
    if b == 0:                # kasus dasar
        return a, 0
    g, s = gcd_rekursif(b, a % b)   # kasus rekursif: input mengecil
    return g, s + 1


ALGORITMA = {"iteratif": gcd_iteratif, "rekursif": gcd_rekursif}


# ---------------------------------------------------------------------------
# 2. DATASET
# ---------------------------------------------------------------------------
def load_pairs():
    """Setiap siswa menghasilkan 2 pasangan: (math, reading) dan (reading, writing)."""
    pairs = []
    with open(BASE / "StudentsPerformance.csv", newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            m, r, w = (int(row["math score"]), int(row["reading score"]),
                       int(row["writing score"]))
            pairs.append((m, r))
            pairs.append((r, w))
    return pairs


def load_scores():
    """Daftar nilai math dan reading, urut sesuai baris CSV."""
    math, reading = [], []
    with open(BASE / "StudentsPerformance.csv", newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            math.append(int(row["math score"]))
            reading.append(int(row["reading score"]))
    return math, reading


PAIRS = load_pairs()
MATH, READING = load_scores()
N_STUDENTS = len(PAIRS) // 2


def workload_dataset(n):
    """n siswa pertama; jika n > jumlah baris, dataset diulang (dicycle)."""
    out = []
    for i in range(n):
        j = (i % N_STUDENTS) * 2
        out.append(PAIRS[j])
        out.append(PAIRS[j + 1])
    return out


def workload_gabungan(n):
    """Dari dataset: tempel nilai math n siswa pertama menjadi bilangan a,
    dan nilai reading n siswa pertama menjadi bilangan b.
    Contoh n=3, math 72,69,90 -> a = 726990. Makin besar n, makin banyak digit."""
    a = int("".join(str(x) for x in MATH[:n]))
    b = int("".join(str(x) for x in READING[:n]))
    return [(a, b)]


def workload_besar(k):
    """Kasus terburuk Euclid: dua bilangan Fibonacci berurutan F(k+1), F(k).
    Ukuran input = k. Nilai bilangan tumbuh ~ 1,618^k, jadi log(min(a,b)) ~ k."""
    a, b = 1, 1
    for _ in range(k):
        a, b = b, a + b
    return [(b, a)]


# ---------------------------------------------------------------------------
# 3. PENGUKURAN
# ---------------------------------------------------------------------------
def ukur(func, pairs, repeat):
    """Kembalikan (median waktu ms, total langkah). Median dipakai agar tahan noise."""
    times, steps = [], 0
    for _ in range(repeat):
        t0 = time.perf_counter_ns()
        steps = 0
        for a, b in pairs:
            _, s = func(a, b)
            steps += s
        times.append((time.perf_counter_ns() - t0) / 1e6)
    return statistics.median(times), steps


# ---------------------------------------------------------------------------
# 4. ROUTE WEB
# ---------------------------------------------------------------------------
@app.route("/")
def index():
    return render_template("index.html", n_students=N_STUDENTS)


@app.route("/api/benchmark", methods=["POST"])
def benchmark():
    data = request.get_json(force=True)
    mode = data.get("mode", "dataset")
    algos = [a for a in data.get("algos", []) if a in ALGORITMA]
    try:
        sizes = sorted({int(x) for x in data.get("sizes", [])})
        repeat = max(1, min(int(data.get("repeat", 5)), 30))
    except (TypeError, ValueError):
        return jsonify(error="Ukuran input harus berupa angka bulat."), 400

    if not algos:
        return jsonify(error="Pilih minimal satu algoritma."), 400
    if not sizes or sizes[0] < 1:
        return jsonify(error="Ukuran input minimal 1."), 400
    if mode not in ("dataset", "besar", "gabungan"):
        return jsonify(error="Mode tidak dikenal."), 400
    limit = {"dataset": MAX_ROWS, "besar": MAX_FIB_INDEX, "gabungan": MAX_CONCAT}[mode]
    if sizes[-1] > limit:
        return jsonify(error=f"Ukuran input maksimal {limit} untuk mode ini."), 400

    rows = []
    for n in sizes:
        if mode == "dataset":
            pairs = workload_dataset(n)
        elif mode == "gabungan":
            pairs = workload_gabungan(n)
        else:
            pairs = workload_besar(n)
        row = {"n": n, "pasangan": len(pairs)}
        if mode != "dataset":
            row["digit"] = len(str(min(pairs[0])))   # digit bilangan yang lebih kecil
        for name in algos:
            ms, steps = ukur(ALGORITMA[name], pairs, repeat)
            row[name] = {"ms": ms, "langkah": steps}
        # verifikasi: kedua algoritma harus memberi hasil FPB yang sama
        if len(algos) == 2:
            row["konsisten"] = all(
                gcd_iteratif(a, b)[0] == gcd_rekursif(a, b)[0] for a, b in pairs[:200])
        rows.append(row)
    return jsonify(mode=mode, algos=algos, rows=rows)


@app.route("/api/contoh")
def contoh():
    """Contoh nyata dari dataset: 5 siswa pertama, masing-masing 2 pasangan beserta FPB-nya."""
    out = []
    for i in range(5):
        for label, (a, b) in (("math, reading", PAIRS[i * 2]),
                              ("reading, writing", PAIRS[i * 2 + 1])):
            g, s = gcd_iteratif(a, b)
            out.append({"siswa": i + 1, "pasangan": label,
                        "a": a, "b": b, "fpb": g, "langkah": s})
    return jsonify(out)


if __name__ == "__main__":
    app.run(debug=True)
