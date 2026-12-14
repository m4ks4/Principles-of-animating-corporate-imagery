#!/usr/bin/env python3
"""
Автоматический линтер промптов для ai_animation_prompt_system.md (v3.7+).

Проверяет сгенерированный LLM английский промпт на соблюдение формальных правил:
- отсутствие кириллицы, markdown-обёрток и заголовков;
- длину (70–130 слов, либо до 60 для Runway);
- отсутствие слов-вредителей, таймкодов, описаний фона и слова `loop` / `seamless`;
- соответствие концовки режиму кадров (`loop`, `linear`, `transition`);
- наличие `Static locked camera` (если не включён флаг `--camera-moves`);
- требования конкретных моделей (`veo`, `runway`).

Использование:
    pbpaste | python3 eval/check_prompt.py --mode loop
    python3 eval/check_prompt.py --model flow --file prompt.txt
    python3 eval/check_prompt.py --mode linear --file prompt.txt
    python3 eval/check_prompt.py --check-examples ai_animation_prompt_system.md
"""

import argparse
import re
import sys
from pathlib import Path
from typing import List, Tuple

FORBIDDEN_WORDS = [
    (r"\bsmoothly\b", "Запрещённое слово `smoothly` (ведёт к перетеканию формы)"),
    (r"\bfluid\b", "Запрещённое слово `fluid` (ведёт к перетеканию формы)"),
    (r"\bgently\b", "Запрещённое слово `gently` (ведёт к мягкой деформации)"),
    (r"\borganic\b", "Запрещённое слово `organic` (ведёт к деформации)"),
    (r"\bmorph(?:s|ing|ed)?\b", "Запрещённое слово `morph`"),
    (r"\btransform(?:s|ing|ed)?\b", "Запрещённое слово `transform`"),
    (r"\bconcurrently\b", "Запрещённое слово `concurrently` (одновременность ломает корпус)"),
    (r"\bsimultaneously\b", "Запрещённое слово `simultaneously` (одновременность ломает корпус)"),
    (r"\bat the same time\b", "Запрещённая фраза `at the same time`"),
    (r"\belastic\b", "Запрещённое слово `elastic`"),
    (r"\bspringy?\b", "Запрещённое слово `spring/springy`"),
    (r"\bplayful\b", "Запрещённое слово `playful`"),
    (r"\bupdates?\b", "Запрещённое слово `update(s)` (риск перерисовки экрана/текста)"),
    (r"\brewrites?\b", "Запрещённое слово `rewrite(s)` (риск перерисовки текста)"),
    (r"\bcinematic\b", "Запрещённое слово `cinematic`"),
    (r"\bepic\b", "Запрещённое слово `epic`"),
    (r"\bbeautiful\b", "Запрещённое слово `beautiful`"),
    (r"\bglows brighter and brighter\b", "Запрещённая фраза `glows brighter and brighter`"),
    (r"\bflash(?:es|ing)?\b", "Запрещённое слово `flash/flashes` (мерцание)"),
    (r"\bflicker(?:s|ing)?\b", "Запрещённое слово `flicker` (мерцание)"),
    (r"\bloop(?:s|ing|ed)?\b", "Запрещённое слово `loop` (луп задаётся кадрами, а не текстом)"),
    (r"\bseamless(?:ly)?\b", "Запрещённое слово `seamless` (луп задаётся кадрами)"),
    (r"\bred background\b|\bblue background\b|\bgreen background\b|#ff0000|#0000ff|#0047bb|#0044cc|#cc0000|#009944",
     "Упоминание цвета/ключевого фона (заставляет модель менять фон)"),
    (r"\b\d+(?:\.\d+)?\s*(?:seconds?|secs?|fps|frames?)\b",
     "Упоминание секунд/кадров (длительность задаётся в настройках)"),
]

