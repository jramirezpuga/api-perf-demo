import glob, json, os, statistics, sys

REQUEST = os.getenv("REQUEST_NAME", "Listar usuarios")
THRESHOLD_PCT = float(os.getenv("THRESHOLD_PCT", "50"))
MIN_DIFF_MS = float(os.getenv("MIN_DIFF_MS", "10"))


def find(node, name):
    if isinstance(node, dict):
        if node.get("name") == name and "stats" in node:
            return node["stats"]
        for value in node.values():
            found = find(value, name)
            if found:
                return found
    return None


def p95_values(folder):
    values = []
    for path in sorted(glob.glob(os.path.join(folder, "*.json"))):
        with open(path, encoding="utf-8") as f:
            stats = find(json.load(f), REQUEST)
        if stats is None:
            sys.exit(f"No encontre '{REQUEST}' en {path}")
        values.append(float(stats["percentiles3"]["total"]))
    if not values:
        sys.exit(f"No hay resultados en {folder}")
    return values


base = p95_values(sys.argv[1])
pr = p95_values(sys.argv[2])
b, p = statistics.median(base), statistics.median(pr)
diff = p - b
pct = (diff / b * 100) if b else float("inf")
regression = pct > THRESHOLD_PCT and diff > MIN_DIFF_MS

base_txt = ", ".join(f"{v:.0f}" for v in base)
pr_txt = ", ".join(f"{v:.0f}" for v in pr)
status = "REGRESION" if regression else "OK"
verdict = "Posible regresion de rendimiento" if regression else "Sin regresion significativa"

lines = [
    f"## [{status}] Performance: {verdict}",
    "",
    f"Endpoint: `{REQUEST}`. p95 en ms, mediana de {len(base)} corridas alternadas.",
    "",
    "| Version | p95 (mediana) | Corridas |",
    "|---|---|---|",
    f"| main | {b:.0f} | {base_txt} |",
    f"| PR | {p:.0f} | {pr_txt} |",
    "",
    f"Diferencia: {diff:+.0f} ms ({pct:+.0f}%). Se marca regresion si supera {THRESHOLD_PCT:.0f}% y {MIN_DIFF_MS:.0f} ms.",
]

with open("report.md", "w", encoding="utf-8") as f:
    f.write("\n".join(lines) + "\n")
print("\n".join(lines))
sys.exit(1 if regression else 0)
