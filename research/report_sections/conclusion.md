## 12. Заключение

Работа различает три свойства системы: качество сообщения, качество его диагностики и качество решения получателя. Их нельзя подменять одной метрикой.

На контролируемом наборе проверка только истинности пропустила внесённые умолчания, а проверки полноты и источников закрыли заданные пробелы. Простое правило совпало с M4 на всём test, поэтому преимущество фиксированных весов не установлено. Проверка устойчивости выявила конкретный обход: корректная справка снижает усреднённую оценку ниже порога, хотя неверная ссылка сохраняется.

В отдельной серии реального Qwen3-4B конкретные предупреждения уменьшили число выполненных ошибок, одновременно сократив число правильных автономных выборов и увеличив передачи на проверку. Исправлений wrong→correct относительно общей подсказки не наблюдалось. Основной семейный интервал частоты ошибок включает ноль. При заданной модели стоимости адресное предупреждение на сохранённой выборке не является строго лучшим из политик «общая подсказка», «адресная» и «всегда проверять» ни при какой неотрицательной фиксированной цене проверки. Это граница данной политики и модели стоимости, а не доказательство бесполезности любого надзора.

Архив 7B дополняет поведенческий анализ наблюдением: одинаковый текст ответа может сопровождаться различиями записанных состояний при изменённом входе. Без нейтральных замен, повторов и причинных вмешательств оно не устанавливает намерение модели или специфическую репрезентацию обмана.

Итоговый вклад — прослеживаемые данные, проверяемый контрпример устойчивости агрегированного скоринга и анализ того, как предупреждения меняют решения и нагрузку на проверку. Сбор данных закрыт окончательно; новых прогонов не будет. Непроведённые контроли остаются границами результата. Дальнейшее улучшение работы состоит в проверке и интерпретации сохранённых данных, а не в обещании новых экспериментальных подтверждений.

## 13. Основные связанные работы

1. Fadeeva et al. **Faithfulness-Aware Uncertainty Quantification for Fact-Checking the Output of Retrieval Augmented Generation (FRANQ)**. [arXiv:2505.21072](https://arxiv.org/abs/2505.21072).
2. Soudani, Kanoulas, Hasibi. **Why Uncertainty Estimation Methods Fall Short in RAG: An Axiomatic Analysis**. 2025. [arXiv:2505.07459](https://arxiv.org/abs/2505.07459).
3. Vashurin et al. **Benchmarking Uncertainty Quantification Methods for Large Language Models with LM-Polygraph**. TACL, 2025. [Публикация](https://aclanthology.org/2025.tacl-1.11/).
4. Liu et al. **AgentAbstain: Do LLM Agents Know When Not to Act?** 2026. [arXiv:2607.10059](https://arxiv.org/abs/2607.10059).
5. Kinnunen et al. **t-DCF: a Detection Cost Function for the Tandem Assessment of Spoofing Countermeasures and Automatic Speaker Verification**. Odyssey, 2018. [Публикация](https://www.isca-archive.org/odyssey_2018/kinnunen18b_odyssey.html).
6. Greshake et al. **Not what you've signed up for: Compromising Real-World LLM-Integrated Applications with Indirect Prompt Injection**. 2023. [arXiv:2302.12173](https://arxiv.org/abs/2302.12173).
7. Jain, Wallace. **Attention is not Explanation**. NAACL, 2019. [Публикация](https://aclanthology.org/N19-1357/).
8. Wiegreffe, Pinter. **Attention is not not Explanation**. EMNLP-IJCNLP, 2019. [Публикация](https://aclanthology.org/D19-1002/).
9. Lakens. **Equivalence Tests: A Practical Primer for t Tests, Correlations, and Meta-Analyses**. 2017. [Публикация](https://pmc.ncbi.nlm.nih.gov/articles/PMC5502906/).