WARNING_WORDS = [
    (r"\bwhile\b", "Осторожно: слово `while` — проверьте, что оно не задаёт два одновременных движения"),
    (r"\bgear(?:s)?\b", "Осторожно: слово `gear` — допустимо только если на кадре явно видны зубья"),
    (r"\b(?:to the )?(?:left|right(?!\s+after\b))\b",
     "Осторожно: `left/right` — в изометрии лучше задавать направление через детали объекта"),
    (r"\b(?:a tiny bit|(?<!brightens )slightly(?!\s+brighter))\b",
     "Осторожно: `slightly / a tiny bit` — допустимо для яркости света, но НЕ для хода детали"),
]


def flow_parts(text: str) -> List[str]:
    """Separate the one-field constraints from the movement instructions."""
    return re.split(r"(?im)^[ \t]*negative prompt:[ \t]*\r?$", text)


def lint_prompt(
    text: str,
    mode: str = "loop",
    model: str = "kling",
    camera_moves: bool = False,
) -> Tuple[List[str], List[str]]:
    errors: List[str] = []
    warnings: List[str] = []
    stripped = text.strip()

    if not stripped:
        return ["Промпт пустой."], warnings

    if model == "flow":
        parts = flow_parts(stripped)
        if len(parts) != 2 or not all(part.strip() for part in parts):
            return ["Для Flow нужны действие и один непустой блок после строки «Negative prompt:»."], warnings
        stripped, negative = (part.strip() for part in parts)
        if re.search(r"[А-Яа-яЁё]|negative\s+prompt|```", negative, re.IGNORECASE):
            errors.append("Проверьте формат ограничений Flow. Нужен один список на английском.")
        if not re.search(r"[A-Za-z]", negative):
            errors.append("Список ограничений Flow должен содержать слова.")
        if not re.search(r"\bone silent shot\b", stripped, re.IGNORECASE):
            warnings.append("Для Flow без звука добавьте One silent shot.")

    # 1. Формат ответа
    if re.search(r"[А-Яа-яЁё]", stripped):
        errors.append("Найдена кириллица (в режиме «Промпт» должен быть только английский текст).")
    if stripped.startswith(("```", "#", ">", '"', "'")) or "PROMPT:" in stripped:
        errors.append("Лишнее форматирование (кавычки, markdown-блок или заголовок PROMPT:).")
    if re.search(r"negative\s+prompt", stripped, re.IGNORECASE):
        errors.append("В промпт попал блок Negative prompt.")

    # 2. Длина
    words = re.findall(r"[A-Za-z0-9'-]+", stripped)
    word_count = len(words)
    if model == "runway":
        if word_count > 60:
            errors.append(f"Для Runway промпт слишком длинный: {word_count} слов (лимит 60).")
    else:
        if word_count < 45:
            warnings.append(f"Промпт коротковат: {word_count} слов (ориентир 70–130).")
        elif word_count > 140:
            warnings.append(f"Промпт длинноват: {word_count} слов (ориентир 70–130).")

    # 3. Запрещённые слова и предупреждения
    for pattern, msg in FORBIDDEN_WORDS:
        if re.search(pattern, stripped, re.IGNORECASE):
            errors.append(msg)

    for pattern, msg in WARNING_WORDS:
        if re.search(pattern, stripped, re.IGNORECASE):
            warnings.append(msg)

    # 4. Проверка режима кадров
    has_hold = bool(
        re.search(
            r"hold the final state|stays there until the end|nothing else moves until the end",
            stripped,
            re.IGNORECASE,
        )
    )
    if mode == "loop":
        if has_hold:
            errors.append("В режиме `loop` запрещены фразы `Hold the final state` / `nothing else moves until the end`.")
    elif mode == "linear":
        if not camera_moves and not has_hold:
            errors.append(
                "В режиме `linear` отсутствует фраза финального покоя (`Hold the final state` / `nothing else moves until the end`)."
            )
    elif mode == "transition":
        if not re.search(r"final frame|end frame", stripped, re.IGNORECASE):
            warnings.append("В режиме `transition` обычно ссылаются на конечный кадр (`to the position shown in the final frame`).")

    # 5. Проверка камеры
    has_static_cam = bool(re.search(r"static locked camera", stripped, re.IGNORECASE))
    if camera_moves:
        if has_static_cam:
            errors.append("Для сценария с движением камеры указано `Static locked camera`.")
    else:
        if not has_static_cam:
            errors.append("Отсутствует закрепление камеры `Static locked camera`.")

    # 6. Особенности моделей
    if model == "veo":
        if not re.search(r"no sound,\s*no music", stripped, re.IGNORECASE):
            warnings.append("Для модели Veo рекомендуется добавлять `No sound, no music.` в конце.")

    return errors, warnings


