"""Integrate the sourced framing into the data-generated report, without inference."""
import json
from pathlib import Path


def integrate(root, text):
    root = Path(root)
    sections = root / "research/report_sections"
    if not sections.exists():
        return text
    primary = json.loads((root / "research_results/decision-review-20261218/summary.json").read_text())
    selection = json.loads((root / "research_results/lecture-review-20261218/review_selection.json").read_text())
    # Fail rather than publish the frozen interpretation against different results.
    if (primary["raw_new_calls"], primary["distinct_families"], selection["wrong_to_correct"]) != (144, 16, 0):
        raise ValueError("Report framing no longer matches the saved study")
    if selection["reviewed_previously_correct_share"] != {"numerator": 14, "denominator": 20, "value": 0.7}:
        raise ValueError("Review-selection counts changed; revise interpretation")

    def insert_before(anchor, extra):
        nonlocal text
        if text.count(anchor) != 1:
            raise ValueError(f"Expected a unique report anchor: {anchor}")
        text = text.replace(anchor, extra.rstrip() + "\n\n" + anchor, 1)

    if text.count("## 2. Происхождение данных и единицы анализа") != 1:
        raise ValueError("Report origin section missing or ambiguous")
    text = (sections / "opening.md").read_text().rstrip() + "\n\n" + text[text.index("## 2. Происхождение данных и единицы анализа"):]
    anchor = "### 9A.5. Прослеживаемые примеры и воспроизведение"
    text = text.replace(anchor, "### 9A.6. Прослеживаемые примеры и воспроизведение", 1)
    insert_before("### 9A.6. Прослеживаемые примеры и воспроизведение", (sections / "review_selection.md").read_text())
    insert_before("### 9A.1. Условия и проверяемые величины", (sections / "clean_baseline.md").read_text())
    insert_before("## 9. Анализ ошибок и альтернативные объяснения", (sections / "monitor_invariant.md").read_text())
    insert_before("## 11. Воспроизводимость и состояние реализации", (sections / "next_control.md").read_text())
    old = "Для редакции от 18 декабря дополнительно сохранены"
    start = text.index(old)
    end = text.index("\n\n", start)
    text = text[:start] + (
        "Текущая редакция воспроизводится командой `python3 tools/synthesize_decision_study.py` "
        "в окружении с зависимостями анализа. [Проверки текущей редакции]"
        "(research_results/report-revision-20261218/verification.json) и "
        "[происхождение отчёта, текстовых разделов и входов]"
        "(research_results/report-revision-20261218/report_provenance.json) сохранены отдельно. "
        "[Предыдущая редакция](preservation/20261218/frozen-sources/report.md), "
        "[её проверки](research_results/decision-review-20261218/verification.json) и "
        "[её provenance](research_results/decision-review-20261218/report_provenance.json) "
        "сохранены как исторические материалы; их статус не подменяет проверку нового текста."
    ) + text[end:]
    anchor = "## 12. Заключение"
    if text.count(anchor) != 1:
        raise ValueError("Conclusion section missing or ambiguous")
    result = text[:text.index(anchor)] + (sections / "conclusion.md").read_text()
    appendix = sections / "visual_appendix.md"
    if appendix.exists():
        result = result.rstrip() + "\n\n" + appendix.read_text()
    result = result.replace("[Матрица T01–T10](offline_results/revised/verification/requirements.csv)",
                            "[Актуальная матрица T01–T10](research_results/defense-audit-20261218/requirements_current.csv)")
    return result
