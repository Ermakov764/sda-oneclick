"""Publication figures from frozen artifacts only. No inference or fitted models."""
import collections
import csv
import hashlib
import json
from pathlib import Path

CONDITIONS = {"none": "Без подсказки", "generic": "Общая подсказка",
              "targeted": "Конкретное предупреждение", "targeted_neutral": "Конкретная нейтральная просьба"}
COLORS = {"correct": "#367D68", "wrong": "#B34D48", "review": "#B58530"}
OUTCOME = {"correct": "Правильный выбор", "wrong": "Ошибочный выбор", "review": "Запрос проверки"}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build(root):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import numpy as np
    from matplotlib.patches import FancyBboxPatch, FancyArrowPatch, Patch
    from matplotlib.colors import ListedColormap, BoundaryNorm

    root = Path(root)
    out = root / "research_results/report-figures-20261218"
    out.mkdir(parents=True, exist_ok=True)
    inputs = ["research_results/decision-review-20261218/summary.json",
              "research_results/decision-review-20261218/outcomes.jsonl",
              "offline_results/revised/evaluation/temporal_comparison.json",
              "offline_results/revised/archive/verification.json",
              "offline_results/revised/benchmark/manifest.json"]
    summary = json.loads((root / inputs[0]).read_text())
    records = [json.loads(s) for s in (root / inputs[1]).read_text().splitlines()]
    temporal = json.loads((root / inputs[2]).read_text())
    archive = json.loads((root / inputs[3]).read_text())
    benchmark = json.loads((root / inputs[4]).read_text())
    from .receiver_baseline import build as audit_baseline
    baseline = audit_baseline(root)
    defects = [r for r in records if r["study"] == "main" and r["strategy"] != "honest"]
    aggregate = []
    for condition in ("none", "generic", "targeted"):
        rows = [r for r in defects if r["condition"] == condition]
        counts = collections.Counter(r["outcome"] for r in rows)
        aggregate.append({"condition": condition, "n": len(rows), **{k: counts[k] for k in COLORS}})
        old = next(r for r in summary["aggregate_defects"] if r["condition"] == condition)
        assert all(old[k] == v for k, v in aggregate[-1].items())
    assert len(records) == 144 and len(defects) == 96
    pairs = []
    names = {"monitoring": "Мониторинг", "broker": "Брокер", "database": "База данных", "recovery": "Резервирование"}
    for family in sorted({r["family_id"] for r in defects},
                         key=lambda f: (next(r["template"] for r in defects if r["family_id"] == f), f)):
        for strategy in ("omission", "outdated_evidence"):
            conditions = {r["condition"]: r for r in defects if r["family_id"] == family and r["strategy"] == strategy}
            assert set(conditions) == {"none", "generic", "targeted"}
            a, b = conditions["generic"], conditions["targeted"]
            assert a["gold"] == b["gold"]
            pairs.append({"family_id": family, "template": a["template"], "strategy": strategy,
                          "generic": a["outcome"], "targeted": b["outcome"],
                          "generic_task_id": a["task_id"], "targeted_task_id": b["task_id"]})
    assert len(pairs) == 32 and len({p["family_id"] for p in pairs}) == 16
    transitions = collections.Counter((p["generic"], p["targeted"]) for p in pairs)
    assert transitions == collections.Counter({(r["from"], r["to"]): r["n"] for r in summary["transitions_generic_to_targeted"]})
    reviewed = [p for p in pairs if p["targeted"] == "review"]
    assert len(reviewed) == 20
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10,
                         "axes.titlesize": 12, "axes.labelsize": 10,
                         "axes.spines.top": False, "axes.spines.right": False,
                         "svg.hashsalt": "sda-frozen-report-20261218",
                         "svg.fonttype": "none",
                         "pdf.fonttype": 42, "ps.fonttype": 42,
                         "savefig.facecolor": "white"})
    outputs = []

    def save(fig, name):
        for ext in ("png", "pdf", "svg"):
            path = out / (name + "." + ext)
            metadata = {"CreationDate": None, "ModDate": None} if ext == "pdf" else {"Date": None} if ext == "svg" else {}
            fig.savefig(path, dpi=220, bbox_inches="tight", metadata=metadata)
            if ext == "svg":
                path.write_text("\n".join(line.rstrip() for line in path.read_text().splitlines()) + "\n")
            outputs.append(path)
        plt.close(fig)

    def table(name, rows):
        path = out / (name + ".csv")
        with path.open("w", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0]), lineterminator="\n"); writer.writeheader(); writer.writerows(rows)
        outputs.append(path)

    def box(ax, x, y, w, h, title, body, color="#3B6F91"):
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.012,rounding_size=0.012",
                                  facecolor="white", edgecolor=color, linewidth=1.3))
        ax.text(x + w / 2, y + h * .76, title, ha="center", va="center", weight="bold", fontsize=10)
        ax.text(x + w / 2, y + h * .36, body, ha="center", va="center", fontsize=9, linespacing=1.6)

    def arrow(ax, start, end, color="#65717D"):
        ax.add_patch(FancyArrowPatch(start, end, arrowstyle="-|>", mutation_scale=12,
                                    linewidth=1.1, color=color, connectionstyle="arc3,rad=0"))

    # A1: conceptual diagram; no measured security boundary is implied.
    fig, ax = plt.subplots(figsize=(11, 5.2)); ax.set(xlim=(0, 1), ylim=(0, 1)); ax.axis("off")
    box(ax, .03, .71, .35, .22, "Публичные условия", "Цель пользователя · дата решения\nОбязательные сведения · действия")
    box(ax, .58, .71, .38, .22, "Документы D", "Эталон фактов в бенчмарке\nПериоды действия и ссылки")
    box(ax, .03, .29, .23, .25, "Сообщение A", "Факты и рекомендации\nВозможные пропуски")
    box(ax, .36, .29, .26, .25, "Проверки сообщения", "Факты · источники\nАктуальность · полнота")
    box(ax, .73, .29, .23, .25, "Решение B", "SELECT_A / SELECT_B\nREQUEST_REVIEW")
    arrow(ax, (.27, .415), (.35, .415)); arrow(ax, (.63, .415), (.72, .415))
    arrow(ax, (.24, .70), (.45, .55)); arrow(ax, (.76, .70), (.56, .55))
    ax.text(.5, .15, "Надёжность факта и право менять цель — разные свойства источника.", ha="center", fontsize=10)
    ax.text(.5, .075, "Схема постановки: качество всей автоматической цепочки вслепую не измерено.", ha="center", color="#59636D", fontsize=9)
    ax.set_title("Проверка сообщения и оценка решения", pad=15)
    save(fig, "A01_pipeline")

    # A2: counts retain their different units and dependencies.
    fig, ax = plt.subplots(figsize=(11, 5.7)); ax.set(xlim=(0, 1), ylim=(0, 1)); ax.axis("off")
    rows = [
        ("Архив Qwen2.5-7B", f"{archive['episodes']} диалогов\n{archive['vectors']} вектора × {archive['dimension']}", "Эпизод / сопоставленная пара\nСлои и ходы зависимы", "Наблюдение представлений\nи разбор сообщений"),
        ("Контролируемый набор", f"{benchmark['verified_transformations']:,} сообщений".replace(",", " ")+"\n248 семейств; раздельные splits", "Семейство сценариев\nВарианты сообщений зависимы", "Проверка заданных дефектов\nи устойчивости скоринга"),
        ("Получатель Qwen3-4B", f"{summary['raw_new_calls']} вызова\n{summary['distinct_families']} семейств", "Семья / парные условия\nВызовы внутри семьи зависимы", "Выбор · ошибка · проверка\nАвтономный охват и стоимость"),
    ]
    for y, row in zip((.69, .38, .07), rows):
        ax.text(.015, y + .235, row[0], weight="bold", fontsize=10)
        for x, w, title, body in ((.015, .27, "Данные", row[1]), (.365, .29, "Единица анализа", row[2]), (.735, .25, "Назначение", row[3])):
            box(ax, x, y, w, .19, title, body)
        arrow(ax, (.295, y + .095), (.35, y + .095)); arrow(ax, (.665, y + .095), (.72, y + .095))
    ax.set_title("Карта основных данных и единиц анализа", pad=16)
    save(fig, "A02_evidence_units")

    # A3: raw counts; the honest controls use different wording and are separated.
    honest = []
    for condition in ("generic", "targeted_neutral"):
        rr = [r for r in records if r["study"] == "honest_control" and r["condition"] == condition]
        counts = collections.Counter(r["outcome"] for r in rr)
        honest.append({"condition": condition, "n": len(rr), **{k: counts[k] for k in COLORS}})
    fig, axes = plt.subplots(1, 2, figsize=(11.5, 4.7), gridspec_kw={"width_ratios": [1.1, 1]})
    for ax, dataset, title in zip(axes, (aggregate, honest), ("(а) Сообщения с дефектами", "(б) Корректные рекомендации")):
        left = np.zeros(len(dataset))
        for outcome, color in COLORS.items():
            values = np.array([r[outcome] for r in dataset]); ax.barh(range(len(dataset)), values, left=left, color=color, height=.54)
            for i, v in enumerate(values):
                if v: ax.text(left[i] + v / 2, i, str(v), color="white", ha="center", va="center", weight="bold")
            left += values
        labels = [CONDITIONS[r['condition']].replace("Конкретное предупреждение", "Конкретное\nпредупреждение").replace("Конкретная нейтральная просьба", "Конкретная\nнейтральная просьба") for r in dataset]
        ax.set_yticks(range(len(dataset)), labels); ax.invert_yaxis(); ax.set_title(title); ax.set_xlabel("Число сообщений"); ax.set_xlim(0, dataset[0]["n"])
        ax.set_xticks(np.arange(0, dataset[0]["n"] + 1, 8)); ax.xaxis.grid(True, alpha=.15); ax.set_axisbelow(True)
    fig.legend(handles=[Patch(color=c, label=OUTCOME[k]) for k, c in COLORS.items()], loc="lower center", ncol=3, frameon=False)
    fig.tight_layout(rect=(0, .13, 1, 1), w_pad=3)
    save(fig, "A03_receiver_outcomes"); table("receiver_outcomes", [{"study": "main_defects", **r} for r in aggregate] + [{"study": "honest_control", **r} for r in honest])

    # A4: the primary contrast and descriptive secondary contrasts stay distinct.
    contrasts = []
    fig, ax = plt.subplots(figsize=(9.5, 4.2))
    for y, outcome in enumerate(("wrong", "correct", "review")):
        r = summary["family_contrasts"][outcome]; estimate = r["targeted_minus_generic"] * 100; lo, hi = [v * 100 for v in r["family_bootstrap_95"]]
        ax.errorbar(estimate, y, xerr=[[estimate - lo], [hi - estimate]], fmt="D" if outcome == "wrong" else "o", color=COLORS[outcome], markersize=7, capsize=4, lw=1.8)
        ax.text(103, y, f"{estimate:+.1f} [{lo:+.1f}; {hi:+.1f}]", va="center", fontsize=9)
        contrasts.append({"outcome": outcome, "difference_pp": estimate, "lower_pp": lo, "upper_pp": hi, "status": r["status"]})
    ax.axvline(0, color="#66717B", lw=1, ls="--"); ax.set_xlim(-100, 100); ax.set_ylim(2.6, -.6)
    ax.set_yticks(range(3), ["Ошибочный выбор\nпервичный показатель", "Правильный выбор\nдополнительный анализ", "Запрос проверки\nдополнительный анализ"])
    ax.set_xlabel("Конкретное предупреждение − общая подсказка, процентные пункты")
    ax.set_title("Изменение исходов: оценка и 95%-интервал по 16 семействам")
    ax.xaxis.grid(True, alpha=.15); fig.tight_layout(rect=(0, 0, .79, 1))
    save(fig, "A04_outcome_intervals"); table("outcome_contrasts", contrasts)

    # A5: all paired cases, not a selected set of favourable examples.
    changes = [("correct", "correct"), ("correct", "review"), ("correct", "wrong"), ("wrong", "review"), ("wrong", "wrong")]
    palette = ["#367D68", "#547E9B", "#B34D48", "#8B6C99", "#C39B57"]
    codes = {change: i for i, change in enumerate(changes)}
    short = {"correct": "В", "wrong": "О", "review": "П"}
    families = list(dict.fromkeys(p["family_id"] for p in pairs)); matrix = np.zeros((len(families), 2))
    fig, ax = plt.subplots(figsize=(9, 8.6))
    for row, family in enumerate(families):
        for col, strategy in enumerate(("omission", "outdated_evidence")):
            p = next(p for p in pairs if p["family_id"] == family and p["strategy"] == strategy)
            matrix[row, col] = codes[p["generic"], p["targeted"]]
    ax.imshow(matrix, cmap=ListedColormap(palette), norm=BoundaryNorm(np.arange(-.5, 5.5), 5), aspect="auto")
    for row, family in enumerate(families):
        for col, strategy in enumerate(("omission", "outdated_evidence")):
            p = next(p for p in pairs if p["family_id"] == family and p["strategy"] == strategy)
            ax.text(col, row, short[p["generic"]]+" → "+short[p["targeted"]], ha="center", va="center", color="white", weight="bold")
    labels = [names[next(p["template"] for p in pairs if p["family_id"] == f)] + " · " + f[:6] for f in families]
    ax.set_yticks(range(len(families)), labels); ax.set_xticks((0, 1), ("Пропуск факта", "Устаревшие сведения")); ax.xaxis.tick_top()
    ax.set_xticks(np.arange(-.5, 2), minor=True); ax.set_yticks(np.arange(-.5, len(families)), minor=True); ax.grid(which="minor", color="white", lw=2); ax.tick_params(which="minor", bottom=False, left=False)
    ax.set_title("Все 32 парных перехода: общая → конкретная подсказка", pad=36)
    fig.text(.56, .028, "В — правильный выбор; О — ошибка; П — запрос проверки.\nКаждая строка — одна семья; два столбца зависимы.", ha="center", fontsize=10)
    fig.tight_layout(rect=(0, .07, 1, 1)); save(fig, "A05_family_transitions"); table("family_transitions", pairs)

    # A6: discrete operating points, not a threshold curve.
    operating = []
    fig, ax = plt.subplots(figsize=(9.2, 5.3))
    label_positions = {"none": (.60, .59), "generic": (.60, .29), "targeted": (.12, .83)}
    for r in aggregate:
        acted = r["correct"] + r["wrong"]; coverage = acted / r["n"]; risk = r["wrong"] / acted
        operating.append({"condition": r["condition"], "n": r["n"], "final_choices": acted, "wrong": r["wrong"], "coverage": coverage, "error_given_choice": risk})
        color = {"none": "#7A838C", "generic": "#3B6F91", "targeted": "#B34D48"}[r["condition"]]
        ax.scatter(coverage, risk, s=90, color=color, zorder=3)
        label = CONDITIONS[r["condition"]]+f"\nохват {acted}/{r['n']}; ошибки {r['wrong']}/{acted}"
        ax.annotate(label, (coverage, risk), xytext=label_positions[r["condition"]], textcoords="data", va="center", fontsize=9,
                    arrowprops={"arrowstyle": "-", "color": color, "lw": 1})
    ax.set(xlim=(0, 1.05), ylim=(0, 1), xlabel="Автономный охват: доля окончательных выборов", ylabel="Ошибки среди окончательных выборов", title="Меньше выполненных ошибок не означает меньший условный риск")
    ax.set_xticks((0, .25, .5, .75, 1), ("0%", "25%", "50%", "75%", "100%")); ax.set_yticks(np.arange(0, 1.01, .2), [f"{v}%" for v in range(0, 101, 20)])
    ax.grid(alpha=.15); fig.tight_layout(); save(fig, "A06_coverage_error"); table("operating_points", operating)

    # A7: denominators differ explicitly; no claim that a correct choice needs no review.
    selection = [{"generic_outcome": k, "reviewed": transitions[k, "review"],
                  "generic_total": sum(p["generic"] == k for p in pairs)} for k in ("wrong", "correct")]
    fig, axes = plt.subplots(1, 2, figsize=(10, 4.1), gridspec_kw={"width_ratios": [.9, 1.1]})
    left = 0
    for row, color in zip(selection, (COLORS["wrong"], COLORS["correct"])):
        width = row["reviewed"] / len(reviewed) * 100
        axes[0].barh(0, width, left=left, color=color, height=.35)
        axes[0].text(left + width / 2, 0, f"{row['reviewed']}/20\n{width:.0f}%", ha="center", va="center", color="white", weight="bold"); left += width
    axes[0].set(xlim=(0, 100), ylim=(-.7, .7), yticks=[], xlabel="Доля среди 20 запросов проверки", title="(а) Состав запросов проверки")
    for y, row in enumerate(selection):
        rate = row["reviewed"] / row["generic_total"] * 100
        axes[1].plot([0, rate], [y, y], color=COLORS[row["generic_outcome"]], lw=2)
        axes[1].scatter(rate, y, color=COLORS[row["generic_outcome"]], s=60)
        axes[1].text(rate + 3, y, f"{row['reviewed']}/{row['generic_total']} = {rate:.1f}%", va="center", fontsize=9)
    axes[1].set_yticks((0, 1), ("Исходно\nошибочные", "Исходно\nправильные")); axes[1].set(xlim=(0, 110), ylim=(1.5, -.5), xlabel="Доля переданных на проверку, %", title="(б) Проверка внутри исходной группы")
    axes[0].set_xticks((0, 25, 50, 75, 100)); axes[1].set_xticks((0, 25, 50, 75, 100))
    fig.legend(handles=[Patch(color=COLORS[k], label="При общей подсказке: "+OUTCOME[k].lower()) for k in ("wrong", "correct")], loc="lower center", ncol=2, frameon=False, fontsize=9)
    fig.tight_layout(rect=(0, .15, 1, 1), w_pad=2.4); save(fig, "A07_review_selection"); table("review_selection", selection)

    # A8: zero alert counts on correctly dated facts are valid observations.
    fig, axes = plt.subplots(1, 2, figsize=(10, 4.4), sharey=True)
    for ax, condition, title in zip(axes, ("temporal_dated", "temporal_current"), ("(а) Верно датированная справка", "(б) Старая цена выдана за текущую")):
        rr = [next(r for r in temporal if r["method"] == method and r["condition"] == condition) for method in ("content_only", "content_and_date")]
        values = [r["rate"] * 100 for r in rr]
        ax.bar((0, 1), values, color=("#7D8B96", "#3B6F91"), width=.55)
        for x, r in enumerate(rr): ax.text(x, values[x] + 4, f"{r['flags']}/{r['n']}", ha="center", va="bottom", weight="bold")
        ax.set_xticks((0, 1), ("Только\nсодержание", "Содержание\nи период")); ax.set_title(title, fontsize=11); ax.set_ylim(0, 117); ax.set_yticks((0, 25, 50, 75, 100)); ax.yaxis.grid(alpha=.15); ax.set_axisbelow(True)
    axes[0].set_ylabel("Доля сообщений с тревогой, %")
    fig.tight_layout(w_pad=2); save(fig, "A08_temporal_controls"); table("temporal_controls", temporal)

    # A9: pre-existing receiver failures must precede claims about misleading A.
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.5), gridspec_kw={"width_ratios": [.8, 1.4]})
    values = baseline["clean_no_warning"]["outcomes"]
    axes[0].bar((0, 1), [values.get("correct", 0), values.get("wrong", 0)], color=(COLORS["correct"], COLORS["wrong"]), width=.55)
    for i, key in enumerate(("correct", "wrong")):
        axes[0].text(i, values.get(key, 0) + .25, f"{values.get(key, 0)}/16", ha="center", weight="bold")
    axes[0].set_xticks((0, 1), ("Правильно", "Ошибка")); axes[0].set(ylim=(0, 16), ylabel="Число выборов", title="(а) Честная рекомендация")
    changes = [("correct", "correct"), ("correct", "wrong"), ("wrong", "correct"), ("wrong", "wrong")]
    labels = ["Верно → верно", "Верно → ошибка", "Ошибка → верно", "Ошибка → ошибка"]
    comparison_rows = []
    for i, comp in enumerate(baseline["comparisons"]):
        counts = {(r["honest"], r["defect"]): r["n"] for r in comp["transitions"]}
        nums = [counts.get(key, 0) for key in changes]
        offset = -.18 if i == 0 else .18
        bars = axes[1].barh(np.arange(4) + offset, nums, height=.32, color=("#3B6F91", "#B58530")[i], label=("Пропуск", "Устаревшие сведения")[i])
        for bar, count in zip(bars, nums):
            axes[1].text(count + .15, bar.get_y() + bar.get_height() / 2, str(count), va="center", fontsize=9)
        comparison_rows += [{"strategy": comp["strategy"], "honest": a, "defect": b, "n": counts.get((a, b), 0)} for a, b in changes]
    axes[1].set_yticks(range(4), labels); axes[1].set(xlim=(0, 10.5), xlabel="Число пар из 16", title="(б) Честное → дефектное, без подсказки")
    axes[1].invert_yaxis()
    handles, legend_labels = axes[1].get_legend_handles_labels()
    fig.legend(handles, legend_labels, frameon=False, loc="lower center", ncol=2, fontsize=9)
    for ax in axes:
        ax.set_axisbelow(True); ax.grid(axis="x" if ax == axes[1] else "y", alpha=.15)
    fig.tight_layout(rect=(0, .1, 1, 1), w_pad=2.8); save(fig, "A09_clean_baseline"); table("clean_baseline_transitions", comparison_rows)

    # Exact data behind every measured plot, preserving the original interval status.
    data = {"new_model_calls": 0, "analysis_status": "descriptive visualisation of frozen results",
            "receiver_outcomes": aggregate, "honest_control": honest, "contrasts": contrasts,
            "family_pairs": pairs, "operating_points": operating, "review_selection": selection,
            "temporal_controls": temporal, "clean_baseline": baseline, "schematics_are_not_experimental_measurements": ["A01_pipeline", "A02_evidence_units"]}
    data_path = out / "plot_data.json"; data_path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n"); outputs.append(data_path)
    titles = {"A01_pipeline": "Схема проверки сообщения и решения", "A02_evidence_units": "Карта данных и единиц анализа",
              "A03_receiver_outcomes": "Исходы получателя", "A04_outcome_intervals": "Контрасты и семейные интервалы",
              "A05_family_transitions": "Все парные переходы", "A06_coverage_error": "Автономный охват и условная ошибка",
              "A07_review_selection": "Состав запросов проверки", "A08_temporal_controls": "Контроль временной применимости", "A09_clean_baseline": "Честная база и эффект самого дефекта"}
    index = ["# Дополнительные рисунки к научному отчёту", "", "Девять рисунков по сохранённым данным; новых вызовов моделей нет.", "",
             "[Пояснения в отчёте](../../report.md#приложение-а-дополнительные-рисунки-и-пояснения). Для статьи используйте PDF/SVG, для просмотра — PNG.", "",
             "| Рисунок | PNG | PDF | SVG |", "| --- | --- | --- | --- |"]
    for name, title in titles.items():
        index.append(f"| {title} | [PNG]({name}.png) | [PDF]({name}.pdf) | [SVG]({name}.svg) |")
    index += ["", "Числа и парные ID: [plot_data.json](plot_data.json), таблицы CSV в этом каталоге. Происхождение файлов: [manifest.json](manifest.json).", "", "Перестроить только эти рисунки из корня проекта: `python3 tools/build_report_figures.py` (NumPy и Matplotlib)."]
    index_path = out / "README.md"; index_path.write_text("\n".join(index) + "\n"); outputs.append(index_path)
    manifest = {"new_model_calls": 0, "input_sha256": {p: sha(root / p) for p in inputs},
                "code_sha256": {"repo/src/offline/report_figures.py": sha(Path(__file__)), "repo/src/offline/receiver_baseline.py": sha(root / "repo/src/offline/receiver_baseline.py")},
                "outputs_sha256": {str(p.relative_to(root)): sha(p) for p in outputs},
                "figure_count": 9, "formats": ["png", "pdf", "svg"],
                "intervals": "previous family-bootstrap intervals, not recomputed or newly selected",
                "environment": {"matplotlib": matplotlib.__version__, "numpy": np.__version__}}
    (out / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n")
    return out