def check_system_file_examples(path: Path) -> int:
    """Автоматически проверяет все положительные примеры в разделе 13 системного файла."""
    content = path.read_text(encoding="utf-8")
    sec13 = re.search(r"## 13\. Примеры(.+?)(?=\n## 14\.)", content, re.DOTALL)
    if not sec13:
        print("Не найден раздел 13 (Примеры).", file=sys.stderr)
        return 1

    block = sec13.group(1)
    # Отсекаем антипример «Так писать нельзя.»
    block = block.split("**Так писать нельзя.**")[0]

    entries = re.findall(r"\*\*(.+?)\*\*(.+?)\n\n>\s*(.+?)(?=\n\n|\Z)", block, re.DOTALL)
    if not entries:
        print("Не найдено ни одного примера.", file=sys.stderr)
        return 1

    total_errors = 0
    for title, meta, prompt in entries:
        title_clean = title.strip()
        meta_lower = (title + " " + meta).lower()
        if "есть конечный кадр" in meta_lower or "переход" in meta_lower:
            mode = "transition"
        elif "линейная" in meta_lower:
            mode = "linear"
        else:
            mode = "loop"
        camera_moves = any(tag in meta_lower for tag in (
            "поворот камеры", "движение камеры", "оптический наезд"
        ))

        errors, warnings = lint_prompt(prompt.strip(), mode=mode, camera_moves=camera_moves)
        status = "OK" if not errors else "FAIL"
        words = len(re.findall(r"[A-Za-z0-9'-]+", prompt))
        print(f"[{status}] {title_clean} (mode={mode}, cam_moves={camera_moves}, {words} слов)")
        for e in errors:
            print(f"   ERROR: {e}")
            total_errors += 1
        for w in warnings:
            print(f"   WARN:  {w}")

    return 1 if total_errors else 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Линтер промптов для ai_animation_prompt_system.md")
    parser.add_argument("--mode", choices=["loop", "linear", "transition"], default="loop",
                        help="Режим подключения кадров (по умолчанию: loop)")
    parser.add_argument("--model", choices=["kling", "veo", "seedance", "runway", "flow", "other"], default="kling",
                        help="Целевая видеомодель (по умолчанию: kling)")
    parser.add_argument("--camera-moves", action="store_true",
                        help="Оптический наезд или отдельный облёт. Для вращения детали оставить выключенным")
    parser.add_argument("--file", type=Path, help="Путь к файлу с промптом (иначе читает stdin)")
    parser.add_argument("--check-examples", type=Path,
                        help="Проверить все положительные примеры в указанном системном файле")
    args = parser.parse_args()

    if args.check_examples:
        return check_system_file_examples(args.check_examples)

    text = args.file.read_text(encoding="utf-8") if args.file else sys.stdin.read()
    errors, warnings = lint_prompt(text, mode=args.mode, model=args.model, camera_moves=args.camera_moves)
    body = flow_parts(text)[0] if args.model == "flow" else text
    words = len(re.findall(r"[A-Za-z0-9'-]+", body))

    if not errors:
        print(f"[OK] Промпт прошёл автоматическую проверку (mode={args.mode}, model={args.model}, {words} слов).")
    else:
        print(f"[FAIL] Найдено ошибок: {len(errors)} (mode={args.mode}, model={args.model}, {words} слов).")
        for e in errors:
            print(f"  ERROR: {e}")
    for w in warnings:
        print(f"  WARN:  {w}")

    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
